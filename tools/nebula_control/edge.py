"""Offline Edge flight views with the installed Cadiz and Sigma-8 zone geometry."""
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

import crow
import rheinland
from crow import CONFIG, GAME, ROOT, SHADER, bench, digest, job, ref, sampling

DATA = GAME / 'DATA'
OUT = ROOT / 'out/graphics_settings/nebula_edge/cloud_banks'
EDGE = SHADER.parent / 'nebula_edge_fibre.hlsl'
job.OUT = job.hidden.OUT = OUT


def fields():
    cases = []
    for system in ('CO_CADIZ/co_cad.ini', 'SIGMA8/sig8.ini'):
        path = DATA / 'UNIVERSE/SYSTEMS_MOD' / system
        entries = ref.sections(ref.read(path))
        star = next(v['star'] for k, v in entries if k == 'object' and 'star' in v)
        zones = {v['nickname'].lower():v for k, v in entries if k == 'zone'}
        for kind, nebula in entries:
            if kind != 'nebula':
                continue
            field = ref.path(DATA, nebula['file'])
            text = ref.read(field)
            if ref.style_for(text) != 'edge':
                continue
            name = nebula['zone'].lower()
            pockets = next((v.get('exclusion', []) for k,v in ref.palette_sections(text)
                            if k == 'exclusion zones'), [])
            cases.append(dict(id=name, basename=field.stem, text=text,
                              context=dict(star=star, volumetric=True), zone=zones[name],
                              pockets=[zones[p.lower()] for p in pockets], files=[path,field]))
    assert len(cases) == 4
    return cases


