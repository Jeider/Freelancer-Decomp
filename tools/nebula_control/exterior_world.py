"""Read the installed universe, verify exterior routing and render D3D9 comparisons offline."""
from pathlib import Path
import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile

import sigma8_exterior as gpu

OUT = gpu.ROOT / 'out/graphics_settings/nebula_exterior/world'
REFRACTION = gpu.SHADER.with_name('nebula_refraction.hlsl')
DATA = gpu.GAME / 'DATA'
UNIVERSE = DATA / 'UNIVERSE'
SKIP = {'sig13', 'tau23', 'om7', 'tau31'}


def sections(text):
    for part in re.split(r'(?m)^\s*\[', text.lower())[1:]:
        name, _, body = part.partition(']')
        values = {}
        for line in body.splitlines():
            key, eq, value = line.partition(';')[0].partition('=')
            if eq:
                values.setdefault(key.strip(), []).append(value.strip())
        yield name.strip(), values


def ini(path):
    assert path.suffix.lower() == '.ini' and path.resolve().is_relative_to(DATA.resolve())
    return list(sections(path.read_text(encoding='cp1251', errors='replace')))


def fields():
    for section, system in ini(UNIVERSE / 'universe.ini'):
        if section != 'system':
            continue
        contents = ini(UNIVERSE / system['file'][0])
        zones = {z['nickname'][0]: z for k, z in contents if k == 'zone'}
        for kind, nebula in contents:
            if kind == 'nebula':
                path = DATA / nebula['file'][0]
                yield system['nickname'][0], path.stem, zones[nebula['zone'][0]], dict(ini(path))


def vector(values, key):
    xyz = [float(s) for s in values[key][0].split(',')]
    assert len(xyz) == 3
    return '{' + ','.join(f'{v}f' for v in xyz) + '}'


