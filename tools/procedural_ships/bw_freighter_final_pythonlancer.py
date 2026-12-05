"""Review a pirate-only template; installation is a separate explicit command."""
import difflib
import json
import re
import sys
import bw_freighter_final as d
import rh_freighter_final_pythonlancer as shared
from bw_fighter_final_pythonlancer import sections

OUT=d.OUT;PY=d.PY;TPL=shared.TPL;STAGE=OUT/'pythonlancer'
shared.OUT=OUT;shared.STAGE=STAGE


def prepare():
    original=(PY/'world/ship.py').read_bytes();text=original.decode('utf8');nl='\r\n' if b'\r\n' in original else '\n'
    assert not re.search(r'class PirateDromader\(Dromader\):\s+SHIPARCH_TEMPLATE',text)
    text=text.replace('class PirateDromader(Dromader):','class PirateDromader(Dromader):'+nl+"    SHIPARCH_TEMPLATE = 'bw_pir_freighter'",1)
    updates={'world/ship.py':text.encode('utf8')}
    text=(PY/(TPL+'bw_freighter.ini')).read_text('utf8').replace('bw{{ prefix }}_','bw_pir_')
    text=text.replace('LODranges = 0, 1000, 5000, 10000','LODranges = 0, 250, 750, 10000')
    chunks=re.split(r'(?m)(?=^\[CollisionGroup\])',text);changed=[]
    for i,block in enumerate(chunks):
        for z in d.read('build.json')['damage']:
            if re.search(r'(?m)^obj = '+re.escape(z['part'])+r'\s*$',block):
                block=re.sub(r'(?m)^dmg_hp = .*$', 'dmg_hp = '+z['hardpoint'],block)
                block=re.sub(r'(?m)^dmg_obj = .*$', 'dmg_obj = '+z['archetype'],block);changed.append(z['part'])
        chunks[i]=block
    assert len(changed)==4
    text=''.join(chunks)
    text+='''
[CollisionGroup]
obj = main_engine
separable = true
parent_impulse = 240
child_impulse = 7
debris_type = debris_small_ship
dmg_hp = DpMainEngine01
dmg_obj = bw_pir_freighter_dmg_main_engine_cap
separation_explosion = explosion_small_ship_breakoff
mass = 5
type = Engine
{{ bwfr.eng3 }}
'''
    for z in d.read('build.json')['damage']:
        text+='\n[Simple]\nnickname = '+z['archetype']+'\nDA_archetype = ships\\border_world\\'+d.NAME+'\\'+z['file']+'\nmaterial_library = ships\\border_world\\bw_pir_ships.mat\nmass = 5\nLODranges = 0, 250, 750, 10000\n'
    updates[TPL+d.NAME+'.ini']=text.encode('utf8');manifest={};diff=[]
    for rel,raw in updates.items():
        path=PY/rel;before=path.read_bytes() if path.exists() else None;dst=STAGE/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
        manifest[rel]=dict(before=shared.sha(before) if before else None,after=shared.sha(raw))
        diff.extend(difflib.unified_diff(before.decode('utf8').splitlines(True) if before else [],raw.decode('utf8').splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
    shared.save(OUT/'pythonlancer.patch',''.join(diff));d.dump('source_changes.json',manifest)


def check():
    before=(OUT/'review_data/baseline/DATA/SHIPS/shiparch.ini').read_text('utf8')
    after=(OUT/'review_data/staged/DATA/SHIPS/shiparch.ini').read_text('utf8')
    old,new=shared.blocks(before),shared.blocks(after);assert old.keys()==new.keys()
    norm=lambda text:[s.split(';',1)[0].strip() for s in text.splitlines() if s.split(';',1)[0].strip()]
    changed=[k for k in old if norm(old[k])!=norm(new[k])];assert changed==['bw_freighter_pir'],changed
    a,b=sections(before,'Simple'),sections(after,'Simple')
    assert all(k in b and norm(v)==norm(b[k]) for k,v in a.items())
    assert set(b)-set(a)=={z['archetype'] for z in d.read('build.json')['damage']}
    block=new[changed[0]];hp=d.read('input.json')['hardpoints'];referenced=set()
    for line in block.splitlines():
        if line.startswith('hp_type'):referenced.update(n.strip().lower() for n in line.split(',')[1:])
        if line.lower().startswith(('hp_bay_surface','hp_bay_external','hp_tractor_source')):referenced.add(line.split('=',1)[1].strip().lower())
        if line.startswith('shield_link'):referenced.update(n.strip().lower() for n in line.split(',')[1:])
    assert referenced<=set(hp),referenced-set(hp)
    for z in d.read('build.json')['damage']:
        assert z['hardpoint'].lower() in hp
        assert 'dmg_hp = '+z['hardpoint'] in block and 'dmg_obj = '+z['archetype'] in block
        assert z['file'] in b[z['archetype']] and 'bw_pir_ships.mat' in b[z['archetype']]
    # Original hull/equipment/balance and four group health values are untouched.
    oldsections=re.split(r'(?m)(?=^\[CollisionGroup\])',old[changed[0]])
    newsections=re.split(r'(?m)(?=^\[CollisionGroup\])',block)
    allowed=('LODranges','DA_archetype','material_library','dmg_hp','dmg_obj')
    for a,c in zip(oldsections,newsections[:5]):
        assert [x for x in norm(a) if not x.startswith(allowed)]==[x for x in norm(c) if not x.startswith(allowed)]
    assert len(newsections)==6 and 'group_dmg_' not in block
    assert len([x for x in block.splitlines() if x.startswith('material_library')])==2
    shared.save(OUT/'shiparch_review.ini',block+'\n'+''.join(b[z['archetype']] for z in d.read('build.json')['damage']))
    shared.save(OUT/'save_damage.ini','; [Player]: 0 = destroyed, 1 = intact\n'+'\n'.join('collision_group = '+p+', 0' for p in d.PARTS.values())+'\n')
    d.dump('pythonlancer_check.json',dict(changed_ship=changed[0],unaffected_ships=len(old)-1,new_damage_simples=5,
        existing_simples_unchanged=True,all_references_resolve=True,original_balance_unchanged=True,
        main_engine_uses_existing_eng3_health=True,live_DATA_written=False))
    print('PYTHONLANCER PASS',changed,len(old)-1,'other ships unchanged',flush=True)


if __name__=='__main__':
    command=sys.argv[1]
    if command in ('baseline','staged','applied'):shared.render(command)
    else:{'prepare':prepare,'check':check}[command]()
