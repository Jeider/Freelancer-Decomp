"""Run actual bar/cargo window methods against a recording UI/server boundary."""
from pathlib import Path
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile

from check_service import block, compiler_env, ROOT, OUT
sys.path.insert(0, str(ROOT / 'tools/train_courier'))
from export import sections, one


def check_installed():
    import resources

    client = resources.GAME / 'bin/freelancer.exe'
    binary = client.read_bytes()
    if b'FreightFilter%d' not in binary or b'FreightFilterText%d' not in binary:
        raise RuntimeError(f'{client} has no freight filter controls')
    symbols = client.with_suffix('.pdb').read_bytes()
    for path in (ROOT / 'src/freelancer/Client/nn_cargo_contract.cpp', ROOT / 'src/include/cargo_route_bridge.h'):
        if hashlib.sha256(path.read_bytes()).digest() not in symbols:
            raise RuntimeError(f'Installed client symbols do not match {path}')
    texts = resources.translations()
    for language, (_, path) in resources.targets().items():
        resources.verify(path, {number: texts[language][number] for number in resources.FILTER_IDS})
    print('PASS: installed filter controls, client source checksums and RU/EN filter labels')


def bismarck():
    data = Path('D:/Games/FL_MOD/DATA')
    objects = sections(data / 'UNIVERSE/SYSTEMS_MOD/RH_BIZMARK/rh_biz.ini')
    rings = {one(o, 'nickname').lower(): o for kind, o in objects
             if kind == 'object' and ('next_ring' in o or 'prev_ring' in o)}
    code = ['void ReadBismarck() {']
    visited = set()
    for key, first in rings.items():
        if one(first, 'prev_ring'):
            continue
        code.append('{ FTradeLane Lane;')
        while key:
            assert key not in visited
            visited.add(key)
            ring = rings[key]
            yaw = one(ring, 'rotate').split(',')[1].strip()
            code.append('Lane.Rings.push_back({%d, {%s}, {%s * 0.017453293f}});'
                        % (len(visited), one(ring, 'pos'), yaw))
            key = one(ring, 'next_ring').lower()
        code.append('Lane.StartPosition=Lane.Rings.front().Position;')
        code.append('Lane.EndPosition=Lane.Rings.back().Position; Bismarck.Lanes.push_back(Lane); }')
    assert visited == set(rings)
    route = sections(data / 'MISSIONS/CargoRoute/route.ini')
    ports = {one(o, 'nickname'): o for kind, o in route if kind == 'port'}
    for step in route[0][1]['step']:
        port = ports[step.split(',')[1].strip()]
        assert one(port, 'system') == 'rh_biz'
        pos = ','.join(str(float(v)) + 'f' for v in one(port, 'position').split(','))
        code.append('OfferTrip.stops[OfferTrip.count++]={1,%s,{%s}};' % (one(port, 'name'), pos))
    code.append('}')
    return '\n'.join(code)


def main():
    vendor = (ROOT / 'src/freelancer/Client/nn_mission_vendor.cpp').read_text()
    cargo = (ROOT / 'src/freelancer/Client/nn_cargo_contract.cpp').read_text()
    maneuvers = (ROOT / 'src/freelancer/Client/hud_maneuvers.cpp').read_text()
    paths = (ROOT / 'src/Content/SpacePaths.cpp').read_text()
    support = (ROOT / 'src/Content/SpaceSupport.cpp').read_text()
    content = (ROOT / 'src/Content/CargoRoute.cpp').read_text()
    mission = (ROOT / 'src/Content/MissionObject.h').read_text()
    loading = (ROOT / 'src/include/cargo_loading_bridge.h').read_text()
    parts = ['#include "cargo_route_bridge.h"', block(loading, 'namespace CargoLoadingTest'),
             '#include "board_fixture.h"', '#include "map_fixture.h"', bismarck(),
             block(mission, 'struct FNnPathLeg\n') + ';',
             block(paths, 'namespace\n'), block(paths, 'double __cdecl FastLength('),
             block(paths, 'void __cdecl FindEntryRing('), block(paths, 'bool __cdecl BuildNnPath('),
             block(support, 'bool __cdecl BuildBestPathLegs('),
             block(content, 'extern "C" bool __cdecl CargoRoutePreview(')]
    for method in ('bool NnMissionVendor::Create(', 'bool NnMissionVendor::CreateBoard(',
                   'void NnMissionVendor::RefreshRows(', 'void NnMissionVendor::ShowSelected('):
        parts.append(block(vendor, method))
    parts.append('extern "C" __declspec(dllimport) unsigned long __stdcall CharLowerBuffW(wchar_t*,unsigned long); using DWORD=unsigned long;')
    parts.append(block(cargo, 'static void FoldSearch('))
    parts.append(block(maneuvers, 'void HUD_Maneuvers::StopForMenu('))
    parts.append(block(cargo, 'namespace\n'))
    for method in ('void NnCargoContractPrepare(', 'void NnCargoShipOpen(', 'void NnCargoContractOpen('):
        parts.append(block(cargo, method))
    parts.append((ROOT / 'src/freelancer/Client/hud_cargo_actions.inl').read_text())
    hud = (ROOT / 'src/freelancer/Client/player_cargo_loading.cpp').read_text()
    parts.append(block(hud, 'void UpdateManifest('))
    parts.append('#include "test_board.cpp"')
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='board_') as folder:
        work = Path(folder) / 'bin'
        work.mkdir()
        trade = work.parent / 'DATA_EXTRA/TRADE'
        trade.mkdir(parents=True)
        (trade / 'shipyard.ini').write_bytes((ROOT / 'DATA_EXTRA/TRADE/shipyard.ini').read_bytes())
        (work / 'check.cpp').write_text('\n'.join(parts))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD', '/D_ITERATOR_DEBUG_LEVEL=1',
                   '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(ROOT / 'src/include'),
                   '/I' + str(Path(__file__).parent), 'check.cpp', '/Fe:check.exe',
                   '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'User32.lib']
        for name, args in [('compile', command), ('run', [str(work / 'check.exe')])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (OUT / ('board_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
        print((OUT / 'board_run.log').read_text(), end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', action='store_true', help='Also verify the deployed client and translations')
    if parser.parse_args().installed:
        check_installed()
    main()
