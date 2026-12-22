"""Compile configured VisEffect programs twice in an isolated cache."""
import os
from pathlib import Path
import subprocess
import tempfile
from check_light_grid import ROOT, OUT, compiler_env

compiler, env = compiler_env()
game = Path('D:/Games/FL_MOD')
sdk = Path('C:/DXSDK_Jun10')
includes = env['INCLUDE'].split(';')
winrt = next(Path(d).parent / 'winrt' for d in includes if Path(d).name == 'um')
env['INCLUDE'] = ';'.join([*includes[:-1], str(winrt), str(sdk / 'Include')])
rp9 = OUT / 'build/scope/src/RP9'
if not rp9.exists():
    rp9 = ROOT / 'src/RP9'
with tempfile.TemporaryDirectory(prefix='vis_', dir=OUT) as directory:
    work = Path(directory)
    env['TEMP'] = env['TMP'] = directory
    env['PATH'] = str(game / 'bin') + os.pathsep + env['PATH']
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
                    '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(rp9),
                    Path(__file__).with_suffix('.cpp'), '/Fecheck.exe', '/link', 'user32.lib', 'gdi32.lib',
                    'd3d9.lib', sdk / 'Lib/x86/d3dx9.lib'], cwd=work, env=env, check=True)
    (work / 'cache').mkdir()
    result = subprocess.run([work / 'check.exe', game.as_posix() + '/DATA_EXTRA/SHADERS/', work / 'cache'],
                            cwd=work, env=env, stdout=subprocess.PIPE, text=True, timeout=90)
    print(result.stdout)
    result.check_returncode()
    (OUT / 'vis_preload.txt').write_text(result.stdout, encoding='utf8')