def cases(work):
    # Inspect the literal only. Do not import or run the generator.
    template = gpu.GAME / 'Assets/Pythonlancer/templates/nebula/invisible_nebula.py'
    module = ast.parse(template.read_text(encoding='utf-8-sig'))
    text = next(ast.literal_eval(n.value) for n in ast.walk(module)
                if isinstance(n, ast.Assign) and n.targets[0].id == 'TEMPLATE')
    invisible = dict(sections(text.format(exclusions='')))['exterior']
    assert float(invisible['refraction_px'][0]) == 1.5
    assert not {'shape', 'fill_shape', 'bit_radius', 'plane_slices'} & invisible.keys()
    rows, skipped, manual = [], [], []
    for system, name, z, nebula in fields():
        if not name.startswith('gen_'):
            manual.append(name)
            continue
        if system in SKIP:
            skipped.append(system)
            continue
        assert z['shape'] == ['ellipsoid']
        rx, angle, rz = map(float, z.get('rotate', ['0,0,0'])[0].split(','))
        assert rx == rz == 0
        e, fog = nebula['exterior'], nebula['fog']
        style = nebula['volumetric']['style'][0]
        if name in ('gen_sig42_invisible1_nebula', 'gen_sig42_invisible2_nebula'):
            # Tests also work before the owner regenerates the installed data.
            assert e == invisible or e.get('plane_slices') == ['0']
            e = invisible
        lens = float(e.get('refraction_px', ['0'])[0])
        clouds = ''
        if not lens:
            clouds = e['shape'][0][:-1]
            assert e['shape'] == [clouds + str(i) for i in range(1, 5)]
            assert e['shape_weights'] == ['1, 1, 1, 1']
        names = [system, name, style, clouds, e.get('fill_shape', [''])[0]]
        values = [json.dumps(s) for s in names] + [vector(z, 'pos'), vector(z, 'size'), f'{angle}f', f'{lens}f']
        if not lens:
            values += [e[k][0] for k in ('plane_slices', 'min_bits', 'max_bits')]
            values += [str(float(e[k][0])) + 'f' for k in
                       ('bit_radius', 'bit_radius_random_variation', 'move_bit_percent', 'equator_bias')]
            values += [vector(e, 'color'), vector(fog, 'color'), fog['near'][0], fog['distance'][0]]
        rows.append((dict(system=system, name=name, style='refraction' if lens else style),
                     '{' + ','.join(values) + '},\n'))
    assert set(skipped) == SKIP and all(not n.startswith('gen_') for n in manual)
    rows.sort(key=lambda r: (r[0]['style'], r[0]['name']))
    (work / 'cases.inl').write_text(''.join(row for _, row in rows))
    return dict(cases=[meta for meta, _ in rows], skipped=skipped, manual=manual)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    source = Path(__file__).with_suffix('.cpp')
    with tempfile.TemporaryDirectory(prefix='exterior_') as folder:
        work = Path(folder)
        evidence = cases(work)
        env = gpu.build(work, source)
        if '--approach' in sys.argv:
            output = OUT / 'shapes'
            output.mkdir(exist_ok=True)
            for name in sys.argv[2:]:
                assert any(f['name']==name and f['style'] in ('walker','crow_exclusion') for f in evidence['cases'])
                args = [work/'exterior_world.exe',gpu.SHADER,output,REFRACTION,name]
                with subprocess.Popen(args, cwd=work, env=env, stdout=subprocess.PIPE,
                                      creationflags=subprocess.CREATE_NO_WINDOW) as frames:
                    subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','rawvideo',
                                    '-pix_fmt','bgra','-s','1440x810','-r','30','-i','-','-an',
                                    '-c:v','libx264','-preset','veryfast','-crf','12','-pix_fmt','yuv420p',
                                    '-movflags','+faststart',output/(name+'.mp4')], stdin=frames.stdout,
                                   check=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    assert frames.wait()==0
            return
        verify = '--verify' in sys.argv
        output = OUT / 'shapes' if verify else OUT
        output.mkdir(exist_ok=True)
        args = [work/'exterior_world.exe', gpu.SHADER, output, REFRACTION]
        if verify:
            match = sys.argv[2] if len(sys.argv)>2 else ''
            installed = gpu.GAME/'DATA_EXTRA/SHADERS'/gpu.SHADER.name
            args.extend([match, installed])
            evidence['cases'] = [c for c in evidence['cases'] if match in c['name']]
            assert evidence['cases']
            evidence['sources'] = {str(f):hashlib.sha256(f.read_bytes()).hexdigest()
                                   for f in (installed,gpu.SHADER,REFRACTION,gpu.CLIENT/'nebula_exterior.cpp')}
        run = subprocess.run(args, cwd=work, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=subprocess.CREATE_NO_WINDOW)
        evidence['gpu'] = run.stdout.decode('utf-8', 'replace')
        print(evidence['gpu'])
        run.check_returncode()
        if verify:
            hashes = {}
            for field in evidence['cases']:
                reference = OUT / 'om15' if field['system'] == 'om15' else OUT
                for suffix in ('original', 'shader', 'later'):
                    name = f"{field['name']}_{suffix}.png"
                    hashes[name] = hashlib.sha256((output / name).read_bytes()).hexdigest()
                    if suffix == 'original' or field['style'] == 'refraction':
                        assert hashes[name] == hashlib.sha256((reference / name).read_bytes()).hexdigest(), name
            evidence['verified'] = hashes
            (output / (match+'gpu.json')).write_text(json.dumps(evidence, indent=2))
            print('Checked fields:', len(evidence['cases']))
            return
        for field in evidence['cases']:
            if field['style'] != 'refraction':
                continue
            args = [work/'exterior_world.exe', gpu.SHADER, OUT, REFRACTION, field['name']]
            video = OUT / (field['name'] + '.mp4')
            with subprocess.Popen(args, cwd=work, env=env, stdout=subprocess.PIPE,
                                  creationflags=subprocess.CREATE_NO_WINDOW) as frames:
                subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo',
                                '-pix_fmt', 'bgra', '-s', '1440x810', '-r', '30', '-i', '-', '-an',
                                '-c:v', 'libx264', '-crf', '5', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                                video], stdin=frames.stdout, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
                assert frames.wait() == 0
    files = [gpu.SHADER, REFRACTION, gpu.CLIENT/'cli_nebula.cpp', gpu.CLIENT/'nebula_exterior.cpp',
             gpu.CLIENT/'nebula_volume.cpp', source, source.with_name('sigma8_exterior.cpp')]
    evidence['sources'] = {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    (OUT / 'gpu.json').write_text(json.dumps(evidence, indent=2))
    html = source.with_suffix('.html').read_text(encoding='utf-8')
    (OUT / 'index.html').write_text(html.replace('/*CASES*/', json.dumps(evidence['cases'])), encoding='utf-8')


if __name__ == '__main__':
    main()
