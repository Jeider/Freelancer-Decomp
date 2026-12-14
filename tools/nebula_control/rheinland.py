"""Replay the four brown Rheinland fields on a hidden D3D9 device."""
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

import crow
from crow import CONFIG, GAME, ROOT, SHADER, bench, digest, job, ref, sampling

OUT = ROOT / 'out/graphics_settings/nebula_rheinland/filaments'
DATA = GAME / 'DATA'
FIELDS = ('gen_rh_biz_neb1_nebula', 'gen_rh_biz_neb2_nebula',
          'gen_sig8_neb4_nebula', 'gen_rh_kgb_neb1_nebula')
job.OUT = job.hidden.OUT = OUT


def fields():
    systems = ref.sections(ref.read(DATA / 'UNIVERSE/universe.ini'))
    result = {}
    for kind, system in systems:
        if kind != 'system' or system['nickname'] not in ('rh_biz', 'sig8', 'rh_kgb'):
            continue
        path = ref.path(DATA / 'UNIVERSE', system['file'])
        entries = ref.sections(ref.read(path))
        star = next(v['star'] for k,v in entries if k == 'object' and 'star' in v)
        zones = {v['nickname'].lower():v for k,v in entries if k == 'zone'}
        for k,v in entries:
            if k != 'nebula':
                continue
            field = ref.path(DATA, v['file'])
            text = ref.read(field)
            fog = next(s for n,s in ref.sections(text) if n == 'fog')
            if ref.style_for(text) != 'generic' or fog['color'] != '40, 20, 10':
                continue
            assert v.get('volumetric', 'true') not in ('false','0')
            names = next((s.get('exclusion', []) for n,s in ref.palette_sections(text)
                          if n == 'exclusion zones'), [])
            result[field.stem] = dict(text=text, id=field.stem, basename=field.stem,
                context=dict(star=star, volumetric=True), zone=zones[v['zone'].lower()],
                pockets=[zones[name.lower()] for name in names], files=[path,field])
    assert set(result) == set(FIELDS)
    return result


def view(base, case, offset):
    zone = case['zone']
    centre = np.fromstring(zone['pos'], sep=',')
    eye = centre + offset
    frame = crow.camera(base, eye)
    frame[6,:3] = centre - eye
    angle = np.deg2rad(float(zone['rotate'].split(',')[1]))
    a, b = np.cos(angle), np.sin(angle)
    frame[7:10,:3] = np.array([[a,0,-b],[0,1,0],[b,0,a]]) / np.fromstring(zone['size'],sep=',')[:,None]
    frame[90,:3] = (centre * [1.37e-4,1.71e-4,1.19e-4] + [.13,.47,.79]) % 1
    frame[131:135] = frame[6:10]
    frame[131,3] = 1
    pockets = case['pockets']
    frame[35,0] = len(pockets)
    for i, pocket in enumerate(pockets):
        radius = float(pocket['size'])
        frame[37+i,:3] = np.fromstring(pocket['pos'],sep=',') - eye
        frame[37+i,3] = 1/float(pocket['edge_fraction'])
        frame[45+i] = [1/radius,0,0,-.75]
        frame[53+i] = [0,1/radius,0,radius+3]
        frame[61+i,2] = 1/radius
    return frame


def check():
    assert shutil.disk_usage(ROOT).free > 2**30
    cases = fields()
    config = crow.profile(ROOT/CONFIG)
    selected = {name for name, patch in config[2].items() if patch.get('style') == 'rheinland'}
    assert selected == set(cases)
    stars = {s['nickname'].lower():s for k,s in ref.sections(ref.read(DATA/'SOLAR/stararch.ini'))
             if 'nickname' in s}
    files = [ROOT/CONFIG, DATA/'SOLAR/STARS_MOD/rh_biz_nebula.cmp', ROOT/'src/RP9/RP9ShaderManifest.h']
    files.append(DATA/'SOLAR/NEBULA_MOD/exclusion_edge_new.3db')
    for case in cases.values():
        files.extend(case['files'])
    for name in ('nebula_rheinland.hlsl','nebula_volume.hlsl','nebula_volume.hlsli',
                 'nebula_composite.hlsl','common.hlsli'):
        files.append(ROOT/SHADER.parent/name)
    pins = {str(f):digest(f) for f in files}
    results = {}
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        sampling.PROBE = ref.OUT = bench.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe / part).mkdir()
        for case in cases.values():
            ref.constants(case, *config, stars)
            assert case['status'] == 'ready' and case['shader'] == 'nebula_rheinland.hlsl'
        env = bench.build_probe(flight=True, flight_shader='nebula_rheinland.hlsl')
        env['FL_NEBULA_TIMING'] = '1'
        for width, height, quality in [(1360,768,3),(2560,1440,3),(1360,768,2),(1360,768,1)]:
            label = f'volume_{height}_q{quality}'
            frames = []
            for name in FIELDS:
                case = cases[name]
                base = crow.volume_constants(probe,case,quality,(width,height))
                frames.append(view(base,case,[0,0,4100]))
            case = cases[FIELDS[0]]
            base = crow.volume_constants(probe,case,quality,(width,height))
            frames.append(view(base,case,[7000,0,-5000]))
            # Inside the pocket around the Koenigsberg jump hole to Sigma-8.
            kgb = cases['gen_rh_kgb_neb1_nebula']
            pocket = next(p for p in kgb['pockets'] if 'jh_to_sig8' in p['nickname'].lower())
            centre = np.fromstring(kgb['zone']['pos'], sep=',')
            offset = np.fromstring(pocket['pos'], sep=',') - centre
            frames.append(view(crow.volume_constants(probe,kgb,quality,(width,height)),kgb,offset))
            frames.append(view(base,case,[0,0,4107]))
            frames.append(frames[0].copy())
            assert len({tuple(f[36,:2]) for f in frames}) == 1
            images = sampling.render(env,np.stack(frames).reshape(len(frames),-1),label,ROOT/SHADER.parent,True)
            assert np.array_equal(images[0],images[-1])
            delta = np.abs(images[0]-images[-2])
            assert delta.mean() > 0
            stats = []
            for index, image in enumerate(images[:-2],1):
                assert image.std() > 1
                stats.append(np.round(np.percentile(image[::4,::4],[5,50,95],axis=(0,1)),2).tolist())
                if quality == 3 and height == 768:
                    shutil.copyfile(probe/f'volume.bin_{index}.png',OUT/f'view_{index}.png')
            times = [float(line.split()[-1]) for line in (OUT/(label+'.log')).read_text().splitlines()
                     if 'sky_ms' in line]
            assert len(times) == len(images)
            results[label] = dict(target=base[36,:2].astype(int).tolist(),steps=int(base[10,0]),
                sky_ms=times,median_ms=float(np.median(times)),rgb=stats,
                shift_mean=float(delta.mean()),shift_p99=float(np.percentile(delta,99)))
            print(label,stats[0],np.median(times),delta.mean(),flush=True)
    assert pins == {str(f):digest(f) for f in files}
    job.save('checks.json',dict(guards=pins, fields=FIELDS, results=results))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    OUT.mkdir(exist_ok=True,parents=True)
    job.hidden.run_hidden('check',__file__)
    check()
