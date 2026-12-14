"""Roll out OM15's procedural asteroid density; planetary rings remain untouched."""
from pathlib import Path
from collections import Counter
import argparse, ast, difflib, importlib.util, json, os, re, subprocess, sys
import numpy as np
from audit_native_asteroid_world import registered_systems
from native_asteroid_lods import sections
from check_native_asteroid_lods import load_levels
from build_asteroid_lods import fnv
from install_native_asteroid_om15 import folder

ROOT=Path(__file__).resolve().parents[2]
GAME=Path('D:/Games/FL_MOD'); PL=GAME/'Assets/Pythonlancer'
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/pythonlancer'
BUILD=OUT/'build'; STAGE=OUT/'stage'
HEADER=ROOT/'src/include/pythonlancer_asteroid_fields.inl'
GENERATOR=PL/'universe/content/asteroid_definition.py'
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT,base.BUILD=OUT,BUILD
import check_asteroid_fields as lifecycle
SOURCES=tuple(lifecycle.SOURCES)+('src/include/pythonlancer_asteroid_fields.inl',
    'src/freelancer/Client/asteroid_decor_data.h','tools/nebula_control/pythonlancer_density.py')
FILES=('Server.dll','Server.pdb','freelancer.exe','freelancer.pdb')

def norm(s):return s.replace('\\','/').lower()
def read(p):return json.loads(p.read_text())
def save(name,v):
    OUT.mkdir(parents=True,exist_ok=True);(OUT/name).write_text(json.dumps(v,indent=2))
def hashes():return {p:base.digest(ROOT/p) for p in SOURCES}
def matches(values):
    for p,h in values.items():assert base.digest(Path(p))==h,p

