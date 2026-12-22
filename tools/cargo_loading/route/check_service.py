"""Exercise the production terminal query/range/service code without launching the game."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def block(source, marker):
    start = source.index(marker)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def main():
    source = (ROOT / 'src/Server/cargo_route_runtime.inl').read_text()
    parts = ['#include "cargo_route_history.h"', '#include "trade_access.h"', '#include <map>',
             block(source, 'struct RouteOffers {') + ';',
             source[source.index('constexpr char LicenseRoute'):source.index('std::string routeDirectory(')],
             '#include "service_fixture.h"',
             (ROOT / 'src/Server/cargo_shipyard_config.inl').read_text(),
             block(source, 'std::vector<std::string> routeFiles()'),
             block(source, 'CargoRoute::Catalog const& routeCatalog()'),
             block(source, 'bool routeLicense('),
             block(source, 'bool routeFriendly('),
             block(source, 'bool readSavedRoute(')]
    for signature in ('bool routeInRange(', 'void routeCloseService()', 'void routeCheckService(',
                      'bool routeResumeJump(', 'bool routeWrongCargo(', 'void routeFillManifest(', 'void routeManifest(',
                      'void routeDispatchInfo(',
                      'void routeDescribeOffer(', 'void routeDescribe(', 'void routeLoadAlternatives(',
                      'bool routeCanOrder(', 'bool routeAcceptContract('):
        parts.append(block(source, signature))
    for signature in ('bool routeChangePod(', 'bool routePrepareMiner(', 'CargoRoute::Box* routePod(',
                      'bool routeCanRelease(', 'void routeRestoreOriginals('):
        parts.append(block(source, signature))
    parts.append((ROOT / 'src/Server/cargo_shipyard.inl').read_text())
    parts.append(block(source, 'void routeReset()'))
    parts.append(block(source, 'int routeQueryTerminal('))
    parts.append('int queryTerminal(CargoRoute::Packet& p) {return routeQueryTerminal(p);}')
    dispatch = block(source, 'int routeDispatch(')
    parts.append('int issueRequest(CargoRoute::Packet& p) {auto& r=routeRuntime();using CargoRoute::Command;using CargoRoute::Result;'
                 + block(dispatch, 'if(p.command==Command::Available)') + '\n'
                 + block(dispatch, 'if(p.command==Command::Load)') + '\n'
                 + block(dispatch, 'if(p.command==Command::Issue)') + 'return 0;}')
    parts.append('int shipRequest(CargoRoute::Packet& p) {auto& r=routeRuntime();using CargoRoute::Command;using CargoRoute::Result;'
                 + block(dispatch, 'if(p.command==Command::Ships ||') + 'return 0;}')
    parts.append('int routeDispatch(CargoRoute::Packet& p) {\n'
                 'using CargoRoute::Command;auto& r=routeRuntime();auto* player=playerShip(p.player);auto& s=yard().vehicles[0];\n' +
                 block(dispatch, 'if(p.command==Command::JumpBegin)') + '\n' +
                 block(dispatch, 'if(p.command==Command::JumpEnd)') + '\nreturn 0;\n}')
    parts.append('int request(CargoRoute::Packet& p) {return routeDispatch(p);}')
    parts.append(block((ROOT / 'src/Content/CargoRoute.cpp').read_text(), 'void CargoFleetJump('))
    parts.append(block((ROOT / 'src/Server/server_cargo_loading.cpp').read_text(), 'bool CargoRouteSystemSwitch('))
    start = dispatch.index('    auto const* step=', dispatch.index('Command::JumpEnd'))
    parts.append('int requestService(CargoRoute::Packet& p) {\n'
                 'using CargoRoute::Command;using CargoRoute::Result;auto& r=routeRuntime();\n'
                 'unsigned requested=p.offer;routeDescribe(p);auto* player=playerShip(p.player);auto& s=yard().vehicles[0];\n' + dispatch[start:])
    content = (ROOT / 'src/Content/CargoRoute.cpp').read_text(encoding='utf-8')
    parts.append('#include "dispatch_fixture.h"')
    parts.append(block(content, 'float dispatchMessage('))
    parts.append('struct Briefing { FmtStr Field_0x50,Field_0x68; unsigned lastStage=0;\n' +
                 block(content, 'void updateBriefing(') + '};')
    client = (ROOT / 'src/freelancer/Client/best_path.cpp').read_text(encoding='utf-8')
    parts.append(block(client, 'bool BestPathHasText('))
    parts.append(block(client, 'static bool BestPathIsCargoRoute('))
    parts.append(block(client, 'bool BestPathLocksWaypoints('))
    parts.append(block(client, 'void BestPathObjectivesChanged('))
    # Use Common.dll's real FmtStr from mission creation through client selection.
    mission = (ROOT / 'src/Content/MissionObject.cpp').read_text(encoding='utf-8')
    header = (ROOT / 'src/Content/MissionObject.h').read_text(encoding='utf-8')
    hud_path = (ROOT / 'src/freelancer/Client/hud_waypoint.cpp').read_text(encoding='utf-8')
    binding = block(content, 'bool BuildPathObjectives(')
    parts.append('namespace freight {\n#include "waypoint_fixture.h"')
    parts.append(block(header, 'struct FNnPathLeg\n') + ';')
    parts.append('struct FMissionObject { virtual ' + binding.split(' override')[0] + '; };')
    parts.append('using FMissionScript = FMissionObject;')
    parts.append('struct RouteMission : FMissionScript { unsigned objectiveObject=0;\n' + binding + '};')
    for signature in ('Vector GetMarkerPosition(', 'void FillPathObjective(', 'bool IsAxisClose(',
                      'bool FMissionObject::BuildPathObjectives(', 'void DestroyAndZero(',
                      'bool FNNObjectiveNavMarker::BuildDescription(', 'void BuildType56('):
        parts.append(block(mission, signature))
    for signature in ('FmtStr::Val const* FindObjectToken(', 'IObjRW* ResolveObjectToken(',
                      'IObjRW* BestPathWaypointResolveObject(', 'bool BestPathWaypointResolvePosition('):
        parts.append(block(client, signature))
    parts.append(block(hud_path, 'void HudWaypointSelectBestPath('))
    # Stop before scaling and drawing the marker.
    watch = hud_path.index('if (WatchedObjRw(Waypoint) != nullptr && bActive != 0)')
    scale = hud_path.index('double const Dist = Distance(', watch)
    parts.append('void updateTarget() {\n' + hud_path[watch:scale] + '\n} } }')
    parts.append('#include "test_waypoint.cpp"\n}')
    parts.append('#include "test_service.cpp"')
    # Cargo terminals must not intercept native Dock or manipulate cinematic controls.
    assert 'HoldShip(' not in source and 'set_control_exclusion(' not in source
    assert 'tickReturn' not in source
    hud = (ROOT / 'src/freelancer/Client/hud_maneuvers.cpp').read_text()
    assert 'PlayerRoute::Moor' not in hud and 'PlayerRoute::CanMoor' not in hud
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT, prefix='service_') as folder:
        work = Path(folder) / 'bin'
        work.mkdir()
        trade = work.parent / 'DATA_EXTRA/TRADE'
        trade.mkdir(parents=True)
        (trade / 'shipyard.ini').write_bytes((ROOT / 'DATA_EXTRA/TRADE/shipyard.ini').read_bytes())
        (work / 'check.cpp').write_text('\n'.join(parts))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), '/I' + str(Path(__file__).parent),
                   'check.cpp', '/Fe:check.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib']
        contracts = [str(OUT / f'{name}.txt') for name in ('bremen', 'route', 'matilda', 'eberbach', 'wadern', 'marpingen')]
        contracts.append(str(OUT / 'tuebingen.txt'))
        # Existing service tests populate their own in-memory station fixtures.
        for name in ('legacy', 'matilda', 'eberbach', 'wadern', 'marpingen', 'tuebingen'):
            (work / f'{name}.ini').touch()
        # Exercise the actual directory search and native INI reader in isolation.
        catalog = work / 'catalog'
        catalog.mkdir()
        local = Path(contracts[0]).read_text(encoding='utf-8')
        (catalog / 'route.ini').write_text(local)
        for index in range(120):
            route = local.replace('rh_bremen_delivery', f'extra_{index}').replace('238472', str(300000 + index))
            (catalog / f'offer_{index}.ini').write_text(route)
        (catalog / 'duplicate.ini').write_text(route)
        (catalog / 'primary_copy.ini').write_text(local)
        other = local.replace('rh_bremen_delivery', 'unrelated')
        (catalog / 'other_base.ini').write_text(other.replace('rh_biz_01_base', 'another_base'))
        (catalog / 'other_terminal.ini').write_text(other.replace('rh_biz_01_tr_point1', 'another_terminal'))
        (catalog / 'disabled.ini.bak').write_text(other)
        (catalog / 'broken.ini').write_text('[Route]\n')
        (catalog / 'folder.ini').mkdir()
        generated = work / 'generated'
        generated.mkdir()
        source = ROOT / 'out/cargo_loading/economy/contracts/catalog.txt'
        if source.exists():
            (generated / 'contracts.ini').write_bytes(source.read_bytes())
            (generated / 'route.ini').write_text(local)
            report = json.loads(source.with_name('offers.json').read_text(encoding='utf-8'))
            with (generated / 'expected.txt').open('w', encoding='ascii') as expected:
                for row in report['offers']:
                    print(row['nickname'], row['jumps'], row['stops'], row['peak'], int(row['returns']), file=expected)
        for name, args in [('compile', command), ('run', [str(work / 'check.exe'), *contracts, *sys.argv[1:]])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (OUT / ('service_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
        print((OUT / 'service_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
