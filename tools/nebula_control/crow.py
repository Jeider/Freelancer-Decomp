"""Crow profiles. Compare the volume at the Sigma-13 gas miners on a hidden D3D9 device."""
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

import walker_sampling as sampling
from walker_sampling import ROOT, GAME, CONFIG, SHADER, job, bench, digest
import exclusion_volume_all as ref

OUT = ROOT / 'out/graphics_settings/nebula_crow'
SHELL = GAME / 'DATA/SOLAR/NEBULA/crow_exclusion.3db'
SYSTEM = GAME / 'DATA/UNIVERSE/SYSTEMS_MOD/SIGMA13/sig13.ini'
SIG13 = 'gen_sig13_neb1_nebula'
INTRO = ('intro_sig13_nebula', 'li_cal_blue_nebula')
START = b'; Crow exclusion banks'
END = b'[NebulaStyle]\r\nname = walker\r\n'
job.OUT = job.hidden.OUT = OUT


def profile(path):
    sections = ref.sections(ref.read(path))
    common = {**ref.defaults(), **next(v for k,v in sections if k == 'nebula')}
    styles = {v['name']:v for k,v in sections if k == 'nebulastyle'}
    overrides = {v['file']:v for k,v in sections if k == 'nebulaoverride'}
    return common, styles, overrides


def fields():
    folder = GAME / 'DATA/SOLAR/NEBULA_MOD'
    names = {p.stem for p in (folder / 'GENERATED').glob('*.ini')
             if ref.style_for(ref.read(p)) == 'crow'}
    # Columbia keeps the Crow exterior around its Generic volume.
    names.difference_update(('gen_li_col_neb1_nebula', 'gen_li_col_neb2_nebula'))
    # Tau-29 keeps its Generic exterior and uses Crow for the volume.
    names.add('gen_tau29_neb1_nebula')
    intro = ref.sections(ref.read(GAME / 'DATA/UNIVERSE/INTRO/the_intro_sys.ini'))
    zones = [ref.path(GAME / 'DATA', v['file']) for k,v in intro if k == 'nebula']
    banks = [p.stem.lower() for p in zones if ref.style_for(ref.read(p)) == 'crow']
    assert sorted(banks) == [INTRO[0], INTRO[1], INTRO[1]], banks
    _, _, overrides = profile(ROOT / CONFIG)
    selected = {k for k,v in overrides.items() if v.get('style') == 'crow_exclusion'}
    for path in (ROOT / CONFIG, GAME / CONFIG):
        entries = [v['file'] for k,v in ref.sections(ref.read(path)) if k == 'nebulaoverride']
        assert all(entries.count(k) <= 1 for k in selected)
    expected = names.union(INTRO)
    assert expected == selected, expected ^ selected
    assert overrides[INTRO[0]]['fog_colour'] == overrides[SIG13]['fog_colour']
    assert 'fog_colour' not in overrides[INTRO[1]]
    return sorted(names)


def view_constants(probe, source, name, stars, star, quality=3, size=(1360, 768)):
    folder = GAME / 'DATA/SOLAR/NEBULA_MOD'
    if name not in INTRO:
        folder = folder / 'GENERATED'
    case = dict(id=name, basename=name, context=dict(star=star, volumetric=True),
                text=ref.read(folder / (name + '.ini')))
    common, styles, overrides = profile(source)
    # The unmodified Crow style stays available for comparisons after installation.
    if source == GAME / CONFIG and overrides.get(name, {}).get('style') == 'crow_exclusion':
        del overrides[name]
    ref.constants(case, common, styles, overrides, stars)
    assert case['style'] == ('crow' if source == GAME / CONFIG else 'crow_exclusion')
    assert case['status'] == 'ready' and case['shader'] == 'nebula_volume.hlsl'
    return volume_constants(probe, case, quality, size)


def volume_constants(probe, case, quality, size):
    name = case['id']
    settings = case['settings']
    def value(key):
        return float(settings[key])
    c = np.fromfile(probe / 'inputs' / (name + '.bin'), '<f4').reshape(-1,4)
    p = np.zeros((28,4), '<f4')
    p[3] = c[112]
    c = c[:112]
    width, height = size
    scale = max(.125, min(value('resolution_scale'), value('max_volume_height') / height or 1))
    if quality < 3:
        scale = min(scale, .25 if quality == 1 else .5)
        c[10,0] = min(c[10,0], 32 if quality == 1 else 64)
    w, h = int(width * scale), int(height * scale)
    c[2,1:] = height/width, .5/width, .5/height
    c[7:10,:3] = np.eye(3) / 200000
    c[36,:2] = w, h
    volume = next((v for k,v in ref.sections(case['text']) if k == 'volumetric'), {})
    c[36,3] = float(volume.get('exclusion_density', 0))
    p[27,3] = 1 - float(volume.get('saturation', 1))
    c[78,1:3] = 2*c[2,1]/h, 64*c[14,3]
    c[79,3] = 1/max(1, value('exterior_shadow_fade_in'))
    c[80,0] = c[11,0]*value('exterior_shadow_density')
    p[0] = c[0]
    p[1] = w, h, 1/w, 1/h
    p[2] = .5/width, .5/height, value('upsample_depth_threshold'), 0
    p[4:9] = c[1:6]
    p[14:18] = c[93:97]
    p[26] = float(quality>=2), c[89,3], c[10,1], 0
    p[27,:3] = c[106,0], value('fog_ramp_distance'), c[106,1]
    return np.vstack((c,p))


