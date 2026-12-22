"""Run preview button methods with the installed EngBase and read-only ship models."""
from pathlib import Path
import argparse
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
CLIENT = ROOT / 'src/freelancer/Client'
OUT = ROOT / 'out/ship_parking/shipdealer/wing_preview'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalogue', action='store_true', help='Check every available ship CMP in shiparch.ini')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for window in ('nn_ship_trader.cpp', 'nn_ship_park.cpp'):
        assert (CLIENT / window).read_text('utf-8').count('ShipView->CreateWingButtons();') == 1
    source = (CLIENT / 'ship_view_control.cpp').read_text('utf-8')
    begin = source.index('void ShipViewControl::CreateWingButtons()')
    load = source.index('bool ShipViewControl::LoadShip(', begin)
    methods = source[begin:load]
    assert 'LoadWingPoses(Ship->DaArchetype.Value);' in source[load:]
    start = source.index('intptr_t ShipViewControl::SetProperty(')
    methods += source[start:source.index('\n}', start) + 2]
    models = {}
    ini = (GAME / 'DATA/SHIPS/shiparch.ini').read_text('latin1')
    for section in re.split(r'(?m)^\[', ini):
        if not section.lower().startswith('ship]'):
            continue
        fields = dict(re.findall(r'(?m)^(nickname|da_archetype)\s*=\s*([^;\r\n]+)', section.lower()))
        if 'da_archetype' in fields:
            models[fields['nickname'].strip()] = GAME / 'DATA' / fields['da_archetype'].strip()

    compiler, env = compiler_env()
    env['PATH'] = str(GAME / 'bin') + ';' + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        tmp = Path(work)
        (tmp / 'wing_methods.inc').write_text(methods, encoding='utf-8')
        config = tmp / 'engine.cfg'
        config.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(GAME / 'bin') + '\\\n'
                          '[Libraries]\nReadFile.dll\nx86math.dll\n' + str(GAME / 'bin/EngBase.dll') +
                          '\n[Engine]\nAnimation\nHardpoint\n')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MD', '/utf-8',
                        '/I' + str(ROOT / 'src/include'), '/I' + str(CLIENT), '/I' + work,
                        Path(__file__).with_name('test_wings.cpp').resolve(), '/Fecheck.exe',
                        '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'DALib.lib', 'dacom.lib'],
                       cwd=tmp, env=env, check=True)
        ships = {models['rh_elite']: True, models['br_freighter']: False, models['bw_fighter']: True,
                 models['ku_elite']: True, models['ku_freighter']: True, models['li_elite']: True}
        if args.catalogue:
            for path in models.values():
                if path.suffix == '.cmp' and path.is_file() and path not in ships:
                    ships[path] = b'sc_launch extend\0' in path.read_bytes().lower()
        command = [tmp / 'check.exe', config]
        for path, animated in ships.items():
            command.extend([path, 'animated' if animated else 'static'])
        test = subprocess.run(command,
                              cwd=tmp, env=env, capture_output=True, timeout=45)
        log = test.stdout + test.stderr
        report = OUT / ('catalogue.log' if args.catalogue else 'native.log')
        report.write_bytes(log)
        if test.returncode:
            print(log[-1500:].decode(errors='replace'))
        test.check_returncode()
        assert test.stdout.count(b'PASS ') == 2 * len(ships)
        print(f'PASS: {len(ships)} models, {sum(ships.values())} animated, fresh and cached previews')
        print(report)


if __name__ == '__main__':
    main()
