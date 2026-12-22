"""Install the checked trader DLL pair and its localized resources. No DATA writes."""
import json
import os
from pathlib import Path
import subprocess
import sys

import resources
from install_animation import digest, idle, safe

OUT = Path(__file__).resolve().parents[3] / 'out/cargo_loading/route'
BUILD = OUT / 'build'
GAME = Path('D:/Games/FL_MOD/bin')
FILES = ('Server.dll', 'Server.pdb', 'Content.dll', 'Content.pdb')


def main():
    idle()
    manifest = json.loads((OUT / 'trader_prepared.json').read_text())
    assert set(manifest['files']) == set(FILES)
    checks = json.loads((OUT / 'trader_prebuild.json').read_text())
    assert checks['status'] == 'passed'
    assert {'courier_bar', 'cargo_route', 'cargo_loading'} <= {
        row['name'] for row in checks['features'] if row['status'] == 'passed' and row['inputs']}
    for path, expected in manifest['sources'].items():
        assert digest(Path(path)) == expected, 'Changed input: ' + path
    for name, expected in manifest['dependencies'].items():
        assert digest(GAME / name) == expected, 'Changed dependency: ' + name

    previous, staged = {}, {}
    for name in FILES:
        destination = safe(GAME / name, GAME)
        source = safe(BUILD / 'bin' / name, BUILD)
        assert digest(destination) == manifest['files'][name]['before'], name
        assert digest(source) == manifest['files'][name]['after'], name
        previous[name] = destination.read_bytes()
        staged[name] = source.read_bytes()

    idle()
    written = []
    try:
        for name in FILES:
            assert (GAME / name).read_bytes() == previous[name], 'Target changed: ' + name
            written.append(name)
            (GAME / name).write_bytes(staged[name])
        for name in FILES:
            assert digest(GAME / name) == manifest['files'][name]['after'], name
        # A failed request must still be able to roll back both DLLs and symbols.
        subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check_runtime.py')),
                        '--data', str(GAME.parent / 'DATA')], check=True)
        resources.apply()
    except BaseException:
        for name in reversed(written):
            (GAME / name).write_bytes(previous[name])
        raise
    previous.clear()
    staged.clear()
    manifest.update(installed=True, scope='Cargo traders', game_launched=False, data_written=False)
    (OUT / 'trader_installed.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Verified Server.dll, Content.dll and both PDBs. Game not launched.')

    intermediates = {'.obj', '.lib', '.tlog', '.pdb', '.exp', '.ipdb', '.dll', '.recipe',
                     '.iobj', '.lastbuildstate', '.rsp'}
    pending = []
    for folder, children, files in os.walk(safe(BUILD, OUT), followlinks=False):
        for child in children:
            safe(Path(folder) / child, BUILD)
        for name in files:
            path = safe(Path(folder) / name, BUILD)
            if path.suffix.lower() in intermediates:
                pending.append((path, path.stat()))
    for path, before in pending:
        now = safe(path, BUILD).stat()
        assert (now.st_size, now.st_mtime_ns) == (before.st_size, before.st_mtime_ns), path
        path.unlink()
    print('Removed verified staging files and compiler intermediates:', len(pending))


if __name__ == '__main__':
    main()
