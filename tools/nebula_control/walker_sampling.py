"""Measure moving cloud bands against a denser integration of the same captured rays."""
import shutil
import sys

import numpy as np
from PIL import Image

import walker_flight as flight
from walker_flight import ROOT, GAME, SHADER, CONFIG, bench, job, walker, digest

PREVIOUS = flight.OUT
OUT = PREVIOUS.parent / 'sampling'
PROBE = OUT / 'probe'
flight.PROBE = bench.PROBE = PROBE
for module in (flight, walker, bench, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, OUT / 'build'


def render(env, frames, name, shaders, composite=False):
    source, target = PROBE / 'frames.bin', PROBE / 'volume.bin'
    with source.open('wb') as stream:
        for i, frame in enumerate(frames, 1):
            np.append(frame, -i if composite else 0).astype('<f4').tofile(stream)
    job.run(name, [PROBE / 'gpu.exe', source, str(shaders) + '/', PROBE / 'cache', target, '3'], env)
    if composite:
        images = []
        for i in range(1, len(frames)+1):
            with Image.open(target.with_name(f'{target.name}_{i}.png')) as image:
                images.append(np.asarray(image.convert('RGB'), dtype='f')[16:-16,16:-16])
        return images
    volume = np.fromfile(target, dtype='<f2').reshape(len(frames), 384, 680, 4)
    assert np.isfinite(volume).all()
    c = volume[:,:,:,:3].astype('f')
    return c[:,:,:,0] * .2126 + c[:,:,:,1] * .7152 + c[:,:,:,2] * .0722


def reconstruct(light, blur):
    # Four bilinear taps of PSComposite over smooth depth. At half resolution
    # the output pixels are +/- 1/4 texel from a low-resolution sample.
    for axis in (1, 2):
        size = light.shape[axis]
        x = (np.arange(2*size, dtype='f') + .5) * .5 - .5
        total = 0
        for u in (x - .75 * blur, x + .75 * blur):
            u = np.clip(u, 0, size - 1)
            lo = u.astype('i')
            frac = (u - lo).astype('f').reshape([1 if d != axis else -1 for d in range(3)])
            total += light.take(lo, axis) * (1-frac) + light.take(np.minimum(lo+1, size-1), axis) * frac
        light = total * .5
    return light[:,16:-16,16:-16]


def rms(a):
    return float(np.mean(a*a, dtype=float)**.5)


def measure(test, truth, blur):
    actual = reconstruct(test, blur)
    difference = actual - reconstruct(truth, blur)
    # Broad bands survive 8x8 averaging. A fine grid instead shows up as
    # changes in the error between consecutive pixels in X or Y.
    coarse = difference.reshape(len(test), 92, 8, 166, 8).mean(axis=(2, 4))
    return dict(error=rms(difference), motion=rms(np.diff(difference, axis=0)),
                bands=rms(np.diff(coarse, axis=0)), contrast=float(actual.std()),
                fine=max(rms(np.diff(difference, axis=i)) for i in (1, 2)))


def pan(env, frame):
    # One low-resolution pixel changes the phase but should leave the final
    # image intact after aligning the same world rays. Measure in 8-bit levels.
    frames = []
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        view = frame.copy().reshape(-1, 4)
        view[1, :2] += [dx / 680, dy / 384]
        view[116] = view[1]
        frames.append(view.ravel())
    base, right, down, both = render(env, frames, 'pan', ROOT / SHADER.parent, True)
    return [rms(right[:,2:] - base[:,:-2]), rms(down[2:] - base[:-2]),
            rms(both[2:,2:] - base[:-2,:-2])]


def compare():
    print('Free GiB', round(shutil.disk_usage(ROOT).free / 1024**3, 1), flush=True)
    (PROBE / 'cache').mkdir(parents=True, exist_ok=True)
    env = bench.build_probe(flight=True)
    profile = flight.settings(GAME / CONFIG)
    trace = np.load(flight.TRACE)['frames'][918:982:4]
    assert trace[:,4].max() == 0 and np.all(np.diff(trace[:,0]) == 4)
    frames = np.asarray([flight.constants(row[7:], profile, False) for row in trace])
    assert np.all(frames[:,43] == 0)
    old = render(env, frames, 'baseline', GAME / SHADER.parent)
    # Eight different positions within every step, for the reference only.
    # Changing the shader in this private copy leaves the client and cache alone.
    folder = PROBE / 'reference'
    folder.mkdir(exist_ok=True)
    for src in (GAME / SHADER.parent).glob('*.hlsl*'):
        shutil.copyfile(src, folder / src.name)
    (folder / 'SMAA').mkdir(exist_ok=True)
    shutil.copyfile(GAME / SHADER.parent / 'SMAA/SMAA.hlsl', folder / 'SMAA/SMAA.hlsl')
    path = folder / SHADER.name
    shader = path.read_text()
    line = next(s for s in shader.splitlines() if 'float Jitter =' in s)
    path.write_text(shader.replace(line, '    float Jitter = March.w;'))
    truth = np.zeros_like(old)
    for i in range(8):
        frames[:,43] = (i + .5) / 8
        truth += render(env, frames, 'phase_%d' % i, folder) / 8
    frames[:,43] = 0
    cases = {}
    def record(label, pixels, blur):
        cases[label] = measure(pixels, truth, blur)
        print(label, {k:round(v, 7) for k,v in cases[label].items()}, flush=True)
    blur = float(profile['upsample_blur'])
    record('original', old, blur)
    unchanged = render(env, frames, 'disabled', ROOT / SHADER.parent)
    assert np.array_equal(old, unchanged), rms(old - unchanged)
    after = flight.settings(ROOT / CONFIG)
    frames = np.asarray([flight.constants(row[7:], after, False) for row in trace])
    assert np.all(frames[:,322] == 1) and np.allclose(frames[:,463], 2/3)
    record('interleaved', render(env, frames, 'local', ROOT / SHADER.parent), frames[0,463])
    shift = pan(env, frames[0])
    print('Registered pan RMS in display levels', shift)
    original, local = cases['original'], cases['interleaved']
    assert local['bands'] < original['bands'] * .25 and local['fine'] < original['fine']
    assert abs(local['contrast'] / original['contrast'] - 1) < .02 and max(shift) < .5
    job.save('motion.json', dict(cases=cases, first=int(trace[0,0]), last=int(trace[-1,0]),
                                 trace=digest(flight.TRACE), pan=shift, disabled_identical=True,
                                 shader=digest(ROOT / SHADER), config=digest(ROOT / CONFIG),
                                 baseline=digest(GAME / CONFIG), baseline_shader=digest(GAME / SHADER)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True)
    job.hidden.run_hidden(action, __file__)
    if action == 'compare':
        compare()
    elif action == 'build':
        walker.build()
    elif action == 'check':
        text = bench.cloud_text()
        walker.preview(text)
        walker.objects(text)
        compare()
    elif action == 'install':
        report = job.read('motion.json')
        assert report['baseline'] == digest(GAME / CONFIG)
        assert report['baseline_shader'] == digest(GAME / SHADER)
        assert report['shader'] == digest(ROOT / SHADER)
        assert report['config'] == digest(ROOT / CONFIG)
        walker.install()
    else:
        raise SystemExit('Expected compare, build, check or install')
