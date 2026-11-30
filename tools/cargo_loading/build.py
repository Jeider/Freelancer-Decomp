"""Build the loading prototype in isolation, pin the installed ABI, never install/launch."""
from pathlib import Path
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading'
BUILD=OUT/'build'
GAME=Path('D:/Games/FL_MOD/bin')
FILES=('Common.dll','Common.pdb','Server.dll','Server.pdb','Content.dll','Content.pdb','freelancer.exe','freelancer.pdb')
spec=importlib.util.spec_from_file_location('cargo_abi',ROOT/'tools/tractor_magnet/build.py')
abi=importlib.util.module_from_spec(spec);spec.loader.exec_module(abi)
abi.OUT,abi.BUILD,abi.FILES=OUT,BUILD,FILES
base=abi.base;base.OUT,base.BUILD=OUT,BUILD
digest=abi.digest

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-data',type=Path,default=GAME.parent/'DATA')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(ROOT).free<4*1024**3:raise RuntimeError('Insufficient disk space')
    before={n:digest(GAME/n) for n in FILES}
    subprocess.run([sys.executable,'-B','tools/check_features.py','--report',str(OUT/'prebuild.json')],cwd=ROOT,check=True)
    sources=json.loads((OUT/'checks.json').read_text())['inputs']
    for feature in json.loads((OUT/'prebuild.json').read_text())['features']:
        sources.update(feature.get('inputs',{}))
    for project in ('Common','Server','Content','freelancer'):
        p=ROOT/'src'/project/(project+'.vcxproj');sources[str(p)]=digest(p)
    # Other user tasks share this tree. Detect edits anywhere in the compiled
    # engine/client input, not only within this feature's files.
    for path in (ROOT/'src').rglob('*'):
        if path.is_file() and path.suffix.lower() in ('.cpp','.h','.inl','.props','.vcxproj','.rc','.def') and 'obj' not in path.parts:
            sources[str(path)]=digest(path)
    binary=BUILD/'bin';binary.mkdir(parents=True,exist_ok=True)
    for path in (ROOT/'bin').glob('*.lib'):
        if not (binary/path.name).exists():shutil.copy2(path,binary/path.name)
    compiler,env=base.compiler_env();env['LIB']=str(binary)+';'+env.get('LIB','')
    msbuild='C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe'
    preserved={}
    # Pin Common before dependent links: the new APIs must be present in its import library.
    for project,name in [('Common','Common.dll'),('Server','Server.dll'),('Content','Content.dll'),('freelancer','freelancer.exe')]:
        obj=BUILD/'obj'/project;obj.mkdir(parents=True,exist_ok=True)
        command=[msbuild,str(ROOT/'src'/project/(project+'.vcxproj')),'/t:Build',
            '/p:Configuration=Release','/p:Platform=Win32','/p:PlatformToolset=v145',
            '/p:FreelancerRp9=1','/p:FreelancerDlss5=1','/p:FreelancerRpgWorld=1',
            '/p:Dx8SdkDir=C:/DXSDK','/p:Dx9SdkDir=C:/DXSDK_Jun10','/p:BuildProjectReferences=false',
            '/p:FlASanOutDir='+str(binary),'/p:OutDir='+str(binary)+'/',
            '/p:IntDir='+str(obj)+'/', '/m:4','/nr:false','/v:minimal','/nologo']
        log=OUT/(project+'_build.log')
        with log.open('wb') as stream:result=subprocess.run(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:print(log.read_text(encoding='utf-8',errors='replace')[-8000:]);result.check_returncode()
        preserved[name]=abi.pin_exports(name,project,compiler,env)
        print('Built/pinned:',name,flush=True)
        if project=='Common':
            subprocess.run([sys.executable,'-B','tools/cargo_loading/check_native.py','--data',str(args.native_data),'--transport-data',str(args.native_data)],cwd=ROOT,check=True)
            subprocess.run([sys.executable,'-B','tools/cargo_loading/check_reputation.py'],cwd=ROOT,check=True)
    dependencies,count=abi.verify_imports(compiler,env)
    size=base.verify_resource(binary/'freelancer.exe')
    assert before=={n:digest(GAME/n) for n in FILES},'Installed binaries changed'
    assert all(digest(p)==h for p,h in sources.items()),'Sources changed during compilation'
    manifest=dict(files={n:dict(before=before[n],after=digest(binary/n)) for n in FILES},
        sources=sources,dependencies=dependencies,preserved_exports=preserved,verified_imports=count,
        embedded_bytes=size,prebuild=digest(OUT/'prebuild.json'),checks=digest(OUT/'checks.json'),
        native_checks=digest(OUT/'native_checked.json'),
        reputation_checks=digest(OUT/'miner_cargo/reputation/checked.json'))
    (OUT/'prepared.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Prepared Common/Server/client:',count,'imports checked',flush=True)

if __name__=='__main__':main()
