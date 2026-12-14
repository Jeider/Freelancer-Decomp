"""Run the contract state/save tests without the game or DATA generation."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import os

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check_sources.py'))], check=True)
    subprocess.run(['D:/Games/FL_MOD/Assets/Pythonlancer/.venv/Scripts/python.exe', '-B',
                    str(Path(__file__).with_name('check_trader.py'))], check=True)
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check_service.py'))], check=True)
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check_board.py'))], check=True)
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check_models.py'))], check=True)
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check_terminal.py'))], check=True)
    sources = [ROOT / name for name in (
        'src/include/cargo_route_state.h', 'src/include/cargo_route_save.h',
        'tools/cargo_loading/route/test_state.cpp', 'tools/cargo_loading/route/check.py',
        'src/include/cargo_route_config.h', 'tools/cargo_loading/route/test_ini.cpp')]
    with tempfile.TemporaryDirectory(dir=OUT, prefix='check_') as folder:
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/W4', '/WX',
                   '/I' + str(ROOT / 'src/include'), str(sources[2]), '/Fe:contract.exe']
        for name, args in [('compile', command), ('run', [str(Path(folder) / 'contract.exe')])]:
            result = subprocess.run(args, cwd=folder, env=env, capture_output=True)
            (OUT / (name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD', '/D_ITERATOR_DEBUG_LEVEL=1',
                   '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(ROOT / 'src/include'), str(sources[-1]), '/Fe:native_ini.exe',
                   '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib']
        env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
        for name, args in [('ini_compile', command), ('ini_run', [str(Path(folder) / 'native_ini.exe'), str(OUT / 'route.ini')])]:
            result = subprocess.run(args, cwd=folder, env=env, capture_output=True)
            (OUT / (name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'));result.check_returncode()
    sources.append(Path(__file__).with_name('check_trader.py'))
    sources += [Path(__file__).with_name(name) for name in ('check_service.py', 'service_fixture.h', 'test_service.cpp', 'miner_fixture.h', 'test_miner.cpp')]
    sources += [Path(__file__).with_name(name) for name in ('check_board.py', 'board_fixture.h', 'test_board.cpp')]
    sources += [Path(__file__).with_name(name) for name in ('check_models.py', 'test_models.cpp')]
    sources += [ROOT / 'src/freelancer/Client' / name for name in
                ('nn_cargo_contract.cpp', 'nn_mission_vendor.cpp', 'nn_mission_vendor.h')]
    # Exercise the production F3/F2 input and autopilot functions at their engine
    # boundary. The harness records directives; it never launches the game.
    with tempfile.TemporaryDirectory(dir=OUT, prefix='controls_') as folder:
        control_env = dict(os.environ, FL_ROUTE_CONTROLS_OUT=folder)
        with (OUT / 'controls.log').open('wb') as log:
            subprocess.run([sys.executable, '-B', str(ROOT / 'tools/route_autopilot/check_controls.py')],
                           cwd=ROOT, env=control_env, stdout=log, stderr=subprocess.STDOUT, check=True)
    sources += [ROOT / name for name in ('tools/route_autopilot/check_controls.py',
                'src/freelancer/Client/player_route.cpp', 'src/freelancer/Client/hud_maneuvers.cpp',
                'src/freelancer/Client/player_behavior.cpp', 'src/freelancer/Client/space_state.cpp',
                'src/freelancer/Client/space_camera_game.cpp', 'src/Server/cargo_route_runtime.inl')]
    report = dict(status='passed', scope='Contract/save, native INI, trader planner, 500 m service, native F3/F2 and production bar/cargo board UI functions against recording controls; no game/renderer run',
                  inputs={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
    (OUT / 'checked.json').write_text(json.dumps(report, indent=2) + '\n')
    print((OUT / 'run.log').read_text(), end='')
    print((OUT / 'ini_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
