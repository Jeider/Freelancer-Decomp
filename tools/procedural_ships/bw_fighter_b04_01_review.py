"""Validate the limited fighter derivation and make its offline review index."""
from collections import Counter
from html import escape
import json
from pathlib import Path

import numpy as np
import bw_fighter_b04_01 as q

OUT, f, b = q.OUT, q.f, q.b


def rows(obj):
    return np.concatenate([np.array(g['corners']) for g in obj['groups']])


def geometric_rows(obj):
    return Counter(t[:,:6].tobytes() for t in rows(obj))


def underside_rays(data):
    ts = np.concatenate([rows(o) for o in data['objects'] if o['category'] != 'Native rig helpers'])
    points = ts[:,:,:3]; e1 = points[:,1]-points[:,0]; e2 = points[:,2]-points[:,0]
    direction = np.array([0.,1.,0.]); p = np.cross(direction,e2); det = np.einsum('ij,ij->i',e1,p)
    inverse = np.divide(1.,det,out=np.zeros(len(det)),where=abs(det)>1e-10)
    normals = np.cross(e1,e2); normals /= np.linalg.norm(normals,axis=1)[:,None]
    proof = []
    for x in (-.78,-.39,0.,.39,.78):
        for z in np.linspace(-4.9,4.95,37):
            origin = np.array([x,-2.,z]); t = origin-points[:,0]
            u = np.einsum('ij,ij->i',t,p)*inverse
            cross = np.cross(t,e1); v = cross@direction*inverse
            distance = np.einsum('ij,ij->i',e2,cross)*inverse
            ids = np.where((abs(det)>1e-10)&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)&(distance>1e-6))[0]
            assert len(ids), ('Missing underside surface',origin)
            index = ids[np.argmin(distance[ids])]
            hit = origin+distance[index]*direction
            assert normals[index]@direction < -.1, ('Back face at underside',origin,hit)
            assert -.92 < hit[1] < -.30, ('Unexpected belly height',origin,hit)
            proof.append(dict(origin=origin,hit=hit,front_facing=True))
    return proof


