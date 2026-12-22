"""Verify the actual Server.dll against installed cargo offers, without starting the game."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from check_service import ROOT, OUT, compiler_env

sys.path.insert(0, str(ROOT / 'tools/train_courier'))
from check_bar import bindings


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(data, server, report):
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({'passed': False, 'server': str(server)}))
    owners, inputs, errors = bindings(data)
    if errors:
        raise RuntimeError('\n'.join(errors))
    game = data.parent / 'bin'
    inputs.update([server, game / 'Common.dll', game / 'DALib.dll', game / 'dacom.dll', game / 'ReadFile.dll',
                   data / 'MISSIONS/CargoRoute/contracts.ini',
                   data / 'MISSIONS/CargoRoute/route.ini', data / 'EQUIPMENT/comm_equip.ini',
                   data / 'EQUIPMENT/GENERATED/comm_equip.ini'])
    before = {str(path): digest(path) for path in sorted(inputs)}
    compiler, env = compiler_env()
    env['PATH'] = str(game) + os.pathsep + env['PATH']
    source = Path(__file__).with_name('test_runtime.cpp').resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='runtime_') as folder:
        config = Path(folder) / 'filesystem.cfg'
        config.write_text(f'[DACOM]\nIgnoreDACOMEnv = true\nDllPath = {game}\\\n\n[Libraries]\nReadFile.dll\n')
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/O2', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), str(source), '/Fe:check.exe',
                   '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'DALib.lib', 'dacom.lib']
        subprocess.run(command, cwd=folder, env=env, check=True)
        result = subprocess.run([str(Path(folder) / 'check.exe'), str(server), str(data)],
                                cwd=folder, env=env, stdout=subprocess.PIPE, text=True, check=True)
    if any(digest(Path(path)) != sha for path, sha in before.items()):
        raise RuntimeError('Runtime inputs changed during the test')

    boards = {}
    for line in result.stdout.splitlines():
        base, base_id, status = line.split()
        boards[base] = {'id': int(base_id), 'status': status}
    traders = sorted(base for base, _ in owners)
    missing = sorted(set(traders) - boards.keys())
    rejected = [base for base in boards if boards[base]['status'] != 'ready']
    unavailable = sorted(set(missing) | set(traders).intersection(rejected))
    passed = bool(boards and traders) and not missing and not rejected
    report.write_text(json.dumps({'passed': passed, 'server': str(server), 'inputs': before,
                                  'traders': traders, 'boards': boards, 'missing': missing}, indent=2))
    print(f'{server}: {len(boards) - len(rejected)}/{len(boards)} boards ready, '
          f'{len(traders) - len(unavailable)}/{len(traders)} traders ready')
    if not passed:
        raise RuntimeError(f'Unavailable traders: {unavailable}, rejected boards: {len(rejected)}. See {report}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path('D:/Games/FL_MOD/DATA'))
    parser.add_argument('--server', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    server = args.server or args.data.parent / 'bin/Server.dll'
    report = args.report or OUT / ('runtime_candidate.json' if args.server else 'runtime_installed.json')
    check(args.data.resolve(), server.resolve(), report)
