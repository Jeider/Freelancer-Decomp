"""Complete the checked asteroid fade installation with RP9 and two shaders."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/shader_startup'), str(ROOT / 'tools/graphics_settings')]
import install_animation as base
import audit_render as hidden

OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/lod/decor/band'
BUILD = OUT / 'build'
GAME = base.GAME.parent
PLAN = OUT / 'installation.json'
SHADERS = ('asteroid_simple.hlsl', 'far_rocks.hlsl')
TARGETS = {base.GAME / name: BUILD / 'bin' / name for name in ('RP9.dll', 'RP9.pdb')}
TARGETS.update({GAME / 'DATA_EXTRA/SHADERS' / name: ROOT / 'DATA_EXTRA/SHADERS' / name for name in SHADERS})
base.OUT, base.BUILD = OUT, BUILD


def match(records, root=Path()):
    for name, expected in records.items():
        assert base.digest(root / name) == expected, 'Changed file: ' + name


def verify_renderer_imports():
    # Check the actual installed dependencies. The staged Common import library
    # predates the neighbouring cargo build, which already installed the client.
    compiler, env = base.compiler_env()
    def dump(option, path):
        return subprocess.check_output([str(compiler / 'dumpbin.exe'), option, str(path)],
                                       env=env, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    def exports(path):
        return {name: int(ordinal) for ordinal, name in re.findall(
            r'^\s+(\d+)\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)', dump('/exports', path), re.M)}
    old, new = exports(base.GAME / 'RP9.dll'), exports(BUILD / 'bin/RP9.dll')
    assert all(new.get(name) == ordinal for name, ordinal in old.items()), 'RP9 export ABI changed'
    dependencies, available, count = {}, {}, 0
    dependency = None
    for line in dump('/imports', BUILD / 'bin/RP9.dll').splitlines():
        header = re.match(r'^    (\S+\.dll)\s*$', line, re.I)
        if header:
            dependency = header[1]
            continue
        symbol = re.match(r'^\s+[0-9A-F]+\s+(\?\S+|[A-Za-z_]\S*)\s*$', line)
        if not dependency or not symbol:
            continue
        path = base.GAME / dependency
        if path.exists():
            if dependency not in available:
                available[dependency] = exports(path)
                dependencies[dependency] = base.digest(path)
            assert symbol[1] in available[dependency], (dependency, symbol[1])
            count += 1
    return dependencies, count


def prepare():
    if PLAN.exists():
        assert not json.loads(PLAN.read_text())['installed'], 'Keep the completed installation record'
    built = json.loads((OUT / 'build.json').read_text())
    checked = json.loads((OUT / 'checks.json').read_text())
    native = json.loads((OUT / 'native_checks.json').read_text())
    assert checked['passed'] and checked['sources'] == built['sources']
    assert native['passed'] and native['build'] == base.digest(OUT / 'build.json')
    assert built['checks'] == base.digest(OUT / 'checks.json')
    assert native['log'] == base.digest(OUT / 'native_result.log')
    assert checked['log'] == base.digest(OUT / 'result.log')
    match(built['sources'], ROOT)
    match(built['binaries'], BUILD / 'bin')
    match(checked['assets'])
    # Do not replace the neighbouring build. Prove that it contains our client
    # and Common inputs before discarding their now-redundant staged binaries.
    cargo_path = ROOT / 'out/cargo_loading/installed.json'
    cargo = json.loads(cargo_path.read_text())
    assert cargo['installed']
    for name in ('freelancer.exe', 'Common.dll', 'Server.dll'):
        assert base.digest(base.GAME / name) == cargo['files'][name]['after'], name
    for name, expected in built['sources'].items():
        if name.startswith(('src/freelancer/', 'src/Common/', 'src/include/')):
            assert cargo['sources'][str(ROOT / name)] == expected, name
    dependencies, count = verify_renderer_imports()
    guards = [base.GAME / name for name in
              ('freelancer.exe', 'freelancer.pdb', 'Common.dll', 'Common.pdb',
               'Server.dll', 'Server.pdb', 'Content.dll', 'Shading.dll', 'nomad_legacy_engine.ini')]
    guards += [GAME / 'DATA_EXTRA/SHADERS' / name for name in
               ('surface_material.hlsl', 'nebula_volume.hlsl', 'nebula_composite.hlsl',
                'solar_corona.hlsl', 'solar_rays.hlsl')]
    assert base.digest(GAME / 'DATA_EXTRA/SHADERS/surface_material.hlsl') == built['sources']['DATA_EXTRA/SHADERS/surface_material.hlsl']
    plan = dict(installed=False, game_launched=False, cache_cleared=False,
                sources=built['sources'], dependencies=dependencies, verified_imports=count,
                client_installation=str(cargo_path), client_manifest=base.digest(cargo_path),
                reports={name: base.digest(OUT / name) for name in
                         ('build.json', 'checks.json', 'native_checks.json')},
                installer=base.digest(Path(__file__)),
                guards={str(path): base.digest(path) for path in guards},
                files={str(path): dict(source=str(source), before=base.digest(path), after=base.digest(source))
                       for path, source in TARGETS.items()})
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Ready: RP9 + symbols, two shaders; {count} installed imports checked; client already includes our sources')


def verify(plan):
    assert plan['installed']
    for name, record in plan['files'].items():
        assert base.digest(Path(name)) == record['after'], name
    match(plan['guards'])
    match(plan['dependencies'], base.GAME)


def cleanup_probe():
    probe = base.safe(OUT / 'probe', OUT)
    candidates = []
    for folder, children, names in os.walk(probe, followlinks=False):
        for child in children:
            base.safe(Path(folder) / child, probe)
        for name in names:
            path = base.safe(Path(folder) / name, probe)
            if path.suffix.lower() in ('.exe', '.dll', '.obj', '.pdb', '.lib', '.exp', '.ilk', '.bin', '.texture'):
                candidates.append((path, path.stat()))
    total = 0
    for path, before in candidates:
        current = path.stat()
        assert (before.st_size, before.st_mtime_ns) == (current.st_size, current.st_mtime_ns), path
        path.unlink()
        total += before.st_size
    return total


def apply():
    base.idle()
    plan = json.loads(PLAN.read_text())
    assert not plan['installed']
    assert plan['installer'] == base.digest(Path(__file__))
    assert plan['client_manifest'] == base.digest(Path(plan['client_installation']))
    match(plan['reports'], OUT)
    match(plan['sources'], ROOT)
    match(plan['guards'])
    match(plan['dependencies'], base.GAME)
    assert set(plan['files']) == {str(path) for path in TARGETS}
    before, after, written = {}, {}, []
    for name, record in plan['files'].items():
        path = base.safe(Path(name), GAME)
        source = base.safe(Path(record['source']), ROOT)
        assert source == TARGETS[Path(name)].resolve()
        before[path], after[path] = path.read_bytes(), source.read_bytes()
        assert hashlib.sha256(before[path]).hexdigest() == record['before'], path
        assert hashlib.sha256(after[path]).hexdigest() == record['after'], source
    base.idle()
    try:
        for path, data in after.items():
            written.append(path)
            path.write_bytes(data)
        plan['installed'] = True
        verify(plan)
    except BaseException:
        for path in reversed(written):
            path.write_bytes(before[path])
        raise
    before.clear()
    after.clear()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    plan['cleaned_bytes'] = base.cleanup() + cleanup_probe()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Installed and hash-verified; cleaned {plan["cleaned_bytes"] / 1024**2:.1f} MiB; game not launched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'apply', 'verify'))
    action = parser.parse_args().action
    hidden.OUT = OUT
    hidden.run_hidden(action, __file__)
    if action == 'verify':
        verify(json.loads(PLAN.read_text()))
        print('PASS installed RP9/symbols/shaders and preserved client/dependencies')
    else:
        globals()[action]()