def main():
    manifest = q.read(OUT/'manifest.json'); data = q.read(OUT/'geometry.json')
    baseline = q.read(q.GEOMETRY); original = {o['name']:o for o in baseline['objects']}
    blend = q.read(OUT/'blend_validation.json')
    assert f.digest(Path(blend['blend'])) == blend['sha256']
    assert f.digest(OUT/'geometry.json') == blend['geometry_sha256']
    assert f.digest(OUT/q.NAME) == manifest['export']['sha256']
    assert manifest['export']['embedded_materials'] is False
    exact = []; modified = []
    for obj in data['objects']:
        previous = original[obj['name']]
        assert geometric_rows(obj) == geometric_rows(previous), obj['name']
        if obj == previous: exact.append(obj['name'])
        else:
            assert obj['name'] == manifest['belly_material_changes']['object']
            # All upper and side faces above the underside restriction remain
            # identical, including native UVs and material assignments.
            def upper(o):
                return Counter((g['material'],np.array(t).tobytes()) for g in o['groups']
                               for t in g['corners'] if np.array(t)[:,1].max() >= -.30)
            assert upper(obj) == upper(previous)
            modified.append(obj['name'])
    assert len(exact) == 24 and len(modified) == 1
    assert len(data['objects']) == 25 and manifest['triangles'] == 7584
    assert manifest['bounds'][0][1] > -.92
    for path,sha in data['sources'].items(): assert f.digest(Path(path)) == sha, path
    _,nodes = q.elite.tree(OUT/q.NAME)
    assert not any(owner in q.LOWER_OWNERS for owner in f.component_map(nodes).values())
    assert not any(n.name.lower() == 'animation' for n in nodes[0].children)
    used = {g['material'] for o in data['objects'] for g in o['groups']}
    materials = f.audit.material_table([q.elite.MAT,q.elite.ENV])
    for mid in used:
        assert mid in materials
        assert 'metal' not in materials[mid]['texture'].lower()
    rays = underside_rays(data)
    art = q.ROOT/'out/ship_design/bw_family/concepts/round_04/bw_family_B04_VIEWS_B_sheet.png'
    reference = dict(path=str(art),sha256=f.digest(art),observations=[
        'FIGHTER: one lateral wing pair and one central engine, without ELITE lower tier',
        'BOTTOM: shallow longitudinal panel fields and mechanical stern recesses',
        'Current user instruction preserves the accepted upper ELITE model as the starting point'])
    result = dict(status='passed',cmp_sha256=f.digest(OUT/q.NAME),geometry_sha256=f.digest(OUT/'geometry.json'),
        unchanged_objects=exact,underside_uv_only_objects=modified,
        retained_geometry_normals_exact=True,removed_objects=manifest['removed_objects'],
        underside_rays=rays,upper_user_HPs=manifest['hardpoints'],
        shared_materials_only=True,game_files_changed=False,reference=reference,
        preview_scope='static LOD0 prototype; fighter rig, final HP layout, damage, LOD and SUR are not finalized')
    b.dump(OUT/'validation.json',result)
    files=[('CMP для просмотра',q.NAME),('Blender','bw_pir_fighter_b04.blend'),
           ('Описание','README.md'),('Проверки','validation.json')]
    links=''.join(f'<p>{label}<br><a href="{(OUT/name).as_uri()}">{escape(str(OUT/name))}</a></p>' for label,name in files)
    views=[('front','Спереди'),('rear','Сзади'),('side','Низкий профиль'),
           ('bottom','Днище'),('bottom_plan','Днище прямо'),('belly_detail','Четыре неглубокие механические секции')]
    cards=''.join(f'<figure><a href="{name}.png"><img src="{name}.png" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in views)
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BW fighter B04 — прототип 01</title>
<style>body{background:#171e25;color:#e5e8ec;font:16px system-ui;max-width:1500px;margin:30px auto;padding:0 22px}a{color:#8cc7f4;overflow-wrap:anywhere}p{line-height:1.55}.views{display:grid;grid-template-columns:repeat(auto-fit,minmax(450px,1fr));gap:18px}figure{margin:0;background:#222c35}img{display:block;width:100%}figcaption{padding:12px}</style>
<h1>BW fighter B04 — прототип 01</h1><p>Одна пара крыльев, один двигатель, без нижней стойки и гондолы.
Низкий корпус сохраняет неглубокие вырезы. Четыре секции днища выделены механической фактурой panel 256,
обшивка и скосы остаются светлыми. Кабина, нос, верхние арки, крылья и двигатель — из принятого elite.</p>
<p>Статичный LOD0 для просмотра формы. Игровые файлы не изменены. Материалы — из общего bw_pir_ships.mat.</p>'''+links+'<div class="views">'+cards+'</div></html>'
    (OUT/'index.html').write_text(html,encoding='utf8')
    absolute = lambda name: f'[{OUT/name}]({(OUT/name).as_posix()})'
    text = f'''# BW pirate fighter B04 — прототип 01

27 ноября 2026. Пользователь принял проверку разрушений elite и попросил сначала
прототип fighter без нижнего выступа, с низким, но фактурным днищем.

Просмотр: {absolute('index.html')}.
CMP: {absolute(q.NAME)}.
Blender: {absolute('bw_pir_fighter_b04.blend')}.

Основа: `{q.SOURCE}`; SHA256 `{f.digest(q.SOURCE)}`.
Геометрия принятой UV/16: `{q.GEOMETRY}`; SHA256 `{f.digest(q.GEOMETRY)}`.
Референс: `{art}`; SHA256 `{reference['sha256']}`.
На FIGHTER из B04_VIEWS_B одна пара крыльев, осевой двигатель и неглубокие
продольные поля днища. Для этого прототипа использован принятый верх elite,
как следует из текущего запроса, а не новая интерпретация всей формы арта.

Удалены 13 объектов нижнего яруса: стойка, гондола, двигатель, оба нижних крыла,
их площадки, пилоны и служебные владельцы. У 25 оставшихся объектов исходные
вершины и нормали сохранены; у 24 из них полностью сохранены также материалы и UV.
На четырёх существующих неглубоких вырезах основного днища размещены целые
механические участки panel 256 с единым масштабом 0.30 UV/ед.; боковинки тёмные.
Дно не закрывалось накладной плитой. Его малый рельеф и вырезы под кабиной сохранены.

7584 треугольника, только LOD0. Экспорт статичен в полётной позе. Семантические
владельцы сохранены, приватные CMP/VMS имена получили новый экспортный salt,
карта записана в manifest.json. Для редактора используются только
`{q.elite.MAT}` и `{q.elite.ENV}`; новый MAT не создавался.

43 унаследованных HP оставлены для продолжения работы; у 41 все поля сохранены
побайтно. HpEngineGlow поставлен на единственное сопло, HpMount — под новым дном.
14 HP удалённого яруса убраны из прототипа. Окончательная расстановка fighter,
анимации, LOD, разрушения и SUR относятся к будущей финализации после просмотра.
Принятые исходники elite и файлы игры не изменены.

Проверки: экспорт CMP прочитан обратно; сохранённый Blender открыт повторно;
185 лучей снизу попадают в лицевую поверхность днища, включая место бывшей стойки.
Рендеры выполнены через {blend['render_device']['backend']} на {', '.join(blend['render_device']['devices'])},
с явным отсечением обратных граней. Численные проверки не заменяют художественное
принятие нового fighter пользователем. {absolute('validation.json')}.
'''
    (OUT/'README.md').write_text(text,encoding='utf8')
    print('REVIEW VERIFIED',len(exact),'exact objects;',len(rays),'front-facing belly rays;',manifest['triangles'],'triangles',flush=True)


if __name__ == '__main__': main()
