"""Exercise production dispatch functions with real CMP hardpoints, without launching the game."""
import argparse
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile

from check_service import block, compiler_env, ROOT, OUT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed-gas', action='store_true',
                        help='Test the installed Eberbach contract and station together.')
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / 'tools'))
    spec = importlib.util.spec_from_file_location('terminal_utf', ROOT / 'tools/generate_station_lods.py')
    utf = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = utf
    spec.loader.exec_module(utf)
    model = Path('D:/Games/FL_MOD/DATA/SOLAR/DOCKABLE/depot_terminal_a.cmp')
    miner = Path('D:/Games/FL_MOD/DATA/SHIPS/utility/mining/mining_with_panels.cmp')
    wagon = Path('D:/Games/FL_MOD/DATA/SHIPS/utility/freight_train/train_wagons_04.cmp')
    route = Path('D:/Games/FL_MOD/DATA/MISSIONS/CargoRoute/route.ini')
    matilda = OUT / 'matilda.ini'
    eberbach = OUT / 'eberbach.ini'
    gas_model = OUT / 'gas_miner/clearance/gas_miner_b_lod.cmp'
    if args.installed_gas:
        eberbach = route.with_name('eberbach.ini')
    if args.installed_gas or not gas_model.is_file():
        gas_model = Path('D:/Games/FL_MOD/DATA/SOLAR/DOCKABLE/gas_miner_b_lod.cmp')
    hardpoints = {}

    def visit(node):
        if node.name.startswith('Hp'):
            leaves = {child.name: child.blob for child in node.children}
            if 'Position' in leaves and 'Orientation' in leaves:
                hardpoints[node.name] = (struct.unpack('<3f', leaves['Position']),
                                         struct.unpack('<9f', leaves['Orientation']))
        for child in node.children:
            visit(child)

    def read_mounts(path):
        hardpoints.clear()
        _, roots = utf.read_tree(path.read_bytes())
        for root in roots:
            visit(root)

    read_mounts(wagon)
    assert 'HpCargo01' in hardpoints
    read_mounts(miner)
    assert all(name in hardpoints for name in ('HpCargoA01', 'HpCargoA02', 'HpDockMountB'))
    intake = hardpoints['HpDockMountB']
    original = OUT / 'gas_miner/source/gas_miner_b_lod.cmp'
    read_mounts(original)
    native = {name: hp for name, hp in hardpoints.items() if name.startswith('HpCargo')}
    assert len(native) == 15
    read_mounts(gas_model)
    assert native == {name: hp for name, hp in hardpoints.items() if name.startswith('HpCargo')}
    gas_intakes = {k: v for k, v in hardpoints.items() if k.startswith('HpFreight')}
    assert len(gas_intakes) == 12
    read_mounts(model)
    hardpoints['HpDockMountB'] = intake
    hardpoints.update(gas_intakes)
    loader = ['void loadHardpoints() {']
    for name, (position, matrix) in hardpoints.items():
        xyz = ','.join(f'{v:.9g}f' if '.' in f'{v:.9g}' or 'e' in f'{v:.9g}' else f'{v:.1f}f' for v in position)
        axes = ','.join('{' + ','.join(str(matrix[row * 3 + col]) for row in range(3)) + '}' for col in range(3))
        loader.append(f'hardpoints["{name}"] = {{{{{xyz}}}, {{{{{axes}}}}}}};')
    loader.append('}')
    source = (ROOT / 'src/Server/cargo_route_runtime.inl').read_text()
    code = ['#include "terminal_fixture.h"', block(source, 'struct TerminalPath') + ';']
    for signature in ('M routeRotation(', 'bool routeFrame(', 'bool routePrepareVehicle(',
                      'bool routeTerminalPath(', 'bool routePlaceDispatch(',
                      'void routeAdvanceDispatches(', 'bool routeReleaseDispatch(', 'CargoRoute::Box* routeBox(',
                      'void routeAdvanceIntakes(', 'bool routeIntake('):
        code.append(block(source, signature))
    server = (ROOT / 'src/Server/server_cargo_loading.cpp').read_text()
    code.append(block(server, 'void CargoRouteAnimate('))
    # The actual simulation entry must drive animation even with the HUD closed.
    elapsed = block((ROOT / 'src/Server/IServerImpl.cpp').read_text(), 'void IServerImpl::ElapseTime(')
    assert elapsed.count('CargoRouteAnimate(dt);') == 1
    heartbeat = block(source, 'void routeTick(')
    assert 'routeAdvanceDispatches(' not in heartbeat and 'routeAdvanceIntakes(' not in heartbeat
    code.extend(loader)
    code.append('#include "test_terminal.cpp"')
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='terminal_') as folder:
        work = Path(folder)
        (work / 'check.cpp').write_text('\n'.join(code))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), '/I' + str(ROOT / 'src/Common'),
                   '/I' + str(Path(__file__).parent), 'check.cpp', '/Fe:check.exe',
                   '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib']
        for name, args in [('compile', command), ('run', [str(work / 'check.exe'), str(OUT / 'route.ini'),
                                                         str(route), str(matilda), str(OUT / 'bremen.ini'), str(eberbach)])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (OUT / ('terminal_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
    (OUT / 'terminal_checked.json').write_text(json.dumps({
        'status': 'passed', 'model': str(model), 'model_sha256': hashlib.sha256(model.read_bytes()).hexdigest(),
        'route': str(route), 'route_sha256': hashlib.sha256(route.read_bytes()).hexdigest(),
        'hardpoints': len(hardpoints) - 1 - len(gas_intakes), 'slots_tested': 12, 'miner_bays': 2,
        'gas_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (original, gas_model, eberbach)},
        'gas_bays': 4, 'gas_native_mounts': native, 'gas_intakes': gas_intakes,
        'matilda_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (miner, wagon, matilda)},
        'scope': 'Production dispatch and intake functions at recorded engine boundaries; installed CMP HPs and native INI parser; no game'
    }, indent=2))
    print((OUT / 'terminal_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