def prepare_content():
    inputs={};payload={};models={}
    def parse(p):
        inputs[str(p)]=base.digest(p)
        return list(sections(p.read_bytes().decode('cp1251')))
    launch=parse(GAME/'bin/freelancer.ini');active={};registry={}
    for _,v,_ in launch:
        for rel in v.get('universe',[]):
            for k,z,_ in parse(GAME/'DATA'/norm(rel)):
                if k=='system':active[z['nickname'][0].lower()]=GAME/'DATA/UNIVERSE'/norm(z['file'][0])
        for rel in v.get('solar',[])+v.get('asteroids',[]):
            for k,z,_ in parse(GAME/'DATA'/norm(rel)):
                if 'nickname' in z and 'da_archetype' in z:registry[z['nickname'][0].lower()]=z
    declared=registered_systems()
    for p in (GENERATOR,PL/'universe/system.py',PL/'universe/sirius.py',PL/'tools/data_folder.py',PL/'universe/systems/tau29.py'):
        inputs[str(p)]=base.digest(p)
    source=GENERATOR.read_bytes();newline='\r\n' if b'\r\n' in source else '\n'
    text=source.decode('utf-8');ns={}
    tree=ast.parse(text)
    # Execute only the pure converter, not the universe generator.
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name=='_convert_server_field':
            exec(compile(ast.Module(body=[node],type_ignores=[]),str(GENERATOR),'exec'),ns)
    convert=ns['_convert_server_field']
    decor=read(ROOT/'out/graphics_settings/nebula_asteroid_mesh/lod/decor/geometry.json')['models']
    def model(rel):
        rel=norm(rel)
        if rel in models:return models[rel]
        p=GAME/'DATA'/rel;inputs[str(p)]=base.digest(p)
        _,_,parts=load_levels(p)
        assert len(parts)==1 and len(parts[0]['levels'][0])==1,rel
        g=parts[0]['levels'][0][0]
        corners=np.ascontiguousarray(g['corners'].reshape(-1,g['corners'].shape[-1])[:,:8],dtype='<f4')
        result={'fingerprint':hex(fnv(corners.tobytes())),
            'radius':float(np.linalg.norm(corners[:,:3],axis=1).max()),'levels':len(parts[0]['levels'])}
        models[rel]=result;return result
    eligible=[];excluded=[]
    for name,path in active.items():
        raw=parse(path);zones={z['nickname'][0].lower():z for k,z,_ in raw if k=='zone'}
        for kind,v,_ in raw:
            if kind!='asteroids':continue
            rel=norm(v['file'][0]);p=GAME/'DATA'/rel;field=parse(p)
            d=[z for k,z,_ in field if k=='dynamicasteroids'];s=[z for k,z,_ in field if k=='serverdynamicasteroids']
            zone=v['zone'][0];z=zones[zone.lower()];names=[q['asteroid'][0].lower() for q in d]
            ring=('ring' in zone.lower() or z.get('shape',[''])[0].lower()=='ring' or
                any('_ring_' in n for n in names) or any(float(q.get('band_thickness',['0'])[0])>0 for q in d))
            reason=('planetary ring' if ring else 'outside ordinary Pythonlancer systems' if
                name not in declared or declared[name]['root']!='SYSTEMS_MOD' else
                'no dynamic rocks' if not d else 'ship debris' if any('debris' in n for n in names) else
                'authored non-generated client field' if not s and not rel.startswith('solar/asteroids_mod/generated/') else
                'cube geometry' if any(q for k,q,_ in field if k=='cube') else '')
            row={'system':name,'zone':zone,'file':rel}
            if reason:excluded.append(dict(row,reason=reason));continue
            assert 1<=len(d)<=4,(rel,len(d))
            if not s:
                before=p.read_bytes();after=convert(before.decode('cp1251'),names).encode('cp1251')
                payload[rel]=after;field=list(sections(after.decode('cp1251')))
                d=[q for k,q,_ in field if k=='dynamicasteroids'];s=[q for k,q,_ in field if k=='serverdynamicasteroids']
                assert len(s)==len(d)
                # Only legacy counts and appended server recipes may differ.
                old=list(sections(before.decode('cp1251')))
                for (k,a,_),(j,b,_) in zip(old,[q for q in field if q[0]!='serverdynamicasteroids']):
                    assert k==j
                    if k=='dynamicasteroids':a=dict(a,count=['0'])
                    assert a==b,(rel,k)
            assert len(d)==len(s) and all(q['count']==['0'] for q in d)
            pairs=[]
            for visual,physical in zip(d,s):
                a=registry[visual['asteroid'][0].lower()];b=registry[physical['asteroid'][0].lower()]
                assert b['type'][0].lower()=='server_asteroid'
                ap,bp=norm(a['da_archetype'][0]),norm(b['da_archetype'][0])
                ma,mb=model(ap),model(bp)
                assert ma['fingerprint']==mb['fingerprint'],(ap,bp)
                assert ma['fingerprint']==decor[ap]['fingerprint'],ap
                assert [norm(x) for x in a.get('material_library',[])]==[norm(x) for x in b.get('material_library',[])]
                for mat in a.get('material_library',[]):inputs[str(GAME/'DATA'/norm(mat))]=base.digest(GAME/'DATA'/norm(mat))
                sur=(GAME/'DATA'/bp).with_suffix('.sur');inputs[str(sur)]=base.digest(sur)
                pairs.append({'visual':visual['asteroid'][0],'physical':physical['asteroid'][0],'model':ap})
            exclusions=[x for k,q,_ in field if k=='exclusion zones' for x in q.get('exclusion',[])]
            assert all(e.lower() in zones for e in exclusions),rel
            eligible.append(dict(row,models=pairs,exclusions=exclusions))
    # The protocol/cache is keyed by zone. Old Upsilon fields deliberately share
    # a zone but use different recipes; retain their spawner and increase its
    # population instead of overwriting the first recipe with the second.
    counts=Counter((r['system'],r['zone']) for r in eligible)
    legacy_boost=[]
    for row in eligible[:]:
        if counts[(row['system'],row['zone'])]==1:continue
        rel=row['file'];raw=(GAME/'DATA'/rel).read_bytes().decode('cp1251');changes=[]
        for kind,v,match in reversed(list(sections(raw))):
            if kind!='serverdynamicasteroids':continue
            old=int(v['count'][0]);new=min(256,old*2)
            body,n=re.subn(r'(?mi)^(count\s*=\s*)\d+',lambda m:m[1]+str(new),match[0])
            assert n==1 and new>old,(rel,old,new)
            raw=raw[:match.start()]+body+raw[match.end():]
            changes.append({'archetype':v['asteroid'][0],'before':old,'after':new})
        payload[rel]=raw.encode('cp1251')
        eligible.remove(row);legacy_boost.append(dict(row,counts=list(reversed(changes))))
        excluded.append(dict(row,reason='shared-zone legacy spawner; population increased separately'))
    # Never change a resource shared with a protected/ring field.
    assert not set(payload)&{r['file'] for r in excluded if not r['reason'].startswith('shared-zone')}
    assert all(not ('ring' in r['zone'].lower()) for r in eligible)
    # Persist the extra generated normal fields; Tau29's ring is an explicit exception.
    pattern=r'(?m)^_SERVER_ASTEROID_SYSTEMS = ([^\r\n]+)'
    scope=set(ast.literal_eval(re.search(pattern,text)[1]))|{'tau29','om11'}
    updated=re.sub(pattern,lambda _: '_SERVER_ASTEROID_SYSTEMS = '+repr(tuple(sorted(scope))),text)
    anchor='    scale = 2 if str(system.NAME).lower() in (\'sig8\', \'om15\') else 1'
    assert updated.count(anchor)==1
    guard="    # Planetary rings retain their authored client population and thin slab."+newline+"    import re"+newline+"    if re.search(r'(?im)^\\s*asteroid\\s*=\\s*ast_tau29_ring_', content):"+newline+"        return content"+newline
    updated=updated.replace(anchor,guard+anchor);compile(updated,str(GENERATOR),'exec')
    STAGE.mkdir(parents=True,exist_ok=True)
    (STAGE/'asteroid_definition.py').write_bytes(updated.encode('utf-8'))
    data=folder(STAGE)
    for rel,content in payload.items():data.sync_data_file(rel,content)
    (OUT/'generator.patch').write_text(''.join(difflib.unified_diff(text.splitlines(True),updated.splitlines(True),fromfile=str(GENERATOR),tofile=str(GENERATOR))),encoding='utf-8')
    for rel,content in payload.items():
        (OUT/(Path(rel).stem+'.patch')).write_text(''.join(difflib.unified_diff((GAME/'DATA'/rel).read_bytes().decode('cp1251').splitlines(True),content.decode('cp1251').splitlines(True),fromfile=rel,tofile=rel)))
    pairs=sorted({(r['system'],r['zone']) for r in eligible})
    HEADER.write_text('// Audited ordinary Pythonlancer fields; planetary rings are excluded.\n// Regenerate with tools/nebula_control/pythonlancer_density.py prepare-content.\n'+
        ''.join('{id('+json.dumps(s)+'),id('+json.dumps(z)+')},\n' for s,z in pairs))
    report={'passed':True,'fields':eligible,'legacy_boost':legacy_boost,'excluded':excluded,'models':models,'inputs':inputs,
        'data_files':{n:{'before':base.digest(GAME/'DATA'/n),'after':base.digest(STAGE/'DATA'/n)} for n in payload},
        'generator':{'before':base.digest(GENERATOR),'after':base.digest(STAGE/'asteroid_definition.py')},
        'header':base.digest(HEADER)}
    save('audit.json',report)
    print(f'PASS {len(eligible)} procedural fields / {len({r["system"] for r in eligible})} systems, {len(legacy_boost)} shared-zone population boosts; {len(models)} models; {len(payload)} field edits; rings excluded',flush=True)