def camera(base, eye, pocket=None):
    c = base.copy()
    c[6,:3] = -eye
    c[131:135] = c[6:10]
    c[131,3] = 1
    key = -eye / np.linalg.norm(eye)
    c[25,:3] = key
    stretch = np.array([1.,1+c[12,3],1.])
    c[27,:3] = key * stretch
    for i in range(13,16):
        c[i,:3] = (eye*stretch*c[i,3] + .37*(i-13)) % 1
    if pocket is not None:
        c[35,0] = 1
        c[37] = [*(pocket-eye),5]
        distance = np.linalg.norm(pocket - eye) - 2000
        t = np.clip(distance / 3000 - 1, 0, 1)
        c[45] = [1/2000,0,0,-.75*(1 - .9*t*t*(3-2*t))]
        c[53] = [0,1/2000,0,2003]
        c[61,2] = 1/2000
    return c


def check():
    assert shutil.disk_usage(ROOT).free > 2**30
    guards = [GAME / CONFIG, ROOT / CONFIG, SHELL, SYSTEM, GAME/'bin/freelancer.exe']
    names = fields()
    guards += [GAME / 'DATA/UNIVERSE/INTRO/the_intro_sys.ini']
    guards += [GAME / 'DATA/SOLAR/NEBULA_MOD' / (name + '.ini') for name in INTRO]
    guards += [GAME / ('DATA/SOLAR/NEBULA_MOD/GENERATED/'+name+'.ini') for name in names]
    for name in ('nebula_volume.hlsl', 'nebula_composite.hlsl', 'nebula_volume.hlsli'):
        assert digest(ROOT/SHADER.parent/name) == digest(GAME/SHADER.parent/name)
        guards.append(GAME/SHADER.parent/name)
    pins = {str(f):digest(f) for f in guards}
    client = (GAME/'bin/freelancer.exe').read_bytes()
    source = (ROOT / CONFIG).read_bytes()
    block = source[source.index(START):source.index(END)]
    for section, settings in ref.sections(block.decode()):
        for key in settings:
            assert key.encode() in client, key
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        sampling.PROBE = ref.OUT = bench.PROBE = probe
        for part in ('inputs','textures','cache'):
            (probe / part).mkdir()
        system = ref.sections(ref.read(SYSTEM))
        miner = next(v for k,v in system if k=='zone' and v['nickname'].lower()=='zone_sig13_06_nebula_exclusion')
        assert float(miner['size']) == 2000 and float(miner['edge_fraction']) == .2
        pocket = np.fromstring(miner['pos'], sep=',')
        star = next(v['star'] for k,v in system if k=='object' and 'star' in v)
        stars = {v['nickname'].lower():v for k,v in ref.sections(ref.read(GAME/'DATA/SOLAR/stararch.ini')) if 'nickname' in v}
        env = bench.build_probe(flight=True)
        env["FL_NEBULA_TIMING"] = "1"
        for name in names:
            view_constants(probe, ROOT / CONFIG, name, stars, star)
        intro = ref.sections(ref.read(GAME / 'DATA/UNIVERSE/INTRO/the_intro_sys.ini'))
        intro_star = next(v['star'] for k,v in intro if k == 'object' and 'star' in v)
        for name in INTRO:
            view_constants(probe, ROOT / CONFIG, name, stars, intro_star)
        assert np.allclose(pocket, [55000, 0, -20000])
        results = {}
        for label, src in [('before',GAME), ('after',ROOT)]:
            base = view_constants(probe, src/CONFIG, SIG13, stars, star)
            frames = [camera(base, pocket + [0,0,offset], pocket) for offset in (0, 2400, 4600, 8500)]
            frames.append(camera(base, np.array([29000.,-728.,13700.])))
            frames.append(frames[3].copy())
            frames.append(camera(base, pocket + [0,0,8507], pocket))
            # Compare the same camera movement at the shader's 128-step limit.
            for index in (3, 6):
                dense = frames[index].copy()
                dense[10,0] = 128
                frames.append(dense)
            images = sampling.render(env, np.array(frames).reshape(len(frames),-1), label, GAME/SHADER.parent, True)
            assert np.array_equal(images[3], images[5])
            delta = np.abs(images[3]-images[6])
            assert delta.mean() > 0
            error = np.abs((images[3] - images[6]) - (images[7] - images[8]))
            print('motion error vs 128 steps', error.mean(), np.percentile(error,99))
            stats = []
            for i,image in enumerate(images[:5],1):
                shutil.copyfile(probe / f'volume.bin_{i}.png', OUT / f'{label}_{i}.png')
                rgb = image[::4,::4]
                stats.append(dict(mean=rgb.mean((0,1)).tolist(), percentiles=np.percentile(rgb,[2,50,98],axis=(0,1)).tolist()))
            times = [float(line.split()[-1]) for line in (OUT / f'{label}.log').read_text().splitlines()
                     if 'sky_ms' in line]
            assert len(times) == len(frames)
            print('GPU sky + composite ms', times[:5])
            results[label] = dict(views=stats, sky_ms=times[:5], shift_mean=float(delta.mean()),
                                  motion_error=float(error.mean()), error_p99=float(np.percentile(error,99)),
                                  shift_p99=float(np.percentile(delta,99)))
            print(label, np.round([v['mean'] for v in stats]), 'motion', delta.mean())
            wide = view_constants(probe, src/CONFIG, SIG13, stars, star, size=(2560, 1440))
            views = [camera(wide, pocket + [0,0,z], pocket) for z in (0, 2400, 8500)]
            sampling.render(env, np.array(views).reshape(len(views),-1), label+'_1440', GAME/SHADER.parent, True)
            results[label]['sky_ms_1440'] = [
                float(line.split()[-1]) for line in (OUT / f'{label}_1440.log').read_text().splitlines()
                if 'sky_ms' in line]
            assert len(results[label]['sky_ms_1440']) == len(views)
            shutil.copyfile(probe / 'volume.bin_2.png', OUT / f'{label}_1440.png')
        del env['FL_NEBULA_TIMING']
        for quality in (1, 2):
            settings = view_constants(probe, ROOT/CONFIG, SIG13, stars, star, quality)
            view = camera(settings, pocket + [0,0,2400], pocket)
            sampling.render(env, view.reshape(1,-1), f'q{quality}', GAME/SHADER.parent, True)
            shutil.copyfile(probe / 'volume.bin_1.png', OUT / f'quality_{quality}.png')
        # Isolate palette differences under the same light and geometry.
        samples = ['gen_rh_ber_neb1_nebula', 'gen_li_for_neb1_nebula', 'gen_br_cam_neb1_nebula']
        frames = [camera(view_constants(probe, ROOT/CONFIG, name, stars, star), pocket + [0,0,2400])
                  for name in samples]
        images = sampling.render(env, np.array(frames).reshape(len(frames),-1), 'tints', GAME/SHADER.parent, True)
        for i, (name, image) in enumerate(zip(samples, images),1):
            shutil.copyfile(probe / f'volume.bin_{i}.png', OUT / f'{name}.png')
            print(name, image.mean((0,1)))
        assert pins == {str(f):digest(f) for f in guards}
        job.save('checks.json', dict(guards=pins, fields=names, results=results))


