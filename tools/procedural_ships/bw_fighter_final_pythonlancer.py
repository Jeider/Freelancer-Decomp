"""Source integration only. Never installs ships or writes to the working DATA."""
import difflib
import json
import re
import sys
from pathlib import Path
sys.dont_write_bytecode=True
import bw_fighter_final as d
import rh_freighter_final_pythonlancer as shared
OUT=d.OUT;PY=d.PY;STAGE=OUT/'pythonlancer';TPL=shared.TPL
shared.OUT=OUT;shared.STAGE=STAGE
sha,save=shared.sha,shared.save


def prepare():
    text=(PY/'world/ship.py').read_text(encoding='utf8')
    assert 'class PirateDagger(Dagger):\n    SHIPARCH_TEMPLATE' not in text
    text=text.replace('class PirateDagger(Dagger):',"class PirateDagger(Dagger):\n    SHIPARCH_TEMPLATE = 'bw_pir_fighter'",1)
    updates={'world/ship.py':text}
    text=(PY/(TPL+'bw_fighter.ini')).read_text(encoding='utf8')
    text=text.replace('bw{{ prefix }}_','bw_pir_').replace('LODranges = 0, 500, 1000, 10000','LODranges = 0, 180, 550, 10000')
    chunks=re.split(r'(?m)(?=^\[CollisionGroup\])',text);changed=[]
    for i,block in enumerate(chunks):
        for zone in d.read('build.json')['damage']:
            if re.search(r'(?m)^obj = '+re.escape(zone['part'])+r'\s*$',block):
                block=re.sub(r'(?m)^dmg_hp = .*$', 'dmg_hp = '+zone['hardpoint'],block)
                block=re.sub(r'(?m)^dmg_obj = .*$', 'dmg_obj = '+zone['archetype'],block);changed.append(zone['part'])
        chunks[i]=block
    assert set(changed)==set(d.PARTS.values())
    # Elite already defines these Simple archetypes. Do not duplicate definitions or files.
    updates[TPL+'bw_pir_fighter.ini']=''.join(chunks)
    manifest={};diff=[]
    for rel,text in updates.items():
        path=PY/rel;old=path.read_bytes() if path.exists() else None
        save(STAGE/rel,text);manifest[rel]=dict(before=sha(old) if old is not None else None,after=sha((STAGE/rel).read_bytes()))
        diff.extend(difflib.unified_diff(old.decode('utf8').splitlines(True) if old else [],text.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
    save(OUT/'pythonlancer.patch',''.join(diff));d.dump(OUT/'source_changes.json',manifest)
    assert not list(d.ASSETS.glob('*.mat'))
    assets={p.name:dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size) for p in d.ASSETS.iterdir() if p.suffix.lower() in ('.cmp','.sur')}
    assert set(assets)=={'bw_pir_fighter.cmp','bw_pir_fighter.sur'}
    d.dump(OUT/'source_assets.json',dict(destination=str(PY/'assets/ships/border_world/bw_pir_fighter'),files=assets))
    print('STAGED fighter class/template + CMP/SUR; references existing elite damage Simples',flush=True)


def sections(text,name):
    result={}
    for block in re.split(r'(?m)(?=^\[)',text):
        if not block.startswith('['+name+']'):continue
        nick=re.search(r'(?m)^nickname\s*=\s*(.+)$',block)[1].strip();assert nick not in result,nick
        result[nick]=block
    return result


def check():
    oldtext=(OUT/'review_data/baseline/DATA/SHIPS/shiparch.ini').read_text(encoding='utf8')
    newtext=(OUT/'review_data/staged/DATA/SHIPS/shiparch.ini').read_text(encoding='utf8')
    old,new=shared.blocks(oldtext),shared.blocks(newtext);assert old.keys()==new.keys()
    norm=lambda text:[s.split(';',1)[0].strip() for s in text.splitlines() if s.split(';',1)[0].strip()]
    changed=[k for k in old if norm(old[k])!=norm(new[k])];assert changed==['bw_fighter_pir'],changed
    simples=sections(newtext,'Simple');assert sections(oldtext,'Simple')==simples,'No shared Simple definition may change'
    block=new[changed[0]];hp=d.read('review.json')['hardpoints']
    for z in d.read('build.json')['damage']:
        assert z['hardpoint'].lower() in hp
        assert 'dmg_hp = '+z['hardpoint'] in block and 'dmg_obj = '+z['archetype'] in block
        simple=simples[z['archetype']]
        assert z['file'] in simple and 'bw_pir_ships.mat' in simple and 'LODranges = 0, 180, 550, 10000' in simple
        assert 'bw_pir_elite\\' in simple
    allowed=('LODranges','DA_archetype','material_library','dmg_hp','dmg_obj')
    assert [s for s in norm(old[changed[0]]) if not s.startswith(allowed)]==[s for s in norm(block) if not s.startswith(allowed)],'Balance/equipment bindings changed'
    referenced=set()
    for line in block.splitlines():
        if line.startswith('hp_type'):
            for name in line.split(',')[1:]:referenced.add(name.strip().lower())
        if line.lower().startswith(('hp_bay_surface','hp_bay_external','hp_tractor_source')):referenced.add(line.split('=',1)[1].strip().lower())
        if line.startswith('shield_link'):
            for name in line.split(',')[1:]:referenced.add(name.strip().lower())
    assert referenced<=set(hp),referenced-set(hp)
    assert 'group_dmg_' not in block and 'num_exhaust_nozzles = 1' in block
    save(OUT/'shiparch_review.ini',block)
    d.dump(OUT/'pythonlancer_check.json',dict(changed_ship=changed[0],unaffected_ships=len(old)-1,damage_zones=3,
         reused_simple_archetypes=[z['archetype'] for z in d.read('build.json')['damage']],all_simple_definitions_unchanged=True,
         all_references_resolve=True,balance_and_equipment_classes_unchanged=True,live_DATA_written=False))
    print('PYTHONLANCER PASS',changed,len(old)-1,'other ships and all Simple definitions unchanged',flush=True)


def apply():
    assert d.read('pythonlancer_check.json')['all_references_resolve']
    assert d.read('validation.json')['cmp_sha256']==d.f.digest(d.ASSETS/'bw_pir_fighter.cmp')
    assert d.read('blend_check.json')['cmp_sha256']==d.f.digest(d.ASSETS/'bw_pir_fighter.cmp')
    live_before,external_changes=d.verify_release_sources()
    manifest=d.read('source_changes.json');assert set(manifest)=={'world/ship.py',TPL+'bw_pir_fighter.ini'}
    for rel,entry in manifest.items():
        src,dst=STAGE/rel,PY/rel
        assert sha(src.read_bytes())==entry['after']
        assert (sha(dst.read_bytes()) if dst.exists() else None) in (entry['before'],entry['after']),('Concurrent edit',dst)
    assets=d.read('source_assets.json');target=Path(assets['destination']).resolve()
    assert target==PY/'assets/ships/border_world/bw_pir_fighter' and target.is_relative_to(PY/'assets/ships')
    assert set(assets['files'])=={'bw_pir_fighter.cmp','bw_pir_fighter.sur'}
    for name,entry in assets['files'].items():assert sha((d.ASSETS/name).read_bytes())==entry['sha256']
    for rel in manifest:
        dst=PY/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes((STAGE/rel).read_bytes())
        assert sha(dst.read_bytes())==manifest[rel]['after']
    target.mkdir(parents=True,exist_ok=True)
    for name,entry in assets['files'].items():
        dst=target/name;assert dst.parent==target;dst.write_bytes((d.ASSETS/name).read_bytes());assert sha(dst.read_bytes())==entry['sha256']
    d.dump(target/'manifest.json',dict(source=str(OUT),files=assets['files'],shared_damage=[z['source'] for z in d.read('build.json')['damage']],installation='User controlled; no automatic DATA synchronization'))
    assert d.protect()==live_before,'An external input changed during source publication'
    d.dump(OUT/'source_applied.json',dict(source_files=manifest,asset_source_directory=str(target),asset_count=2,
        live_DATA_written=False,game_launched=False,preexisting_external_changes=external_changes,protected_before_after_identical=True))
    print('SOURCE INTEGRATED. No game DATA writes, shared MAT writes or duplicated damage assets.',flush=True)


if __name__=='__main__':
    command=sys.argv[1]
    if command in ('baseline','staged','applied'):shared.render(command)
    else:{'prepare':prepare,'check':check,'apply':apply}[command]()
