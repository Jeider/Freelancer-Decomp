"""Syntax-check the changed native units with the production x86 headers."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    units = [('Common/common_cargo_loading.cpp', 'COMMON_EXPORTS'),
             ('Server/server_cargo_loading.cpp', 'SERVER_EXPORTS'),
             ('Server/server_gameobject.cpp', 'SERVER_EXPORTS'), ('Server/server_loot.cpp', 'SERVER_EXPORTS'),
             ('Server/server_pub.cpp', 'SERVER_EXPORTS'), ('Server/server_train_yard.cpp', 'SERVER_EXPORTS'),
             ('Content/CargoRoute.cpp', ''), ('Content/GameSupport.cpp', ''),
             ('Content/RpgDialog.cpp', ''), ('freelancer/Client/nn_cargo_contract.cpp', ''),
             ('freelancer/Client/nn_mission_vendor.cpp', ''),
             ('freelancer/Client/hud_target_panel.cpp', ''), ('freelancer/Client/player_cargo_loading.cpp', ''),
             ('freelancer/Client/hud_status_core.cpp', ''), ('freelancer/Client/client_gameobj.cpp', ''),
             ('freelancer/Client/player_route.cpp', ''), ('freelancer/Client/hud_maneuvers.cpp', ''),
             ('freelancer/Client/space_state.cpp', '')]
    if len(sys.argv) > 1:
        units = [item for item in units if item[0].split('/')[0] in sys.argv[1:]]
    failures = 0
    for source, export in units:
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/Zs', '/MD',
                   '/DWIN32', '/D_CRT_SECURE_NO_WARNINGS', '/D_ITERATOR_DEBUG_LEVEL=1', '/DFREELANCER_RPG_WORLD',
                   '/DFREELANCER_PLAYER_FLIGHT_ACTIONS',
                   '/I' + str(ROOT / 'src/include'), '/I' + str(ROOT / 'src/Common')]
        if source.startswith('freelancer/'):
            command.append('/DFREELANCER_MOD_PLUGINS')
        if export:
            command.append('/D' + export)
        command.append(str(ROOT / 'src' / source))
        result = subprocess.run(command, cwd=OUT, env=env, capture_output=True)
        log = OUT / (Path(source).stem + '_syntax.log')
        log.write_bytes(result.stdout + result.stderr)
        print(source, result.returncode)
        if result.returncode:
            failures += 1
            print(log.read_text(errors='replace')[-4000:])
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
