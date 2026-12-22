"""Run the mission preload planner with the installed Common INI reader."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
from check_light_grid import CLIENT, ROOT, OUT, compiler_env, section

compiler, env = compiler_env()
game = Path('D:/Games/FL_MOD')
source = (CLIENT / 'mission_preload.cpp').read_text(encoding='utf8')
action = (ROOT / 'src/Content/MissionAct.cpp').read_text(encoding='utf8')
with tempfile.TemporaryDirectory(prefix='story_', dir=OUT) as directory:
    work = Path(directory)
    env['TEMP'] = env['TMP'] = directory
    env['PATH'] = str(game / 'bin') + os.pathsep + env['PATH']
    (work / 'plan.inl').write_text(source[source.index('namespace\n{'):], encoding='utf8')
    (work / 'action.inl').write_text(section(action, 'void ActPreloadSystem::Parse', '// ---'), encoding='utf8')
    dump = subprocess.check_output([compiler / 'dumpbin.exe', '/exports', game / 'bin/Common.dll'],
                                   env=env, text=True)
    names = re.findall(r'^\s+\d+\s+[0-9A-F]+\s+[0-9A-F]+\s+(\S+)', dump, re.M)
    exports = [n for n in names if 'INI_Reader@@' in n or n.startswith('?CreateID@@')]
    (work / 'Common.def').write_text('LIBRARY Common.dll\nEXPORTS\n' + '\n'.join(exports) + '\n', encoding='ascii')
    subprocess.run([compiler / 'lib.exe', '/nologo', '/machine:x86', '/def:Common.def', '/out:Common.lib'],
                   cwd=work, env=env, check=True)
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
                    '/DNOMINMAX', '/D_ITERATOR_DEBUG_LEVEL=1', '/I' + directory,
                    '/I' + str(CLIENT), '/I' + str(ROOT / 'src/include'),
                    Path(__file__).with_suffix('.cpp'), '/Fecheck.exe', '/link', 'Common.lib'],
                   cwd=work, env=env, check=True)
    result = subprocess.run([work / 'check.exe', game / 'DATA'], cwd=work, env=env,
                            stdout=subprocess.PIPE, text=True, timeout=30)
    print(result.stdout)
    result.check_returncode()
    (OUT / 'mission_preload.txt').write_text(result.stdout, encoding='utf8')
