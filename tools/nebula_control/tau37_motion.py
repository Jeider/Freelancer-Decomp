"""Compare moving Tau-37 rays with the same view integrated at eight sample phases."""
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np

import edge_motion
import tau37
from tau37 import ROOT, GAME, CONFIG, SHADER, ICE, bench, job, ref, crow, digest

OUT = tau37.OUT / 'motion'
job.OUT = job.hidden.OUT = OUT


def views(probe, source, quality):
    profile = crow.profile(source / CONFIG)
    frames = []
    for case in tau37.fields():
        ref.constants(case, *profile, {})
        assert case['shader'] == ICE.name
        base = crow.volume_constants(probe, case, quality, (1360, 768))
        for i in range(6):
            frames.append(tau37.camera(base, case, [0, 0, 1400 - i * 10]))
    for i in range(6):
        frames.append(tau37.camera(base, case, [8 * i, 6 * i, 1400]))
    for i in range(6):
        frame = tau37.camera(base, case, [0, 0, 1400])
        a = i * 0.003
        frame[3:6, :3] = [[1, 0, 0], [0, np.cos(a), np.sin(a)], [0, -np.sin(a), np.cos(a)]]
        frame[118:121, :3] = frame[3:6, :3]
        frames.append(frame)
    return np.stack(frames)


def reference(probe, env, source, frames):
    folder = probe / 'dense'
    folder.mkdir(exist_ok=True)
    for path in (source / SHADER.parent).glob('*.hlsl*'):
        shutil.copyfile(path, folder / path.name)
    (folder / 'SMAA').mkdir(exist_ok=True)
    shutil.copyfile(source / SHADER.parent / 'SMAA/SMAA.hlsl', folder / 'SMAA/SMAA.hlsl')
    text = (source / SHADER).read_text()
    line = 'Jitter = lerp(Jitter, Phase, MacroShadow.z);'
    assert text.count(line) == 1
    (folder / SHADER.name).write_text(text.replace(line, 'Jitter = MacroShadow.w;'))
    phases = frames.copy()
    total = 0
    for i in range(8):
        phases[:, 80, 3] = (i + 0.5) / 8
        total += edge_motion.render(probe, env, folder, 'dense', phases)
    return total / 8


def measure(actual, truth):
    result = {}
    for i, label in enumerate(('zone1', 'zone2', 'zone3', 'lateral', 'pitch')):
        span = slice(6 * i, 6 * i + 6)
        result[label] = edge_motion.motion(actual[span], truth[span])
    # Residual shimmer after the composite's half-texel tent, at low-res pixel centres.
    def tent(lum):
        row = (lum[:, 2:] + 2 * lum[:, 1:-1] + lum[:, :-2]) * .25
        return (row[:, :, 2:] + 2 * row[:, :, 1:-1] + row[:, :, :-2]) * .25

    luma = np.array([.2126, .7152, .0722], dtype='f')
    signal = tent(actual[..., :3] @ luma)
    ideal = tent(truth[..., :3] @ luma)
    error = signal - ideal
    fine = error[:, 1:-1, 1:-1] - tent(error)
    for metric, series in [('shimmer', error), ('fine_shimmer', fine)]:
        paths = series.reshape(5, 6, *series.shape[1:])
        result[metric] = 1000 * crow.sampling.rms(np.diff(paths, axis=1))
    result['contrast'] = float(signal.std() / ideal.std())
    result['bias'] = float((signal - ideal).mean())
    return result


def main():
    assert shutil.disk_usage(ROOT).free > 2**30
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        probe = Path(directory)
        ref.OUT = bench.PROBE = probe
        for part in ('inputs', 'textures', 'cache'):
            (probe / part).mkdir()
        env = bench.build_probe(flight=True, flight_shader=ICE.name)
        for quality in (3, 2, 1):
            baseline = views(probe, GAME, quality)
            truth = reference(probe, env, GAME, baseline)
            for name, source in [('installed', GAME), ('trial', ROOT)]:
                frames = views(probe, source, quality)
                tag = f'{name}_q{quality}'
                volume = edge_motion.render(probe, env, source / SHADER.parent, tag, frames)
                stats = measure(volume, truth)
                print(tag, stats['shimmer'], stats['fine_shimmer'], stats['contrast'], flush=True)
                results[tag] = stats
    hashes = {str(root / name): digest(root / name) for name in (CONFIG, SHADER, ICE) for root in (GAME, ROOT)}
    (OUT / 'motion.json').write_text(json.dumps(dict(files=hashes, results=results), indent=2))


if __name__ == '__main__':
    main()
