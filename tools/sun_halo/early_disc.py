"""Build/check/install earlier basic solar-disc visibility; optical rays unchanged."""
from pathlib import Path
import argparse, json, os, subprocess, sys
ROOT=Path(__file__).resolve().parents[2]
GAME=Path('D:/Games/FL_MOD')
OUT=ROOT/'out/graphics_settings/sun_halo/early_disc';BUILD=OUT/'build';PROBE=OUT/'probe'
sys.path[:0]=[str(ROOT/'tools/shader_startup'),str(ROOT/'tools/nebula_control')]
import install_animation as base
base.OUT,base.BUILD=OUT,BUILD
FILES=('freelancer.exe','freelancer.pdb')
SOURCES=('src/freelancer/Client/star_sphere.cpp','src/freelancer/Client/solar_nebula_transition.h',
    'tools/sun_halo/early_disc.py','tools/sun_halo/early_disc_cases.inl')
def hashes():return {n:base.digest(ROOT/n) for n in SOURCES}
def read(name):return json.loads((OUT/name).read_text())
def save(name,value):
    OUT.mkdir(parents=True,exist_ok=True);(OUT/name).write_text(json.dumps(value,indent=2))

def block(source):
    a=source.index('    struct FSolarNebulaState');b=source.index('    // Set by DrawBillboard',a)
    return source[a:b]
def function(source,signature):
    a=source.index(signature);b=source.index('{',a)+1;depth=1
    while depth:depth+=(source[b]=='{')-(source[b]=='}');b+=1
    return source[a:b]

def check():
    PROBE.mkdir(parents=True,exist_ok=True)
    before=(OUT/'baseline_source.cpp').read_text(encoding='utf-8')
    after=(ROOT/SOURCES[0]).read_text(encoding='utf-8')
    assert base.digest(OUT/'baseline_source.cpp')==read('baseline.json')['star_sphere_sha256']
    preserved=('float SolarVisualImmersion(', 'float SolarStructuredStrength(',
        'void FStarSphere::Draw(', 'void FStarSphere::DrawFlare(',
        'float StarSphereAttachedEffectVisibility(', 'void StarSphereDrawNebulaHalo(',
        'void StarGlowDrawBillboard(')
    for signature in preserved:assert function(before,signature)==function(after,signature),signature
    billboard=function(after,'void FStarSphere::DrawBillboard(')
    assert 'if(!(NebulaFade>0.0f) && !(DiscFade>0.0f)) return;' in billboard
    assert 'this->StarCenter != nullptr && !GbSolarPostBurnthrough' in billboard
    assert 'GSolarGlowFade = DiscFade;\n            StarGlowDrawBillboard(this->StarCenter' in billboard
    assert 'AlphaSq,false);\n            GSolarGlowFade = NebulaFade;' in billboard
    stub=r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <unordered_map>
