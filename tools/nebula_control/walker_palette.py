"""Fit the Walker volume hue to the exterior textures on a hidden D3D9 device."""
import json
import tempfile
from pathlib import Path

import numpy as np

import walker_sampling as sampling
from walker_sampling import ROOT, SHADER, GAME, CONFIG, bench, job, flight

ref = flight.reference
OUT = ROOT / 'out/graphics_settings/nebula_object_fog/volume_palette'
job.OUT = job.hidden.OUT = OUT
ZONES = {
    'gen_om15_neb1_nebula': 'Omega15LargeNebulaTemplate',
    'gen_om15_neb2_nebula': 'Omega15SmallNebulaTemplate',
    'gen_om15_neb3_nebula': 'Omega15DangerNebulaTemplate',
    'gen_om15_story_neb1_nebula': 'Omega15NorthStoryNebulaTemplate',
    'gen_om7_neb1_nebula': 'Om7MainNebulaTemplate',
    'gen_co_och_neb2_nebula': 'OchWalkerNebulaTemplate',
    'gen_ku_hkd_neb2_nebula': 'KuHkdOrangeNebulaTemplate',
    'gen_rh_stut_neb1_nebula': 'RhStutOrangeNebulaTemplate',
}


def atlas_mean(name):
    texture = ref.texture(GAME/'DATA/SOLAR/NEBULA/walker.txm', name)
    rgba = np.asarray(texture, dtype=float).reshape(-1, 4)
    return np.average(rgba[:, :3], axis=0, weights=rgba[:, 3])


def views(constants):
    # Identical orientations for all systems. Keep the actual star tint and ambient light.
    frames = []
    for angle in (0, 60, 120, 180):
        a = np.radians(angle)
        c = constants[:112].copy()
        c[2, 1:] = 768/1360, .5/1360, .5/768
        c[25, :3] = c[27, :3] = [np.sin(a), 0, np.cos(a)]
        c[36, :2] = 680, 384
        c[78, 1] = 2*c[2, 1]/384
        c[78, 2] = 64*c[14, 3]*8
        for i in range(13, 16):
            c[i, :3] = (np.array([29000 + 45*angle, -728, 13700])*c[i, 3] + .37*(i-13)) % 1
        p = np.zeros((28, 4), dtype='<f4')
        p[0] = c[0]
        p[1] = 680, 384, 1/680, 1/384
        p[2] = .5/1360, .5/768, .06, 0
        p[3] = constants[112]
        p[4:9] = c[1:6]
        p[14:18] = c[93:97]
        frames.append(np.vstack((c,p)))
    return np.array(frames)


def fit(env, frames, name, exterior, brightness):
    def measure(colours):
        c = frames.copy()
        c[:, 21:23, :3] = colours * brightness / 255
        c[:, 87, :3] = c[:, 22, :3] - c[:, 21, :3]
        images = sampling.render(env, c.reshape(len(c), -1), 'probe_palette', ROOT/SHADER.parent, True)
        return np.mean([im[::4, ::4].mean(axis=(0, 1)) for im in images], axis=0)

    original = np.array([[211,196,138],[50,47,37]])
    old = measure(original)
    # Keep red and the A/B contrast. Compare colour ratios independently of exposure.
    target = exterior * old[0] / exterior[0]
    low, high = np.array([1., .08, .08]), np.array([1., 1.30, 1.85])
    best = original.copy()
    error = abs(target-old)
    for _ in range(6):
        scale = (low+high)*.5
        candidate = np.minimum(255, np.rint(original * scale)).astype(int)
        rgb = measure(candidate)
        better = abs(target-rgb) < error
        best[:, better] = candidate[:, better]
        error = np.minimum(error, abs(target-rgb))
        low = np.where(rgb < target, scale, low)
        high = np.where(rgb < target, high, scale)
    new = measure(best)
    print(name, best.tolist(), old.round(1), new.round(1), target.round(1), flush=True)
    return dict(colours=best.tolist(), before=old.tolist(), after=new.tolist(), target=target.tolist())


def main(probe):
    ref.OUT = bench.PROBE = sampling.PROBE = probe
    for folder in ('cache','inputs','textures'):
        (probe/folder).mkdir()
    env = bench.build_probe(flight=True)
    cases, templates, stars = ref.inventory()
    walker = flight.settings(ROOT / CONFIG)
    textures = atlas_mean('walker_exterior'), atlas_mean('walker_circle')
    # Three parts exterior wisps to one part fill approximate the measured 130/82/36 at Kalina.
    exterior = (3*textures[0] + textures[1])/4
    result = {}
    for zone, name in ZONES.items():
        case = next(c for c in cases if c['basename'] == zone and c['context']['star'])
        case['id'] = zone
        text = next(t['attrs']['TEMPLATE'] for t in templates if t['class'] == name)
        case['text'] = text
        ref.constants(case, ref.defaults(), {'walker': walker}, {}, stars)
        assert case['status'] == 'ready' and case['style'] == 'walker'
        tint = next(v['color'] for k, v in ref.sections(text) if k == 'exterior')
        target = exterior * np.fromstring(tint, sep=',')/255
        frames = views(np.fromfile(probe/'inputs'/(zone+'.bin'), '<f4').reshape(-1, 4))
        result[name] = fit(env, frames, name, target, float(walker['cloud_brightness']))
    job.save('walker_fit.json', dict(atlas=exterior.tolist(), zones=result))


if __name__ == '__main__':
    job.hidden.run_hidden('palette', __file__)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        main(Path(folder))
