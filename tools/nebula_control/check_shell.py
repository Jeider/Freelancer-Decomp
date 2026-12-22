"""Exercise the actual exclusion reader and renderer offline, optionally on D3D9."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_asf_hq import ROOT, compiler_env

client = ROOT / 'src/freelancer/Client'
out = ROOT / 'out/global_exclusion/shell'
out.mkdir(parents=True, exist_ok=True)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gpu', action='store_true')
args = parser.parse_args()


def function(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end] + '\n'


nebula = (client / 'cli_nebula.cpp').read_text(encoding='utf-8-sig')
volume = (client / 'nebula_volume.cpp').read_text(encoding='utf-8-sig')
code = function(volume, 'void Set4(') + function(volume, 'float NebulaCameraConstants(')
code += function(nebula, 'FNebulaZoneShellMap& NebulaZoneShells(')
code += function(nebula, 'FNebulaZoneShellMap::iterator NebulaFindZoneShell(')
code += function(nebula, 'void ParseExclusionZonesSection(')
compiler, env = compiler_env()
fxc = shutil.which('fxc.exe', path=env['PATH'])
assert fxc, 'Windows SDK shader compiler is missing'
env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())
with tempfile.TemporaryDirectory(dir=out) as folder:
    probe = Path(folder)
    env['TEMP'] = env['TMP'] = folder
    (probe / 'shell_client.inl').write_text(code, encoding='utf-8')
    for stage, entry in [('vs', 'VSMain'), ('ps', 'PSMain')]:
        subprocess.run([fxc, '/nologo', '/T', stage + '_3_0', '/E', entry, '/Fo', stage + '.bin',
                        ROOT / 'DATA_EXTRA/SHADERS/nebula_shell_sample.hlsl'], cwd=probe, env=env, check=True)
    exe = probe / 'check.exe'
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/MT', '/utf-8',
                    '/DNOMINMAX', '/I' + str(client), '/I' + folder, Path(__file__).with_suffix('.cpp').resolve(),
                    '/Fe' + str(exe), '/link', 'd3d9.lib', 'user32.lib'], cwd=probe, env=env, check=True)
    result = subprocess.run([exe, '--gpu' if args.gpu else '--cpu'], cwd=probe, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    print(result.stdout, end='')
    result.check_returncode()
