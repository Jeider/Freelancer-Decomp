"""Walker display saturation. Build and check without launching the game."""
import sys
import tempfile
from pathlib import Path

import numpy as np

import walker_palette as palette
from walker_palette import ROOT, GAME, SHADER, CONFIG, job, bench, flight, sampling, ref

walker = sampling.walker
digest = walker.digest
COMPOSITE = SHADER.with_name('nebula_composite.hlsl')
OUT = ROOT / 'out/graphics_settings/nebula_walker/saturation'
BUILD = OUT / 'build'
for module in (walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD


def build():
    assert not (BUILD / walker.CLIENT[0]).exists()
    job.save('composite.json', {str(root): digest(root / COMPOSITE) for root in (GAME, ROOT)})
    walker.build()


def views(probe, text):
    ref.OUT = probe
    _, _, stars = ref.inventory()
    system = ref.sections(ref.read(GAME/'DATA/UNIVERSE/SYSTEMS_MOD/OMEGA15/om15.ini'))
    name = 'gen_om15_neb1_nebula'
    star = next(v['star'] for k, v in system if k == 'object' and 'star' in v)
    zone = next(v for k, v in system if k == 'zone' and v['nickname'].lower() == 'zone_om15_neb1_nebula')
    axes = np.fromstring(zone['size'], sep=',')
    config = flight.settings(ROOT / CONFIG)
    case = dict(id=name, basename=name, context=dict(volumetric=True, star=star), text=text)
    ref.constants(case, ref.defaults(), {'walker': config}, {}, stars)
    data = np.fromfile(probe/'inputs'/(name + '.bin'), '<f4').reshape(-1, 4)
    frames = list(palette.views(data))
    # Travel down the long axis in zone coordinates. Keep the 3-D field stationary.
    for radius in (1.07, 1.02, 1.0, .98, .93, .85, .72):
        c = frames[2].copy()
        centre = np.array([0, 0, -axes[2] * radius])
        c[6, :3] = centre
        c[7:10, :3] = np.diag(1 / axes)
        for i in range(13, 16):
            c[i, :3] = (-centre*c[i, 3] + .37*(i-13)) % 1
        inner = 1 - float(config['shell_width'])
        w = np.clip((radius-inner) / (np.sqrt(c[89, 3])-inner), 0, 1)
        c[91, 0] = (float(config['exterior_shell_density'])-1) * w*w*(3-2*w)
        frames.append(c)
    return np.array(frames)


def compare(probe, text, saturation):
    for folder in ('cache', 'inputs', 'textures'):
        (probe / folder).mkdir()
    sampling.PROBE = bench.PROBE = probe
    env = bench.build_probe(flight=True)
    frames = views(probe, text)

    def render(folder, strength):
        frames[:, 112+27, 3] = 1 - strength
        images = sampling.render(env, frames.reshape(len(frames), -1), 'frames', folder, True)
        return [image[::4, ::4].copy() for image in images]

    original = render(GAME / SHADER.parent, 1)
    unchanged = render(ROOT / SHADER.parent, 1)
    assert all(np.array_equal(a,b) for a,b in zip(original, unchanged))
    changed = render(ROOT / SHADER.parent, saturation)
    luma = np.array([.2126, .7152, .0722])
    results = []
    for a,b in zip(original,changed):
        # Display RGB over the same dark sky. Check shadows and highlights separately.
        old, new = a @ luma, b @ luma
        delta = np.abs(old-new)
        bands = []
        for mask in (old < 70, (old >= 70) & (old <= 150), old > 150):
            if mask.sum() < 100:
                continue
            x,y = (np.ptp(im[mask], axis=1).mean() for im in (a,b))
            bands.append([float(x), float(y)])
            assert y <= saturation*x + 5, (x,y)
        assert delta.max() < 1.1 and delta.mean() < .5
        results.append(dict(before=a.mean((0,1)).tolist(), after=b.mean((0,1)).tolist(),
                            chroma=bands, luminance_error=float(delta.max())))
    job.save('views.json', dict(saturation=saturation, default_identical=True, views=results))
    print('PASS 4 light angles, 7 shell positions, unchanged default')
    print('Mean RGB', np.mean(original[:4],axis=(0,1,2)), np.mean(changed[:4],axis=(0,1,2)))


def check():
    import check_object_volume as optics
    text = bench.cloud_text()
    settings = next(v for k,v in ref.sections(text) if k == 'volumetric')
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        job.run('register', [sys.executable, '-B', ROOT/'tools/nebula_control/check.py', probe])
        compare(probe, text, float(settings['saturation']))
        optics.OUT, optics.PROBE, optics.BUILD = OUT/'optics', probe/'objects', BUILD
        optics.OUT.mkdir(exist_ok=True)
        optics.ALLOW_SHADER_CHANGES = (COMPOSITE.name,)
        optics.VOLUME_CONFIG = ROOT / CONFIG
        optics.REPAIR_OBJECT_DEPTH = True
        optics.CHECK_VOLUME_PALETTE = True
        optics.main(text)


def install():
    client = job.read('client.json')
    checks = job.read('optics/checks.json')
    views = job.read('views.json')
    shader = job.read('composite.json')
    assert checks['passed'] and checks['binary'] == client['files'][str(walker.CLIENT[0])]
    assert views['default_identical'] and len(views['views']) == 11
    settings = next(v for k,v in ref.sections(bench.cloud_text()) if k == 'volumetric')
    assert float(settings['saturation']) == views['saturation']
    assert client['sources'] == walker.client_sources()
    for path, sha in checks['sources'].items():
        assert digest(ROOT/path) == sha, path
    for path, sha in checks['guards'].items():
        assert digest(Path(path)) == sha, path
    for name, sha in client['dependencies'].items():
        assert digest(GAME/'bin'/name) == sha, name
    for path, sha in job.read('shells.json')['files'].items():
        assert digest(Path(path)) == sha, path
    before = {**client['before'], str(COMPOSITE): shader[str(GAME)]}
    expected = {**client['files'], str(COMPOSITE): shader[str(ROOT)]}
    old, new = {}, {}
    for name in (*walker.CLIENT, COMPOSITE):
        src = ROOT if name == COMPOSITE else BUILD
        path = job.base.safe(GAME/name, GAME)
        assert digest(path) == before[str(name)] and digest(job.base.safe(src/name, src)) == expected[str(name)]
        old[path] = path.read_bytes()
        new[path] = (src/name).read_bytes()
    job.base.idle()
    written = []
    try:
        for path, data in new.items():
            assert path.read_bytes() == old[path]
            written.append(path)
            path.write_bytes(data)
        assert all(digest(GAME/path) == sha for path,sha in expected.items())
        job.save('installation.json', dict(installed=expected, generated_ini_changed=False, game_launched=False))
    except BaseException:
        for path in reversed(written):
            path.write_bytes(old[path])
        raise
    print('Verified client, symbols and composite. Removed build MiB', round(job.base.cleanup()/1024**2, 1))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    job.hidden.run_hidden(action, __file__)
    {'build': build, 'check': check, 'install': install}[action]()
