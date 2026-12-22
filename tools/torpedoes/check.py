"""Run the server explosion path with synthetic ships and the staged Common.dll."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / 'out/torpedoes/build/bin'
sys.path.insert(0, str(ROOT / 'tools/cloak'))
from build_mission import GAME, compiler_env


def main():
    server = (ROOT / 'src/Server/server_gameobject.cpp').read_text(encoding='utf-8')
    header = (ROOT / 'src/include/server_gameobject.h').read_text(encoding='utf-8')
    guided = (ROOT / 'src/Server/server_guided.cpp').read_text(encoding='utf-8')
    assert 'Blast.ShieldOverflow = MunitionArch->bShieldOverflow;' in guided
    test = Path(__file__).with_name('test_damage.cpp').read_text(encoding='utf-8')
    start = header.index('struct ExplosionDamageEvent\n{')
    test = test.replace('// EVENT', header[start:header.index('\n};', start) + 3])
    functions = []
    for signature in ('static int EqObj_ExplosionBand(', 'void EqObj::explosion_hit(',
                      'bool EqObj::explosion_hit_shield(', 'void EqObj::explosion_hit_hull(',
                      'bool EqObj::damage_shield(', 'bool EqObj::damage_hull(', 'bool GameObject::damage_hull('):
        start = server.index(signature)
        functions.append(server[start:server.index('\n}', start) + 2])
    source = BIN / 'test_damage.cpp'
    source.write_text(test.replace('// FUNCTIONS', '\n'.join(functions)), encoding='utf-8')
    compiler, env = compiler_env()
    env['PATH'] = str(GAME) + ';' + env['PATH']
    env['INCLUDE'] += ';' + str(ROOT / 'src/include')
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/MD', '/utf-8',
                    '/D_ITERATOR_DEBUG_LEVEL=1', source, '/link', 'Common.lib'], cwd=BIN, env=env, check=True)
    subprocess.run([BIN / 'test_damage.exe'], cwd=BIN, env=env, check=True)


if __name__ == '__main__':
    main()
