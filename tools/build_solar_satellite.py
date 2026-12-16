"""Build the satellite's Common and Server against the installed SP client."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
from solar_satellite_export import ROOT, OUT as MODEL, CACHE, DATA, sha

OUT = MODEL.parent/'integration_06'
BUILD = CACHE/'build'
BIN = BUILD/'bin'
PROJECTS = {'Common':'Common.dll','Server':'Server.dll'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--common-only',action='store_true')
    args = parser.parse_args()
    if shutil.disk_usage(ROOT).free<4*1024**3:
        raise RuntimeError('Insufficient disk space')
    BIN.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    for name in ('select_equip.ini','solararch.ini'):
        shutil.copyfile(ROOT/'tools/solar_satellite'/name,OUT/name)
    spec = importlib.util.spec_from_file_location('abi',ROOT/'tools/tractor_magnet/build.py')
    abi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(abi)
    abi.OUT,abi.BUILD,abi.FILES = BUILD,BUILD,tuple(PROJECTS.values())
    compiler,env = abi.base.compiler_env()
    names = [*PROJECTS.values(),'Common.pdb','Server.pdb']
    before = {name:sha(DATA.parent/'bin'/name) for name in names}
    sources = {str(p):sha(p) for p in (ROOT/'src/Common/solar_animation.cpp',ROOT/'src/include/solar_animation.h',
                                      ROOT/'src/Server/solar_satellite.inl',ROOT/'src/Server/solar_satellite.h',
                                      ROOT/'src/Server/server_cargo_loading.cpp',ROOT/'src/Server/server_gameobject.cpp',
                                      ROOT/'src/include/solar_satellite_bridge.h',
                                      ROOT/'src/Common/common_tractor_magnet.cpp',ROOT/'src/include/tractor_magnet.h',
                                      ROOT/'src/freelancer/Client/player_magnet.cpp',
                                      ROOT/'src/freelancer/Client/player_cargo_loading.h',
                                      ROOT/'src/freelancer/Client/player_cargo_loading.cpp')}
    for path in (ROOT/'bin').glob('*.lib'):
        if path.name.lower() not in ('server.lib','common.lib','freelancer.lib'):
            shutil.copy2(path,BIN/path.name)
    env['LIB'] = str(BIN)+os.pathsep+env['LIB']
    msbuild = 'C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe'
    exports = {}
    for project,name in PROJECTS.items():
        cmd = [msbuild,ROOT/'src'/project/(project+'.vcxproj'),'/t:Build','/p:Configuration=Release',
               '/p:Platform=Win32','/p:PlatformToolset=v145','/p:FreelancerRp9=1','/p:FreelancerDlss5=1',
               '/p:FreelancerRpgWorld=1','/p:Dx8SdkDir=C:/DXSDK','/p:Dx9SdkDir=C:/DXSDK_Jun10',
               '/p:BuildProjectReferences=false','/p:FlASanOutDir='+str(BIN),
               '/p:OutDir='+str(BIN)+'/', '/p:IntDir='+str(BUILD/'obj'/project)+'/',
               '/m:4','/nr:false','/v:minimal','/nologo']
        path = BUILD/(project+'.log')
        with path.open('wb') as log:
            result = subprocess.run(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            print(path.read_text(encoding='utf8',errors='replace')[-2500:])
            result.check_returncode()
        exports[name] = abi.pin_exports(name,project,compiler,env)
        print(project,'built',flush=True)
        if args.common_only:
            return
    dependencies,count = abi.verify_imports(compiler,env)
    assert before=={name:sha(DATA.parent/'bin'/name) for name in names}
    assert all(sha(Path(p))==h for p,h in sources.items())
    abi.base.verify_resource(DATA.parent/'bin/freelancer.exe')
    assert 'SolarSatelliteUpdate' in subprocess.check_output([compiler/'dumpbin.exe','/exports',BIN/'Server.dll'],env=env,text=True)
    report = dict(installed=False,build=str(BIN),sources=sources,before=before,files={name:sha(BIN/name) for name in names},
                  preserved=exports,imports=count,dependencies=dependencies)
    (OUT/'runtime.json').write_text(json.dumps(report,indent=2))
    print('PASS',count,'imports')

if __name__=='__main__':
    main()
