"""BW pirate family: local gun yaw limits, 15 degrees inward / 60 outward.

Prepare only. Preserve every UTF leaf except selected Min/Max and export salts.
Installed models and matching edited review CMPs are authoritative inputs.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import secrets
import struct
import sys

sys.dont_write_bytecode = True
import numpy as np
import bw_elite_final as d
from rh_pir_elite_build import salt_tree
from archive_authoring_controls import extract

ROOT=d.ROOT; OUT=ROOT/'out/ship_design/bw_family/wing_weapon_arcs'
PY=d.GAME/'Assets/Pythonlancer'
MODELS={'bw_pir_fighter':'fighter','bw_pir_elite':'elite','bw_pir_vheavy_fighter':'vheavy_fighter'}
INWARD=15.; OUTWARD=60.
f=d.f

def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def sha_bytes(blob):return hashlib.sha256(blob).hexdigest()

def limits(nodes,pose):
    hp=d.hardpoints(nodes,pose)
    selected={k:v for k,v in hp.items() if k.startswith('hpweapon') and '_wing' in v['owner']}
    result={}
    for name,h in selected.items():
        orientation=np.array(h['orientation']);position=np.array(h['position'])
        assert abs(position[0])>2 and np.allclose(orientation,np.eye(3),atol=.001)
        axis=np.frombuffer(bytes.fromhex(h['leaves']['Axis']),'<f4')
        assert np.array_equal(axis,[0,1,0])
        assert h['kind']=='Revolute'
        # CEGun::ComputeAimAngles: yaw = -atan2(local.x, -local.z).
        # Native forward is -Z. Positive yaw turns to -X, negative to +X.
        port=position[0]<0
        lo,hi=(-INWARD,OUTWARD) if port else (-OUTWARD,INWARD)
        before=[math.degrees(struct.unpack('<f',bytes.fromhex(h['leaves'][key]))[0]) for key in ('Min','Max')]
        result[name]=dict(name=h['name'],owner=h['owner'],side='port' if port else 'starboard',
            position=position.tolist(),orientation=orientation.tolist(),before_degrees=before,
            after_degrees=[lo,hi],inward_degrees=INWARD,outward_degrees=OUTWARD)
        for angle in (lo,hi):
            a=math.radians(angle);direction=orientation@np.array([-math.sin(a),0,-math.cos(a)])
            assert abs(math.degrees(math.atan2(abs(direction[0]),-direction[2]))-abs(angle))<.02
            toward=direction[0]*position[0]<0
            assert abs(abs(angle)-(INWARD if toward else OUTWARD))<1e-6
    return result

def patch(nodes,changes):
    modified=[]
    for path,node in f.mesh.walk(nodes):
        bits=path.split('/');hp=bits[-2].lower() if len(bits)>1 else ''
        if '/hardpoints/revolute/' in path.lower() and hp in changes and bits[-1] in ('Min','Max'):
            i=0 if bits[-1]=='Min' else 1
            node.blob=struct.pack('<f',math.radians(changes[hp]['after_degrees'][i]));modified.append(path)
    assert len(modified)==len(changes)*2
    return modified

def validate(before,after,mapping,changes,pose):
    # Undo only export-private renames in a verification copy; then compare all
    # raw leaves. This also covers every LOD, wire, animation and non-gun HP.
    normalized=copy.deepcopy(after);reverse={v:k for k,v in mapping.items()}
    crc_reverse={f.mesh.crc(v):f.mesh.crc(k) for k,v in mapping.items() if k.endswith('.vms')}
    for path,node in f.mesh.walk(normalized):
        if path.lower().endswith(('/vmeshref','/vwiredata')):
            raw=bytearray(node.blob);struct.pack_into('<I',raw,4,crc_reverse[struct.unpack_from('<I',raw,4)[0]]);node.blob=bytes(raw)
        if node.name.lower()=='file name':
            name=f.mesh.string(node.blob)
            if name in reverse:node.blob=reverse[name].encode()+b'\0'
    def restore(items):
        for node in items:
            node.name=reverse.get(node.name,node.name)
            if node.children:restore(node.children)
    restore(normalized)
    leaves=lambda ns:{p:n.blob for p,n in f.mesh.walk(ns) if not n.children}
    a,b=leaves(before),leaves(normalized);assert a.keys()==b.keys()
    expected=copy.deepcopy(before);changed=patch(expected,changes)
    assert leaves(expected)==b,'Unexpected model change'
    assert set(p for p in a if a[p]!=b[p])==set(changed)
    ah,bh=d.hardpoints(before,pose),d.hardpoints(after,pose)
    for name,h in ah.items():
        assert name in bh and h['owner']==bh[name]['owner']
        assert np.array_equal(h['position'],bh[name]['position'])
        assert np.array_equal(h['orientation'],bh[name]['orientation'])
    for name,h in limits(after,pose).items():
        assert np.allclose(h['before_degrees'],changes[name]['after_degrees'],atol=1e-4)
    return dict(changed_leaves=changed,hardpoints=len(ah),all_other_leaf_bytes_identical=True,
        geometry_uv_lods_wire_animation_identical=True,positions_orientations_axes_owners_identical=True,
        mirrored_inward_outward_limits_verified=True)

def plot(rows):
    from PIL import Image,ImageDraw,ImageFont
    canvas=Image.new('RGB',(1500,880),'#111b24');draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',21)
    small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',15)
    draw.text((750,18),'Wing guns: 15 degrees inward / 60 outward',anchor='mt',fill='white',font=font)
    draw.text((750,48),'Top view, nose up; positions unchanged',anchor='mt',fill='#a7b7c3',font=small)
    for column,row in enumerate(rows):
        _,nodes=d.tree(Path(row['source_game']))
        parts=d.world(nodes,('Sc_extend wing',0),2)
        triangles=np.concatenate([np.array(g['corners'])[...,:3] for gs in parts.values() for g in gs])
        xy=triangles[...,[0,2]].copy();lo=xy.reshape(-1,2).min(0);hi=xy.reshape(-1,2).max(0)
        center=(hi+lo)*.5;scale=min(440/(hi[0]-lo[0]+1),670/(hi[1]-lo[1]+1))
        def pixel(p):return tuple(np.array([250+500*column,475])+(p-center)*scale)
        for tri in xy:draw.polygon([pixel(p) for p in tri],fill='#3d4b57')
        draw.text((250+500*column,90),row['model'],anchor='mt',fill='white',font=font)
        for h in row['changes'].values():
            p=np.array(h['position'])[[0,2]]
            a=np.radians(np.linspace(*h['after_degrees'],61));ray=np.column_stack((-np.sin(a),-np.cos(a)))*3
            draw.line([pixel(q) for q in p+ray],fill='#60f5dc',width=2)
            for end in ray[[0,-1]]:draw.line([pixel(p),pixel(p+end)],fill='#60f5dc',width=2)
            x,y=pixel(p);draw.ellipse((x-3,y-3,x+3,y+3),fill='#f5be5c')
            draw.text((x+4,y+4),h['name'],fill='#f5be5c',font=small)
    canvas.save(OUT/'arcs.png')

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[]
    for model,topic in MODELS.items():
        base=ROOT/'out/ship_design/bw_family'/topic/model
        live=d.GAME/'DATA/ships/border_world'/model/(model+'.cmp')
        source=PY/'assets/ships/border_world'/model/(model+'.cmp')
        review=base/(model+'_review_open.cmp')
        assert f.digest(live)==f.digest(source),'User edited DATA/source independently; inspect first'
        _,ln=d.tree(live);_,rn=d.tree(review)
        lh,rh=d.hardpoints(ln,('Sc_extend wing',0)),d.hardpoints(rn)
        assert lh.keys()==rh.keys()
        for name,h in lh.items():
            assert h['owner']==rh[name]['owner']
            for k in ('position','orientation'):assert np.allclose(h[k],rh[name][k],atol=2e-5),name
        changes=limits(ln,('Sc_extend wing',0));assert len(changes)==(2 if model=='bw_pir_fighter' else 4)
        exports={}
        for src,pose in ((live,('Sc_extend wing',0)),(review,None)):
            header,before=d.tree(src);nodes=copy.deepcopy(before);patch(nodes,changes)
            salt=secrets.token_hex(6);mapping=salt_tree(nodes,salt)
            out=OUT/model/src.name;out.parent.mkdir(parents=True,exist_ok=True)
            out.write_bytes(f.mesh.write_tree(header,nodes));_,after=d.tree(out)
            check=validate(before,after,mapping,changes,pose)
            exports[src.name]=dict(path=str(out),source=str(src),source_sha256=f.digest(src),sha256=f.digest(out),
                bytes=out.stat().st_size,export_salt=salt,private_resources=mapping,checks=check)
        control=OUT/model/'authoring_controls.json';save(control,extract(OUT/model/(model+'.cmp')))
        row=dict(model=model,source_game=str(live),source_pythonlancer=str(source),source_review=str(review),
            changes=changes,files=exports,controls=str(control),controls_sha256=f.digest(control),
            sur=dict(path=str(live.with_suffix('.sur')),sha256=f.digest(live.with_suffix('.sur')),
                     unchanged_reason='Only yaw limits changed; no mount transform or collision geometry changed'))
        rows.append(row)
        print('PREPARED',model,len(changes),'wing guns; all other model leaves identical',flush=True)
    plot(rows)
    report=dict(inward_degrees=INWARD,outward_degrees=OUTWARD,models=rows,installed=False,
        yaw_reference='src/Common/common_cegun.cpp:135, -atan2(local.x,-local.z)',
        parent_limit_reference='src/Common/common_cattachment.cpp:132-162; parent arc 75 degrees; native br_auto_shotgun/br_mass_driver/br_railgun HpConnect has +/-360 degrees, normalized to full circle',
        game_DATA_written=False,pythonlancer_written=False,game_launched=False)
    save(OUT/'manifest.json',report)
    text=['# Крыльевые пушки пиратской линейки BW','',
        'Внутрь 15°, наружу 60° вместо прежних примерно 45° в обе стороны.',
        'Fighter: HpWeapon03/04. Elite и elite2: HpWeapon03/04/05/06.',
        'Левый борт: Min −15°, Max +60°. Правый: Min −60°, Max +15°.',
        'Положения, ориентации, оси и владельцы HP сохранены; остальные HP не изменены.',
        'Сверены все листья UTF после обратной нормализации свежей экспортной соли:',
        'меняются только Min/Max выбранных пушек. Геометрия, UV, LOD, wire и анимации идентичны.',
        'SUR остаётся прежним, поскольку трансформации оборудования не менялись.',
        'Исходники — текущие игровые CMP и совпадающие с ними ручные review_open.',
        'Направление проверено по CEGun::ComputeAimAngles: -atan2(local.x, -local.z).',
        'У проверенных br_auto_shotgun, br_mass_driver, br_railgun HpConnect имеет ±360°.',
        'Новый полный сектор 75° уже этого нормализуемого полного круга, поэтому при соединении',
        'движок выбирает ограничения корабельного HP (common_cattachment.cpp).',
        'В игре поведение ещё не проверялось; игру запускает пользователь.','',
        '## Файлы','']
    for row in rows:
        p=OUT/row['model']/(row['model']+'.cmp');text.append(f'- [{p}]({p.as_posix()})')
    text+=['',f'Схема: [{OUT/"arcs.png"}]({(OUT/"arcs.png").as_posix()}).','',
        'Подготовлены офлайн. Размещение в DATA требует отдельного разрешения пользователя.',
        'Для будущих экспортов использовать новые authoring_controls и review_open из этого каталога.','']
    (OUT/'README.md').write_text('\n'.join(text),encoding='utf8')

if __name__=='__main__':main()