def check(quick, compare):
    assert shutil.disk_usage(ROOT).free > 2**30
    cases = fields()
    config = crow.profile(ROOT/CONFIG)
    folder = DATA / 'SOLAR/NEBULA_MOD/GENERATED'
    names = sorted(p.stem for p in folder.glob('*.ini') if ref.style_for(ref.read(p)) == 'edge')
    assert all(config[2].get(n, {}).get('style', 'edge') == 'edge' for n in names)
    stars = {s['nickname'].lower():s for k,s in ref.sections(ref.read(DATA/'SOLAR/stararch.ini'))
             if 'nickname' in s}
    files = [DATA/'SOLAR/STARS_MOD/co_cad_nebula.cmp', DATA/'SOLAR/NEBULA/edge.txm',
             DATA/'SOLAR/NEBULA_MOD/exclusion_edge_new.3db',
             ROOT/'src/RP9/RP9ShaderManifest.h', ROOT/'src/freelancer/Client/nebula_volume.cpp']
    for case in cases:
        files.extend(case['files'])
    files.extend(folder/(n+'.ini') for n in names)
    files.extend(ROOT/SHADER.parent/n for n in
                 ('nebula_volume.hlsli', 'nebula_composite.hlsl', 'common.hlsli'))
    files.extend(ROOT/n for n in (CONFIG, SHADER, EDGE))
    if compare:
        files.extend(GAME/n for n in (CONFIG, SHADER, EDGE))
    pins = {str(f):digest(f) for f in files}
    results = {}
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        probe = Path(directory)
        sampling.PROBE = ref.OUT = bench.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe / part).mkdir()
        for case in cases:
            ref.constants(case, *config, stars)
            assert case['status'] == 'ready' and case['shader'] == EDGE.name
            assert float(case['settings']['replace_clouds']) == 1
            assert float(case['settings']['hybrid_clouds']) == 0
        env = bench.build_probe(flight=True, flight_shader=EDGE.name)
        modes = [(1360,768,3)]
        if not quick:
            compiler, _ = job.base.compiler_env()
            job.run('stages_build', [compiler/'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MT', '/O2',
                '/utf-8', '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX', '/I' + str(ROOT/'src/RP9'),
                ROOT/'tools/nebula_control/badlands_shaders.cpp', '/Fo'+str(probe/'stages.obj'),
                '/Fe'+str(probe/'stages.exe'), '/link', 'd3d9.lib', 'user32.lib',
                'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env)
            job.run('stages', [probe/'stages.exe', str(ROOT/SHADER.parent)+'/', probe/'cache'], env)
            stages = (OUT/'stages.log').read_text()
            assert 'PASS nebula_edge_fibre.hlsl PSRaymarch' in stages
            env['FL_NEBULA_TIMING'] = '1'
            modes.extend([(2560,1440,3),(1360,768,2),(1360,768,1)])
        for width, height, quality in modes:
            label = f'volume_{height}_q{quality}'
            frames = []
            for case in cases:
                base = crow.volume_constants(probe,case,quality,(width,height))
                frames.append(rheinland.view(base,case,[0,0,4100]))
            pocket = np.fromstring(case['pockets'][0]['pos'], sep=',') - np.fromstring(case['zone']['pos'], sep=',')
            for offset in ([7000,400,-5000],[-4000,-500,2200],pocket):
                frames.append(rheinland.view(base,case,offset))
            # Three steps along the same line of sight, then return to the exact original camera.
            for advance in (7,14,21):
                frames.append(rheinland.view(base,case,[0,0,4100+advance]))
            frames.append(frames[3].copy())
            inputs = np.stack(frames).reshape(len(frames),-1)
            if compare:
                # Replay the same rays through the installed field before updating its lighting.
                previous = sampling.render(env,inputs,'before_'+label,GAME/SHADER.parent,True)
                alpha = np.fromfile(probe/'volume.bin',dtype='<f2').reshape(-1,4)[:,3].copy()
            images = sampling.render(env,inputs,label,ROOT/SHADER.parent,True)
            assert np.array_equal(images[3], images[-1])
            flight = [images[3], *images[-4:-1]]
            delta = np.stack([np.abs(a-b) for a,b in zip(flight, flight[1:])])
            assert 0 < delta.mean() < 5
            assert np.percentile(delta,99) < 20
            stats = []
            for index, image in enumerate(images[:-4],1):
                assert image.std() > 1
                stats.append(np.round(np.percentile(image[::4,::4],[5,50,95],axis=(0,1)),2).tolist())
                if quality == 3 and height == 768:
                    shutil.copyfile(probe/f'volume.bin_{index}.png',OUT/f'view_{index}.png')
            times = [float(line.split()[-1]) for line in (OUT/(label+'.log')).read_text().splitlines()
                     if 'sky_ms' in line]
            if not quick:
                assert len(times) == len(images)
                assert base[10,0] == {1:32, 2:64, 3:int(config[1]['edge']['step_count'])}[quality]
                assert base[36,1] <= 352
            results[label] = dict(target=base[36,:2].astype(int).tolist(),steps=int(base[10,0]),
                sky_ms=times, rgb=stats, shift_mean=float(delta.mean()),shift_p99=float(np.percentile(delta,99)))
            if compare:
                updated = np.fromfile(probe/'volume.bin',dtype='<f2').reshape(-1,4)[:,3]
                assert np.isfinite(updated).all()
                error = np.abs(alpha.astype('f') - updated.astype('f'))
                print(label,'alpha changed/max/mean',np.count_nonzero(error),error.max(),error.mean(),flush=True)
                # Lighting changes should preserve extinction. Allow for half-float rounding.
                assert updated.min() >= 0 and updated.max() <= 1
                assert error.max() <= 1 / 1024 and error.mean() < 1e-6
                before = [float(line.split()[-1]) for line in (OUT/('before_'+label+'.log')).read_text().splitlines()
                          if 'sky_ms' in line]
                assert len(before) == len(times)
                results[label]['before_ms'] = before
                results[label]['alpha_samples'] = len(alpha)
                results[label]['alpha_changed'] = int(np.count_nonzero(error))
                results[label]['alpha_max'] = float(error.max())
                results[label]['alpha_mean'] = float(error.mean())
                results[label]['mean_rgb_change'] = [float(np.abs(a-b).mean()) for a,b in zip(images,previous)]
                del previous
            print(label,stats[3],np.median(times) if times else '',delta.mean(),flush=True)
    assert pins == {str(f):digest(f) for f in files}
    job.save('preview.json' if quick else 'checks.json', dict(guards=pins, fields=names, results=results))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    OUT.mkdir(exist_ok=True,parents=True)
    quick = '--preview' in sys.argv or 'preview' in sys.argv
    compare = 'compare' in sys.argv
    job.hidden.run_hidden('preview' if quick else 'compare' if compare else 'check',__file__)
    check(quick, compare)
