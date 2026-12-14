"""Exercise the production terminal query/range/service code without launching the game."""
from pathlib import Path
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
    parts = ['#include "service_fixture.h"']
    for signature in ('bool routeInRange(', 'void routeCloseService()', 'void routeCheckService(',
                      'bool routeResumeJump(', 'void routeManifest(', 'void routeDescribeOffer(', 'void routeDescribe(', 'void routeLoadAlternatives(',
                      'void routeCancelExchange()', 'bool routeFinishExchange(', 'bool routeAcceptAlternative('):
        parts.append(block(source, signature))
    for signature in ('bool routeChangePod(', 'bool routePrepareMiner(', 'CargoRoute::Box* routePod(',
                      'bool routeCanRelease(', 'void routeRestoreOriginals('):
        parts.append(block(source, signature))
    parts.append('int queryTerminal(CargoRoute::Packet& p) {\n'
                 'using CargoRoute::Command;using CargoRoute::Result;auto& r=routeRuntime();\n' +
                 block(source, 'if(p.command==Command::Query && p.target)') + '\nreturn 0;\n}')
    dispatch = block(source, 'int routeDispatch(')
    parts.append('int request(CargoRoute::Packet& p) {\n'
                 'using CargoRoute::Command;auto& r=routeRuntime();auto* player=playerShip(p.player);auto& s=yard().vehicles[0];\n' +
                 block(dispatch, 'if(p.command==Command::JumpBegin)') + '\n' +
                 block(dispatch, 'if(p.command==Command::JumpEnd)') + '\nreturn 0;\n}')
    parts.append(block((ROOT / 'src/Content/CargoRoute.cpp').read_text(), 'void CargoFleetJump('))
    start = dispatch.index('    auto const* step=', dispatch.index('Command::JumpEnd'))
    parts.append('int requestService(CargoRoute::Packet& p) {\n'
                 'using CargoRoute::Command;using CargoRoute::Result;auto& r=routeRuntime();\n'
                 'unsigned requested=p.offer;routeDescribe(p);auto* player=playerShip(p.player);auto& s=yard().vehicles[0];\n' + dispatch[start:])
    parts.append('#include "test_service.cpp"')
    # Cargo terminals must not intercept native Dock or manipulate cinematic controls.
    assert 'HoldShip(' not in source and 'set_control_exclusion(' not in source
    assert 'tickReturn' not in source
    hud = (ROOT / 'src/freelancer/Client/hud_maneuvers.cpp').read_text()
    assert 'PlayerRoute::Moor' not in hud and 'PlayerRoute::CanMoor' not in hud
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT, prefix='service_') as folder:
        work = Path(folder)
        (work / 'check.cpp').write_text('\n'.join(parts))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), '/I' + str(Path(__file__).parent),
                   'check.cpp', '/Fe:check.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib']
        for name, args in [('compile', command), ('run', [str(work / 'check.exe'), str(OUT / 'bremen.ini'), str(OUT / 'route.ini'),
                str(OUT / 'matilda.ini'), str(OUT / 'eberbach.ini'), *sys.argv[1:]])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (OUT / ('service_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
        print((OUT / 'service_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
