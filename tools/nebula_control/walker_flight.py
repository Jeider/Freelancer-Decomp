"""Replay a straight cruise and an exclusion view using the actual Walker noise and shaders."""
import json
import math
import sys

import numpy as np

import walker
import walker_performance as bench
from walker import ROOT, GAME, CONFIG, SHADER, digest, job, reference

PREVIOUS = bench.CAPTURES.parent / 'flight'
CAMERA = PREVIOUS / 'camera_31498.json'
OUT = PREVIOUS.parent / 'banks'
PROBE = OUT / 'probe'
bench.OUT = job.OUT = job.hidden.OUT = OUT
bench.PROBE = PROBE
for module in (walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, OUT / 'build'
TRACE = OUT.parent / 'quality/flight_59188_11978.npz'
DEPTHS = [600, 1000, 1500, 2000, 3000, 4500, 6000, 8000, 9500, 0]


def settings(path):
    sections = reference.sections(reference.read(path))
    common = next(v for k, v in sections if k == 'nebula')
    style = next(v for k, v in sections if k == 'nebulastyle' and v['name'] == 'walker')
    outpost = next((v for k, v in sections if k == 'nebulaoverride' and
                    v['file'] == 'gen_om15_neb1_nebula'), {})
    return {'distant_exclusion_haze': 0, **common, **style, **outpost}


def outpost_view(pocket):
    # Reconstruct the camera of frame 29523 from the same zone's later capture.
    # The scene depths are test planes, not a reconstruction of individual rocks.
    m = pocket.copy().reshape(-1, 4)
    m[3:6,:3] = [[-.99435, .0258896, -.1029206],
                 [.0172768, .9963403, .0837112],
                 [.1047112, .0814603, -.9911609]]
    centre = np.array([1944.31836, 161.9507, -2464.33398])
    delta = centre - m[6,:3]
    m[6,:3] = centre
    stretch = np.array([1, 1 + m[12,3], 1])
    for row in m[13:16]:
        row[:3] = (row[:3] - delta * stretch * row[3]) % 1
    key = centre - [30000, 0, 20000]
    key /= np.linalg.norm(key)
    m[25,:3] = key
    m[27,:3] = key * stretch
    local = m[7:10,:3] @ key
    m[92] = [*local, local @ local]
    m[37:45,:3] += delta
    for i in (37, 45, 53, 61):
        m[[i, i+1]] = m[[i+1, i]]
    assert np.allclose(m[37,:3], [-55.68164, 161.9507, -464.33398], atol=.01)
    assert np.isclose(m[45,0], 1/4000)
    m[108] = [*m[37,:3], 3200**2]
    m[118:121] = m[3:6]
    m[131,:3] = centre
    m[137] = m[108]
    return m.ravel()


def constants(frame, profile, inside):
    c, p = frame[:448].copy(), frame[448:].copy()
    def value(key):
        return float(profile[key])
    assert c[144] == 680 and c[145] == 384
    c[27] = 0
    steps = value('step_count')
    cap = value('max_march_distance')
    if inside:
        assert np.dot(c[432:435], c[432:435]) < c[435] * .64
        steps = round(steps * value('exclusion_step_fraction'))
        limit = value('exclusion_march_distance')
        if 1 < limit < cap:
            steps = round(steps * limit / cap)
            cap = limit
    c[40:44] = steps, cap, value('step_distribution'), value('jitter')
    c[322] = float(profile.get('interleave_steps', 0)) > .5 and c[315] < .5
    p[15] = 2/3 if c[322] else value('upsample_blur')
    p[106] = cap
    sigma = -math.log(value('haze_transmittance_at_fog_distance')) * value('density_scale') / 2500
    # All Walker exclusions on the captured route have [Fog] 200/2500 and fog_far 20000.
    # The skipped core is capped separately from the other pockets on the ray.
    inside_scale = min(1., 2500 / (20000 - 200) * value('exclusion_density_scale'))
    for i in range(int(c[140])):
        centre = c[(37+i)*4:(37+i)*4+3]
        radius = (c[(53+i)*4+3] - 1) / 1.001
        distance = np.linalg.norm(centre) - radius
        u = np.clip(distance / 2500 - 1, 0, 1)
        weight = u * u * (3 - 2*u)
        c[(45+i)*4+3] = (inside_scale - 1) * (1 - weight * value('distant_exclusion_haze'))
    if inside:
        limit = -math.log(1 - value('exclusion_core_haze')) / math.sqrt(c[435])
        p[99] = min(limit, sigma * inside_scale)
    c[44] = sigma
    c[64:67] = value('coverage'), value('cloud_softness'), value('erosion')
    c[68] = value('warp') * 1600
    c[69:71] = value('cloud_near_fade_start'), value('cloud_near_fade_end')
    fog = np.array([130, 85, 50]) / 255
    c[76:79] = fog * value('haze_emission')
    c[80:83] = fog * value('emission')
    c[83] = value('powder_strength')
    c[84:87] = np.array([211, 196, 138]) * value('cloud_brightness') / 255
    c[88:91] = np.array([50, 47, 37]) * value('cloud_brightness') / 255
    c[91] = 1 / (c[70] - c[69])
    # Same shadow intervals, AO probe, cloud density and scale as the recorded flight.
    c[95] *= value('ao_strength') / 2.35
    c[29*4+1:35*4:4] *= value('shadow_density') / 3.3
    c[81*4+1:84*4:4] *= value('shadow_density') / 3.3
    c[348:351] = c[88:91] - c[84:87]
    c[423] = value('cloud_billow')
    c[428] = value('vein_emission')
    start, ramp = value('fog_ramp_start'), value('fog_ramp_distance')
    c[424:426] = start, 1 / ramp
    p[108:111] = start, ramp, 1 / ramp
    return np.concatenate((c, p))


def render(env, frames, name):
    source, target = PROBE / 'flight.bin', PROBE / 'pixels.bin'
    with source.open('wb') as stream:
        for frame, depth in frames:
            np.append(frame, depth).astype('<f4').tofile(stream)
    job.run(name, [PROBE / 'gpu.exe', source, str(ROOT / SHADER.parent) + '/', PROBE / 'cache', target, '3'], env)
    for i, scene in enumerate(('cruise', 'core', 'outpost'), 1):
        target.with_name(f'{target.name}_{i}.png').replace(OUT / f'{name}_{scene}.png')
    pixels = np.fromfile(target, dtype='<f2').reshape(len(frames), 384, 680, 4)
    assert np.isfinite(pixels).all() and pixels[:,:,:,3].max() <= 1.001
    return pixels[:, 8:-8, 8:-8]


def mining_field(camera):
    # Project the authored mining rocks in the next clear zone.
    # Use their actual view depths, without relying on the billboard spawn seed.
    m = camera.reshape(-1, 4)
    eye = [30000, 0, 20000] - m[6,:3]
    system = GAME / 'DATA/UNIVERSE/SYSTEMS_MOD/OMEGA15/om15.ini'
    rocks = []
    for kind, obj in reference.sections(reference.read(system)):
        if kind != 'object' or not obj['nickname'].startswith('om15_field_miner2_reward_field_asteroid_'):
            continue
        pos = np.fromstring(obj['pos'], sep=',')
        view = m[3:6,:3] @ (pos - eye)
        depth = -float(view[2])
        xy = [340, 192] + [340, -192] * view[:2] / (depth * m[2,:2])
        x, y = int(xy[0]) - 8, int(xy[1]) - 8
        if depth > 0 and 2 <= x < 662 and 2 <= y < 366:
            rocks.append((x, y, depth))
    return rocks


def flight():
    (PROBE / 'cache').mkdir(parents=True, exist_ok=True)
    config = digest(ROOT / CONFIG)
    baseline = digest(GAME / CONFIG)
    env = bench.build_probe(flight=True)
    camera = json.loads(CAMERA.read_text())
    pocket = np.frombuffer(bytes.fromhex(camera['GRaymarchConstants'] + camera['GCompositeConstants']), '<f4')
    outpost_camera = outpost_view(pocket)
    rocks = mining_field(outpost_camera)
    cruise = np.load(TRACE)['frames'][918:943]
    assert np.all(np.diff(cruise[:,0]) == 1) and cruise[:,4].max() == 0
    assert np.ptp(cruise[:,19:31], axis=0).max() < .001
    result = {}
    for label, profile in [('before', settings(GAME / CONFIG)), ('after', settings(ROOT / CONFIG))]:
        frames = [constants(row[7:], profile, False) for row in cruise]
        core = constants(pocket, profile, True)
        outpost = constants(outpost_camera, profile, True)
        batch = [(frame, 0) for frame in frames]
        for i, view in enumerate((frames[0], core, outpost), 1):
            # Negative depth marks a sky view for saving the composite.
            batch.extend((view, depth or -i) for depth in DEPTHS)
        end = len(batch)
        batch.extend((outpost, depth) for x, y, depth in rocks)
        # Two output pixels = one low-resolution texel. Compare the same world rays
        # after a screen shift to isolate screen-locked jitter from cloud parallax.
        pan = frames[0].copy()
        pan[4] += 1 / 680
        batch.append((pan, 0))
        pixels = render(env, batch, label)
        # Compare rapid changes at the same cloud edges, before tone mapping and upsampling.
        light = pixels[:len(frames),:,:,:3].astype(float) @ [.2126, .7152, .0722]
        if label == 'before':
            grad = np.hypot(*np.gradient(light[0]))
            edges = grad > np.percentile(grad, 90)
        delta = np.diff(light, n=2, axis=0)
        shift = pixels[-1,:,1:,:3].astype(float) - pixels[0,:,:-1,:3]
        stats = dict(edge_rms=float(np.mean(delta[:,edges]**2)**.5),
                     pan_rms=float(np.mean(shift**2)**.5), mean=float(light.mean()),
                     rms=float(np.mean(delta**2)**.5), contrast=float(light.std()),
                     steps=[int(frames[0][40]), int(core[40])])
        for name, view in zip(('flight', 'core', 'outpost'), np.split(pixels[len(frames):end], 3)):
            stats[name] = dict(transmission=view[:,:,:,3].mean(axis=(1,2), dtype=float).tolist(),
                sky_difference=np.abs(view[:,:,:,:3].astype(float) - view[-1,:,:,:3]).mean(axis=(1,2,3)).tolist())
        # A 2 km view-depth plane crosses the clear wall at the screen corners.
        # Test all interior pixels, excluding a 10 m band for depth quantisation.
        m = outpost.reshape(-1, 4)
        y, x = np.mgrid[8:376, 8:672]
        vx = ((x + .5) / 340 - 1) * m[2,0]
        vy = (1 - (y + .5) / 192) * m[2,1]
        ray = vx[...,None] * m[3,:3] + vy[...,None] * m[4,:3] - m[5,:3]
        radius = np.linalg.norm(ray * 2000 - m[108,:3], axis=2)
        inside = radius < math.sqrt(m[108,3]) - 10
        plane = pixels[end - len(DEPTHS) + DEPTHS.index(2000),:,:,3]
        stats['outpost']['core_min'] = float(plane[inside].min())
        stats['mining_transmission'] = [float(plane[y-2:y+3, x-2:x+3, 3].mean(dtype=float))
            for plane, (x, y, depth) in zip(pixels[end:], rocks)]
        result[label] = stats
    assert config == digest(ROOT / CONFIG) and baseline == digest(GAME / CONFIG)
    job.save('flight.json', dict(config=config, baseline=baseline, trace=digest(TRACE),
        template=digest(bench.TEMPLATE), camera=digest(CAMERA),
        shader=digest(ROOT / SHADER), frames=[int(cruise[0,0]), int(cruise[-1,0])],
        depths=DEPTHS, mining_depths=[rock[2] for rock in rocks], results=result))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True)
    job.hidden.run_hidden(action, __file__)
    if action == 'build':
        walker.build()
    elif action in ('flight', 'check'):
        if action == 'check':
            text = bench.cloud_text()
            walker.preview(text)
            walker.objects(text)
        flight()
    elif action == 'install':
        report = job.read('flight.json')
        assert report['baseline'] == digest(GAME / CONFIG)
        assert report['config'] == digest(ROOT / CONFIG)
        assert report['template'] == digest(bench.TEMPLATE)
        assert report['shader'] == digest(ROOT / SHADER) == digest(GAME / SHADER)
        before, after = report['results']['before'], report['results']['after']
        assert after['edge_rms'] < before['edge_rms']
        assert after['pan_rms'] < before['pan_rms']
        assert after['contrast'] > before['contrast']
        assert after['outpost']['transmission'][:3] == [1.] * 3
        assert after['outpost']['core_min'] == 1.
        assert len(after['mining_transmission']) == 16
        assert np.mean(after['mining_transmission']) < np.mean(before['mining_transmission'])
        walker.install()
    else:
        raise SystemExit('Expected build, flight, check or install')
