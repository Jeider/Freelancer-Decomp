"""Replay Generic and Tau-4 separately on the offline D3D9 volume probe."""
import shutil
import tempfile
from pathlib import Path

import numpy as np

import crow
import rheinland
from crow import CONFIG, GAME, ROOT, SHADER, bench, job, ref, sampling

OUT = ROOT / 'out/graphics_settings/nebula_tau4'
DATA = GAME / 'DATA'
BANKS = 'nebula_banks.hlsl'


def fields(config):
    systems = ref.sections(ref.read(DATA / 'UNIVERSE/universe.ini'))
    result = {'generic': [], 'tau4': []}
    for kind, system in systems:
        if kind != 'system' or system['nickname'] not in ('sig22', 'ku_hkd', 'li_col', 'rh_kgb', 'tau4'):
            continue
        path = ref.path(DATA / 'UNIVERSE', system['file'])
        entries = ref.sections(ref.read(path))
        star = next(v['star'] for k, v in entries if k == 'object' and 'star' in v)
        zones = {v['nickname'].lower(): v for k, v in entries if k == 'zone'}
        for k, v in entries:
            if k != 'nebula':
                continue
            field = ref.path(DATA, v['file'])
            text = ref.read(field)
            override = config[2].get(field.stem, {})
            style = override.get('style', ref.style_for(text))
            if style not in result:
                continue
            assert v.get('volumetric', 'true') not in ('0', 'false')
            names = next((s.get('exclusion', []) for n, s in ref.palette_sections(text)
                          if n == 'exclusion zones'), [])
            result[style].append(dict(id=field.stem, basename=field.stem, text=text,
                context=dict(star=star, volumetric=True), zone=zones[v['zone'].lower()],
                pockets=[zones[name.lower()] for name in names]))
    assert {v['id'] for v in result['tau4']} == {f'gen_tau4_neb{i}_nebula' for i in range(1, 4)}
    generic = {v['id'] for v in result['generic']}
    for system in ('sig22', 'li_col'):
        for number in (1, 2):
            assert f'gen_{system}_neb{number}_nebula' in generic
    assert config[2]['gen_rh_kgb_neb1_nebula']['style'] == 'rheinland'
    assert config[2]['gen_rh_kgb_neb2_nebula']['style'] == 'badlands'
    return result


def replay(probe, env, style, cases, size, quality):
    # The probe allocates a single target for the entire flight.
    frames = []
    for case in cases:
        base = crow.volume_constants(probe, case, quality, size)
        frames.append(rheinland.view(base, case, [0, 0, 1800]))
    if size[1] == 768 and quality == 3:
        case = cases[0]
        base = crow.volume_constants(probe, case, quality, size)
        for dz in (7, 14, 21):
            frames.append(rheinland.view(base, case, [0, 0, 1800 + dz]))
        centre = np.fromstring(case['zone']['pos'], sep=',')
        pocket = np.fromstring(case['pockets'][0]['pos'], sep=',')
        frames.append(rheinland.view(base, case, pocket - centre))
    frames.append(frames[0].copy())
    assert len({tuple(f[36, :2]) for f in frames}) == 1
    tag = f'{style}_{size[1]}_q{quality}'
    inputs = np.stack(frames).reshape(len(frames), -1)
    images = sampling.render(env, inputs, tag, ROOT / SHADER.parent, True)
    assert np.isfinite(np.fromfile(probe / 'volume.bin', '<f2')).all()
    assert np.array_equal(images[0], images[-1])
    assert all(im.std() > 1 for im in images)
    times = [float(line.split()[-1]) for line in (OUT / (tag + '.log')).read_text().splitlines()
             if 'sky_ms' in line]
    assert len(times) == len(frames)
    result = dict(target=base[36, :2].astype(int).tolist(), median_ms=float(np.median(times)))
    if size[1] == 768 and quality == 3:
        for i, case in enumerate(cases, 1):
            shutil.copyfile(probe / f'volume.bin_{i}.png', OUT / (case['id'] + '.png'))
        flight = [images[0], *images[len(cases):-2]]
        delta = np.stack([np.abs(a - b) for a, b in zip(flight, flight[1:])])
        result['flight_mean'] = float(delta.mean())
        result['flight_p99'] = float(np.percentile(delta, 99))
        assert result['flight_mean'] > 0
    return tag, result


def check():
    assert shutil.disk_usage(ROOT).free > 2**30
    OUT.mkdir(parents=True, exist_ok=True)
    job.OUT = job.hidden.OUT = OUT
    config = crow.profile(ROOT / CONFIG)
    stars = {v['nickname'].lower(): v for k, v in ref.sections(ref.read(DATA / 'SOLAR/stararch.ini'))
             if 'nickname' in v}
    results = {}
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        ref.OUT = bench.PROBE = sampling.PROBE = probe
        for part in ('inputs', 'textures', 'cache'):
            (probe / part).mkdir()
        env = bench.build_probe(flight=True, flight_shader=BANKS)
        env['FL_NEBULA_TIMING'] = '1'
        for style, cases in fields(config).items():
            for case in cases:
                ref.constants(case, *config, stars)
                assert case['status'] == 'ready' and case['shader'] == BANKS
                assert case['style'] == style
            for quality in (3, 2, 1):
                tag, result = replay(probe, env, style, cases, (1360, 768), quality)
                results[tag] = result
            tag, result = replay(probe, env, style, cases[:1], (2560, 1440), 3)
            results[tag] = result
    job.save('checks.json', results)


if __name__ == '__main__':
    check()
