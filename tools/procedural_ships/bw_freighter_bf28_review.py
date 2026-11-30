"""Validate the saved offline BF28 prototype and assemble its review gallery."""
import hashlib
import html
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw,ImageFont

import bw_freighter_bf28 as author

f=author.f
OUT=author.OUT
REVISION=sys.argv[sys.argv.index('--revision')+1] if '--revision' in sys.argv else 'bf28_01'
assert REVISION in ('bf28_01','bf28_02')
OUT=OUT.parent/REVISION


def read(name):return json.loads((OUT/name).read_text(encoding='utf8'))


def main():
    manifest=read('manifest.json');geometry=read('geometry.json')
    blend=read('blend_readback.json');qa=read('blender_validation.json')
    assert qa['geometry_sha256']==f.digest(OUT/'geometry.json')
    assert blend['sha256']==f.digest(Path(blend['path']))
    assert blend['reopened'] and blend['embedded_controls']
    assert not qa['sampled_motion_contacts'],qa['sampled_motion_contacts']
    for path,sha in manifest['sources'].items():assert f.digest(Path(path))==sha,path
    animated=next(e for e in manifest['exports'] if e['animated'])
    assert f.digest(Path(animated['path']))==animated['sha256']
    _,nodes=f.mesh.read_tree(Path(animated['path']).read_bytes())
    _,native=f.mesh.read_tree(author.SOURCE.read_bytes())
    assert author.source_controls(nodes)==author.source_controls(native)
    names=f.component_map(nodes);local=f.local_geometry(nodes)
    zero,_=f.audit.transforms(nodes,None)
    folded,_=f.audit.transforms(nodes,('Sc_extend wing',1))
    flight,_=f.audit.transforms(nodes,('Sc_extend wing',0))
    launched,_=f.audit.transforms(nodes,('Sc_launch extend',1))
    rest_delta=max(max(float(abs(zero[k][i]-folded[k][i]).max()) for i in (0,1)) for k in zero)
    launch_delta=max(max(float(abs(launched[k][i]-flight[k][i]).max()) for i in (0,1)) for k in zero)
    assert max(rest_delta,launch_delta)<1e-7
    world={}
    for file,gs in local.items():
        r,t=flight[file.lower()];out=[]
        for g in gs:
            q=g['corners'].copy();q[...,:3]=q[...,:3]@r.T+t;q[...,3:6]=q[...,3:6]@r.T
            out.append(dict(g,corners=q))
        world[names[file]]=out
    cabin=[]
    for e in geometry['objects']:
        if e['category']!='Immutable native cabin':continue
        lookup={g['material']:cKDTree(g['corners'].reshape(-1,8)) for g in world[e['owner']]}
        maximum=0
        for g in e['groups']:
            points=np.array(g['corners']).reshape(-1,8)
            distance,_=lookup[g['material']].query(points);maximum=max(maximum,float(distance.max()))
        assert maximum<5e-6,(e['name'],maximum)
        cabin.append(dict(object=e['name'],all_position_normal_uv_corners_preserved=True,maximum_error=maximum))
    mats=f.audit.material_table([author.MAT,author.ENV])
    used={g['material'] for gs in local.values() for g in gs}
    assert used<=mats.keys()
    assert not any('metal' in (mats[m]['name']+' '+mats[m]['texture']).lower() for m in used)
    assert not any(n.name.lower() in ('material library','texture library') for n in nodes[0].children)
    report=dict(stage='Offline artistic prototype validation, not game or final production acceptance',
        animated_cmp_sha256=animated['sha256'],blend_sha256=blend['sha256'],
        authoring_geometry_sha256=f.digest(OUT/'geometry.json'),
        native_cabin=cabin,all_55_native_hardpoints_and_animation_payloads_identical=True,
        native_zero_equals_stowed_maximum_matrix_error=rest_delta,
        launch_end_equals_flight_maximum_matrix_error=launch_delta,
        motion_samples_per_mechanism=qa['swept_samples_per_mechanism'],motion_triangle_contacts=0,
        compartment_front_facing_ray_hits=len(qa['cargo_inward_ray_hits']),
        materials=[mats[m]['name'] for m in sorted(used)],external_material_libraries_only=True,
        game_source_and_mat_unchanged=True,game_launched=False,
        limitations=['31 sampled poses per mechanism are not a continuous collision proof.',
            'HP are preserved references; engine/nozzle and equipment placements are not finalized.',
            'New UVs are an initial physical-scale native patch layout, not an accepted art pass.',
            'No final SUR, damage caps, distant LODs, HUD wire or deployment in this shape prototype.'])
    author.dump(OUT/'validation.json',report)
    labels=[('form_front_34','Форма — спереди'),('form_rear_34','Форма — сзади'),
        ('form_side','Профиль'),('form_top','Вид сверху'),('form_rear','Корма — три двигателя'),
        ('form_belly','Днище'),('form_folded','Крылья убраны'),('form_hold','Открытый трюм'),
        ('texture_front_34','Материалы — первый проход'),('texture_rear_34','Материалы — сзади')]
    # Offline review sheet: actual Blender renders, never AI-painted geometry.
    sheet=Image.new('RGB',(1600,1240),(29,32,37));draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',22)
    for i,(name,label) in enumerate(labels[:6]):
        im=Image.open(OUT/(name+'.png')).convert('RGB');im.thumbnail((800,365))
        x=(i%2)*800;y=(i//2)*410
        sheet.paste(im,(x+(800-im.width)//2,y+34));draw.text((x+22,y+8),label,fill=(225,227,229),font=font)
    sheet.save(OUT/'form_sheet.jpg',quality=94)
    art=Path(next(p for p in manifest['sources'] if p.endswith('BF28_sheet.png')))
    sections=[]
    for name,label in labels:
        cat='textures' if name.startswith('texture') else ('motion' if name in ('form_folded','form_hold') else 'form')
        sections.append(f'<figure data-kind="{cat}"><a href="{name}.png"><img loading="lazy" src="{name}.png" alt="{html.escape(label)}"></a><figcaption>{html.escape(label)}</figcaption></figure>')
    links=[]
    for name,label in [('bw_pir_freighter_bf28.blend','Blender — редактируемая сцена'),
        ('bw_pir_freighter_bf28_review_open.cmp','CMP — статичная полётная поза'),
        ('bw_pir_freighter_bf28_animated.cmp','CMP — анимированный прототип'),('README.md','Заметки этапа')]:
        links.append(f'<p><a class="file" href="{name}">{label}</a><code>{html.escape(str(OUT/name))}</code></p>')
    content='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BW Freighter — BF28 / 01</title><style>
*{box-sizing:border-box}body{margin:0;background:#171b20;color:#e6e8eb;font:17px/1.55 system-ui,sans-serif}
main{max-width:1480px;margin:auto;padding:30px}h1{font-size:42px;margin:0 0 10px}h2{font-size:24px;margin-top:36px}
p{max-width:1100px;color:#b8c0ca}a{color:#f2ba70;text-decoration:none}a:hover{text-decoration:underline}
.badge{font-size:13px;letter-spacing:.15em;color:#f2ba70}nav{position:sticky;top:0;background:#171b20e8;padding:14px 0;z-index:1;backdrop-filter:blur(12px)}
button{background:#292f38;color:#e6e8eb;border:1px solid #454e5d;border-radius:5px;padding:10px 17px;margin:3px;cursor:pointer}
button.active{background:#b68043;color:white}.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}figure{margin:0;background:#242a32;border:1px solid #343d49;border-radius:8px;overflow:hidden}
img{width:100%;display:block}figcaption{padding:13px 18px}.art{max-width:950px}code{display:block;font-size:12px;overflow-wrap:anywhere;color:#a2adb9;margin:5px 0 20px}.file{font-weight:650}
@media(max-width:800px){main{padding:16px}.grid{grid-template-columns:1fr}h1{font-size:30px}}
</style><main><div class="badge">BF28 / 01 · ПЕРВЫЙ ПРОТОТИП ФОРМЫ</div>
<h1>BW pirate freighter</h1><p>Шевронные закрытые ниши, длинная передняя часть, три двигателя и короткие сдвижные крылья.
Родная кабина сохранена целиком. Цветные виды показывают первоначальную раскладку штатных текстур; форму удобнее оценивать на светлых видах.</p>
<nav><button class="active" data-filter="all">Все виды</button><button data-filter="form">Форма</button><button data-filter="motion">Механизмы</button><button data-filter="textures">Материалы</button><a href="#files">Файлы</a> · <a href="#art">Выбранный арт</a></nav>
<div class="grid">'''+''.join(sections)+'''</div><h2 id="art">Выбранный BF28</h2><p>Концепт принят 19 ноября. Текущий прототип ещё ожидает художественного ревью.</p>
<a href="'''+art.as_uri()+'''"><img class="art" src="'''+art.as_uri()+'''" alt="Выбранный BF28"></a>
<h2 id="files">Продолжить работу</h2><p>В Blender: кадр 1 — полёт; 46 — крылья убраны; 80 — полёт; 180 — трюм открыт. Текстуры, исходные controls и скрипты упакованы в сцену.</p>
'''+''.join(links)+'''<p>Это офлайн-прототип. Хардпоинты сохранены из исходника как опорные; финальная расстановка оборудования, UV, LOD, SUR и разрушения ещё предстоят.</p>
</main><script>document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-filter]').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('figure').forEach(f=>f.hidden=b.dataset.filter!=='all'&&f.dataset.kind!==b.dataset.filter)});</script></html>'''
    if REVISION=='bf28_02':
        content=content.replace('BF28 / 01','BF28 / 02').replace('ПЕРВЫЙ ПРОТОТИП ФОРМЫ','ПЕРЕСОБРАННАЯ ФОРМА')
        content=content.replace('Шевронные закрытые ниши, длинная передняя часть, три двигателя и короткие сдвижные крылья.',
            'После отклонённого /01: плечи заходят вперёд рядом с родной кабиной; ширина борта меняется по длине. '
            'Пересобраны наклонные щёки, нижний клин, крылья и ступенчатые посадки двигателей.')
        content=content.replace('Цветные виды показывают первоначальную раскладку штатных текстур; форму удобнее оценивать на светлых видах.',
            'Главная проверка этого этапа — крупные плоскости и силуэт без текстур. UV осталась предварительной.')
        comparison='<h2>Изменение объёма — /01 и /02</h2><div class="grid">'
        for view in ['form_front_34','form_side']:
            for rev,label in [('bf28_01','Отклонённый /01'),('bf28_02','Новая форма /02')]:
                uri=(OUT.parent/rev/(view+'.png')).as_uri()
                comparison+=f'<figure><a href="{uri}"><img loading="lazy" src="{uri}"></a><figcaption>{label}</figcaption></figure>'
        comparison+='</div>'
        content=content.replace('<h2 id="art">',comparison+'<h2 id="art">')
    (OUT/'index.html').write_text(content,encoding='utf8')
    print(json.dumps(dict(validation='pass',triangles=manifest['total_triangles'],gallery=str(OUT/'index.html'))))


if __name__=='__main__':main()
