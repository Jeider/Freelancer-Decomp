"""Check the Sphere source template and render the HUD layers without starting the game."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
OUT = ROOT / 'out/radar/passages'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    env['PATH'] = str(GAME / 'bin') + ';' + env['PATH']
    env['INCLUDE'] += ';' + str(ROOT / 'src/include')
    env['LIB'] += ';' + str(ROOT / 'bin')
    source = Path(__file__).with_name('test_passages.cpp').resolve()
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/utf-8', '/O2',
                    '/W4', '/WX', '/MD', '/D_ITERATOR_DEBUG_LEVEL=1', source,
                    '/link', 'Common.lib', 'dacom.lib', 'gdiplus.lib'], cwd=OUT, env=env, check=True)
    subprocess.run([OUT / 'test_passages.exe', GAME / 'DATA'], cwd=OUT, env=env, check=True)
    print(OUT / 'passages.png')


if __name__ == '__main__':
    main()
