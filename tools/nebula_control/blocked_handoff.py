"""Check, build and install the matching blocked-placement client and Server."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/handoff/blocked'
sys.path.insert(0, str(ROOT / 'tools/graphics_settings'))
import audit_render
import build_asteroid_tooltip as client_build

base = client_build.base
BUILD = OUT / 'build'
PLAN = OUT / 'installation.json'
FILES = ('freelancer.exe', 'freelancer.pdb', 'Server.dll', 'Server.pdb')
base.OUT, base.BUILD = OUT, BUILD


def match(records, root=Path()):
    for name, expected in records.items():
        assert base.digest(root / name) == expected, 'Changed file: ' + name


def source_tree():
    extensions = ('.cpp', '.c', '.h', '.inl', '.rc', '.props', '.vcxproj', '.def', '.asm')
    return {str(p.relative_to(ROOT)): base.digest(p) for p in sorted((ROOT / 'src').rglob('*'))
            if p.is_file() and p.suffix.lower() in extensions and not p.is_relative_to(ROOT / 'src/obj')}


def check():
    import check_asteroid_handoff as server
    import check_asteroid_performance as client
    server.OUT = OUT / 'server'
    client.OUT = OUT / 'client'
    server.main()
    client.main()
    sources = ('src/include/procedural_asteroids.h',
               'src/Server/server_procedural_asteroids.inl',
               'src/freelancer/Client/procedural_asteroid_client.cpp',
               'tools/nebula_control/check_asteroid_handoff.cpp',
               'tools/nebula_control/check_asteroid_performance.cpp')
    report = {'passed': True, 'sources': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sources},
              'installed': False}
    (OUT / 'checks.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


def pin_server_exports():
    compiler, env = base.compiler_env()

    def exports(path):
        listing = subprocess.check_output([str(compiler / 'dumpbin.exe'), '/exports', str(path)], env=env, text=True)
        return {name: int(ordinal) for ordinal, name in re.findall(
            r'^\s+(\d+)\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)', listing, re.M)}

    original = exports(base.GAME / 'Server.dll')
    target = BUILD / 'bin/Server.dll'
    current = exports(target)
    assert original.keys() <= current.keys(), 'Missing Server exports'
    pinned = dict(original)
    for name in sorted(current.keys() - original.keys()):
        pinned[name] = max(pinned.values()) + 1
    definition = BUILD / 'Server_exports.def'
    definition.write_text('EXPORTS\n' + ''.join(f'    {name} @{ordinal}\n' for name, ordinal in pinned.items()))
    lines = (BUILD / 'obj/Server/Server.tlog/link.command.1.tlog').read_text(encoding='utf-16').splitlines()
    assert sum(line.startswith('^') for line in lines) == 1
    command = '\n'.join(lines[1:])
    assert '/DEF:' not in command.upper()
    response = BUILD / 'Server_exports.rsp'
    response.write_text(command + f'\n/DEF:"{definition}"\n', encoding='utf-8')
    with (BUILD / 'Server_exports.log').open('wb') as log:
        subprocess.run([str(compiler / 'link.exe'), '@' + str(response)], cwd=ROOT / 'src/Server',
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert exports(target) == pinned, 'Server exports differ from installed ordinals'
    print(f'PASS {len(original)} Server export ordinals preserved', flush=True)


def build():
    free = shutil.disk_usage(ROOT).free
    print('Free GiB:', round(free / 1024**3, 2), flush=True)
    assert free > 4 * 1024**3
    checked = json.loads((OUT / 'checks.json').read_text())
    assert checked['passed']
    match(checked['sources'], ROOT)
    # The current client already contains the previously requested solar
    # registration work. Validate that code before it enters this rebuild.
    import shadow_solar_events as shadows
    shadows.check()
    sources = source_tree()
    installed = {name: base.digest(base.GAME / name) for name in FILES}
    subprocess.run([sys.executable, '-B', str(ROOT / 'tools/shader_startup/build.py'),
                    '--client-only', '--server', '--build-dir', str(BUILD)], check=True)
    client_build.OUT, client_build.BUILD = OUT, BUILD
    previous = sys.argv
    sys.argv = [client_build.__file__, '--relink-only']
    try:
        client_build.main()
    finally:
        sys.argv = previous
    pin_server_exports()
    assert sources == source_tree(), 'Shared source tree changed during compilation'
    match(installed, base.GAME)
    dependencies, count = base.verify_imports(('Server.dll', 'freelancer.exe'))
    resource = base.verify_resource(BUILD / 'bin/freelancer.exe')
    report = {'sources': sources, 'checks': base.digest(OUT / 'checks.json'),
              'shadow_checks': base.digest(shadows.OUT / 'checks.json'),
              'installed_before': installed,
              'binaries': {name: base.digest(BUILD / 'bin' / name) for name in FILES},
              'dependencies': dependencies, 'verified_imports': count,
              'embedded_animation_bytes': resource, 'game_launched': False}
    (OUT / 'build.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('PASS matching client/Server built; exports, imports, animation and source consistency verified', flush=True)


def prepare():
    if PLAN.exists():
        assert not json.loads(PLAN.read_text())['installed'], 'Preserve the completed installation receipt'
    built = json.loads((OUT / 'build.json').read_text())
    assert built['checks'] == base.digest(OUT / 'checks.json')
    match(built['sources'], ROOT)
    match(built['binaries'], BUILD / 'bin')
    match(built['dependencies'], base.GAME)
    match(built['installed_before'], base.GAME)
    guards = [p for p in base.GAME.iterdir() if p.is_file()
              and p.name.lower() not in {n.lower() for n in FILES}
              and p.suffix.lower() in ('.dll', '.exe', '.pdb', '.ini', '.conf')]
    guards += list((base.GAME.parent / 'DATA_EXTRA/SHADERS').glob('*.hlsl'))
    plan = {'installed': False, 'game_launched': False, 'cache_cleared': False,
            'sources': built['sources'], 'dependencies': built['dependencies'],
            'reports': {name: base.digest(OUT / name) for name in ('build.json', 'checks.json')},
            'installer': base.digest(Path(__file__)),
            'guards': {str(path): base.digest(path) for path in guards},
            'files': {name: {'before': built['installed_before'][name], 'after': built['binaries'][name]}
                      for name in FILES}}
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('Ready: freelancer.exe, Server.dll and their current PDBs; renderer/configuration/DATA untouched')


def verify(plan):
    assert plan['installed']
    match({name: row['after'] for name, row in plan['files'].items()}, base.GAME)
    match(plan['guards'])
    match(plan['dependencies'], base.GAME)


def apply():
    base.idle()
    plan = json.loads(PLAN.read_text())
    assert not plan['installed'] and plan['installer'] == base.digest(Path(__file__))
    assert set(plan['files']) == set(FILES)
    match(plan['reports'], OUT)
    match(plan['sources'], ROOT)
    match(plan['guards'])
    match(plan['dependencies'], base.GAME)
    before, after, written = {}, {}, []
    for name in FILES:
        target = base.safe(base.GAME / name, base.GAME)
        source = base.safe(BUILD / 'bin' / name, BUILD)
        before[name], after[name] = target.read_bytes(), source.read_bytes()
        assert hashlib.sha256(before[name]).hexdigest() == plan['files'][name]['before'], name
        assert hashlib.sha256(after[name]).hexdigest() == plan['files'][name]['after'], name
    base.idle()
    try:
        for name in FILES:
            written.append(name)
            (base.GAME / name).write_bytes(after[name])
        plan['installed'] = True
        verify(plan)
        base.verify_resource(base.GAME / 'freelancer.exe')
    except BaseException:
        for name in reversed(written):
            (base.GAME / name).write_bytes(before[name])
        raise
    before.clear()
    after.clear()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    removed = base.cleanup()
    # This same client includes the solar-registration work whose earlier
    # build was interrupted. Its old staging binaries are now redundant too.
    shadow_out = ROOT / 'out/graphics_settings/space_depth/shadows/events'
    shadow_checked = json.loads((shadow_out / 'checks.json').read_text())
    for name, digest in shadow_checked['sources'].items():
        if name.startswith('src/'):
            assert plan['sources'][str(Path(name))] == digest
    base.OUT, base.BUILD = shadow_out, shadow_out / 'build'
    try:
        removed += base.cleanup()
    finally:
        base.OUT, base.BUILD = OUT, BUILD
    for directory in (OUT / 'server/probe', OUT / 'client/client_probe'):
        for folder, dirs, names in os.walk(base.safe(directory, OUT), followlinks=False):
            for name in dirs:
                base.safe(Path(folder) / name, directory)
            for name in names:
                path = base.safe(Path(folder) / name, directory)
                if path.suffix.lower() in ('.exe', '.obj', '.pdb', '.ilk'):
                    state = path.stat()
                    assert path.stat().st_mtime_ns == state.st_mtime_ns
                    path.unlink()
                    removed += state.st_size
    plan['cleaned_bytes'] = removed
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Installed and hash-verified client/Server + symbols; cleaned {removed / 1024**2:.1f} MiB; game not launched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'build', 'prepare', 'apply', 'verify'))
    args = parser.parse_args()
    audit_render.OUT = OUT
    audit_render.run_hidden(args.action, __file__)
    if args.action == 'verify':
        verify(json.loads(PLAN.read_text()))
        print('PASS installed files and preserved dependencies')
    else:
        globals()[args.action]()
