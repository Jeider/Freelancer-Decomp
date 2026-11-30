"""Publish reviewed Pythonlancer sources/assets only; never install into game DATA."""
import difflib,hashlib,json,re,sys
from pathlib import Path
sys.dont_write_bytecode=True
import bw_vheavy_final as d
import rh_freighter_final_pythonlancer as shared
from bw_fighter_final_pythonlancer import sections
OUT=d.OUT;PY=d.PY;STAGE=OUT/'pythonlancer';TPL=shared.TPL
shared.OUT=OUT;shared.STAGE=STAGE
sha,save=shared.sha,shared.save

def verify_atlas():
    # The original standalone DDS was cleaned after installation. Its exact
    # shared-MAT leaf hashes remain in the verified elite migration receipt.
    receipt=json.loads((d.elite.OUT/'shared_materials_check.json').read_text('utf8'))
    expected=receipt['identical_material_and_texture_leaves']['bw_pir_elite_lods.mat']['resources']
    _,nodes=d.tree(d.MAT)
    leaves={p.lower().lstrip('/\\'):hashlib.sha256(n.blob).hexdigest() for p,n in d.f.mesh.walk(nodes) if n.blob is not None}
    assert all(leaves.get(p)==digest for p,digest in expected.items()),'Shared elite atlas changed'
    return dict(shared_mat_sha256=d.f.digest(d.MAT),verified_leaves=expected,new_mat=False)

