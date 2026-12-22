"""Audit/build/install object fog for all nebula sources, including Pythonlancer."""
from pathlib import Path
import argparse, json, os, shutil, subprocess, sys
import audit_native_asteroid_world as inventory
from native_asteroid_lods import sections

ROOT=Path(__file__).resolve().parents[2]
GAME=Path('D:/Games/FL_MOD');PL=GAME/'Assets/Pythonlancer'
OUT=ROOT/'out/graphics_settings/nebula_object_fog/all_nebulae';BUILD=OUT/'build';PROBE=OUT/'probe'
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT,base.BUILD=OUT,BUILD
FILES=('freelancer.exe','freelancer.pdb')
SOURCES=tuple(sorted({p.relative_to(ROOT).as_posix()
    for folder in ('src/freelancer','src/include') for p in (ROOT/folder).rglob('*')
    if p.suffix.lower() in ('.h','.cpp','.inl','.rc','.vcxproj')
} | {'tools/nebula_control/pythonlancer_fog.py','tools/nebula_control/pythonlancer_fog_cases.inl',
     'tools/nebula_control/all_nebula_fade_cases.inl'}))

def hashes():return {n:base.digest(ROOT/n) for n in SOURCES}
def norm(value):return value.replace('\\','/').lower()

def audit():
    OUT.mkdir(parents=True,exist_ok=True);inputs={}
    def parse(path):
        inputs[str(path)]=base.digest(path)
        return list(sections(path.read_text(encoding='cp1251')))
    declared=inventory.registered_systems()
    for rel in ('universe/system.py','universe/sirius.py','universe/content/zones.py','tools/data_folder.py','managers/universe.py'):
        inputs[str(PL/rel)]=base.digest(PL/rel)
    zones=(PL/'universe/content/zones.py').read_text()
    assert "ROOT_FOLDER = 'NEBULA_MOD'" in zones and "GENERATED_NEBULA_SUBFOLDER = 'GENERATED'" in zones
    assert "return f'gen_{self.get_zone_base_alias()}'" in zones
    launch=parse(GAME/'bin/freelancer.ini');active={}
    for _,values,_ in launch:
        for rel in values.get('universe',[]):
            for kind,v,_ in parse(GAME/'DATA'/norm(rel)):
                if kind=='system':active[v['nickname'][0].lower()]=GAME/'DATA/UNIVERSE'/norm(v['file'][0])
    used={};other=[];generated={}
    for name,path in active.items():
        for kind,v,_ in parse(path):
            if kind!='nebula':continue
            file=norm(v['file'][0]);nebula=GAME/'DATA'/file
            if file.startswith('solar/nebula_mod/generated/gen_'):
                assert name in declared,('Generated nebula outside Pythonlancer registry',name,file)
                used.setdefault(file,[]).append({'system':name,'zone':v.get('zone',[''])[0]})
            else:
                raw=parse(nebula)
                other.append({'system':name,'file':file,'fog':next((v for k,v,_ in raw if k=='fog'),{})})
    for path in sorted((GAME/'DATA/SOLAR/NEBULA_MOD/GENERATED').glob('*.ini')):
        raw=parse(path);fog=next((v for k,v,_ in raw if k=='fog'),{})
        file=norm(str(path.relative_to(GAME/'DATA')))
        assert file.startswith('solar/nebula_mod/generated/gen_'),file
        generated[file]={'uses':used.get(file,[]),'fog':fog}
    assert used.keys()<=generated.keys(),used.keys()-generated.keys()
    for folder in (GAME/'DATA_EXTRA/SHADERS',GAME/'DATA_EXTRA/VOLUMETRIC'):
        for path in folder.rglob('*'):
            if path.is_file() and path.suffix.lower() in ('.ini','.hlsl','.hlsli'):inputs[str(path)]=base.digest(path)
    result={'passed':True,'generated':generated,'referenced_files':len(used),
        'systems':sorted({v['system'] for entries in used.values() for v in entries}),
        'other_nebulae':other,'inputs':inputs,'tool':base.digest(Path(__file__))}
    (OUT/'audit.json').write_text(json.dumps(result,indent=2))
    print(f'Audit: {len(generated)} generated files, {len(used)} referenced in {len(result["systems"])} systems; {len(other)} other nebula instances also included',flush=True)
    print('Systems:',', '.join(result['systems']),flush=True)
    return result

def build():
    free=shutil.disk_usage(ROOT).free
    print(f'Free disk space: {free/1024**3:.1f} GiB',flush=True)
    assert free>4*1024**3,'Insufficient free disk space'
    audit();sources=hashes()
    import build_asteroid_tooltip as client
    client.OUT,client.BUILD=OUT,BUILD
    argv=sys.argv;sys.argv=[str(client.__file__)]
    try:client.main()
    finally:sys.argv=argv
    assert hashes()==sources
    (OUT/'build.json').write_text(json.dumps({'sources':sources,'binaries':{n:base.digest(BUILD/'bin'/n) for n in FILES}},indent=2))

