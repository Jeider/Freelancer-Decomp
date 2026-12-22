"""Build the mission cloak DLLs and launch UI in isolation. No installation."""
from pathlib import Path
import importlib.util
import json
import os
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/cloak/mission'
BUILD = OUT / 'build'
BIN = BUILD / 'bin'
PROJECTS = ('Common', 'Server', 'Content', 'freelancer')


def main():
    if shutil.disk_usage(ROOT).free < 5 * 1024**3:
        raise RuntimeError('Insufficient disk space')
    BIN.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location('abi', ROOT / 'tools/tractor_magnet/build.py')
    abi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(abi)
    abi.OUT, abi.BUILD = OUT, BUILD
    abi.FILES = ('Common.dll', 'Server.dll', 'Content.dll', 'freelancer.exe')
    # Match the LTCG objects produced by MSBuild v145 even when VS 2022 is installed too.
    older, env = abi.base.compiler_env()
    vs = Path('C:/Program Files/Microsoft Visual Studio/18/Community')
    vc = max((vs / 'VC/Tools/MSVC').glob('14.5*'))
    compiler = vc / 'bin/Hostx64/x86'
    for key in ('INCLUDE', 'LIB', 'PATH'):
        env[key] = env[key].replace(str(older.parents[2]), str(vc))
    env['LIB'] = str(BIN) + os.pathsep + env['LIB']
    for lib in (ROOT / 'bin').glob('*.lib'):
        if lib.stem.lower() not in ('common', 'server', 'content', 'freelancer'):
            shutil.copy2(lib, BIN / lib.name)

    msbuild = vs / 'MSBuild/Current/Bin/MSBuild.exe'
    exports = {}
    for project, binary in zip(PROJECTS, abi.FILES):
        toolset = 'v145'
        if project == 'freelancer':
            toolset = 'v143'
            compiler, env = abi.base.compiler_env()
            env['LIB'] = str(BIN) + os.pathsep + env['LIB']
        command = [msbuild, ROOT / 'src' / project / (project + '.vcxproj'),
                   '/t:Build', '/p:Configuration=Release', '/p:Platform=Win32', '/p:PlatformToolset=' + toolset,
                   '/p:FreelancerRp9=1', '/p:FreelancerDlss5=1', '/p:FreelancerRpgWorld=1',
                   '/p:Dx8SdkDir=C:/DXSDK', '/p:Dx9SdkDir=C:/DXSDK_Jun10', '/p:BuildProjectReferences=false',
                   '/p:FlASanOutDir=' + str(BIN), '/p:OutDir=' + str(BIN) + '/',
                   '/p:IntDir=' + str(BUILD / 'obj' / project) + '/', '/m:4', '/nr:false', '/v:minimal', '/nologo']
        path = OUT / (project + '.log')
        with path.open('wb') as log:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            print(path.read_text(encoding='utf-8', errors='replace')[-4000:])
            result.check_returncode()
        exports[project] = abi.pin_exports(binary, project, compiler, env)
        print('Built', project, flush=True)
    dependencies, count = abi.verify_imports(compiler, env)
    report = dict(installed=False, preserved_exports=exports, verified_imports=count, dependencies=dependencies,
                  files={name: abi.digest(BIN / name) for name in abi.FILES})
    (OUT / 'build.json').write_text(json.dumps(report, indent=2))
    print('PASS', count, 'imports')


if __name__ == '__main__':
    main()