def install():
    # Only insert our block in the renderer's hand-authored style file. The
    # installed copy has a different order of comments and global keys.
    checks = job.read('checks.json')
    assert fields() == checks['fields']
    for name, sha in checks['guards'].items():
        assert digest(Path(name)) == sha, name
    dest = job.base.safe(GAME / CONFIG, GAME)
    old = dest.read_bytes()
    source = (ROOT / CONFIG).read_bytes()
    assert START not in old and source.count(START) == 1
    assert old.count(END) == source.count(END) == 1
    block = source[source.index(START):source.index(END)]
    new = old.replace(END, block + END)
    assert new.replace(block, b'') == old
    assert ref.sections(new.decode()) == ref.sections(source.decode())
    bench.replace_config(dest, old, new)
    try:
        assert dest.read_bytes() == new
        assert profile(dest) == profile(ROOT / CONFIG)
        job.save('installation.json', dict(installed={str(dest): digest(dest)}, fields=checks['fields'],
                 previous=checks['guards'][str(GAME / CONFIG)], generated_ini_changed=False, game_launched=False))
        print(dest, digest(dest), len(checks['fields']), 'Crow fields')
    except BaseException:
        if dest.read_bytes() == new:
            bench.replace_config(dest, new, old)
        raise


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True, parents=True)
    job.hidden.run_hidden(action, __file__)
    {'check': check, 'install': install}[action]()
