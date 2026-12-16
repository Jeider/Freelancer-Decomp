"""Hidden checks and per-module asteroid fixes; never launches the game."""
from pathlib import Path
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/navigation'
CLIENT='--client' in sys.argv or os.environ.get('FL_ASTEROID_NAV_CLIENT')=='1'
SERVER='--server' in sys.argv or os.environ.get('FL_ASTEROID_PLACEMENT_SERVER')=='1'
assert not (CLIENT and SERVER)
if CLIENT:OUT=ROOT/'out/route_autopilot/waypoint_restart'
if SERVER:OUT=OUT.parent/'placement'
BUILD=OUT/'build'
sys.path[:0]=[str(ROOT/'tools/graphics_settings'),str(ROOT/'tools/physics')]
import audit_render as hidden
import check_server_asteroids as checks
spec=importlib.util.spec_from_file_location('asteroid_abi',ROOT/'tools/tractor_magnet/build.py')
abi=importlib.util.module_from_spec(spec);spec.loader.exec_module(abi)
abi.OUT,abi.BUILD,abi.FILES=OUT,BUILD,('Common.dll','Common.pdb')
if CLIENT:abi.FILES=('freelancer.exe','freelancer.pdb')
if SERVER:abi.FILES=('Server.dll','Server.pdb')
base=abi.base
base.OUT,base.BUILD=OUT,BUILD
GAME=abi.GAME
hidden.OUT=OUT

def save(name,value):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/name).write_text(json.dumps(value,indent=2)+'\n')

def read(name):return json.loads((OUT/name).read_text())

def inputs():
    files=list((ROOT/'src/Common').glob('*'))+list((ROOT/'src/include').rglob('*'))
    if CLIENT:
        files+=list((ROOT/'src/freelancer').rglob('*'))
        files+=[ROOT/'tools/route_autopilot/check_controls.py']
    if SERVER:
        files+=list((ROOT/'src/Server').rglob('*'))
        files+=[ROOT/'tools/physics/check_server_asteroid_fields.py',
                ROOT/'tools/nebula_control/check_asteroid_handoff.py',
                ROOT/'tools/nebula_control/check_asteroid_handoff.cpp',
                ROOT/'tools/nebula_control/asteroid_multifield_server.inl']
    files += [Path(__file__),ROOT/'tools/physics/check_server_asteroids.py',
              ROOT/'tools/physics/asteroid_avoidance_cases.h',ROOT/'tools/physics/asteroid_autopilot_fixture.h',
              ROOT/'src/freelancer/Client/player_behavior.cpp',
              ROOT/'src/Server/server_classes.cpp',ROOT/'tools/route_autopilot/check_object_routes.py']
    return {str(p):base.digest(p) for p in files if p.is_file() and p.suffix in ('.h','.cpp','.inl','.vcxproj','.py','.rc','.asm')}

