"""Static Walker volume. Standalone GPU comparison and focused client deployment."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import sys

import badlands as job
import exclusion_volume_all as reference

ROOT, GAME = job.ROOT, job.GAME
OUT = ROOT / 'out/graphics_settings/nebula_walker/volume'
BUILD = OUT / 'build'
CONFIG = Path(job.CONFIG)
SHADER = Path('DATA_EXTRA/SHADERS/nebula_volume.hlsl')
CLIENT = (Path('bin/freelancer.exe'), Path('bin/freelancer.pdb'))
digest = job.base.digest
for module in (job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD


def client_sources():
    return {f: h for f, h in job.sources().items()
            if Path(f).is_relative_to(ROOT / 'src') and 'RP9' not in Path(f).parts}


def build():
    print('Free GiB', round(shutil.disk_usage(ROOT).free / 1024**3, 1), flush=True)
    job.base.safe(BUILD, OUT)
    before = {str(f): digest(GAME / f) for f in (*CLIENT, CONFIG, SHADER)}
    sources = client_sources()
    job.run('client', [sys.executable, '-B', ROOT / 'tools/shader_startup/build.py',
                       '--build-dir', BUILD, '--client-only'])
    compiler, env = job.base.compiler_env()
    pinned = job.abi.pin_exports('freelancer.exe', 'freelancer', compiler, env)
    deps, count = job.base.verify_imports(('freelancer.exe',))
    embedded = job.base.verify_resource(BUILD / CLIENT[0])
    assert sources == client_sources(), 'Client sources changed during build'
    job.save('client.json', dict(before=before, sources=sources, pinned=pinned,
        imports=count, dependencies=deps, embedded=embedded,
        files={str(f): digest(BUILD / f) for f in CLIENT}))
    print('Verified client, imports', count, 'embedded bytes', embedded)


def preview(nebula_text=None):
    import badlands_quality as quality
    from PIL import Image

    probe = OUT / 'probe'
    for folder in ('inputs', 'textures', 'cache'):
        (probe / folder).mkdir(parents=True, exist_ok=True)
    quality.OUT = reference.OUT = probe
    env = quality.build_probe()
    compiler, _ = job.base.compiler_env()
    job.run('stages_build', [compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MT', '/O2',
        '/utf-8', '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX', '/I' + str(ROOT / 'src/RP9'),
        ROOT / 'tools/nebula_control/badlands_shaders.cpp', '/Fo' + str(probe / 'stages.obj'),
        '/Fe' + str(probe / 'stages.exe'), '/link', 'd3d9.lib', 'user32.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env)
    job.run('stages', [probe / 'stages.exe', str(ROOT / SHADER.parent) + '/', probe / 'cache'], env)
    stars = {v['nickname'].lower(): v for n, v in reference.sections(
        reference.read(GAME / 'DATA/SOLAR/stararch.ini')) if 'nickname' in v}
    system = reference.sections(reference.read(GAME / 'DATA/UNIVERSE/SYSTEMS_MOD/OMEGA15/om15.ini'))
    star = next(v['star'] for n, v in system if n == 'object' and 'star' in v)
    name = 'gen_om15_neb1_nebula'
    text = nebula_text or reference.read(GAME / 'DATA/SOLAR/NEBULA_MOD/GENERATED' / (name + '.ini'))
    sections = reference.sections(reference.read(ROOT / CONFIG))
    common = {**reference.defaults(), **next(d for n, d in sections if n == 'nebula')}
    style = next(d for n, d in sections if n == 'nebulastyle' and d.get('name') == 'walker')
    overrides = {d['file'].lower(): d for n, d in sections if n == 'nebulaoverride'}
    cases = {}
    for label in ('walker', 'still', 'turn', 'lit'):
        case = dict(id=label, basename=name, context=dict(volumetric=True, star=star), text=text)
        reference.constants(case, common, {'walker': style}, overrides, stars)
        data = probe / 'inputs' / (label + '.bin')
        constants = list(struct.unpack('<452f', data.read_bytes()))
        # Same world-space position and tile phases as NoiseTileCoordinate, with zone up = Y.
        clock = 600 if label == 'still' else 0
        speed = float(style['drift_scale']) * 3
        for index, direction, rate in ((13, (.8,.2,.56), 1), (14, (-.57,.35,.74), 1.7),
                                        (15, (.29,-.91,.3), 2.6)):
            tile = constants[index*4+3]
            for i, metre in enumerate((29000, -700 * (1 + constants[51]), 13700)):
                moved = metre - direction[i] * speed * rate * clock
                constants[index*4+i] = (moved * tile + 0.37 * (index - 13)) % 1
        if label == 'turn':
            constants[12:15] = [.6, 0, -.8]
            constants[20:23] = [.8, 0, .6]
        texture = case['texture']
        assert style['hybrid_clouds'] == '0' and style['replace_clouds'] == '1' and speed == 0
        assert constants[412:416] == [0, 0, 0, 0] and constants[429] == 0
        if label == 'lit':
            constants[100:103] = [0, 0, -1]
            constants[108:111] = [0, 0, -1]
        data.write_bytes(struct.pack('<452f', *constants))
        target = OUT / (label + '.csv')
        job.run(label, [probe / 'gpu.exe', data, str(ROOT / SHADER.parent) + '/', probe / 'cache',
                        target, '3', style['resolution_scale'], case['shader'], texture, ROOT / job.ASSETS[-1]], env)
        for i in range(2):
            file = Path(str(target) + '_camera%d.png' % i)
            file.replace(OUT / (label + ('_moved.png' if i else '.png')))
        cases[label] = target.read_text()

    def pixels(label):
        with Image.open(OUT / (label + '.png')) as im:
            return im.convert('RGB').tobytes()

    original = pixels('walker')
    assert original == pixels('still') and original != pixels('walker_moved')
    assert original != pixels('turn') and original != pixels('lit')
    job.save('preview.json', dict(config=digest(ROOT / CONFIG), shader=digest(ROOT / SHADER),
        cases=cases, static_seconds=600, move_m=1200,
        scope='Isolated D3D9 gas + composite. Synthetic depth and camera, no sprites, sky, lightning or objects.'))
    print('PASS still for ten simulated minutes, parallax, camera turn and view towards light')


def objects(nebula_text=None):
    import check_object_volume as optics
    optics.OUT, optics.PROBE, optics.BUILD = OUT / 'optics', OUT / 'probe/objects', BUILD
    optics.OUT.mkdir(exist_ok=True)
    optics.ALLOW_SHADER_CHANGES = (SHADER.name,)
    optics.VOLUME_CONFIG = ROOT / CONFIG
    optics.REPAIR_OBJECT_DEPTH = True
    optics.main(nebula_text)


def profile(data):
    marker = b'name = walker\r\n'
    assert data.count(marker) == 1
    start = data.index(marker)
    end = data.index(b'[NebulaStyle]', start)
    return data[start:end]


def payload():
    client = job.read('client.json')
    gpu = job.read('preview.json')
    objects = job.read('optics/checks.json')
    assert client['sources'] == client_sources(), 'Client changed since compilation'
    assert objects['passed'] and objects['binary'] == digest(BUILD / CLIENT[0])
    assert objects['profile_input'] == str(ROOT / CONFIG)
    for name, h in objects['sources'].items():
        assert digest(ROOT / name) == h, name
    assert gpu['config'] == digest(ROOT / CONFIG) and gpu['shader'] == digest(ROOT / SHADER)
    for name, h in client['dependencies'].items():
        assert digest(GAME / 'bin' / name) == h, name
    for name, h in objects['guards'].items():
        assert digest(Path(name)) == h, name
    for name, h in client['before'].items():
        assert digest(job.base.safe(GAME / name, GAME)) == h, name
    for name, h in client['files'].items():
        assert digest(job.base.safe(BUILD / name, BUILD)) == h, name
    # The renderer's hand-authored settings. Preserve all unrelated live sections byte for byte.
    old = (GAME / CONFIG).read_bytes()
    source = (ROOT / CONFIG).read_bytes()
    new = old.replace(profile(old), profile(source))
    assert reference.sections(new.decode()) == reference.sections(source.decode())
    return {SHADER: (ROOT / SHADER).read_bytes(), CONFIG: new,
            **{name: (BUILD / name).read_bytes() for name in CLIENT}}


def verify():
    receipt = job.read('installation.json')
    for name, h in receipt['installed'].items():
        assert digest(GAME / name) == h, name
    assert profile((GAME / CONFIG).read_bytes()) == profile((ROOT / CONFIG).read_bytes())
    print('PASS client, symbols, volume shader and Walker profile')


def install():
    job.base.idle()
    new = payload()
    original = {name: (GAME / name).read_bytes() for name in new}
    written = []
    try:
        job.base.idle()
        for name, data in new.items():
            if data == original[name]:
                continue
            dest = GAME / name
            assert dest.read_bytes() == original[name]
            written.append(name)
            dest.write_bytes(data)
        for name, data in new.items():
            assert (GAME / name).read_bytes() == data, name
        job.save('installation.json', dict(installed={str(n): digest(GAME / n) for n in new},
            game_launched=False, generated_ini_changed=False, profile='walker'))
        verify()
    except BaseException:
        for name in reversed(written):
            dest = GAME / name
            if dest.read_bytes() != original[name]:
                dest.write_bytes(original[name])
        raise
    original.clear()
    new.clear()
    # Only the two scratch directories belonging to this build, after live verification.
    pending = []
    for folder in (BUILD, OUT / 'probe'):
        for directory, dirs, names in os.walk(job.base.safe(folder, OUT), followlinks=False):
            for name in dirs:
                job.base.safe(Path(directory) / name, folder)
            for name in names:
                file = job.base.safe(Path(directory) / name, folder)
                if file.suffix.lower() not in ('.json', '.log', '.cpp', '.h', '.inl'):
                    info = file.stat()
                    pending.append((file, info.st_size, info.st_mtime_ns))
    for file, size, stamp in pending:
        info = file.stat()
        assert (info.st_size, info.st_mtime_ns) == (size, stamp), file
        file.unlink()
    print('Removed scratch outputs, MiB', round(sum(n for _, n, _ in pending) / 1024**2, 1))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'preview', 'objects', 'install', 'verify'))
    action = parser.parse_args().action
    job.hidden.run_hidden(action, __file__)
    globals()[action]()
