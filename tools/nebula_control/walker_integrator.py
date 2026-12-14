"""Time the installed and working Walker shaders on the same captured cameras."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

import walker_sampling as sampling
from walker_sampling import ROOT, GAME, SHADER, CONFIG, bench, flight, walker, job, digest

LIVE = sampling.OUT / 'live_28000'
OUT = sampling.OUT.parent / 'integrator'
COMPOSITE = SHADER.with_name('nebula_composite.hlsl')
FOUR = SHADER.with_name('nebula_volume_four.hlsl')
BUILD = OUT / 'build'
for module in (flight, walker, bench, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD

BINARIES = tuple(Path('bin') / name for name in job.BINARIES)
FILES = (SHADER, FOUR, *BINARIES)


def installed():
    return {str(f): digest(GAME / f) if (GAME / f).exists() else None for f in FILES}


def build():
    print('Free GiB', round(shutil.disk_usage(ROOT).free/1024**3, 1), flush=True)
    job.base.safe(BUILD, OUT)
    before = installed()
    sources = job.sources()
    job.run('build', [sys.executable, '-B', ROOT / 'tools/shader_startup/build.py', '--build-dir', BUILD])
    compiler, env = job.base.compiler_env()
    targets = (('freelancer.exe', 'freelancer'), ('RP9.dll', 'RP9'))
    pinned = {n: job.abi.pin_exports(n, p, compiler, env) for n, p in targets}
    deps, count = job.base.verify_imports()
    embedded = job.base.verify_resource(BUILD / BINARIES[0])
    assert before == installed() and sources == job.sources()
    job.save('prepared.json', dict(before=before, sources=sources, pinned=pinned,
        imports=count, dependencies=deps, embedded=embedded,
        files={str(f): digest((BUILD if f in BINARIES else ROOT) / f) for f in FILES}))
    print('PASS client and RP9, imports', count, 'embedded bytes', embedded)


def captures():
    cases = []
    for path in ('render_state.json', 'render_state_20220.json'):
        dump = {s['name']: s['raw'] for s in json.loads((LIVE/path).read_text())}
        frame = np.frombuffer(bytes.fromhex(dump['GRaymarchConstants'] + dump['GCompositeConstants']), '<f4').copy()
        assert frame[40] == 128 and frame[322] == 1
        frame[27] = 0
        cases.append(frame)
    profile = flight.settings(ROOT / CONFIG)
    cam = json.loads(flight.CAMERA.read_text())
    core = np.frombuffer(bytes.fromhex(cam['GRaymarchConstants'] + cam['GCompositeConstants']), '<f4')
    for view in (core, flight.outpost_view(core)):
        cases.append(flight.constants(view, profile, True))
    trace = np.load(flight.TRACE)['frames']
    for row in trace[918:982:8]:
        cases.append(flight.constants(row[7:], profile, False))
    for steps, blur in ((32, 1.), (64, .88), (128, 0.)):
        generic = cases[0].copy()
        generic[40] = steps
        generic[43] = 1
        generic[322] = 0
        generic[463] = blur
        cases.append(generic)
    for row in trace[::32]:
        frame = row[7:]
        in_core = np.dot(frame[432:435], frame[432:435]) < frame[435] * .64
        cases.append(flight.constants(frame, profile, in_core))
    frames = np.array(cases, dtype='<f4')
    for frame in frames:
        c = frame[:448].reshape(-1, 4)
        assert np.linalg.norm(c[7:10,:3] @ c[6,:3])**2 + .0001 < c[89,3]
        assert not c[35,1] and not c[103,3] and np.count_nonzero(c[29:35,1]) == 4
        assert tuple(c[36,:2]) == (680,384)
    return frames


def compare(name, badlands_frames=None):
    print('Free GiB', round(shutil.disk_usage(ROOT).free/1024**3, 1))
    hashes = {str(root / file): digest(root / file) for root in (GAME, ROOT)
              for file in (SHADER, COMPOSITE, CONFIG, SHADER.with_suffix('.hlsli'))}
    hashes[str(ROOT / FOUR)] = digest(ROOT / FOUR)
    field = CONFIG.with_name('badlands_lines.bin')
    if badlands_frames:
        for file in (field, SHADER.with_name('nebula_badlands.hlsl'), SHADER, COMPOSITE, SHADER.with_suffix('.hlsli')):
            assert digest(ROOT/file) == digest(GAME/file), file
            hashes[str(GAME/file)] = digest(GAME/file)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='probe_') as folder:
        probe = bench.PROBE = Path(folder)
        (probe/'cache').mkdir()
        env = bench.build_probe(compare=True, badlands=bool(badlands_frames))
        frames = badlands_frames(probe, GAME / field) if badlands_frames else captures()
        frames.tofile(probe/'frames.bin')
        # Old installs do not yet contain the extra manifest entry.
        old = probe/'original'
        old.mkdir()
        for src in (GAME / SHADER.parent).glob('*.hlsl*'):
            shutil.copyfile(src, old / src.name)
        (old / 'SMAA').mkdir()
        shutil.copyfile(GAME / SHADER.parent / 'SMAA/SMAA.hlsl', old / 'SMAA/SMAA.hlsl')
        shutil.copyfile(ROOT / FOUR, old / FOUR.name)
        job.run(name, [probe/'gpu.exe',probe/'frames.bin',str(old)+'/',
                       probe/'cache',str(ROOT / SHADER.parent)+'/', '3',
                       *([GAME / field] if badlands_frames else [])],env)
    diffs, times = [], []
    for row in (OUT/(name+'.log')).read_text().splitlines():
        if row.startswith('diff '):
            diffs.append(list(map(int,row.split()[1:])))
        if row.startswith('time '):
            times.append(list(map(float,row.split()[1:])))
    assert len(diffs) == len(frames)*3 and len(times)==10
    assert all(digest(Path(k)) == v for k,v in hashes.items())
    job.save(name+'.json', dict(inputs=hashes, differences=diffs, times=times,
             columns='camera, coverage %, mode (0 march 1 composite 2 pair), old p25/median, new p25/median ms'))
    print('Different FP16 channels, display channels, max delta', np.array(diffs)[:,2:].max(axis=0))


def objects():
    import check_object_volume as optics
    with tempfile.TemporaryDirectory(dir=OUT, prefix='objects_') as folder:
        optics.OUT, optics.PROBE, optics.BUILD = OUT / 'optics', Path(folder), BUILD
        optics.OUT.mkdir(exist_ok=True)
        optics.ALLOW_SHADER_CHANGES = (SHADER.name,)
        optics.VOLUME_CONFIG = ROOT / CONFIG
        optics.REPAIR_OBJECT_DEPTH = True
        optics.main(bench.cloud_text())


def verify():
    receipt = job.read('installation.json')
    assert installed() == receipt['installed']
    for path, sha in receipt['guards'].items():
        assert digest(Path(path)) == sha, path
    print('PASS installed client, RP9, symbols, shaders, protected inputs')


def install():
    plan = job.read('prepared.json')
    optics = job.read('optics/checks.json')
    gpu = job.read('timings.json')
    assert plan['sources'] == job.sources()
    assert optics['passed'] and optics['binary'] == plan['files'][str(BINARIES[0])]
    assert all(not changed and not peak for _, _, _, changed, peak in gpu['differences'])
    assert all(new < old for _, _, mode, _, old, _, new in gpu['times'] if mode == 2)
    assert walker.profile((GAME / CONFIG).read_bytes()) == walker.profile((ROOT / CONFIG).read_bytes())
    guards = {**optics['guards'], **gpu['inputs']}
    for name, sha in plan['dependencies'].items():
        guards[str(GAME / 'bin' / name)] = sha
    for path, sha in guards.items():
        assert digest(Path(path)) == sha, path
    guards.pop(str(GAME / SHADER))
    for f in (SHADER, FOUR):
        assert gpu['inputs'][str(ROOT / f)] == plan['files'][str(f)]
    job.base.idle()
    assert installed() == plan['before']
    old, new = {}, {}
    for f in FILES:
        dest = job.base.safe(GAME / f, GAME)
        old[dest] = dest.read_bytes() if dest.exists() else None
        root = BUILD if f in BINARIES else ROOT
        src = job.base.safe(root / f, root)
        assert digest(src) == plan['files'][str(f)]
        new[dest] = src.read_bytes()
    written = []
    job.base.idle()
    try:
        for path, data in new.items():
            if old[path] == data:
                continue
            if old[path] is None:
                with path.open('xb') as stream:
                    written.append(path)
                    stream.write(data)
            else:
                assert path.read_bytes() == old[path], path
                written.append(path)
                path.write_bytes(data)
        assert installed() == plan['files']
        job.save('installation.json', dict(installed=plan['files'], guards=guards,
            gpu=digest(OUT / 'timings.json'), game_launched=False, generated_ini_changed=False))
        verify()
    except BaseException:
        for path in reversed(written):
            if old[path] is None:
                path.unlink()
            elif path.read_bytes() != old[path]:
                path.write_bytes(old[path])
        raise
    print('Removed scratch build, MiB', round(job.base.cleanup()/1024**2, 1))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True)
    job.hidden.run_hidden(action, __file__)
    if action == 'compare':
        compare('timings')
    elif action == 'build':
        build()
    elif action == 'objects':
        objects()
    elif action == 'install':
        install()
    elif action == 'verify':
        verify()
    else:
        raise SystemExit('Expected build, compare, objects, install or verify')
