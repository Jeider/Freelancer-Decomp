"""Check, build and install bounded solar-shadow selection; never launch the game."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import audit_render

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/graphics_settings/space_depth/shadows/events'
PROBE=OUT/'probe'
BUILD=OUT/'build'
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
import build_asteroid_tooltip as client
base=client.base
base.OUT,base.BUILD=OUT,BUILD
FILES=('freelancer.exe','freelancer.pdb')
PLAN=OUT/'installation.json'
SOURCES=('src/freelancer/Client/space_shadow_solars.inl',
         'src/freelancer/Client/space_scene_obj_draw.cpp', 'src/freelancer/Client/space_scene_obj_draw.h',
         'src/freelancer/Client/client_objdb.cpp','src/freelancer/Client/client_gameobj.cpp',
         'src/freelancer/Client/solar_animation_client.cpp','tools/graphics_settings/space_shadow_events.cpp',
         'tools/graphics_settings/space_shadow_radius.cpp',
         'tools/graphics_settings/shadow_solar_events.py')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def hashes():return {name:digest(ROOT/name) for name in SOURCES}
def check():
    PROBE.mkdir(parents=True,exist_ok=True)
    compiler,env=compiler_env()
    env['TEMP']=env['TMP']=str(PROBE)
    args=[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/D_ITERATOR_DEBUG_LEVEL=1','/DNOMINMAX',
          '/I'+str(ROOT/'src/freelancer/Client'),'/I'+str(ROOT/'src/include'),
          ROOT/'tools/graphics_settings/space_shadow_events.cpp','/Foevents.obj','/Feevents.exe']
    for name,command in [('compile',args),('cpu',[PROBE/'events.exe'])]:
        with (OUT/(name+'.log')).open('wb') as log:
            result=subprocess.run(command,cwd=PROBE,env=env,stdout=log,stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW,timeout=120)
        print((OUT/(name+'.log')).read_text(errors='replace')[-5000:],flush=True)
        result.check_returncode()
    scene=(ROOT/SOURCES[1]).read_text()
    assert 'G_ShadowComponentMotion' not in scene and 'G_ShadowSolarCasters' not in scene
    assert 'BeginStaticShadowCache(G_ShadowSceneRevision,StarSysGetActiveSystemId())' in scene
    assert 'if(!C.Solar && NearCaster(C))' in scene  # moving physical solar asteroids
    start=scene.index('        struct Caster {',scene.index('    IRPLocalShadows* BuildLocalShadows'))
    end=scene.index('        bool SplitNear=',start)
    selection=scene[start:end]
    fixture=(ROOT/'tools/graphics_settings/space_shadow_radius.cpp').read_text()
    old_cull='''            float const* View=Camera->GetViewTransform();
            float Delta[3]={Center.x-Eye[0],Center.y-Eye[1],Center.z-Eye[2]};
            float ViewPoint[3]={
                View[0]*Delta[0]+View[1]*Delta[1]+View[2]*Delta[2],
                View[3]*Delta[0]+View[4]*Delta[1]+View[5]*Delta[2],
                View[6]*Delta[0]+View[7]*Delta[1]+View[8]*Delta[2]};
            if(Camera->ClassifySphere(ViewPoint,Radius)==1) continue;
'''
    assert 'ClassifySphere' not in selection
    for variant,block in (('radius',selection),('old_frustum',selection.replace('            double Along=',old_cull+'            double Along=',1))):
        (PROBE/(variant+'.cpp')).write_text(fixture.replace('    // EXTRACT_SELECTION',block))
        compile_args=[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/D_ITERATOR_DEBUG_LEVEL=1','/DNOMINMAX',
                      '/I'+str(ROOT/'src/freelancer/Client'),'/I'+str(ROOT/'src/include'),
                      variant+'.cpp','/Fo'+variant+'.obj','/Fe'+variant+'.exe']
        with (OUT/(variant+'_build.log')).open('wb') as log:
            subprocess.run(compile_args,cwd=PROBE,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        result=subprocess.run([PROBE/(variant+'.exe')],cwd=PROBE,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (OUT/(variant+'.log')).write_bytes(result.stdout)
        if variant=='old_frustum':
            assert result.returncode==1 and b'off-screen casters missing' in result.stdout
            print('PASS regression control rejects the previous camera-frustum selection',flush=True)
        else:
            print(result.stdout.decode(errors='replace'),flush=True);result.check_returncode()
    (OUT/'checks.json').write_text(json.dumps({'passed':True,'sources':hashes(),'game_launched':False},indent=2))
    for path in PROBE.iterdir():
        assert path.resolve().is_relative_to(PROBE.resolve()) and not path.is_junction() and not path.is_symlink()
        if path.suffix.lower() in ('.exe','.obj','.pdb','.ilk'):path.unlink()
def source_tree():
    return {str(p.relative_to(ROOT)):digest(p) for p in sorted((ROOT/'src').rglob('*'))
            if p.is_file() and p.suffix in ('.cpp','.h','.inl','.rc','.props','.vcxproj') and not p.is_relative_to(ROOT/'src/obj')}
def build():
    assert shutil.disk_usage(ROOT).free>4*1024**3
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,2),flush=True)
    assert json.loads((OUT/'checks.json').read_text())['sources']==hashes()
    before=source_tree()
    installed={name:base.digest(base.GAME/name) for name in FILES}
    client.OUT,client.BUILD=OUT,BUILD
    previous=sys.argv
    sys.argv=[str(client.__file__)]
    try:client.main()
    finally:sys.argv=previous
    assert before==source_tree(),'Shared source tree changed during compilation'
    client.base.BUILD=BUILD
    deps,count=client.base.verify_imports(('freelancer.exe',))
    embedded=client.base.verify_resource(BUILD/'bin/freelancer.exe')
    (OUT/'build.json').write_text(json.dumps({'sources':before,'checks':digest(OUT/'checks.json'),
        'binaries':{n:digest(BUILD/'bin'/n) for n in ('freelancer.exe','freelancer.pdb')},
        'installed_before':installed,
        'dependencies':deps,'imports':count,'embedded_animation_bytes':embedded,
        'installed':False,'game_launched':False},indent=2))
    print('PASS client built, exports/imports checked; not installed',flush=True)

def match(records,root=Path()):
    for name,expected in records.items():assert digest(root/name)==expected,'Changed file: '+name

def prepare():
    if PLAN.exists():assert not json.loads(PLAN.read_text())['installed'],'Preserve completed receipt'
    built=json.loads((OUT/'build.json').read_text())
    assert built['checks']==digest(OUT/'checks.json')
    match(built['sources'],ROOT);match(built['binaries'],BUILD/'bin')
    match(built['installed_before'],base.GAME);match(built['dependencies'],base.GAME)
    guards=[p for p in base.GAME.iterdir() if p.is_file() and p.name.lower() not in {n.lower() for n in FILES}
            and p.suffix.lower() in ('.dll','.exe','.pdb','.ini','.conf')]
    guards+=list((base.GAME.parent/'DATA_EXTRA/SHADERS').glob('*.hlsl'))
    plan={'installed':False,'game_launched':False,'cache_cleared':False,
          'sources':built['sources'],'dependencies':built['dependencies'],
          'reports':{name:digest(OUT/name) for name in ('build.json','checks.json')},
          'installer':digest(Path(__file__)),'guards':{str(p):digest(p) for p in guards},
          'files':{n:{'before':built['installed_before'][n],'after':built['binaries'][n]} for n in FILES}}
    PLAN.write_text(json.dumps(plan,indent=2))
    print('Ready: bounded, view-independent shadow selection; client EXE/PDB only')

def verify(plan):
    assert plan['installed']
    match({n:r['after'] for n,r in plan['files'].items()},base.GAME)
    match(plan['guards']);match(plan['dependencies'],base.GAME)

def apply():
    base.idle();plan=json.loads(PLAN.read_text())
    assert not plan['installed'] and plan['installer']==digest(Path(__file__)) and set(plan['files'])==set(FILES)
    match(plan['reports'],OUT);match(plan['sources'],ROOT);match(plan['guards']);match(plan['dependencies'],base.GAME)
    before,after,written={},{},[]
    for name in FILES:
        target=base.safe(base.GAME/name,base.GAME);source=base.safe(BUILD/'bin'/name,BUILD)
        before[name]=target.read_bytes();after[name]=source.read_bytes()
        assert hashlib.sha256(before[name]).hexdigest()==plan['files'][name]['before']
        assert hashlib.sha256(after[name]).hexdigest()==plan['files'][name]['after']
    base.idle()
    try:
        for name in FILES:written.append(name);(base.GAME/name).write_bytes(after[name])
        plan['installed']=True;verify(plan);base.verify_resource(base.GAME/'freelancer.exe')
    except BaseException:
        for name in reversed(written):(base.GAME/name).write_bytes(before[name])
        raise
    before.clear();after.clear();PLAN.write_text(json.dumps(plan,indent=2))
    plan['cleaned_bytes']=base.cleanup();PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Installed and hash-verified client; cleaned {plan["cleaned_bytes"]/1024**2:.1f} MiB; game not launched')

if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ('check','build','prepare','apply','verify')
    action=sys.argv[1]
    os.environ['PYTHONIOENCODING']='utf-8'
    audit_render.OUT=OUT
    audit_render.run_hidden(action,str(Path(__file__).resolve()))
    if action=='verify':verify(json.loads(PLAN.read_text()));print('PASS installed client and preserved renderer/settings')
    else:globals()[action]()
