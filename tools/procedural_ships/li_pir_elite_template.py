"""Produce a local two-template diff only. No generator, settings or DATA sync."""
import difflib
from pathlib import Path
from jinja2 import Environment
from li_pir_elite_release import WORK,SHIP,DAMAGE,cap_path,sha,save,SWITCH

BASE=Path('D:/Games/FL_MOD/Assets/Pythonlancer')
DIR=Path('templates/hardcoded_inis/shiparch')
MODEL=DIR/'playerships/li_elite.ini'
SIMPLE=DIR/'simples/pir_nmd.ini'
SHIP_MAT=r'material_library = ships\liberty\li_playerships.mat'
MAT_LINE=r'material_library = ships\liberty\li{{ prefix }}_playerships.mat'
RANGES=', '.join(map(str,SWITCH))


def adjust(src,ship):
    old='0, 1000, 5000, 10000' if ship else '0, 500, 2000'
    assert src.count('LODranges = '+old)==src.count(MAT_LINE)==1
    src=src.replace('LODranges = '+old,"LODranges = {% if prefix == '_pir' %}"+RANGES+"{% else %}"+old+"{% endif %}")
    src=src.replace(MAT_LINE,r"material_library = ships\liberty\li{% if prefix != '_pir' %}{{ prefix }}{% endif %}_playerships.mat")
    if ship:
        assert src.count('dmg_obj = li_elite_dmg_')==5
        src=src.replace('dmg_obj = li_elite_dmg_', "dmg_obj = li{% if prefix == '_pir' %}_pir{% endif %}_elite_dmg_")
    return src


def build():
    env=Environment(keep_trailing_newline=True)
    le={k:'stub_'+k for k in ('root','wing1','wing2','spoiler','eng1','eng2')}
    original={path:(BASE/path).read_bytes().decode('utf8').replace('\r\n','\n') for path in (MODEL,SIMPLE)}
    parts=original[SIMPLE].split('[Simple]')
    changes=[i for i,p in enumerate(parts) if 'nickname = li{{ prefix }}_elite_dmg_' in p]
    assert len(changes)==5
    for i in changes:
        parts[i]=adjust(parts[i],False)
    proposal={MODEL:adjust(original[MODEL],True),SIMPLE:'[Simple]'.join(parts)}
    for prefix in ('','_nmd','_pir'):
        def render(text):
            return env.from_string(text).render(prefix=prefix,le=le)
        old={p:render(t) for p,t in original.items()}
        new={p:render(t) for p,t in proposal.items()}
        if prefix!='_pir':
            assert old==new
            continue
        model=new[MODEL]
        assert SHIP_MAT in model and 'LODranges = '+RANGES in model
        assert 'li_pir_elite\\'+SHIP.name in model and 'group_dmg_' not in model
        all_parts=new[SIMPLE].split('[Simple]')
        assert [i for i,(a,b) in enumerate(zip(old[SIMPLE].split('[Simple]'),all_parts)) if a!=b]==changes
        for group in model.split('[CollisionGroup]')[1:]:
            settings=dict(line.split(' = ',1) for line in group.splitlines() if ' = ' in line)
            owner=next(k for k in DAMAGE if k.lower()==settings['obj'].lower())
            assert settings['dmg_hp']=='Dp'+DAMAGE[owner]
            simple,=[s for s in all_parts if 'nickname = '+settings['dmg_obj']+'\n' in s]
            assert SHIP_MAT in simple and 'LODranges = '+RANGES in simple
            assert cap_path(owner).name in simple and cap_path(owner).exists()
    diff=[]
    for path in original:
        diff.extend(difflib.unified_diff(original[path].splitlines(True),proposal[path].splitlines(True),
                                       'a/'+path.as_posix(),'b/'+path.as_posix(),n=2))
    patch=WORK/'pythonlancer_templates.diff'
    patch.write_text(''.join(diff),encoding='utf8',newline='\n')
    save('template_check.json',dict(original={str(BASE/p):sha(BASE/p) for p in original},proposal=sha(patch),
          ranges=SWITCH,other_prefixes_unchanged=['','_nmd'],changed_simples=5,installed=False),2)
    print('Local source diff verified, 5 matching damage templates. No writes to Pythonlancer.')


if __name__=='__main__':
    build()
