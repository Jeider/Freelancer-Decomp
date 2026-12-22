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
    parser.add_argument('--foundry-model', type=Path,
                        help='Check a cargo platform with the installed Wadern and Marpingen contracts.')
    parser.add_argument('--foundry-results', type=Path, help='Directory for the platform revision being checked.')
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
    matilda = OUT / 'matilda.txt'
    eberbach = OUT / 'eberbach.txt'
    wadern = OUT / 'wadern.txt'
    marpingen = OUT / 'marpingen.txt'
    platform = model.with_name('manufacturing_platform_lod.cmp')
    results = OUT
    if args.foundry_model:
        platform = args.foundry_model.resolve(strict=True)
        assert platform.name == 'manufacturing_platform_cargo.cmp'
        wadern = route.with_name('wadern.ini')
        marpingen = route.with_name('marpingen.ini')
        results = args.foundry_results or OUT / 'manufacturing_platform/intake_02'
        if platform.parent == model.parent:
            results = results / 'installed'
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

    solar = ROOT / 'out/stations/solar_plant/solar_plant_big/cargo/solar_plant_big.cmp'
    if not solar.exists():
        solar = Path('D:/Games/FL_MOD/DATA/SOLAR/DOCKABLE/solar_plant_big.cmp')
    read_mounts(solar)
    assert len(hardpoints) == 38
    assert all(f'HpCargo{i:02}' in hardpoints for i in range(1, 4))
    solar_intake = {name: hp for name, hp in hardpoints.items() if name.startswith('HpFreight')}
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
    read_mounts(platform)
    foundry_intakes = {k: v for k, v in hardpoints.items() if k.startswith('HpFoundry')}
    assert len(foundry_intakes) == 6
    assert all(f'HpCargo{i:02}' in hardpoints for i in range(1, 9))
    read_mounts(model)
    hardpoints['HpDockMountB'] = intake
    hardpoints.update(gas_intakes)
    hardpoints.update(foundry_intakes)
    loader = []
    for function, points in [('loadHardpoints', hardpoints), ('loadSolarHardpoints', solar_intake)]:
        loader.extend([f'void {function}() {{', 'hardpoints.clear();'])
        for name, (position, matrix) in points.items():
            xyz = ','.join(f'{v:.9g}f' if '.' in f'{v:.9g}' or 'e' in f'{v:.9g}' else f'{v:.1f}f' for v in position)
            axes = ','.join('{' + ','.join(str(matrix[row * 3 + col]) for row in range(3)) + '}' for col in range(3))
            loader.append(f'hardpoints["{name}"] = {{{{{xyz}}}, {{{{{axes}}}}}}};')
        loader.append('}')
    source = (ROOT / 'src/Server/cargo_route_runtime.inl').read_text()
    bridge = (ROOT / 'src/include/cargo_route_bridge.h').read_text()
    code = ['#include "terminal_fixture.h"', 'namespace CargoRoute {' + block(bridge, 'struct ShipChoice') + ';}',
            block(source, 'struct TerminalPath') + ';']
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
    if args.foundry_model:
        code.append('#define TEST_PLATFORM_CARGO')
    code.extend(loader)
    code.append('#include "test_terminal.cpp"')
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    results.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=results, prefix='terminal_') as folder:
        work = Path(folder)
        (work / 'check.cpp').write_text('\n'.join(code))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), '/I' + str(ROOT / 'src/Common'),
                   '/I' + str(Path(__file__).parent), 'check.cpp', '/Fe:check.exe',
                   '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib']
        for name, args in [('compile', command), ('run', [str(work / 'check.exe'), str(OUT / 'route.txt'),
                                                         str(route), str(matilda), str(OUT / 'bremen.txt'), str(eberbach), str(wadern), str(marpingen),
                                                         str(OUT / 'tuebingen.txt')])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (results / ('terminal_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
    (results / 'terminal_checked.json').write_text(json.dumps({
        'status': 'passed', 'model': str(model), 'model_sha256': hashlib.sha256(model.read_bytes()).hexdigest(),
        'route': str(route), 'route_sha256': hashlib.sha256(route.read_bytes()).hexdigest(),
        'supply_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (OUT / 'route.txt', miner, wagon)},
        'hardpoints': len(hardpoints) - 1 - len(gas_intakes) - len(foundry_intakes), 'slots_tested': 12, 'miner_bays': 2,
        'foundry_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (platform, wadern, marpingen)},
        'foundry_bays': 2, 'foundry_intakes': foundry_intakes,
        'solar_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (solar, OUT / 'tuebingen.txt')},
        'solar_intake': solar_intake,
        'gas_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (original, gas_model, eberbach)},
        'gas_bays': 4, 'gas_native_mounts': native, 'gas_intakes': gas_intakes,
        'matilda_inputs': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (miner, wagon, matilda)},
        'scope': 'Production dispatch and intake functions at recorded engine boundaries; installed CMP HPs and native INI parser; no game'
    }, indent=2))
    print((results / 'terminal_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