def build():
    import build_asteroid_fields as b
    lifecycle.OUT=OUT;lifecycle.SOURCES=SOURCES
    b.OUT,b.BUILD=OUT,BUILD;b.main()

def check():
    lifecycle.OUT=OUT;lifecycle.SOURCES=SOURCES;lifecycle.main()
    audit=read(OUT/'audit.json');matches(audit['inputs'])
    assert audit['header']==base.digest(HEADER)
    # Compile actual client/server scope against every selected and rejected field.
    probe=OUT/'scope_probe';probe.mkdir(parents=True,exist_ok=True)
    code='#include <cassert>\n#include <cstdio>\n#include "procedural_asteroids.h"\nunsigned id(char const* s){unsigned h=0;while(*s){unsigned c=*s++;if(c>=65&&c<=90)c+=32;h=h*31+c;}return h;}\nint main(){\n'
    for enabled,rows in ((True,audit['fields']),(False,audit['excluded'])):
        for r in rows:
            code+='assert('+('' if enabled else '!')+'ProceduralAsteroids::EnabledField(id('+json.dumps(r['system'])+'),id('+json.dumps(r['zone'])+'),id));\n'
    code+='puts("PASS every audited field scope; all planetary rings and unrelated fields excluded");}\n'
    (probe/'scope.cpp').write_text(code)
    compiler,env=base.compiler_env()
    for label,args in [('scope_build',[str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/EHsc','/I'+str(ROOT/'src/include'),'scope.cpp','/Fescope.exe']),('scope',[str(probe/'scope.exe')])]:
        r=subprocess.run(args,cwd=probe,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (OUT/(label+'.log')).write_bytes(r.stdout);print(r.stdout.decode(errors='replace')[-1500:],flush=True);r.check_returncode()
    # Exercise the new generator scope without importing/generating the universe.
    ns={};tree=ast.parse((STAGE/'asteroid_definition.py').read_bytes())
    for node in tree.body:
        if (isinstance(node,ast.FunctionDef) and node.name in ('_convert_server_field','_server_world_field') or
            isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id.startswith('_SERVER_ASTEROID_') for t in node.targets)):
            exec(compile(ast.Module(body=[node],type_ignores=[]),str(GENERATOR),'exec'),ns)
    from types import SimpleNamespace as Obj
    for r in audit['fields']:
        if r['file'] not in audit['data_files']:continue
        field=Obj(system=Obj(NAME=r['system'],SYSTEMS_ROOT='SYSTEMS_MOD',IS_STORY=False))
        raw=(GAME/'DATA'/r['file']).read_bytes().decode('cp1251')
        assert ns['_server_world_field'](field,raw).encode('cp1251')==(STAGE/'DATA'/r['file']).read_bytes()
    for r in audit['excluded']:
        if r['reason']!='planetary ring':continue
        field=Obj(system=Obj(NAME=r['system'],SYSTEMS_ROOT='SYSTEMS_MOD',IS_STORY=False))
        raw=(GAME/'DATA'/r['file']).read_bytes().decode('cp1251')
        assert ns['_server_world_field'](field,raw)==raw,r
    for r in audit['legacy_boost']:
        before=list(sections((GAME/'DATA'/r['file']).read_bytes().decode('cp1251')))
        after=list(sections((STAGE/'DATA'/r['file']).read_bytes().decode('cp1251')))
        assert len(before)==len(after)
        for (k,a,_),(j,b,_) in zip(before,after):
            assert k==j
            if k=='serverdynamicasteroids':
                assert int(b['count'][0])==min(256,2*int(a['count'][0]))
                a=dict(a);b=dict(b);a.pop('count');b.pop('count')
            assert a==b,(r['file'],k)
    built=read(OUT/'build.json');assert built['sources']==hashes()
    save('checks.json',{'passed':True,'sources':hashes(),'audit':base.digest(OUT/'audit.json'),
        'build':base.digest(OUT/'build.json'),'binaries':built['binaries']})
    print('PASS matching native/decorative LOD0, embedded LODs, generator conversions, planetary ring preservation',flush=True)

def prepare():
    audit=read(OUT/'audit.json');checks=read(OUT/'checks.json')
    assert checks['passed'] and checks['sources']==hashes() and checks['audit']==base.digest(OUT/'audit.json')
    matches(audit['inputs']);deps,count=base.verify_imports(('Server.dll','freelancer.exe'))
    guards=dict(audit['inputs'])
    for rel in audit['data_files']:del guards[str(GAME/'DATA'/rel)]
    del guards[str(GENERATOR)]
    for name in ('Common.dll','RP9.dll','RP9.pdb','Shading.dll','Content.dll','nomad_legacy_engine.ini'):
        guards[str(base.GAME/name)]=base.digest(base.GAME/name)
    for d in ('DATA_EXTRA/SHADERS','DATA_EXTRA/VOLUMETRIC'):
        for p in (GAME/d).rglob('*'):
            if p.is_file():guards[str(p)]=base.digest(p)
    save('installation.json',{'installed':False,'game_launched':False,'sources':hashes(),'guards':guards,
        'dependencies':deps,'verified_imports':count,'checks':base.digest(OUT/'checks.json'),
        'embedded_bytes':base.verify_resource(BUILD/'bin/freelancer.exe'),
        'files':{n:{'before':base.digest(base.GAME/n),'after':base.digest(BUILD/'bin'/n)} for n in FILES},
        'data_files':audit['data_files'],'generator':audit['generator']})
    print('Ready: client/Server with symbols, 9 generated normal fields, 4 legacy population boosts and generator scope; planetary rings guarded',flush=True)

def install():
    base.idle();plan=read(OUT/'installation.json');assert not plan['installed']
    assert plan['sources']==hashes() and plan['checks']==base.digest(OUT/'checks.json')
    matches(plan['guards']);matches({str(base.GAME/n):h for n,h in plan['dependencies'].items()})
    entries=[(base.GAME/n,BUILD/'bin'/n,v,None) for n,v in plan['files'].items()]
    entries += [(GAME/'DATA'/n,STAGE/'DATA'/n,v,n) for n,v in plan['data_files'].items()]
    entries += [(GENERATOR,STAGE/'asteroid_definition.py',plan['generator'],None)]
    old={};written=[];data=folder(GAME)
    for p,s,v,rel in entries:
        assert base.digest(p)==v['before'] and base.digest(s)==v['after'],p
        old[p]=p.read_bytes()
    base.idle()
    try:
        for p,s,v,rel in entries:
            written.append((p,rel))
            if rel:data.sync_data_file(rel,s.read_bytes())
            else:p.write_bytes(s.read_bytes())
        for p,s,v,rel in entries:assert base.digest(p)==v['after'],p
        matches(plan['guards']);base.verify_resource(base.GAME/'freelancer.exe')
    except BaseException:
        for p,rel in reversed(written):
            if rel:data.sync_data_file(rel,old[p])
            else:p.write_bytes(old[p])
        raise
    old.clear();plan['installed']=True;save('installation.json',plan)
    pending=[]
    for directory in (BUILD,OUT/'probe',OUT/'client_probe',OUT/'scope_probe'):
        for path,children,names in os.walk(base.safe(directory,OUT),followlinks=False):
            for child in children:base.safe(Path(path)/child,directory)
            for name in names:
                p=base.safe(Path(path)/name,directory)
                remove=(p.suffix.lower() not in ('.log','.json','.def') if directory==BUILD else
                    p.suffix.lower() in ('.exe','.dll','.pdb','.obj','.lib','.exp','.ilk','.pch','.res'))
                if remove:
                    s=p.stat();pending.append((p,s.st_size,s.st_mtime_ns))
    total=0
    for p,size,mtime in pending:
        s=p.stat();assert(s.st_size,s.st_mtime_ns)==(size,mtime)
        p.unlink();total+=size
    plan['cleaned_bytes']=total;save('installation.json',plan)
    print(f'Installed/hash verified; {total/1024**2:.1f} MiB build/probe binaries cleaned; no game launch',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare-content','build','check','prepare','install'))
    args=parser.parse_args();globals()[args.action.replace('-','_')]()
