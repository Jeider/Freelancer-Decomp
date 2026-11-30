"""Build and prepare the hardware HUD client. Installation is a separate command."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/hardware_skills'
BUILD = OUT / 'build'
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base
base.OUT, base.BUILD = OUT, BUILD
FILES = ('freelancer.exe', 'freelancer.pdb')
SOURCES = ('src/freelancer/Client/hud_skills.cpp', 'src/freelancer/Client/hud_skills.h',
           'src/freelancer/Client/hud_health.cpp', 'src/freelancer/Client/hud_health.h',
           'src/freelancer/Client/hud_targeting.cpp', 'src/freelancer/Client/hud_targeting.h',
           'src/freelancer/Client/hud_target_panel.cpp', 'src/freelancer/Client/hud_element_list.cpp',
           'src/freelancer/Client/hud_widescreen.cpp', 'src/freelancer/Client/hud_tilt.cpp',
           'src/freelancer/Client/hud_status_core.cpp', 'src/freelancer/freelancer.vcxproj',
           'src/freelancer/Client/nn_tooltip.cpp', 'src/freelancer/Client/tooltip_hover.h',
           'src/freelancer/Client/wire_controls.cpp', 'src/freelancer/Client/wire_controls.h',
           'src/freelancer/Client/player_magnet.cpp', 'src/freelancer/Client/player_magnet.h',
           'src/freelancer/Client/player_magnet_controls.cpp', 'src/freelancer/Client/player_magnet_controls.h',
           'src/freelancer/Client/player_cargo_loading.cpp', 'src/freelancer/Client/player_cargo_loading.h',
           'src/Common/common_csolar.cpp',
           'src/Common/Common.vcxproj')


def pin_exports():
    compiler, env = base.compiler_env()
    def exports(path):
        listing = subprocess.check_output([str(compiler/'dumpbin.exe'), '/exports', str(path)], env=env, text=True)
        return {name: (int(ordinal), int(rva, 16)) for ordinal, rva, name in re.findall(
            r'^\s+(\d+)\s+[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)', listing, re.M)}
    target = BUILD / 'bin/freelancer.exe'
    old, current = exports(base.GAME/'freelancer.exe'), exports(target)
    assert old.keys() <= current.keys(), 'Client lost installed exports'
    pinned = {name: ordinal for name, (ordinal, _) in old.items()}
    for name in sorted(current.keys() - old.keys()):
        pinned[name] = max(pinned.values()) + 1
    data = target.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, optional = struct.unpack_from('<H', data, pe+6)[0], struct.unpack_from('<H', data, pe+20)[0]
    sections = []
    for i in range(count):
        off = pe+24+optional+40*i
        size, rva, raw = struct.unpack_from('<III', data, off+8)
        flags = struct.unpack_from('<I', data, off+36)[0]
        sections.append((rva, rva+max(size, raw), bool(flags & 0x20000000)))
    lines = ['EXPORTS']
    for name, ordinal in pinned.items():
        executable = next(code for lo, hi, code in sections if lo <= current[name][1] < hi)
        lines.append(f'    {name} @{ordinal}' + ('' if executable else ' DATA'))
    definition = BUILD / 'client_exports.def'
    definition.write_text('\n'.join(lines)+'\n')
    commands = (BUILD/'obj/freelancer/freelancer.tlog/link.command.1.tlog').read_text(encoding='utf-16').splitlines()
    assert sum(line.startswith('^') for line in commands) == 1
    command = '\n'.join(commands[1:])
    assert '/DEF:' not in command.upper()
    response = BUILD / 'client_exports.rsp'
    response.write_text(command+f'\n/DEF:"{definition}"\n')
    with (OUT/'exports_link.log').open('wb') as log:
        subprocess.run([str(compiler/'link.exe'), '@'+str(response)], cwd=ROOT/'src/freelancer',
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert {name: ordinal for name, (ordinal, _) in exports(target).items()} == pinned
    return len(old)


def main(existing=False, common=False):
    OUT.mkdir(parents=True, exist_ok=True)
    files = FILES + (('Common.dll', 'Common.pdb') if common else ())
    sources = {name: base.digest(ROOT/name) for name in SOURCES}
    before = {name: base.digest(base.GAME/name) for name in files}
    if not existing:
        for command in ([sys.executable, '-B', 'tools/check_features.py', '--report', str(OUT/'prebuild.json')],
                        [sys.executable, '-B', 'tools/health_equipment/check_health.py'],
                        [sys.executable, '-B', 'tools/shader_startup/build.py', '--client-only', '--build-dir', str(BUILD),
                         *(['--common'] if common else [])]):
            subprocess.run(command, cwd=ROOT, check=True)
    else:
        log = BUILD/'obj/freelancer/shader_startup_build.log'
        started = log.stat().st_birthtime
        assert all((ROOT/name).stat().st_mtime <= started for name in SOURCES), 'Source changed since compilation began'
    for name in ('checks.json', 'prebuild.json'):
        assert json.loads((OUT/name).read_text())['status'] == 'passed', name
    checked = json.loads((OUT/'checks.json').read_text())['inputs']
    for topic in ('tractor_magnet', 'cargo_loading'):
        report = json.loads((ROOT/'out'/topic/'checks.json').read_text())
        assert report['status'] == 'passed', topic
        checked.update(report['inputs'])
    assert all(base.digest(Path(path)) == value for path, value in checked.items()), 'Regression inputs changed'
    sources.update({str(Path(path).relative_to(ROOT)): value for path, value in checked.items()})
    assert 'PASS: Health groups' in (OUT/'health_regression.log').read_text(errors='replace')
    if common:
        spec = importlib.util.spec_from_file_location('magnet_abi', ROOT/'tools/tractor_magnet/build.py')
        abi = importlib.util.module_from_spec(spec); spec.loader.exec_module(abi)
        abi.OUT, abi.BUILD = OUT, BUILD
        base.OUT, base.BUILD = OUT, BUILD
        compiler, env = base.compiler_env()
        abi.pin_exports('Common.dll', 'Common', compiler, env)
        subprocess.run([sys.executable, '-B', 'tools/cargo_loading/check_native.py', '--build-dir', str(BUILD)],
                       cwd=ROOT, check=True)
    preserved = pin_exports()
    dependencies, count = base.verify_imports(('Common.dll', 'freelancer.exe') if common else ('freelancer.exe',))
    size = base.verify_resource(BUILD/'bin/freelancer.exe')
    assert all(base.digest(ROOT/name) == value for name, value in sources.items())
    assert before == {name: base.digest(base.GAME/name) for name in files}, 'Installed client changed during preparation'
    manifest = dict(sources=sources, files={name: dict(before=before[name], after=base.digest(BUILD/'bin'/name)) for name in files},
                    dependencies=dependencies, verified_imports=count, preserved_exports=preserved, embedded_bytes=size,
                    prebuild=base.digest(OUT/'prebuild.json'), checks=base.digest(OUT/'checks.json'))
    if common:
        manifest['native_validation'] = json.loads((ROOT/'out/cargo_loading/native_checked.json').read_text())
    (OUT/'prepared.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(f'Prepared client: {preserved} preserved exports, {count} imports verified; installation not performed')


def add_renderer():
    """Add the current RP9 to this prepared client without rebuilding the client."""
    manifest = json.loads((OUT/'prepared.json').read_text())
    for name, expected in manifest['sources'].items():
        assert base.digest(ROOT/name) == expected, 'Client source changed: ' + name
    for name, hashes in manifest['files'].items():
        assert base.digest(BUILD/'bin'/name) == hashes['after'], 'Prepared file changed: ' + name
        assert base.digest(base.GAME/name) == hashes['before'], 'Installed file changed: ' + name
    for name, expected in manifest['dependencies'].items():
        assert base.digest(base.GAME/name) == expected, 'Dependency changed: ' + name
    inputs = list((ROOT/'src/RP9').glob('*')) + list((ROOT/'src/include').rglob('*.h'))
    inputs += list((ROOT/'src').glob('*.props')) + list(ROOT.glob('*.props'))
    sources = {str(p.relative_to(ROOT)): base.digest(p) for p in inputs
               if p.is_file() and p.suffix in ('.cpp', '.h', '.inl', '.props', '.vcxproj')}
    files = ('RP9.dll', 'RP9.pdb')
    before = {name: base.digest(base.GAME/name) for name in files}
    subprocess.run([sys.executable, '-B', 'tools/shader_startup/build.py', '--renderer-only',
                    '--build-dir', str(BUILD)], cwd=ROOT, check=True)
    assert all(base.digest(ROOT/name) == value for name, value in sources.items()), 'Renderer sources changed'
    assert before == {name: base.digest(base.GAME/name) for name in files}, 'Installed renderer changed'
    modules = ['freelancer.exe', 'RP9.dll']
    if 'Common.dll' in manifest['files']:
        modules.append('Common.dll')
    dependencies, count = base.verify_imports(modules)
    manifest['sources'].update(sources)
    manifest['files'].update({name: dict(before=before[name], after=base.digest(BUILD/'bin'/name)) for name in files})
    manifest.update(dependencies=dependencies, verified_imports=count)
    (OUT/'prepared.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(f'Prepared client + RP9: {count} imports verified; installation not performed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-existing', action='store_true', help='Finish this topic build after successful compilation/checks')
    parser.add_argument('--common', action='store_true', help='Also build and validate magnet/asteroid physics in Common')
    parser.add_argument('--add-renderer', action='store_true', help='Build and add RP9 to the already prepared client')
    args=parser.parse_args()
    if args.add_renderer:
        add_renderer()
    else:
        main(args.prepare_existing, args.common)
