"""Source-only BW integration. Draft generation is confined to this workspace."""
import sys,re,json,hashlib,difflib,shutil
from pathlib import Path
sys.dont_write_bytecode=True
import bw_elite_final as d
import rh_freighter_final_pythonlancer as shared
OUT=d.OUT;STAGE=OUT/'pythonlancer';PY=shared.PY;TPL=shared.TPL
shared.OUT=OUT;shared.STAGE=STAGE
sha,save=shared.sha,shared.save


def prepare():
    build=d.read('build.json');updates={};text=(PY/'world/ship.py').read_text(encoding='utf8')
    assert 'class PirateStiletto(Stiletto):\n    SHIPARCH_TEMPLATE' not in text
    text=text.replace('class PirateStiletto(Stiletto):',"class PirateStiletto(Stiletto):\n    SHIPARCH_TEMPLATE = 'bw_pir_elite'",1);updates['world/ship.py']=text
    text=(PY/(TPL+'bw_elite.ini')).read_text(encoding='utf8');text=text.replace('bw{{ prefix }}_','bw_pir_').replace('LODranges = 0, 1000, 5000, 10000','LODranges = 0, 180, 550, 10000')
    chunks=re.split(r'(?m)(?=^\[CollisionGroup\])',text);changed=[]
    for i,block in enumerate(chunks):
        for z in build['damage']:
            if re.search(r'(?m)^obj = '+re.escape(z['part'])+r'\s*$',block):
                block=re.sub(r'(?m)^dmg_hp = .*$', 'dmg_hp = '+z['hardpoint'],block)
                block=re.sub(r'(?m)^dmg_obj = .*$', 'dmg_obj = '+z['archetype'],block);changed.append(z['part'])
        chunks[i]=block
    assert len(changed)==6;text=''.join(chunks)
    for z in build['damage']:
        text+='\n\n[Simple]\nnickname = '+z['archetype']+'\nDA_archetype = ships\\border_world\\bw_pir_elite\\'+z['file']+'\nmaterial_library = ships\\border_world\\bw_pir_ships.mat\nmass = 5\nLODranges = 0, 180, 550, 10000\n'
    updates[TPL+'bw_pir_elite.ini']=text
    manifest={};diff=[]
    for rel,text in updates.items():
        path=PY/rel;old=path.read_bytes() if path.exists() else None;save(STAGE/rel,text)
        manifest[rel]=dict(before=sha(old) if old is not None else None,after=sha((STAGE/rel).read_bytes()))
        diff+=list(difflib.unified_diff(old.decode('utf8').splitlines(True) if old else [],text.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
    save(OUT/'pythonlancer.patch',''.join(diff));save(OUT/'source_changes.json',json.dumps(manifest,indent=2))
    # Source assets accompany the isolated template; no DATA sync or game copy.
    assert not list(d.ASSETS.glob('*.mat')), 'Per-ship MAT files are prohibited'
    assets={p.name:dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size) for p in sorted(d.ASSETS.iterdir()) if p.suffix.lower() in ('.cmp','.sur','.3db')}
    save(OUT/'source_assets.json',json.dumps(dict(destination=str(PY/'assets/ships/border_world/bw_pir_elite'),files=assets),indent=2))
    print('STAGED TWO SOURCE FILES; balance and existing equipment classes unchanged')


def check():
    a=(OUT/'review_data/baseline/DATA/SHIPS/shiparch.ini').read_text(encoding='utf8');b=(OUT/'review_data/staged/DATA/SHIPS/shiparch.ini').read_text(encoding='utf8')
    old,new=shared.blocks(a),shared.blocks(b);assert old.keys()==new.keys()
    norm=lambda x:[s.split(';',1)[0].strip() for s in x.splitlines() if s.split(';',1)[0].strip()]
    changed=[k for k in old if norm(old[k])!=norm(new[k])];assert changed==['bw_elite_pir'],changed
    simples={}
    for section in re.split(r'(?m)(?=^\[)',b):
        if section.startswith('[Simple]'):
            name=re.search(r'(?m)^nickname\s*=\s*(.+)$',section)[1].strip();assert name not in simples,name;simples[name]=section
    block=new[changed[0]];hp=d.read('review.json')['hardpoints'];parts=set(d.PARTS.values())
    for z in d.read('build.json')['damage']:
        assert z['part'] in parts and z['hardpoint'].lower() in hp
        assert 'dmg_hp = '+z['hardpoint'] in block and 'dmg_obj = '+z['archetype'] in block
        simple=simples[z['archetype']];assert z['file'] in simple and 'bw_pir_ships.mat' in simple and 'LODranges = 0, 180, 550, 10000' in simple
    assert 'group_dmg_' not in block
    allowed=('LODranges','DA_archetype','material_library','dmg_hp','dmg_obj')
    oldother=[s for s in norm(old[changed[0]]) if not s.startswith(allowed)]
    newother=[s for s in norm(block) if not s.startswith(allowed)]
    assert oldother==newother,'Unexpected balance or equipment binding changes'
    for line in block.splitlines():
        if line.startswith('hp_type'):
            for name in line.split(',')[1:]:assert name.strip().lower() in hp,(line,name)
    save(OUT/'shiparch_review.ini',block+'\n'+'\n'.join(simples[z['archetype']] for z in d.read('build.json')['damage']))
    d.dump(OUT/'pythonlancer_check.json',dict(changed_ship=changed[0],unaffected_ships=len(old)-1,damage_zones=6,all_references_resolve=True,balance_and_equipment_classes_unchanged=True,live_DATA_written=False))
    print('PYTHONLANCER PASS',changed,'other ships unchanged',len(old)-1)


def apply():
    assert d.read('pythonlancer_check.json')['all_references_resolve']
    manifest=d.read('source_changes.json');assert set(manifest)=={'world/ship.py',TPL+'bw_pir_elite.ini'}
    live_paths=[d.GAME/'DATA/SHIPS/shiparch.ini',d.MAT,d.GAME/'DATA/ships/border_world/bw_pir_elite/bw_pir_elite.cmp',d.GAME/'DATA/ships/border_world/bw_pir_elite/bw_pir_elite.sur']
    live_before={str(p):sha(p.read_bytes()) if p.exists() else None for p in live_paths}
    for rel,entry in manifest.items():
        src=STAGE/rel;dst=PY/rel;assert sha(src.read_bytes())==entry['after']
        assert (sha(dst.read_bytes()) if dst.exists() else None) in (entry['before'],entry['after']),('Concurrent edit',dst)
    assetmanifest=d.read('source_assets.json');target=Path(assetmanifest['destination']).resolve()
    assert target==PY/'assets/ships/border_world/bw_pir_elite' and target.is_relative_to(PY/'assets/ships')
    for name,entry in assetmanifest['files'].items():assert sha((d.ASSETS/name).read_bytes())==entry['sha256']
    for rel,entry in manifest.items():
        dst=PY/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes((STAGE/rel).read_bytes());assert sha(dst.read_bytes())==entry['after']
    target.mkdir(parents=True,exist_ok=True)
    for name,entry in assetmanifest['files'].items():
        dst=target/name;assert dst.parent==target;shutil.copyfile(d.ASSETS/name,dst);assert sha(dst.read_bytes())==entry['sha256']
    save(target/'manifest.json',json.dumps(dict(source=str(d.OUT),files=assetmanifest['files'],installation='User controlled; no automatic DATA synchronization'),indent=2))
    assert live_before=={str(p):sha(p.read_bytes()) if p.exists() else None for p in live_paths}
    d.dump(OUT/'source_applied.json',dict(source_files=manifest,asset_source_directory=str(target),asset_count=len(assetmanifest['files']),live_DATA_written=False,live_files_unchanged=live_before,game_launched=False))
    print('APPLIED SOURCE TEMPLATE, CLASS AND SOURCE ASSETS ONLY; NO GAME DATA')


if __name__=='__main__':
    command=sys.argv[1]
    if command=='prepare':prepare()
    elif command in ('baseline','staged','applied'):shared.render(command)
    elif command=='check':check()
    elif command=='apply':apply()
    else:raise SystemExit('Unknown command: '+command)