def check():
    import check_physical_asteroid_fog as queue
    sys.path.insert(0,str(ROOT/'tools/physics'))
    from check_gravity import function
    PROBE.mkdir(parents=True,exist_ok=True)
    data=json.loads((OUT/'audit.json').read_text())
    stub=queue.STUB.replace('unsigned NebulaFogShapeScope(FNebulaEffect const* n = nullptr){return trial&&n?512:0;}','')
    stub=stub.replace('unsigned DrawStateA=','unsigned get_id(){return 0;} unsigned DrawStateA=')
    stub+='''
int quality=3;bool fogEnabled=true,paintEnabled=true,compositeEnabled=true;
namespace GraphicsSettings {enum {Nebulae};int Get(int){return quality;}}
int NomadConfigInt(char const*,char const* key,int value){
 if(!strcmp(key,"nebula_object_fog_shape_test"))return int(fogEnabled);
 if(!strcmp(key,"nebula_asteroid_fog_paint_test"))return int(paintEnabled);
 if(!strcmp(key,"nebula_object_composite_test"))return int(compositeEnabled);
 return value;}
bool IsPlayerShipId(unsigned){return false;}bool G_SimplifyNebulaObjects=true;
struct Entry {FNebulaEffect const* Nebula;void const* RingOwner=nullptr;bool RetailExclusionFog=false;};
std::vector<Entry> GNebulae;
namespace NebulaVolume {bool UsesMaterialFog(FNebulaEffect const*);bool UsesObjectFogShape(FNebulaEffect const*);bool UsesPaintedAsteroidFog(FNebulaEffect const*);}
'''
    policy='src/freelancer/Client/nebula_fog_shape.h';target='src/freelancer/Client/space_scene_obj_draw.cpp'
    code='#include <vector>\n#include <initializer_list>\n#include "nebula_source_policy.h"\n'+stub
    code+=function('src/freelancer/Client/nebula_volume.cpp','bool NebulaVolume::UsesMaterialFog(')
    code+=function('src/freelancer/Client/nebula_volume.cpp','bool NebulaVolume::UsesObjectFogShape(')
    code+=function('src/freelancer/Client/nebula_volume.cpp','bool NebulaVolume::UsesPaintedAsteroidFog(')
    code+=function('src/freelancer/Client/nebula_volume.cpp','float NebulaVolume::SolarMaterialFogEnd(')
    code+=function(policy,'inline unsigned NebulaFogShapeScope(')+function(policy,'inline bool NebulaFogSolarHull(')
    for signature in ('void StarSysApplyObjectLighting(','void GameobjUpdateDrawLighting(','void EnqueueObject(','bool NativeNebulaObject('):code+=function(target,signature)
    fade=(ROOT/'tools/nebula_control/all_nebula_fade_cases.inl').read_text()
    stub,cases=fade.split('// PRODUCTION_BEGIN_OBJECT_FADE\n')
    code+=stub+function('src/freelancer/Client/nebula_volume.cpp','void NebulaVolume::BeginObjectFade(')+cases
    paths=list(data['generated']);negative=sorted({v['file'] for v in data['other_nebulae']})
    code+='\nconst char* Generated[]={'+','.join(json.dumps(n) for n in paths)+'};\n'
    code+='const char* Other[]={'+','.join(json.dumps(n) for n in negative)+'};\n'
    code+=(ROOT/'tools/nebula_control/pythonlancer_fog_cases.inl').read_text()
    source=PROBE/'policy.cpp';source.write_text(code)
    compiler,env=base.compiler_env();exe=PROBE/'policy.exe'
    command=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/DFREELANCER_RP9',
        '/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'src/freelancer/Client'),str(source),
        '/Fo'+str(PROBE/'policy.obj'),'/Fe'+str(exe)]
    for name,cmd in [('compile',command),('enabled',[str(exe)]),('disabled',[str(exe),'disabled']),
                     ('paint_disabled',[str(exe),'paint_disabled']),('composite_disabled',[str(exe),'composite_disabled'])]:
        log=OUT/(name+'.log')
        with log.open('wb') as f:r=subprocess.run(cmd,cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print(log.read_text(errors='replace')[-2200:],flush=True);r.check_returncode()
    built=json.loads((OUT/'build.json').read_text());assert built['sources']==hashes()
    for n,h in built['binaries'].items():assert base.digest(BUILD/'bin'/n)==h,n
    for n,h in data['inputs'].items():assert base.digest(Path(n))==h,n
    checks={**built,'passed':True,'audit_sha256':base.digest(OUT/'audit.json'),
        'tools':{str(p.relative_to(ROOT)):base.digest(p) for p in (Path(__file__),ROOT/'tools/nebula_control/pythonlancer_fog_cases.inl',
            ROOT/'tools/nebula_control/check_physical_asteroid_fog.py',ROOT/'tools/physics/check_gravity.py')},
        'logs':{n:base.digest(OUT/(n+'.log')) for n in ('enabled','disabled','paint_disabled','composite_disabled')}}
    (OUT/'checks.json').write_text(json.dumps(checks,indent=2));print('PASS all nebula sources, medium/high gates, composite/fallback routes, fog range, queue order and unchanged DATA/cloud shaders')

def prepare():
    checks=json.loads((OUT/'checks.json').read_text());assert checks['passed'] and checks['sources']==hashes()
    assert base.digest(OUT/'audit.json')==checks['audit_sha256']
    deps,count=base.verify_imports(('freelancer.exe',))
    guards={str(base.GAME/n):base.digest(base.GAME/n) for n in ('Common.dll','RP9.dll','RP9.pdb','Shading.dll','Content.dll','Server.dll','nomad_legacy_engine.ini')}
    guards.update(json.loads((OUT/'audit.json').read_text())['inputs'])
    plan={'installed':False,'game_launched':False,'data_changed':False,'cache_cleared':False,
        'checks_sha256':base.digest(OUT/'checks.json'),'sources':checks['sources'],'guards':guards,
        'dependencies':deps,'verified_imports':count,'embedded_bytes':base.verify_resource(BUILD/'bin/freelancer.exe'),
        'tool_sha256':base.digest(Path(__file__)),
        'files':{n:{'before':base.digest(base.GAME/n),'after':base.digest(BUILD/'bin'/n)} for n in FILES}}
    (OUT/'install.json').write_text(json.dumps(plan,indent=2));print(f'Ready: client + symbols, {count} imports verified; source nebula DATA and shaders preserved')

def install():
    base.idle();plan=json.loads((OUT/'install.json').read_text());assert not plan['installed']
    assert base.digest(Path(__file__))==plan['tool_sha256'] and hashes()==plan['sources']
    assert base.digest(OUT/'checks.json')==plan['checks_sha256']
    for n,h in plan['guards'].items():assert base.digest(Path(n))==h,n
    for n,h in plan['dependencies'].items():assert base.digest(base.GAME/n)==h,n
    cleanup=[]
    for folder in (BUILD,PROBE):
        for directory,dirs,names in os.walk(base.safe(folder,OUT),followlinks=False):
            for n in dirs:base.safe(Path(directory)/n,folder)
            for n in names:
                p=base.safe(Path(directory)/n,folder)
                remove=p.suffix.lower() not in ('.log','.json','.def') if folder==BUILD else p.suffix.lower() in ('.exe','.obj','.pdb','.lib','.exp','.ilk')
                if remove:s=p.stat();cleanup.append((p,s.st_size,s.st_mtime_ns))
    before={};after={};written=[]
    for n in FILES:
        target=base.safe(base.GAME/n,base.GAME);source=base.safe(BUILD/'bin'/n,BUILD)
        assert base.digest(target)==plan['files'][n]['before'] and base.digest(source)==plan['files'][n]['after'],n
        before[target]=target.read_bytes();after[target]=source.read_bytes()
    base.idle()
    try:
        for p,content in after.items():
            with p.open('wb') as f:written.append(p);f.write(content)
        for n,h in plan['guards'].items():assert base.digest(Path(n))==h,n
        for n,item in plan['files'].items():assert base.digest(base.GAME/n)==item['after'],n
        base.verify_resource(base.GAME/'freelancer.exe')
    except BaseException:
        for p in reversed(written):p.write_bytes(before[p])
        raise
    before.clear();after.clear();plan['installed']=True;(OUT/'install.json').write_text(json.dumps(plan,indent=2))
    total=0
    for p,size,mtime in cleanup:
        base.safe(p,OUT);s=p.stat();assert (s.st_size,s.st_mtime_ns)==(size,mtime),p
        p.unlink();total+=size
    plan['cleaned_bytes']=total;(OUT/'install.json').write_text(json.dumps(plan,indent=2))
    print(f'Installed/hash-verified object fog for all nebulae; cleaned {total/1024**2:.1f} MiB; no game launch')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('audit','build','check','prepare','install'))
    args=parser.parse_args()
    sys.path.insert(0,str(ROOT/'tools/graphics_settings'))
    import audit_render as hidden
    hidden.OUT=OUT;hidden.run_hidden(args.action,__file__)
    globals()[args.action]()
