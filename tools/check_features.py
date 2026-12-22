"""Run named offline feature checks before building. Never start the game."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ('rpg_contacts', 'courier_bar', 'train_evacuation', 'hardware_skills', 'tractor_magnet', 'cargo_loading', 'cargo_route')
DEFAULT_DATA = Path('D:/Games/FL_MOD/DATA')


def run(features=FEATURES, data=DEFAULT_DATA, report=None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    report = Path(report or ROOT / 'out/train_courier/checks/prebuild.json').resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    result = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'data': str(Path(data).resolve()), 'features': [],
              'scope': 'offline functions and selected DATA; not visual/audio/physics validation'}
    def save():
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    save()
    try:
        for name in features:
            if name not in FEATURES:
                raise ValueError(f'Unknown feature: {name}')
            if name == 'rpg_contacts':
                command = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                           '-File', str(ROOT / 'tools/rpg_contacts/check.ps1')]
                sources = [ROOT / p for p in ('src/Content/RpgContacts.cpp', 'src/Content/GenericScripts.cpp',
                           'src/Content/RpgSpace.cpp', 'src/include/rpg_dialog_protocol.h',
                           'src/freelancer/Client/rpg_dialog_model.h', 'tools/rpg_contacts/check.ps1',
                           'tools/rpg_contacts/test_runtime.cpp', 'tools/rpg_contacts/test_space.cpp')]
            elif name == 'train_evacuation':
                command = [sys.executable, '-B', str(ROOT / 'tools/train_courier/check_evacuation.py'), '--runtime-only']
                sources = [ROOT / p for p in ('src/include/train_evacuation.h',
                           'src/Content/TrainCourierEvacuation.inl', 'src/Content/TrainCourier.cpp',
                           'src/Content/FactionProps.cpp', 'src/Server/server_train_yard.cpp',
                           'src/Server/server_gameobject.cpp', 'tools/train_courier/check_evacuation.py',
                           'tools/train_courier/check_order_state.py')]
            elif name == 'hardware_skills':
                command = [sys.executable, '-B', str(ROOT / 'tools/hardware_skills/check.py')]
                sources = [ROOT / p for p in ('src/freelancer/Client/hud_skills.cpp',
                           'src/freelancer/Client/hud_skills.h', 'tools/hardware_skills/fixture.h',
                           'tools/hardware_skills/test.cpp', 'tools/hardware_skills/check.py')]
            elif name == 'cargo_route':
                command = [sys.executable, '-B', str(ROOT / 'tools/cargo_loading/route/check.py')]
                sources = [ROOT / p for p in ('src/include/cargo_route_state.h', 'src/include/cargo_route_save.h',
                           'src/include/cargo_route_history.h', 'src/include/cargo_route_catalog.h',
                           'src/include/trade_access.h', 'src/Content/DockQueues.cpp',
                           'tools/cargo_loading/route/check_contracts.py', 'tools/cargo_loading/route/check_catalog.py',
                           'tools/cargo_loading/route/test_contracts.cpp',
                           'src/include/cargo_route_config.h', 'src/include/cargo_route_bridge.h',
                           'src/include/cargo_route_dispatch.h', 'src/freelancer/Client/best_path.cpp',
                           'src/freelancer/Client/best_path.h', 'src/freelancer/Client/nn_navmap_input.cpp',
                           'src/freelancer/Client/nn_navmap_update.cpp',
                           'src/Server/cargo_route_runtime.inl', 'src/Content/CargoRoute.cpp',
                           'src/Server/server_solar_animation.cpp', 'src/Server/server_cargo_loading.h',
                           'tools/cargo_loading/route/check_solar.py',
                           'src/Server/server_train_yard.cpp', 'src/include/train_courier_bridge.h',
                           'src/Server/server_train_courier.h', 'src/Server/server_port_console.cpp',
                           'src/Server/IServerImpl.cpp', 'src/Server/server_classes.cpp',
                           'src/freelancer/Client/client_iclient_space.cpp', 'src/freelancer/Client/client_gameobj.cpp',
                           'tools/train_courier/check_jump_visibility.py',
                           'src/freelancer/Client/hud_status_core.cpp', 'src/freelancer/Client/player_cargo_loading.cpp',
                           'src/freelancer/Client/player_cargo_loading.h', 'src/include/cargo_route_ids.h',
                           'src/freelancer/Client/hud_skills.h',
                           'src/Content/SpacePaths.cpp', 'src/Content/SpaceSupport.cpp', 'src/Content/Content.def',
                           'tools/cargo_loading/route/check_board.py', 'tools/cargo_loading/route/board_fixture.h',
                           'tools/cargo_loading/route/map_fixture.h', 'tools/cargo_loading/route/test_board.cpp',
                           'src/Server/server_cargo_loading.cpp', 'src/Server/IServerImpl.cpp',
                           'src/freelancer/Client/nn_cargo_contract.cpp', 'src/freelancer/Client/hud_cargo_actions.inl',
                           'src/freelancer/Client/player_route.cpp', 'src/freelancer/Client/player_route.h',
                           'src/freelancer/Client/hud_maneuvers.cpp', 'src/freelancer/Client/player_behavior.cpp',
                           'src/freelancer/Client/space_state.cpp', 'src/freelancer/Client/space_camera_game.cpp',
                           'tools/route_autopilot/check_controls.py',
                           'tools/cargo_loading/route/check.py', 'tools/cargo_loading/route/test_state.cpp',
                           'src/Server/cargo_shipyard.inl', 'src/include/cargo_loading_bridge.h',
                           'src/include/cargo_loading_ids.h', 'tools/cargo_loading/route/check_dispatch.py',
                           'tools/cargo_loading/route/check_trader.py', 'tools/train_courier/check_bar.py',
                           'tools/train_courier/test_vendor.cpp', 'tools/train_courier/vendor_fixture.h',
                           'tools/cargo_loading/route/check_service.py', 'tools/cargo_loading/route/service_fixture.h',
                           'tools/cargo_loading/route/check_platforms.py',
                           'tools/cargo_loading/route/test_service.cpp',
                           'tools/cargo_loading/route/test_miner.cpp', 'tools/cargo_loading/route/miner_fixture.h',
                           'tools/cargo_loading/route/check_terminal.py',
                           'tools/cargo_loading/route/terminal_fixture.h',
                           'tools/cargo_loading/route/test_terminal.cpp',
                           'tools/cargo_loading/route/test_ini.cpp')]
            elif name == 'cargo_loading':
                command = [sys.executable, '-B', str(ROOT / 'tools/cargo_loading/check.py')]
                sources = [ROOT / p for p in ('src/Common/common_cargo_loading.cpp',
                           'src/Common/common_behaviormanager.cpp',
                           'tools/cargo_loading/boarding_fixture.h', 'tools/cargo_loading/test_boarding.cpp',
                           'src/Common/cargo_loading_math.h', 'src/Common/cargo_loading_native.h',
                           'src/include/cargo_loading.h', 'src/include/cargo_loading_bridge.h',
                           'src/Server/server_cargo_loading.cpp', 'src/freelancer/Client/player_cargo_loading.cpp',
                           'src/Server/cargo_transport.inl', 'tools/cargo_loading/check_transport.py',
                           'src/Server/player_ship_transfer.inl', 'src/Server/ship_cache.cpp',
                           'src/freelancer/Client/player_spawn.cpp',
                           'tools/cargo_loading/test_transfer_equipment.cpp',
                           'tools/cargo_loading/spawn_fixture.h', 'tools/cargo_loading/test_spawn.cpp',
                           'tools/cargo_loading/check.py', 'tools/cargo_loading/test_math.cpp')]
            elif name == 'tractor_magnet':
                command = [sys.executable, '-B', str(ROOT / 'tools/tractor_magnet/check.py')]
                sources = [ROOT / p for p in ('src/Common/common_tractor_magnet.cpp',
                           'src/include/tractor_magnet.h', 'src/Common/tractor_magnet_math.h',
                           'tools/tractor_magnet/check.py', 'tools/tractor_magnet/fixture.h',
                           'tools/tractor_magnet/test.cpp')]
            else:
                detail = report.with_name(report.stem + '_courier_bar.json')
                command = [sys.executable, '-B', str(ROOT / 'tools/train_courier/check_bar.py'),
                           '--source-only', '--data', str(data), '--report', str(detail)]
                sources = []  # check_bar records all source/DATA dependencies itself.
            before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
            entry = {'name': name, 'status': 'running', 'command': command}
            result['features'].append(entry)
            save()
            print('Checking:', name, flush=True)
            log = report.with_name(report.stem + '_' + name + '.log')
            with log.open('wb') as stream:
                completed = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
            entry.update(exit_code=completed.returncode, log=str(log))
            if completed.returncode:
                entry['status'] = 'failed'
                print(log.read_text(encoding='utf-8', errors='replace')[-8000:], flush=True)
                raise RuntimeError(f'Feature check failed: {name}; build must not proceed')
            after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
            if before != after:
                entry['status'] = 'failed'
                raise RuntimeError(f'{name}: sources changed during checks')
            entry.update(status='passed', inputs=before)
            if name == 'cargo_route':
                checked = ROOT / 'out/cargo_loading/route/sources_checked.json'
                entry['inputs'].update(json.loads(checked.read_text())['inputs'])
            if name == 'courier_bar':
                entry['detail'] = str(detail)
                entry['inputs'].update(json.loads(detail.read_text(encoding='utf-8'))['inputs'])
            save()
            print('PASS:', name, flush=True)
        result['status'] = 'passed'
    except Exception as exc:
        result.update(status='failed', error=str(exc))
        raise
    finally:
        result['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()
    print('Feature report:', report, flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--features', nargs='+', choices=FEATURES, default=FEATURES)
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    run(args.features, args.data, args.report)
