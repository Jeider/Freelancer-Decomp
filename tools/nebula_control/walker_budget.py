"""Offline Walker comparisons and a focused, verified client install."""
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

import walker_performance as bench
from walker import ROOT, GAME, SHADER, CONFIG, job, digest
import walker

OUT = ROOT / 'out/graphics_settings/nebula_walker/budget'
LIVE = OUT.parent / 'live_gpu'
BUILD = OUT / 'build'
for module in (walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD


def check():
    import check_object_volume as optics
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        job.run('register', [sys.executable, '-B', ROOT / 'tools/nebula_control/check.py', probe])
        optics.OUT, optics.PROBE, optics.BUILD = OUT / 'optics', probe / 'objects', BUILD
        optics.OUT.mkdir(exist_ok=True)
        optics.ALLOW_SHADER_CHANGES = (SHADER.name,)
        optics.VOLUME_CONFIG = ROOT / CONFIG
        optics.REPAIR_OBJECT_DEPTH = True
        optics.CHECK_VOLUME_PALETTE = True
        optics.main(bench.cloud_text())


def captured_views():
    rows = json.loads((LIVE / '39064_render.json').read_bytes())
    outer = json.loads((LIVE.parent.parent / 'sun_halo/boundary_capture/39064_load.json').read_bytes())
    def captured(key):
        raw = next(r['raw'] for r in rows if r['name'] == key)
        return np.frombuffer(bytes.fromhex(raw), '<f4')

    inner = np.r_[captured('GRaymarchConstants'), captured('GCompositeConstants')]
    edge = np.r_[outer['GRaymarchConstants'], outer['GCompositeConstants']]
    return np.array([inner, edge], dtype='<f4').reshape(2, 140, 4)


def flight_frames():
    inner, edge = captured_views()
    assert inner[6, 3] == -1 and edge[6, 3] == 0
    frames = [inner, edge]
    # The first two views are the captured frames. The remaining frames sample
    # a short cruise at each depth and a radial approach through the outer fade.
    for depth in (0, 4000):
        for i in range(12):
            c = inner.copy()
            delta = inner[6, :3] * ((depth + i * 7) / np.linalg.norm(inner[6, :3]))
            move(c, delta)
            radius = np.linalg.norm(c[7:10, :3] @ c[6, :3])
            w = np.clip((radius - .65) / (1.07 - .65), 0, 1)
            c[91, 0] = -.88 * w*w*(3-2*w)
            frames.append(c)
    radius = np.linalg.norm(edge[7:10, :3] @ edge[6, :3])
    for t in np.linspace(0, 1, 21):
        c = edge.copy()
        move(c, edge[6, :3] * (1 - 1.07 / radius) * t)
        w = 1 - (1-t) * 1437.71289 / 1500
        c[78, 0] = c[130, 2] = w*w*(3-2*w)
        frames.append(c)
    # The first twelve frames after the captures also run over moving geometry.
    return np.array(frames[:2] + frames[2:14] + frames[2:], dtype='<f4')


def move(c, delta):
    c[6, :3] -= delta
    c[131, :3] -= delta
    c[37:45, :3] -= delta
    c[13:16, :3] = (c[13:16, :3] + delta * c[13:16, 3:4]) % 1


def budget(frames, height, steps, fraction):
    data = frames.copy()
    width = int(2560 * (height / 1440))
    data[:, 78, 1] *= data[:, 36, 1] / height
    data[:, 36, :2] = width, height
    data[:, 113] = width, height, 1/width, 1/height
    minimum = max(8, steps * fraction)
    data[:, 10, 0] = steps - (steps - minimum) * (1 - data[:, 78, 0])**2
    return data


def run_view(probe, env, name, frames, base):
    path = probe / (name + '.bin')
    frames.tofile(path)
    shaders = str(base / SHADER.parent) + '/'
    job.run(name, [probe / 'timing.exe', path, shaders, probe / 'cache', shaders, '3'], env)
    times = [list(map(float, s.split()[1:])) for s in (OUT / (name + '.log')).read_text().splitlines()
             if s.startswith('result ')]
    assert len(times) == 6 and all(row[3] > 0 for row in times)
    pixels = np.fromfile(str(path)+'.rgb', 'u1').reshape(len(frames)-2, 360, 640, 3)
    assert pixels[0].std() > 2 and not np.array_equal(pixels[0], pixels[11])
    return times, pixels


def compare(original, candidate):
    results = {}
    for name, region in [('objects', slice(0,12)), ('inside', slice(12,24)),
                         ('deeper', slice(24,36)), ('edge', slice(36,None))]:
        a, b = original[region].astype('i2'), candidate[region].astype('i2')
        error = np.abs(a-b)
        temporal = np.abs(np.diff(a-b, axis=0))
        results[name] = dict(mean=float(error.mean()), p99=float(np.percentile(error,99)),
                             motion_mean=float(temporal.mean()), motion_p99=float(np.percentile(temporal,99)),
                             motion_p999=float(np.percentile(temporal,99.9)), fraction_over_8=float((error>8).mean()),
                             original_motion=float(np.abs(np.diff(a,axis=0)).mean()),
                             candidate_motion=float(np.abs(np.diff(b,axis=0)).mean()))
    return results


def measure():
    sections = walker.reference.sections(walker.reference.read(ROOT / CONFIG))
    profile = next(v for k, v in sections if k == 'nebulastyle' and v['name'] == 'walker')
    height = int(profile['max_volume_height'])
    steps = float(profile['step_count'])
    fraction = float(profile['exterior_step_fraction'])
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        bench.PROBE = probe = Path(folder)
        (probe / 'cache').mkdir()
        env = bench.build_probe(compare=True)
        cpp = (probe / 'gpu.cpp').read_text()
        cpp = cpp[:cpp.index('    int camera=0;')] + Path(__file__).with_suffix('.inl').read_text()
        (probe / 'timing.cpp').write_text(cpp)
        compiler, _ = job.base.compiler_env()
        job.run('timing_build', [compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc', '/MT',
            '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I'+str(ROOT / 'src/RP9'), probe / 'timing.cpp',
            '/Fo'+str(probe / 'timing.obj'), '/Fe'+str(probe / 'timing.exe'), '/link', 'd3d9.lib',
            'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env)
        frames = flight_frames()
        before, reference = run_view(probe, env, 'before', frames, GAME)
        results = {}
        for label, h, count in [('full_steps', height, 128), ('lighter', 360, 80), ('third', 480, 96),
                                ('current', height, steps)]:
            data = budget(frames, h, count, fraction)
            times, pixels = run_view(probe, env, label, data, ROOT)
            errors = compare(reference, pixels)
            results[label] = dict(height=h, steps=count, times=times, errors=errors)
            print(label, errors)
        job.save('preview.json', dict(config=digest(ROOT / CONFIG), shader=digest(ROOT / SHADER),
            before=before, columns=['view', 'coverage_percent', 'steps', 'median_ms'], results=results))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True)
    job.hidden.run_hidden(action, __file__)
    {'build': walker.build, 'measure': measure, 'check': check,
     'install': walker.install, 'verify': walker.verify}[action]()
