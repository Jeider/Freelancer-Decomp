"""One-off installation of the reviewed transport stand. Never runs generators or the game."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/cargo_loading'
PACKAGE = OUT / 'transports'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base
base.OUT, base.BUILD = OUT, OUT / 'build'
sys.path.insert(0, str(GAME / 'Assets/Pythonlancer'))
from tools.data_folder import DataFolder


def digest(data):
    return hashlib.sha256(data).hexdigest()


def section_key(data, section, key, value):
    """Only the explicitly installed launcher/stand setting, never generated shiparch."""
    newline = b'\r\n' if b'\r\n' in data else b'\n'
    pattern = rb'(?im)^\[' + section + rb'\][^\r\n]*\r?\n(?:(?!\[).*(?:\r?\n|$))*'
    found = re.search(pattern, data)
    assert found, 'Missing configuration section: ' + section.decode()
    block = found.group()
    line = key + b' = ' + value
    if section == b'Data':
        if re.search(rb'(?im)^\s*' + key + rb'\s*=\s*' + re.escape(value) + rb'\s*$', block):
            return data
        block = block.rstrip(b'\r\n') + newline + line + newline
    elif re.search(rb'(?im)^\s*' + key + rb'\s*=', block):
        block = re.sub(rb'(?im)^\s*' + key + rb'\s*=[^\r\n]*', lambda _: line, block)
    else:
        block = block.rstrip(b'\r\n') + newline + line + newline
    return data[:found.start()] + block + data[found.end():]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    manifest = json.loads((OUT / 'prepared.json').read_text())
    assert base.digest(OUT / 'checks.json') == manifest['checks']
    assert base.digest(OUT / 'prebuild.json') == manifest['prebuild']
    # Pythonlancer has since regenerated ku_tgk. Use the freshly rerun native
    # report against that DATA, while requiring the same reviewed Common build.
    native = json.loads((OUT / 'native_checked.json').read_text())
    assert native['status'] == 'passed'
    common = str(OUT / 'build/bin/Common.dll')
    assert native['inputs'][common] == manifest['files']['Common.dll']['after']
    for path, expected in {**manifest['sources'], **native['inputs']}.items():
        assert base.digest(Path(path)) == expected, 'Changed checked input: ' + path
    for name, expected in manifest['dependencies'].items():
        assert base.digest(GAME / 'bin' / name) == expected, 'Changed runtime dependency: ' + name

    # The user already generated these files. Validate them without rewriting.
    for relative in ('SHIPS/shiparch.ini', 'SHIPS/loadout_msn.ini'):
        text = (GAME / 'DATA' / relative).read_text(encoding='utf-8')
        for name in ('ge_transport_player', 'ge_large_transport_player'):
            assert len(re.findall(r'(?m)^nickname\s*=\s*' + name + r'\s*$', text)) == 1
    untouched = {str(p): base.digest(p) for p in (
        GAME / 'DATA/SHIPS/shiparch.ini', GAME / 'DATA/SHIPS/loadout_msn.ini',
        GAME / 'DATA/EQUIPMENT/misc_equip.ini')}
    old, new = {}, {}
    def add(target, data, expected=None):
        target = base.safe(target, GAME)
        previous = target.read_bytes() if target.exists() else None
        if expected is not None:
            assert previous is not None and digest(previous) == expected, 'Changed target: ' + str(target)
        old[target], new[target] = previous, data

    for name, hashes in manifest['files'].items():
        data = (OUT / 'build/bin' / name).read_bytes()
        assert digest(data) == hashes['after']
        add(GAME / 'bin' / name, data, hashes['before'])
    for record in json.loads((PACKAGE / 'models.json').read_text()):
        model = Path(record['cmp'])
        for source, expected in ((model, record['sha256']), (model.with_suffix('.sur'), record['sur_sha256'])):
            data = source.read_bytes(); assert digest(data) == expected
            add(GAME / 'DATA' / source.relative_to(PACKAGE / 'DATA'), data)
    relative = 'SOLAR/cargo_transports.ini'
    add(GAME / 'DATA' / relative, (PACKAGE / 'DATA' / relative).read_bytes())
    for row in json.loads((PACKAGE / 'resources/manifest.json').read_text()):
        if not row['relative'].endswith('.dll'): continue
        data = (PACKAGE / 'resources/install' / row['relative']).read_bytes()
        assert digest(data) == row['prepared']
        add(GAME / row['relative'], data, row['original'])
    for name in ('freelancer.ini', 'freelan_en.ini'):
        target = GAME / 'bin' / name
        add(target, section_key(target.read_bytes(), b'Data', b'solar', b'SOLAR\\cargo_transports.ini'))
    target = GAME / 'bin/nomad_legacy_engine.ini'
    data = section_key(target.read_bytes(), b'CargoLoadingTest', b'enabled', b'1')
    add(target, section_key(data, b'CargoLoadingTest', b'vehicle', b'ge_transport_player'))
    report = dict(installed=False, files={str(p): dict(before=digest(old[p]) if old[p] is not None else None,
        after=digest(data)) for p, data in new.items()}, unchanged=untouched,
        native_validation=native, build_manifest=base.digest(OUT / 'prepared.json'),
        vehicle='ge_transport_player', pythonlancer_run=False, game_launched=False)
    (PACKAGE / 'installation_plan.json').write_text(json.dumps(report, indent=2)+'\n')
    print('Verified installation plan:', len(new), 'files; generated shiparch/loadout and misc_equip unchanged')
    if not args.apply: return
    base.idle()
    for target, previous in old.items():
        assert (target.read_bytes() if target.exists() else None) == previous, str(target)
    folder = DataFolder(root=GAME)
    def write(target, data):
        if target.is_relative_to(GAME / 'DATA'):
            relative = target.relative_to(GAME / 'DATA')
            if data is None: folder.remove_data_file(relative)
            else: folder.sync_data_file(relative, data)
        elif data is None: target.unlink(missing_ok=True)
        else: target.write_bytes(data)
    written = []
    try:
        for target, data in new.items():
            written.append(target); write(target, data)
        for target, data in new.items(): assert target.read_bytes() == data, str(target)
        for path, expected in untouched.items(): assert base.digest(Path(path)) == expected
        base.verify_resource(GAME / 'bin/freelancer.exe')
    except BaseException:
        for target in reversed(written): write(target, old[target])
        raise
    old.clear()
    report['installed'] = True
    (PACKAGE / 'installation.json').write_text(json.dumps(report, indent=2)+'\n')
    cleaned = base.cleanup()
    # Delete only verified package binaries and this task's native-test copies.
    candidates = list((PACKAGE / 'DATA/SHIPS/UTILITY/CARGO_TRANSPORTS').glob('*'))
    candidates += list((PACKAGE / 'resources/install').rglob('*.dll'))
    candidates += list((OUT / 'native/transport_data').rglob('*'))
    candidates += [OUT / 'native/test_native.obj', OUT / 'native/test_native.pdb']
    candidates += list((OUT / 'miner_cargo/reputation').glob('*.obj'))
    candidates += list((OUT / 'miner_cargo/reputation').glob('*.exe'))
    for path in candidates:
        path = base.safe(path, OUT)
        if not path.is_file() or path.suffix.lower() not in ('.cmp','.sur','.3db','.dll','.obj','.pdb','.exe'): continue
        stat = path.stat(); cleaned += stat.st_size
        assert path.stat().st_mtime_ns == stat.st_mtime_ns
        path.unlink()
    report['cleaned_bytes'] = cleaned
    (PACKAGE / 'installation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('Installed and verified. Removed task build copies:', cleaned, 'bytes')


if __name__ == '__main__':
    main()
