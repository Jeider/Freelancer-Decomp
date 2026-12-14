"""Install the reviewed native LODs as an isolated OM15 content trial.

Shared archetypes/models remain intact. Clone only the six Solar archetypes
actually used in OM15, retaining their collision groups/loadouts/SUR. All DATA
mutation, staging and rollback goes through Pythonlancer DataFolder. No game launch.
"""
from pathlib import Path
import argparse
import collections
import difflib
import importlib.util
import json
import re
import subprocess
import sys

import native_asteroid_lods as a
from check_native_asteroid_lods import load_levels

OUT=a.OUT/'om15_trial'
PLAN=OUT/'installation.json'
SOLAR='solar/solararch.ini'
SYSTEM='universe/systems_mod/omega15/om15.ini'
FIELD='solar/asteroids_mod/generated/om15_ast1_asteroids.ini'
EXPECTED={
    'om15_mineast_super','om15_mineast_super_ultra','om15_mining_asteroid',
    'srv_ast_om15_normal_a','srv_ast_om15_normal_b','srv_ast_om15_normal_c'}
SUFFIX='_lod_om15'

def folder(root):
    spec=importlib.util.spec_from_file_location('om15_data_folder',a.PL/'tools/data_folder.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod.DataFolder(root=root)

def read_json(p):return json.loads(p.read_text(encoding='utf-8'))

def file_hash(p):return a.digest(p.read_bytes()) if p.exists() else None

def safe(path,root):
    path=path.absolute();root=root.resolve()
    assert path.resolve().is_relative_to(root) and path.resolve()!=root,path
    for ancestor in [path,*path.parents]:
        if ancestor==root:break
        assert not ancestor.is_symlink() and not ancestor.is_junction(),ancestor
    return path

def idle():
    tasks=subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    assert not any(b'"'+name+b'"' in tasks for name in
        (b'freelancer.exe',b'flserver.exe',b'freelancer_window.exe')), 'Close the game/server before applying'

def set_value(block,key,value):
    result,n=re.subn(r'(?im)^('+re.escape(key)+r'\s*=\s*)[^\r\n;]+',lambda m:m[1]+value,block)
    assert n==1,(key,n)
    return result

def solar_blocks(text):
    # CollisionGroup headers belong to the preceding Solar. Never copy only the
    # first section of a destructible compound and silently discard its pieces.
    entries=[(v,m) for k,v,m in a.sections(text) if k=='solar']
    blocks={}
    for i,(values,match) in enumerate(entries):
        end=entries[i+1][1].start() if i+1<len(entries) else len(text)
        name=values['nickname'][0]
        if name in blocks:
            # The existing registry contains unrelated duplicate definitions.
            # Preserve them byte-for-byte; only our source/trial names must be unique.
            assert name not in EXPECTED and not name.endswith(SUFFIX),name
            continue
        blocks[name]=(values,text[match.start():end])
    return blocks

def replace_refs(data,section,key,aliases):
    text=data.decode('cp1251');edits=[];counts=collections.Counter()
    for kind,v,m in a.sections(text):
        old=v.get(key,[''])[0]
        if kind==section and old in aliases:
            edits.append((m.start(),m.end(),set_value(m[0],key,aliases[old])));counts[old]+=1
    for lo,hi,replacement in reversed(edits):text=text[:lo]+replacement+text[hi:]
    return text.encode('cp1251'),dict(counts)

def validate_outputs(files,originals,clones,records):
    original=originals[SOLAR].decode('cp1251');solar=files[SOLAR].decode('cp1251')
    assert solar.startswith(original), 'Existing Solar definitions changed'
    before=solar_blocks(original);after=solar_blocks(solar)
    assert set(after)-set(before)==set(clones.values())
    assert len({name.lower() for name in after})==len(after)
    lod_report={}
    for old,new in clones.items():
        ov,ob=before[old];nv,nb=after[new]
        # Gameplay values, source transforms, geometry scale, material/shader
        # identity and all ten collision groups are byte-equivalent.
        restored=set_value(nb,'nickname',old)
        restored=set_value(restored,'DA_archetype',ov['da_archetype'][0])
        restored=set_value(restored,'LODranges',ov['lodranges'][0])
        if 'minspeclod' not in ov:restored=re.sub(r'(?im)^MinSpecLOD = 0\r?\n','',restored)
        assert restored.rstrip()==ob.rstrip(),old
        ranges=[float(x.strip()) for x in nv['lodranges'][0].split(',')]
        model=nv['da_archetype'][0].replace('\\','/').lower()
        r=records[model]
        assert len(ranges)==len(r['levels'])+1<=8 and ranges==sorted(ranges)
        assert ranges[-1]==float(ov['lodranges'][0].split(',')[-1])
        groups_before=[v for k,v,_ in a.sections(ob) if k=='collisiongroup']
        groups_after=[v for k,v,_ in a.sections(nb) if k=='collisiongroup']
        assert groups_before==groups_after
        if 'mineast_super' in old:assert len(groups_after)==10
        # Mirror native selection at each non-empty interval, including the
        # 0.700208 range factor and the final cull. Late zero-width levels stay off.
        actual=[x*.700208 for x in ranges];samples=[]
        for i,(lo,hi) in enumerate(zip(actual,actual[1:])):
            if hi<=lo:continue
            d=(lo+hi)*.5;chosen=next(k for k in range(len(actual)-1) if actual[k]<=d<actual[k+1])
            assert chosen==i
            samples.append(dict(level=i,from_m=round(lo,2),to_m=round(hi,2),vertices=r['vertices'][i],triangles=r['levels'][i]))
        lod_report[new]=dict(intervals=samples,collision_groups=len(groups_after),far_cutoff_preserved=True)
    inverse={v:k for k,v in clones.items()}
    for rel,section,key in [(SYSTEM,'object','archetype'),(FIELD,'serverdynamicasteroids','asteroid')]:
        restored,_=replace_refs(files[rel],section,key,inverse)
        assert restored==originals[rel], 'Non-reference field/system bytes changed'
    # Old client decorations and the procedural seed/model ordering are intact.
    b=[v for k,v,_ in a.sections(originals[FIELD].decode('cp1251')) if k=='dynamicasteroids']
    n=[v for k,v,_ in a.sections(files[FIELD].decode('cp1251')) if k=='dynamicasteroids']
    assert b==n and len(b)==3 and all(v['count']==['0'] for v in n)
    for old,new in zip(
            [v for k,v,_ in a.sections(originals[FIELD].decode('cp1251')) if k=='serverdynamicasteroids'],
            [v for k,v,_ in a.sections(files[FIELD].decode('cp1251')) if k=='serverdynamicasteroids']):
        assert old['seed']==new['seed'] and old['count']==new['count']
    return lod_report

def prepare():
    if PLAN.exists() and read_json(PLAN).get('installed'):
        raise RuntimeError('OM15 trial is already installed; use --verify')
    manifest=read_json(a.OUT/'manifest.json');checks=read_json(a.OUT/'checks.json')
    assert read_json(a.OUT/'package_check.json')['passed']
    live=folder(a.GAME);stage=folder(OUT/'stage');OUT.mkdir(parents=True,exist_ok=True)
    originals={rel:live.data_path(rel).read_bytes() for rel in (SOLAR,SYSTEM,FIELD)}
    arches=solar_blocks(originals[SOLAR].decode('cp1251'))
    seen={v['archetype'][0] for k,v,_ in a.sections(originals[SYSTEM].decode('cp1251')) if k=='object' and
          v.get('archetype',[''])[0].startswith(('om15_mineast_super','om15_mining_asteroid'))}
    seen.update(v['asteroid'][0] for k,v,_ in a.sections(originals[FIELD].decode('cp1251')) if k=='serverdynamicasteroids')
    assert seen==EXPECTED,seen
    aliases={name:name+SUFFIX for name in sorted(seen)}
    assert not (set(aliases.values())&set(arches))
    files={};records={};canonical={};inputs={};blocks=[]
    for old,new in aliases.items():
        values,block=arches[old];source=values['da_archetype'][0].replace('\\','/').lower()
        record=manifest['models'][source];pack=Path(record['path'])
        assert file_hash(pack)==record['sha256']==checks['models'][source]['sha256']
        assert file_hash(live.data_path(source))==record['source_sha256']
        target=str(Path(source).parent/'lod_trial'/Path(source).name).replace('\\','/')
        target_sur=str(Path(target).with_suffix('.sur')).replace('\\','/')
        source_sur=str(Path(source).with_suffix('.sur')).replace('\\','/')
        assert live.data_path(source_sur).is_file(),source_sur
        files[target]=pack.read_bytes();files[target_sur]=live.data_path(source_sur).read_bytes()
        records[target]=dict(record,source_model=source,sur_source=source_sur)
        canonical[source]=dict(staged_path=str(pack),target=target,sha256=record['sha256'])
        inputs[str(pack)]=record['sha256'];inputs[str(live.data_path(source_sur))]=a.digest(files[target_sur])
        inputs[str(live.data_path(source))]=record['source_sha256']
        for p,h in checks['models'][source]['material_hashes'].items():
            assert file_hash(Path(p))==h,p
            inputs[p]=h
        change=next(c for c in manifest['configuration_changes'] if c['nickname']==old)
        assert values['lodranges']==[change['old']]
        block=set_value(block,'nickname',new)
        block=set_value(block,'DA_archetype',target.replace('/','\\'))
        block=set_value(block,'LODranges',change['new'])
        if 'minspeclod' not in values:
            block=re.sub(r'(?im)^(LODranges[^\r\n]*)(\r?\n)',lambda m:m[1]+m[2]+'MinSpecLOD = 0'+m[2],block,count=1)
        blocks.append(block.rstrip()+'\r\n\r\n')
    files[SOLAR]=originals[SOLAR]+b'\r\n; OM15 native asteroid LOD trial - scoped archetypes\r\n'+''.join(blocks).encode('cp1251')
    files[SYSTEM],objects=replace_refs(originals[SYSTEM],'object','archetype',aliases)
    files[FIELD],dynamic=replace_refs(originals[FIELD],'serverdynamicasteroids','asteroid',aliases)
    assert objects=={'om15_mining_asteroid':7,'om15_mineast_super':98,'om15_mineast_super_ultra':14},objects
    assert dynamic=={f'srv_ast_om15_normal_{letter}':1 for letter in 'abc'},dynamic
    assert len(records)==5 and len(files)==13
    intervals=validate_outputs(files,originals,aliases,records)
    # Shared resources stay unchanged, as do executable/shader/fog settings.
    guards={str(live.data_path(rel)):r['source_sha256'] for rel,r in manifest['models'].items()}
    for name in ('freelancer.exe','Common.dll','Server.dll','RP9.dll','Shading.dll','nomad_legacy_engine.ini'):
        p=a.GAME/'bin'/name;guards[str(p)]=file_hash(p)
    for rel in ('data_extra/shaders/asteroid_simple.hlsl','data_extra/shaders/surface_material.hlsl',
                'data/universe/systems_mod/sigma17/sig17.ini'):
        p=a.GAME/rel
        if p.exists():guards[str(p)]=file_hash(p)
    for rel,blob in files.items():
        dest=live.data_path(rel)
        assert rel in originals or not dest.exists(), 'Trial target already exists: '+str(dest)
        stage.sync_data_file(rel,blob)
        assert stage.data_path(rel).read_bytes()==blob
    # Reopen the final staged model files and verify actual per-part LOD counts.
    for target,r in records.items():
        _,_,parts=load_levels(stage.data_path(target));assert len(parts)==len(r['parts'])
        totals=[sum(len(g['corners']) for p in parts for g in p['levels'][level]) for level in range(len(r['levels']))]
        assert totals==r['levels']
        source_parts=a.model(live.data_path(r['source_model']))[2]
        assert [p['name'] for p in parts]==[p['name'] for p in source_parts]
        for p,q in zip(parts,source_parts):
            for g,h in zip(p['groups'],q['groups']):
                assert g['material']==h['material'] and (g['corners']==h['corners']).all()
    diffs=[]
    for rel in originals:
        diffs.extend(difflib.unified_diff(originals[rel].decode('cp1251').replace('\r\n','\n').splitlines(True),
            files[rel].decode('cp1251').replace('\r\n','\n').splitlines(True),fromfile=str(live.data_path(rel)),tofile=str(stage.data_path(rel))))
    (OUT/'om15.patch').write_bytes(''.join(diffs).encode('utf-8'))
    plan=dict(installed=False,game_launched=False,aliases=aliases,object_replacements=objects,
        server_field_replacements=dynamic,models=records,canonical=canonical,lod_intervals=intervals,
        sources=inputs,guards=guards,installer_sha256=file_hash(Path(__file__)),
        data_folder_sha256=file_hash(a.PL/'tools/data_folder.py'),
        files={rel:dict(before=file_hash(live.data_path(rel)),after=a.digest(b),stage=str(stage.data_path(rel))) for rel,b in files.items()})
    PLAN.write_text(json.dumps(plan,indent=2),encoding='utf-8')
    print('READY: 5 models + 5 unchanged SUR; 6 scoped archetypes; 119 OM15 objects + 3 server field entries. No live writes.')

def verify(plan):
    live=folder(a.GAME)
    for rel,r in plan['files'].items():assert file_hash(live.data_path(rel))==r['after'],rel
    for name,h in plan['guards'].items():assert file_hash(Path(name))==h,name
    for target,r in plan['models'].items():
        _,_,parts=load_levels(live.data_path(target))
        assert len(parts)==len(r['parts'])
        assert all(len(p['levels'])==len(r['levels']) for p in parts)
        sur=live.data_path(str(Path(target).with_suffix('.sur')))
        assert sur.read_bytes()==live.data_path(r['sur_source']).read_bytes()
    print('PASS installed hashes, native LOD structure, SUR and shared-resource guards')

def cleanup(plan):
    stage=folder(OUT/'stage');package=folder(a.OUT/'package');removed=[]
    # Exact files only; validate full resolved paths and refuse junction traversal.
    for rel,r in plan['files'].items():
        p=safe(stage.data_path(rel),OUT/'stage')
        if p.exists():
            assert file_hash(p)==r['after'];size=p.stat().st_size
            stage.remove_data_file(rel);removed.append(dict(path=str(p),bytes=size))
    for rel,r in plan['canonical'].items():
        p=safe(package.data_path(rel),a.OUT/'package')
        if p.exists():
            assert file_hash(p)==r['sha256'];size=p.stat().st_size
            package.remove_data_file(rel);removed.append(dict(path=str(p),bytes=size))
    return removed

def apply():
    idle();plan=read_json(PLAN);assert not plan['installed']
    assert file_hash(Path(__file__))==plan['installer_sha256']
    assert file_hash(a.PL/'tools/data_folder.py')==plan['data_folder_sha256']
    for name,h in {**plan['sources'],**plan['guards']}.items():assert file_hash(Path(name))==h,name
    live=folder(a.GAME);before={};after={}
    for rel,r in plan['files'].items():
        target=live.data_path(rel);safe(target,a.GAME/'DATA')
        assert file_hash(target)==r['before'],rel
        source=safe(Path(r['stage']),OUT/'stage');assert file_hash(source)==r['after']
        before[rel]=target.read_bytes() if target.exists() else None;after[rel]=source.read_bytes()
    touched=[]
    try:
        for rel,blob in after.items():
            touched.append(rel);live.sync_data_file(rel,blob)
        verify(plan)
    except BaseException:
        for rel in reversed(touched):
            if before[rel] is None:live.remove_data_file(rel)
            else:live.sync_data_file(rel,before[rel])
        raise
    before.clear();after.clear();plan['installed']=True
    PLAN.write_text(json.dumps(plan,indent=2),encoding='utf-8')
    removed=cleanup(plan);plan['cleanup']=removed
    PLAN.write_text(json.dumps(plan,indent=2),encoding='utf-8')
    print('INSTALLED OM15-only trial; cleaned',sum(r['bytes'] for r in removed),'staged bytes; no game launch')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--apply',action='store_true');ap.add_argument('--verify',action='store_true');args=ap.parse_args()
    if args.verify:verify(read_json(PLAN))
    elif args.apply:apply()
    else:prepare()