def prepare():
    path=PY/'world/ship.py';original=path.read_bytes();text=original.decode('utf8');newline='\r\n' if b'\r\n' in original else '\n'
    assert "class PirateSabre(Sabre):" in text
    assert not re.search(r'class PirateSabre\(Sabre\):\s+SHIPARCH_TEMPLATE',text)
    text=text.replace('class PirateSabre(Sabre):',"class PirateSabre(Sabre):"+newline+"    SHIPARCH_TEMPLATE = 'bw_pir_vheavy_fighter'",1)
    updates={'world/ship.py':text.encode('utf8')}
    text=(PY/(TPL+'bw_elite2.ini')).read_text('utf8')
    text=text.replace(';RH_SHIP','; Accepted ELITE2 B04/06. Model installation remains user-controlled.')
    text=text.replace('bw{{ prefix }}_','bw_pir_').replace('LODranges = 0, 1000, 5000, 10000','LODranges = 0, 180, 550, 10000')
    chunks=re.split(r'(?m)(?=^\[CollisionGroup\])',text);changed=[]
    for i,block in enumerate(chunks):
        for z in d.read('build.json')['damage']:
            if re.search(r'(?m)^obj = '+re.escape(z['part'])+r'\s*$',block):
                block=re.sub(r'(?m)^dmg_hp = .*$', 'dmg_hp = '+z['hardpoint'],block)
                block=re.sub(r'(?m)^dmg_obj = .*$', 'dmg_obj = '+z['archetype'],block);changed.append(z['part'])
        chunks[i]=block
    assert set(changed)==set(d.PARTS.values())
    text=''.join(chunks)
    for z in d.read('build.json')['damage']:
        if z['reused']:continue
        text+='\n[Simple]\nnickname = '+z['archetype']+'\nDA_archetype = ships\\border_world\\'+d.NAME+'\\'+z['file']+'\nmaterial_library = ships\\border_world\\bw_pir_ships.mat\nmass = 5\nLODranges = 0, 180, 550, 10000\n'
    updates[TPL+d.NAME+'.ini']=text.encode('utf8');manifest={};diff=[]
    for rel,raw in updates.items():
        path=PY/rel;old=path.read_bytes() if path.exists() else None;dst=STAGE/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
        manifest[rel]=dict(before=sha(old) if old is not None else None,after=sha(raw))
        diff.extend(difflib.unified_diff(old.decode('utf8').splitlines(True) if old else [],raw.decode('utf8').splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
    save(OUT/'pythonlancer.patch',''.join(diff));d.dump(OUT/'source_changes.json',manifest)
    assert not list(d.ASSETS.glob('*.mat'))
    assets={p.name:dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size) for p in d.ASSETS.iterdir() if p.suffix.lower() in ('.cmp','.sur','.3db')}
    assert len(assets)==6
    d.dump(OUT/'source_assets.json',dict(destination=str(PY/'assets/ships/border_world'/d.NAME),files=assets))
    print('STAGED PirateSabre template, two new damage Simples, six asset files',flush=True)

def check():
    before=(OUT/'review_data/baseline/DATA/SHIPS/shiparch.ini').read_text('utf8')
    after=(OUT/'review_data/staged/DATA/SHIPS/shiparch.ini').read_text('utf8')
    old,new=shared.blocks(before),shared.blocks(after);assert old.keys()==new.keys()
    norm=lambda text:[s.split(';',1)[0].strip() for s in text.splitlines() if s.split(';',1)[0].strip()]
    changed=[k for k in old if norm(old[k])!=norm(new[k])];assert changed==['bw_elite2_pir'],changed
    oldsimple,newsimple=sections(before,'Simple'),sections(after,'Simple')
    assert all(k in newsimple and norm(newsimple[k])==norm(v) for k,v in oldsimple.items())
    assert set(newsimple)-set(oldsimple)=={z['archetype'] for z in d.read('build.json')['damage'] if not z['reused']}
    block=new[changed[0]];hp=d.read('review.json')['hardpoints']
    for z in d.read('build.json')['damage']:
        assert z['hardpoint'].lower() in hp
        assert 'dmg_hp = '+z['hardpoint'] in block and 'dmg_obj = '+z['archetype'] in block
        simple=newsimple[z['archetype']]
        assert z['file'] in simple and 'bw_pir_ships.mat' in simple and 'LODranges = 0, 180, 550, 10000' in simple
        assert Path(z['source']).is_file() and Path(z['sur_source']).is_file()
    allowed=('LODranges','DA_archetype','material_library','dmg_hp','dmg_obj')
    assert [s for s in norm(old[changed[0]]) if not s.startswith(allowed)]==[s for s in norm(block) if not s.startswith(allowed)],'Balance/equipment changed'
    referenced=set()
    for line in block.splitlines():
        if line.startswith('hp_type'):
            referenced.update(n.strip().lower() for n in line.split(',')[1:])
        if line.lower().startswith(('hp_bay_surface','hp_bay_external','hp_tractor_source')):referenced.add(line.split('=',1)[1].strip().lower())
        if line.startswith('shield_link'):referenced.update(n.strip().lower() for n in line.split(',')[1:])
    assert referenced<=set(hp),referenced-set(hp)
    assert 'group_dmg_' not in block and 'num_exhaust_nozzles = 2' in block
    assert 'material_library = ships\\border_world\\bw_pir_ships.mat' in block
    assert len([s for s in block.splitlines() if s.startswith('material_library')])==2
    save(OUT/'shiparch_review.ini',block+'\n'+''.join(newsimple[z['archetype']] for z in d.read('build.json')['damage'] if not z['reused']))
    save(OUT/'save_damage.ini','; Paste selected lines into the save [Player] section. 0 = destroyed, 1 = intact.\n'+
        '\n'.join('collision_group = '+part+', 0' for part in d.PARTS.values())+'\n')
    d.dump(OUT/'pythonlancer_check.json',dict(changed_ship=changed[0],unaffected_ships=len(old)-1,
        new_damage_simples=2,reused_damage_simples=4,existing_simples_unchanged=True,all_references_resolve=True,
        balance_and_equipment_classes_unchanged=True,live_DATA_written=False))
    print('PYTHONLANCER PASS',changed,len(old)-1,'other ships unchanged',flush=True)

def apply():
    assert d.read('pythonlancer_check.json')['all_references_resolve']
    cmpsha=d.f.digest(d.ASSETS/(d.NAME+'.cmp'))
    assert d.read('validation.json')['cmp_sha256']==d.read('blend_check.json')['cmp_sha256']==cmpsha
    protected=d.protect();assert protected==d.read('source_manifest.json')['protected']
    changes=d.read('source_changes.json');assert set(changes)=={'world/ship.py',TPL+d.NAME+'.ini'}
    for rel,row in changes.items():
        dst=PY/rel;assert sha((STAGE/rel).read_bytes())==row['after']
        assert (sha(dst.read_bytes()) if dst.exists() else None) in (row['before'],row['after']),('Concurrent edit',dst)
    assets=d.read('source_assets.json');target=Path(assets['destination']).resolve()
    assert target==PY/'assets/ships/border_world'/d.NAME and target.is_relative_to(PY/'assets/ships')
    assert all((d.ASSETS/n).is_file() and sha((d.ASSETS/n).read_bytes())==r['sha256'] for n,r in assets['files'].items())
    for name,row in assets['files'].items():
        dst=target/name
        assert not dst.exists() or sha(dst.read_bytes())==row['sha256'],('Unexpected existing asset',dst)
    atlas=verify_atlas()
    for rel in changes:
        dst=PY/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes((STAGE/rel).read_bytes());assert sha(dst.read_bytes())==changes[rel]['after']
    target.mkdir(parents=True,exist_ok=True)
    for name,row in assets['files'].items():
        dst=target/name;assert dst.parent==target;dst.write_bytes((d.ASSETS/name).read_bytes());assert sha(dst.read_bytes())==row['sha256']
    dependencies=[dict(file=z['file'],source=z['source'],sha256=z['sha256'],sur_source=z['sur_source'],sur_sha256=z['sur_sha256']) for z in d.read('build.json')['damage'] if z['reused']]
    d.dump(target/'manifest.json',dict(source=str(OUT),files=assets['files'],shared_damage=dependencies,
        installation='User controlled; no automatic DATA synchronization'))
    assert d.protect()==protected
    d.dump(OUT/'source_applied.json',dict(source_files=changes,asset_source_directory=str(target),asset_count=len(assets['files']),
        live_DATA_written=False,game_launched=False,shared_mat_unchanged=True,protected_before_after_identical=True,atlas=atlas))
    print('SOURCE INTEGRATED:',target,'; game DATA untouched',flush=True)

def readback():
    receipt=d.read('source_applied.json')
    for rel,row in receipt['source_files'].items():assert sha((PY/rel).read_bytes())==row['after']
    assets=d.read('source_assets.json');target=Path(assets['destination'])
    for name,row in assets['files'].items():assert sha((target/name).read_bytes())==row['sha256']
    staged=OUT/'review_data/staged/DATA/SHIPS/shiparch.ini'
    applied=OUT/'review_data/applied/DATA/SHIPS/shiparch.ini'
    assert staged.read_bytes()==applied.read_bytes(),'Published Pythonlancer differs from reviewed generation'
    assert d.protect()==d.read('source_manifest.json')['protected']
    d.dump(OUT/'source_readback.json',dict(source_files_verified=True,asset_files_verified=6,
        generation_sha256=d.f.digest(applied),matches_staged_generation=True,
        atlas=verify_atlas(),protected_inputs_unchanged=True,live_DATA_written=False))
    print('SOURCE READBACK PASS; six assets and generated configuration match review',flush=True)

if __name__=='__main__':
    command=sys.argv[1]
    if command in ('baseline','staged','applied'):shared.render(command)
    else:{'prepare':prepare,'check':check,'apply':apply,'readback':readback,'atlas':lambda:print(verify_atlas())}[command]()
