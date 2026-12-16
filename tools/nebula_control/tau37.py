"""Replay the three Tau-37 fields on a hidden D3D9 device, without launching the client."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

import crow
import rheinland
from crow import CONFIG, GAME, ROOT, SHADER, bench, digest, job, ref, sampling

OUT = ROOT / 'out/graphics_settings/nebula_tau37'
DATA = GAME / 'DATA'
SYSTEM = DATA / 'UNIVERSE/SYSTEMS_MOD/TAU37/tau37.ini'
SHELL = DATA / 'SOLAR/NEBULA_MOD/exclusion_ice.3db'
ICE = SHADER.parent / 'nebula_walker_ice.hlsl'
job.OUT = job.hidden.OUT = OUT


def fields():
    entries = ref.sections(ref.read(SYSTEM))
    zones = {v['nickname'].lower(): v for k, v in entries if k == 'zone'}
    result = []
    for kind, nebula in entries:
        if kind != 'nebula':
            continue
        path = ref.path(DATA, nebula['file'])
        text = ref.read(path)
        exclusions = next(v for k, v in ref.palette_sections(text) if k == 'exclusion zones')
        assert all(Path(shell).name.lower() == SHELL.name for shell in exclusions['zone_shell'])
        result.append(dict(id=path.stem, basename=path.stem, text=text, path=path,
                           context=dict(star=None, volumetric=True), zone=zones[nebula['zone'].lower()],
                           pockets=[zones[name.lower()] for name in exclusions['exclusion']]))
    assert [v['id'] for v in result] == [f'gen_tau37_neb{i}_nebula' for i in range(1, 4)]
    return result


def camera(base, case, offset):
    frame = rheinland.view(base, case, offset)
    # This profile fixes the light in the local coordinates of the ellipsoid.
    direction = np.fromstring(case['settings']['key_light_dir'], sep=',')
    axes = frame[7:10, :3] * np.fromstring(case['zone']['size'], sep=',')[:, None]
    frame[25, :3] = axes.T @ (direction / np.linalg.norm(direction))
    frame[27, :3] = frame[25, :3] * [1, 1 + frame[12, 3], 1]
    if frame[103, 3]:
        eye = np.fromstring(case['zone']['pos'], sep=',') + offset
        frame[105, :3] = (eye * [1, 1 + frame[12, 3], 1] * frame[103, 2]) % 1
    return frame


def render(probe, env, source, tag, quality, size, timing):
    config = crow.profile(source / CONFIG)
    if quality == 1:
        profile = config[1]['tau37_frost']
        profile['shadow_steps'] = min(2, int(profile['shadow_steps']))
    env.pop('FL_NEBULA_PUFF_ATLAS', None)
    frames = []
    for case in fields():
        ref.constants(case, *config, {})
        assert case['status'] == 'ready' and case['shader'] == ICE.name
        assert case['style'] == 'tau37_frost'
        assert float(case['settings']['key_light_source']) == 1
        base = crow.volume_constants(probe, case, quality, size)
        if base[103, 3]:
            env['FL_NEBULA_PUFF_ATLAS'] = case['texture']
        frames.append(camera(base, case, [0, 0, 1400]))
    pocket = np.fromstring(case['pockets'][0]['pos'], sep=',') - np.fromstring(case['zone']['pos'], sep=',')
    for offset in (pocket, [4500, 1200, -2500], [-4750, -800, 2300]):
        frames.append(camera(base, case, offset))
    for delta in (7, 14, 21):
        frames.append(camera(base, case, [0, 0, 1400 + delta]))
    frames.append(frames[2].copy())
    inputs = np.stack(frames).reshape(len(frames), -1)
    if timing:
        env['FL_NEBULA_TIMING'] = '1'
    images = sampling.render(env, inputs, tag, source / SHADER.parent, True)
    assert np.array_equal(images[2], images[-1])
    assert np.isfinite(np.fromfile(probe / 'volume.bin', '<f2')).all()
    flight = [images[2], *images[6:9]]
    changes = np.stack([np.abs(a - b) for a, b in zip(flight, flight[1:])])
    rgb = []
    for i, image in enumerate(images[:6], 1):
        assert image.std() > 1
        rgb.append(np.percentile(image[::4, ::4], [5, 50, 95], axis=(0, 1)).round(1).tolist())
        if quality == 3 and size[1] == 768:
            shutil.copyfile(probe / f'volume.bin_{i}.png', OUT / f'{tag}_{i}.png')
    times = [float(line.split()[-1]) for line in (OUT / (tag + '.log')).read_text().splitlines()
             if 'sky_ms' in line]
    result = dict(rgb=rgb, target=base[36, :2].astype(int).tolist(), steps=int(base[10, 0]),
                  motion_mean=float(changes.mean()), motion_p99=float(np.percentile(changes, 99)))
    if timing:
        assert len(times) == len(frames)
        result['median_ms'] = float(np.median(times))
        assert 0 < result['motion_mean'] < 3 and result['motion_p99'] < 12
        if source == ROOT:
            assert all(p[1][2] - p[1][0] > 30 for p in rgb)
    print(tag, rgb[2], result['motion_mean'], result.get('median_ms'))
    return result


def main():
    assert shutil.disk_usage(ROOT).free > 2**30
    OUT.mkdir(exist_ok=True, parents=True)
    full = '--compare' in sys.argv
    files = [SYSTEM, SHELL, *(c['path'] for c in fields())]
    for root in (GAME, ROOT):
        files.extend(root / path for path in (CONFIG, SHADER, ICE, SHADER.parent / 'nebula_composite.hlsl'))
    hashes = {str(f): digest(f) for f in files}
    results = {}
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        probe = Path(directory)
        sampling.PROBE = ref.OUT = bench.PROBE = probe
        for folder in ('cache', 'inputs', 'textures'):
            (probe / folder).mkdir()
        env = bench.build_probe(flight=True, flight_shader=ICE.name)
        modes = [(3, (1360, 768))]
        if full:
            modes.extend([(1, (1360, 768)), (2, (1360, 768)), (3, (2560, 1440))])
        for quality, size in modes:
            for source, label in ((GAME, 'before'), (ROOT, 'after')):
                if not full and label != ('before' if '--before' in sys.argv else 'after'):
                    continue
                tag = f'{label}_{size[1]}_q{quality}'
                results[tag] = render(probe, env, source, tag, quality, size, full)
    assert hashes == {str(f): digest(f) for f in files}
    report = OUT / ('checks.json' if full else 'preview.json')
    report.write_text(json.dumps(dict(files=hashes, results=results), indent=2))


if __name__ == '__main__':
    main()