def check():
    before=inputs()
    save('checks.json',dict(passed=False))
    if SERVER:
        sys.path.insert(0,str(ROOT/'tools/nebula_control'))
        import check_asteroid_handoff as handoff
        handoff.OUT=OUT/'check'
        handoff.main()
        assert before==inputs(),'Sources changed during checks'
        save('checks.json',dict(passed=True,sources=before,game_launched=False))
        return
    if CLIENT:
        env=dict(os.environ);env['FL_ROUTE_TEST_OUT']=str(OUT/'check')
        env['FL_ROUTE_CONTROLS_OUT']=str(OUT/'check/controls')
        for script in ('check_object_routes.py','check_controls.py'):
            result=subprocess.run([sys.executable,'-B',ROOT/'tools/route_autopilot'/script],
                                  cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
            print(result.stdout.decode(errors='replace'),flush=True)
            result.check_returncode()
        assert before==inputs(),'Sources changed during checks'
        save('checks.json',dict(passed=True,sources=before,game_launched=False))
        return
    checks.OUT=OUT/'check'
    checks.main()
    fixture=(ROOT/'tools/physics/asteroid_autopilot_fixture.h').read_text()
    start=fixture.index('inline void CheckRuntime()')
    source=(ROOT/'src/Common/common_asteroid_avoidance.cpp').read_text()
    source='\n'.join(line for line in source.splitlines() if not line.startswith('#include'))
    gate=checks.function('src/include/common_pathfind.h','bool IsCruiseUnobstructed() const')
    header=(ROOT/'src/include/common_pathfind.h').read_text()
    kind='\n'.join(line for line in header.splitlines()
                   if 'static constexpr int ServerAsteroid' in line or 'static constexpr int CargoManeuver' in line)
    gate='struct CruiseGate {int Field_214=0,Field_240=0; struct {int HasContact=0;} Avoidance; struct {int State=3;bool bInReaction=false;} Reaction;'+kind+gate+'};'
    main='''int main(){CheckRuntime();CheckNativePriority();CruiseGate gate;assert(gate.IsCruiseUnobstructed());
        gate.Field_214=2;gate.Field_240=CruiseGate::ServerAsteroidManeuver;assert(!gate.IsCruiseUnobstructed());
        gate.Field_240=CruiseGate::ServerAsteroidStrafe;assert(gate.IsCruiseUnobstructed());
        gate.Field_240=CruiseGate::CargoManeuver;assert(!gate.IsCruiseUnobstructed());
        gate.Field_214=0;assert(gate.IsCruiseUnobstructed());gate.Avoidance.HasContact=1;assert(!gate.IsCruiseUnobstructed());
        puts("PASS production cruise gate: cruise allowed during strafe, blocked during emergency, restored on release, native contacts retained");}'''
    input_code=checks.function('src/Common/common_behaviormanager.cpp',
        'void IBehaviorManager::update_current_behavior_slide_strafe_burst(')
    input_code+=checks.function('src/freelancer/Client/player_behavior.cpp','void SetPlayerStrafeBurst(')
    input_code+=checks.function('src/Common/common_pathfind.cpp','int PathfindManager::SelectAvoidancePoint(')
    input_code+=checks.function('src/Common/common_pathfind.cpp','void PathfindManager::RefreshAvoidance()')
    (checks.OUT/'runtime.cpp').write_text(fixture[:start]+source+input_code+fixture[start:]+gate+main)
    compiler,env=base.compiler_env()
    args=[compiler/'cl.exe','/nologo','/std:c++17','/W4','/WX','/EHsc','/MT','/DNOMINMAX',
          '/I'+str(ROOT/'src/Common'),'/I'+str(ROOT/'src/include'),'runtime.cpp','/Feruntime.exe']
    result=subprocess.run([str(x) for x in args],cwd=checks.OUT,env=env,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    print(result.stdout.decode(errors='replace'),flush=True)
    result.check_returncode()
    result=subprocess.run([str(checks.OUT/'runtime.exe')],cwd=checks.OUT,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    print(result.stdout.decode(errors='replace'),flush=True)
    result.check_returncode()
    assert before==inputs(),'Sources changed during checks'
    save('checks.json',dict(passed=True,sources=before,game_launched=False))

def build():
    proof=read('checks.json');assert proof['passed'] and proof['sources']==inputs()
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,2),flush=True)
    assert shutil.disk_usage(ROOT).free>4*1024**3
    before={n:base.digest(GAME/n) for n in abi.FILES}
    binary=BUILD/'bin';binary.mkdir(parents=True,exist_ok=True)
    if CLIENT or SERVER:
        with (OUT/'build.log').open('wb') as stream:
            target='--server-only' if SERVER else '--client-only'
            subprocess.run([sys.executable,'-B',ROOT/'tools/shader_startup/build.py',target,
                            '--build-dir',BUILD],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                            check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        compiler,env=base.compiler_env()
        finish_build(proof,before,compiler,env)
        return
    for path in (ROOT/'bin').glob('*.lib'):shutil.copy2(path,binary/path.name)
    compiler,env=base.compiler_env();env['LIB']=str(binary)+';'+env.get('LIB','')
    project='Server' if SERVER else 'Common'
    obj=BUILD/'obj'/project;obj.mkdir(parents=True,exist_ok=True)
    msbuild='C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe'
    args=[msbuild,str(ROOT/'src'/project/(project+'.vcxproj')),'/t:Build','/p:Configuration=Release',
          '/p:Platform=Win32','/p:PlatformToolset=v145','/p:FreelancerRp9=1','/p:FreelancerDlss5=1',
          '/p:FreelancerRpgWorld=1','/p:Dx8SdkDir=C:/DXSDK','/p:Dx9SdkDir=C:/DXSDK_Jun10',
          '/p:BuildProjectReferences=false','/p:FlASanOutDir='+str(binary),'/p:OutDir='+str(binary)+'/',
          '/p:IntDir='+str(obj)+'/','/m:4','/nr:false','/v:minimal','/nologo']
    log=OUT/'build.log'
    with log.open('wb') as stream:
        result=subprocess.run(args,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:print(log.read_text(errors='replace')[-6000:]);result.check_returncode()
    finish_build(proof,before,compiler,env)


def finish_build(proof,before,compiler,env):
    binary=BUILD/'bin'
    project='freelancer' if CLIENT else ('Server' if SERVER else 'Common')
    preserved=abi.pin_exports(project+('.exe' if CLIENT else '.dll'),project,compiler,env)
    dependencies,count=abi.verify_imports(compiler,env)
    if CLIENT:base.verify_resource(binary/'freelancer.exe')
    assert proof['sources']==inputs(),'Sources changed during build'
    assert before=={n:base.digest(GAME/n) for n in abi.FILES},'Installed Common changed'
    guards={str(p):base.digest(p) for p in GAME.iterdir() if p.is_file() and
            p.name not in abi.FILES and p.suffix.lower() in ('.dll','.exe','.pdb','.ini')}
    save('prepared.json',dict(files={n:dict(before=before[n],after=base.digest(binary/n)) for n in abi.FILES},
         sources=proof['sources'],checks=base.digest(OUT/'checks.json'),dependencies=dependencies,
         guards=guards,preserved_exports=preserved,verified_imports=count,installed=False,game_launched=False))
    print('PASS module compiled; exports preserved:',preserved,'imports checked:',count,flush=True)

def verify():
    plan=read('installed.json')
    for name,value in plan['files'].items():assert base.digest(GAME/name)==value['after'],name
    for name,value in plan['guards'].items():assert base.digest(Path(name))==value,name
    print('PASS installed module/symbols and all guarded modules/settings')

def install():
    base.idle();plan=read('prepared.json')
    assert plan['sources']==inputs() and plan['checks']==base.digest(OUT/'checks.json')
    assert read('checks.json')['passed']
    for name,value in plan['guards'].items():assert base.digest(Path(name))==value,name
    old={};new={}
    for name,value in plan['files'].items():
        assert name in abi.FILES
        target=base.safe(GAME/name,GAME);source=base.safe(BUILD/'bin'/name,BUILD)
        assert base.digest(target)==value['before'] and base.digest(source)==value['after']
        old[target]=target.read_bytes();new[target]=source.read_bytes()
    written=[];base.idle()
    try:
        for path,data in new.items():written.append(path);path.write_bytes(data)
        for path,data in new.items():assert path.read_bytes()==data
    except BaseException:
        for path in reversed(written):path.write_bytes(old[path])
        raise
    old.clear();new.clear();plan['installed']=True;save('installed.json',plan);verify()
    removed=0
    for folder in (BUILD,OUT/'check'):
        pending=[]
        for root,dirs,files in os.walk(base.safe(folder,OUT),followlinks=False):
            for name in dirs:base.safe(Path(root)/name,folder)
            for name in files:
                path=base.safe(Path(root)/name,folder)
                if path.suffix.lower() in ('.log','.json','.def','.cpp','.h','.py'):continue
                stat=path.stat();pending.append((path,stat.st_size,stat.st_mtime_ns))
        for path,size,mtime in pending:
            stat=path.stat();assert (stat.st_size,stat.st_mtime_ns)==(size,mtime)
            path.unlink();removed+=size
    plan['cleaned_bytes']=removed;save('installed.json',plan)
    print('Cleaned temporary MiB:',round(removed/1024**2,1))

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','build','install','verify'))
    parser.add_argument('--client',action='store_true',help='Build the route planner separately from installed Common')
    parser.add_argument('--server',action='store_true',help='Build and install only the physical asteroid placement server')
    action=parser.parse_args().action
    if CLIENT:os.environ['FL_ASTEROID_NAV_CLIENT']='1'
    if SERVER:os.environ['FL_ASTEROID_PLACEMENT_SERVER']='1'
    hidden.run_hidden(action,__file__)
    globals()[action]()
