"""Check per-system switches against the installed Common INI reader and the client effect table."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
from check_light_grid import CLIENT, ROOT, OUT, compiler_env, section

compiler, env = compiler_env()
game = Path('D:/Games/FL_MOD')
star = (CLIENT / 'star_sys.cpp').read_text(encoding='utf8')
effects = (CLIENT / 'effect_type_info.cpp').read_text(encoding='utf8')
with tempfile.TemporaryDirectory(prefix='benchmark_', dir=OUT) as directory:
    work = Path(directory)
    env['TEMP'] = env['TMP'] = directory
    env['PATH'] = str(game / 'bin') + os.pathsep + env['PATH']
    types = section(effects, 'FEffectTypeInfo G_EffectTypeTable[', 'FEffectTypeInfo* EffectTypeInfoByIndex')
    loader = section(star, '    void LoadSpaceBenchmark(unsigned SystemId)', '\n#endif')
    (work / 'benchmark.inl').write_text(types + loader, encoding='utf8')
    (work / 'profiles.ini').write_text("""[VisEffect]
nickname = existing_effect
[SystemBenchmark]
system = asf_hq
skip_all = true
[SystemBenchmark]
system = asf_prom
skip_lights = true
skip_effect_type = EFT_ENGINE_LARGE_TRAIL
skip_effect_type = EFT_WEAPON_LARGE_PROJ
skip_effect_type = unknown
[SystemBenchmark]
system = asf_prom
skip_all = true
[SystemBenchmark]
system = surface
skip_surfaces = true
[SystemBenchmark]
system = draw
skip_effect_draw = true
skip_shadows = true
[SystemBenchmark]
system = fog
skip_effects = true
skip_nebula = true
skip_post = true
""", encoding='ascii')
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
    subprocess.run([work / 'check.exe'], cwd=work, env=env, check=True, timeout=30)
