"""Verify the cold and repeated noise bakes against the original client output."""
import subprocess
import tempfile
from pathlib import Path
from check_light_grid import ROOT, OUT, CLIENT, REFERENCE, section, compiler_env

source = CLIENT / 'nebula_volume.cpp'
baseline = subprocess.check_output(['git', 'show', REFERENCE + ':' + source.relative_to(ROOT).as_posix()],
                                   cwd=ROOT, encoding='utf8')
current = source.read_text(encoding='utf8')
compiler, env = compiler_env()
OUT.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='noise_', dir=OUT) as directory:
    work = Path(directory)
    env['TEMP'] = env['TMP'] = directory
    for name, src in [('old', baseline), ('new', current)]:
        code = section(src, '    const unsigned long kNoiseSize =', ';') + ';\n'
        code += section(src, '    float Clamp(float V, float Lo, float Hi)', '    double Frac(')
        code += section(src, '    unsigned int Hash(unsigned int X)', '    void CoverageRemap(')
        (work / (name + '.inl')).write_text(code, encoding='utf8')
    (work / 'another.cpp').write_text('#include "tradelane_visual_noise.h"\n'
        'const void* AnotherConsumer() { return TradeLaneNoiseTexels().data(); }\n')
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
                    '/DNOMINMAX', '/I' + str(CLIENT), '/I' + directory,
                    Path(__file__).with_suffix('.cpp'), 'another.cpp', '/Fecheck.exe'],
                   cwd=work, env=env, check=True)
    result = subprocess.run([work / 'check.exe'], cwd=work, env=env, check=True,
                            stdout=subprocess.PIPE, text=True, timeout=60)
    print(result.stdout)
    (OUT / 'noise.txt').write_text(result.stdout, encoding='utf8')