#include "solar_nebula_transition.h"
double now=0;float length=0,immersion=0,fadeSeconds=3;bool blocked=false;unsigned samples=0;
struct Vector {float x=0,y=0,z=100000;};
struct Owner {Vector position;Vector const& get_position(){return position;}} owner;
struct FStarSphere {struct Owner* Owner=&owner;};
struct ICamera {float position[3]={};float const* GetPosition(){return position;}};
struct FNebulaEffect {float GetFloat294(){return immersion;}} controller;
void* GetSpaceFieldController(){return &controller;}
int GetSpaceFieldEnclosure(){return immersion>0?1:0;}
float NomadConfigFloat(char const*,char const*,float){return fadeSeconds;}
double GetClientElapsedTime(){return now;}
bool StarSysNebulaSegmentHits(float const*,float const*){return blocked;}
namespace NebulaVolume {float SegmentNebulaLength(float const*,float const*,float){++samples;return length;}}
'''
    code=stub+'\nnamespace Before {\n'+block(before)+'}\nnamespace After {\n'+block(after)+'}\n'
    code+=(ROOT/'tools/sun_halo/early_disc_cases.inl').read_text()
    (PROBE/'check.cpp').write_text(code)
    compiler,env=base.compiler_env()
    for name,args in [('compile',[str(compiler/'cl.exe'),'/nologo','/EHsc','/MT','/O2','/W4','/WX','/std:c++17',
        '/I'+str(ROOT/'src/freelancer/Client'),'check.cpp','/Fecheck.exe']),('result',[str(PROBE/'check.exe')]),
        ('zero_delay',[str(PROBE/'check.exe'),'zero'])]:
        with (OUT/(name+'.log')).open('wb') as f:r=subprocess.run(args,cwd=PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print((OUT/(name+'.log')).read_text(errors='replace')[-4000:],flush=True);r.check_returncode()
    save('checks.json',{'passed':True,'sources':hashes(),'game_launched':False,
        'preserved_functions':list(preserved),'baseline':base.digest(OUT/'baseline_source.cpp'),
        'log':base.digest(OUT/'result.log'),'zero_delay_log':base.digest(OUT/'zero_delay.log')})
    print('PASS actual before/after solar response; glow/ray/corona/halo paths byte-identical',flush=True)

def build():
    sources=hashes();assert read('checks.json')['sources']==sources
    import build_asteroid_tooltip as client
    client.OUT,client.BUILD=OUT,BUILD
    argv=sys.argv;sys.argv=[str(client.__file__)]
    try:client.main()
    finally:sys.argv=argv
    assert hashes()==sources
    save('build.json',{'sources':sources,'binaries':{n:base.digest(BUILD/'bin'/n) for n in FILES}})

def prepare():
    checks,built=read('checks.json'),read('build.json')
    assert checks['passed'] and checks['sources']==built['sources']==hashes()
    assert checks['log']==base.digest(OUT/'result.log')
    assert checks['zero_delay_log']==base.digest(OUT/'zero_delay.log')
    for n,h in built['binaries'].items():assert base.digest(BUILD/'bin'/n)==h,n
    deps,count=base.verify_imports(('freelancer.exe',))
    guards={str(GAME/'bin'/n):base.digest(GAME/'bin'/n) for n in
        ('Server.dll','Server.pdb','RP9.dll','RP9.pdb','Common.dll','Shading.dll','Content.dll','nomad_legacy_engine.ini')}
    for d in ('DATA_EXTRA/SHADERS','DATA_EXTRA/VOLUMETRIC'):
        for p in (GAME/d).rglob('*'):
            if p.is_file():guards[str(p)]=base.digest(p)
    # Guard the just-installed asteroid rollout, including unchanged planetary rings.
    previous=json.loads((ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/pythonlancer/installation.json').read_text())
    for p in previous['guards']:
        if '/data/' in p.lower().replace('\\','/'):guards[p]=base.digest(Path(p))
    for n in previous['data_files']:guards[str(GAME/'DATA'/n)]=base.digest(GAME/'DATA'/n)
    save('install.json',{'installed':False,'game_launched':False,'data_changed':False,'shader_cache_changed':False,
        'sources':hashes(),'checks':base.digest(OUT/'checks.json'),'build':base.digest(OUT/'build.json'),
        'guards':guards,'dependencies':deps,'verified_imports':count,
        'embedded_bytes':base.verify_resource(BUILD/'bin/freelancer.exe'),
        'files':{n:{'before':base.digest(GAME/'bin'/n),'after':built['binaries'][n]} for n in FILES}})
    print(f'Ready: client + symbols; {count} imports; asteroid rollout, atmosphere, rays and DATA preserved',flush=True)

def install():
    base.idle();plan=read('install.json');assert not plan['installed']
    assert plan['sources']==hashes() and plan['checks']==base.digest(OUT/'checks.json') and plan['build']==base.digest(OUT/'build.json')
    for p,h in plan['guards'].items():assert base.digest(Path(p))==h,p
    for n,h in plan['dependencies'].items():assert base.digest(GAME/'bin'/n)==h,n
    old={};new={};written=[]
    for n,v in plan['files'].items():
        p=base.safe(GAME/'bin'/n,GAME/'bin');s=base.safe(BUILD/'bin'/n,BUILD)
        assert base.digest(p)==v['before'] and base.digest(s)==v['after'],n
        old[p]=p.read_bytes();new[p]=s.read_bytes()
    base.idle()
    try:
        for p,content in new.items():
            with p.open('wb') as f:written.append(p);f.write(content)
        for n,v in plan['files'].items():assert base.digest(GAME/'bin'/n)==v['after'],n
        for p,h in plan['guards'].items():assert base.digest(Path(p))==h,p
        base.verify_resource(GAME/'bin/freelancer.exe')
    except BaseException:
        for p in reversed(written):p.write_bytes(old[p])
        raise
    old.clear();new.clear();plan['installed']=True;save('install.json',plan)
    pending=[]
    for directory in (BUILD,PROBE):
        for path,dirs,names in os.walk(base.safe(directory,OUT),followlinks=False):
            for n in dirs:base.safe(Path(path)/n,directory)
            for n in names:
                p=base.safe(Path(path)/n,directory)
                remove=p.suffix.lower() not in ('.log','.json','.def') if directory==BUILD else p.suffix.lower() in ('.exe','.obj','.pdb','.lib','.exp','.ilk')
                if remove:s=p.stat();pending.append((p,s.st_size,s.st_mtime_ns))
    total=0
    for p,size,mtime in pending:
        s=p.stat();assert(s.st_size,s.st_mtime_ns)==(size,mtime);p.unlink();total+=size
    plan['cleaned_bytes']=total;save('install.json',plan)
    print(f'Installed/hash verified; {total/1024**2:.1f} MiB task binaries cleaned; no game launch',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('check','build','prepare','install'))
    globals()[parser.parse_args().action]()
