"""Journal, gallery and retained Blender selection for the focused UV/HP fix."""
import json
import sys
import bw_freighter_bactrian_cmp_07 as b
import bw_freighter_bactrian_cmp_03_record as common

ROOT,OUT=b.ROOT,b.OUT
TITLE='# BF28 — Бактриан CMP/07: UV кромок переднего горба и актуальные HP'


def read(name):return json.loads((OUT/name).read_text('utf8'))


def docs():
    v=read('validation.json');assert v['reopened']
    note=TITLE+'''

3 декабря 2026. Локальная завершающая правка визуального прототипа; новое
художественное принятие ещё не получено. Офлайн LOD0, установка не выполнялась.

## Источник и задача

Основа — CMP/06 Blender и geometry.json. Пользователь указал растянутую UV
кромки переднего горба при взгляде сверху и попросил подвинуть HP двигателей
вплотную к соплам. Затем сообщил о ручной правке Contrail03/04 и добавлении
Contrail05/06. Текущий CMP/06 review_open закреплён в source/user_review_open.cmp,
SHA256 `c6b730a32678db45870ffa4660faf476ec1715828cbfe2491938979c8504e341`.
В нём 59 HP. Его содержимое, включая владельцев и все поля, авторитетно.

## UV и сохранённая форма

Проблема возникла в CMP/05: общая Y/Z-проекция боковой стенки применялась также
к уступам и стенкам толщины. Она была невырожденной, но растягивалась до 6,84 раза.
Теперь эти грани имеют физические ортогональные координаты вдоль направления
края и поперёк собственной плоскости. Все треугольники одной плоской полосы
используют общую карту. Спокойный участок panel256 заменяет размазанное продолжение
решёток на кромке. Материалы прежние; тёмная тонкая окантовка, светлая рама
и широкие механические задники сохранены. Исправление выполнено на двух бортах,
на нижнем уступе и возвратных гранях верхней панели.

Изменены UV 2456 треугольников; максимальная анизотропия исправленной области
около 1,000001. Все положения вершин, нормали, материалы, число треугольников
и владельцы геометрии точны относительно CMP/06. Форма двигателя, сужение кормы
и соотношение сторон торца неизменны. Осмотрены совпадающие виды до/после
port_rim, starboard_rim и lower_lip. Первоначальное смещение полосы UV за границу
атласа устранено центрированием поперечной координаты в спокойном участке.

## Хардпоинты

HpContrail03/04 остаются на Root в новых ручных позициях. Новые HpContrail05/06
остаются на bf28_crown_lod1. Все четыре дерева HP и их владельцы побайтно
равны пользовательскому файлу. Из 59 HP 55 полностью неизменны. Меняются
только позиции HpEngine01/02/03 и HpEngineGlow; ориентации, оси и пределы прежние.

Точки выхлопа поставлены по центру фактических задних решёток, с зазором 0,005
наружу: боковые Z=9,2600 вместо 9,8010; главный и Glow Z=13,1975 вместо 13,9525.
Передняя решётка бокового двигателя исключена при поиске заднего сопла.
Разрушительный DpMainEngine01 и прочие оборудование/свет/контрейлы не переносились.
Точные исходные/новые координаты — hardpoint_changes.json и hardpoints.md.

## Проверки и сохранение

Три свежезасоленных CMP прочитаны обратно; проверены все 59 HP, четыре контрейла,
55 неизменных деревьев, позиции выхлопа и внешние материалы. Cons/Animation
побайтно равны CMP/06. Геометрия не менялась, поэтому повторная проверка движения
не запускалась: сохранён результат CMP/06 с 81 позой каждого механизма.
Blender изменён непосредственно из CMP/06: UV общих мешей обновлена и в BASE,
все HP сверены с новым авторитетным набором, включая новых владельцев и две новые
точки. Сохранённая сцена заново открыта; 59 HP, 23 упакованных изображения.
Рендер: OptiX, NVIDIA GeForce RTX 5080. Рабочая модель — 42585 треугольников.

DATA, Pythonlancer и shared MAT не менялись; игра не запускалась. Это по-прежнему
LOD0-ревью без окончательных LOD/SUR/damage/wire. Исходный out оставлен целиком.
Начинать следующую работу с CMP/07 Blender и актуального review_open, сначала
проверяя новые ручные HP. Не восстанавливать 57-точечный набор из CMP/06.
'''
    for path in (b.USER,OUT/'bw_pir_freighter_review_open.cmp',OUT/'bw_pir_freighter_animated.cmp',OUT/'bw_pir_freighter_bf28.blend'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    common.append_once(ROOT/'docs/ru/ship_design/model_work_experience.md',TITLE,note)
    lesson='''## BF28 CMP/07 — проекция стенки не подходит её уступам, 3 декабря 2026

Проверка ненулевой UV-площади недостаточна: Y/Z-развёртка наклонной кромки может
иметь растяжение 6,84 при формально правильных треугольниках. Отбирать возвратные
грани по фактической ориентации, разворачивать в собственной плоскости с одинаковой
плотностью по двум направлениям и общей картой на всей полосе. Не перезаписывать
широкий задник или принятую окантовку. Проверять сверху обе стороны до/после.
Поперечную координату спокойного участка центрировать, не выпускать за край атласа.

При поздней ручной правке HP закреплять новый review_open целиком: пользователь
может сменить владельца и добавить имена, а не только передвинуть точки. Здесь
Contrail03/04 перешли на Root, а Contrail05/06 добавлены на crown. При переносе
выхлопа к соплу использовать фактическую заднюю решётку, не максимум корпуса
и не среднее между передней/задней решётками. Ориентации HP сохранять отдельно.
'''
    common.append_once(ROOT/'docs/ru/ship_design/model_review_lessons.md','## BF28 CMP/07',lesson)
    table='# CMP/07 — 59 хардпоинтов\n\n55 HP точны из пользовательского review_open. Перемещены только Engine01/02/03 и EngineGlow.\n\n| HP | Владелец | X / Y / Z |\n|---|---|---|\n'
    for h in sorted(read('hardpoint_proposal.json'),key=lambda h:h['name'].lower()):
        pos=' / '.join(f'{v:.5f}' for v in h['values']['Position'])
        table+=f'| {h["name"]} | {h["owner"]} | {pos} |\n'
    (OUT/'hardpoints.md').write_text(table,encoding='utf8')
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/07</title>
<style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан CMP/07</h1><p>UV кромок переднего горба исправлена с обеих сторон. 59 HP: ручные Contrail03–06 сохранены, выхлоп у решёток сопел. Офлайн LOD0.</p>'''
    for name in ('bw_pir_freighter_review_open.cmp','bw_pir_freighter_animated.cmp','bw_pir_freighter_review_bay_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html+=f'<p><a href="{name}">{OUT/name}</a></p>'
    html+='<div class="grid">'
    for name,label in [('lower_lip_before','Уступ до'),('lower_lip','Уступ после'),('port_rim_before','Левый борт до'),('port_rim','Левый борт после'),('starboard_rim_before','Правый борт до'),('starboard_rim','Правый борт после'),('flight','Общий вид'),('engine_rear','Неизменная форма сопла')]:
        assert (OUT/(name+'.png')).exists()
        html+=f'<figure><a href="{name}.png"><img src="{name}.png"></a><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div>',encoding='utf8')
    intro=f'**3 декабря: BF28 CMP/07 — UV кромок, выхлоп у сопел, 59 пользовательских HP.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        common.common.prepend(p,'**3 декабря: BF28 CMP/07',intro)
    for name in ('selection.json','design_direction.json'):
        p=b.native.TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_cmp_07_review',scope='Physical rim UV; engine HP at grilles; 59 user HP including corrected/new contrails')
        if not any(h['stage']=='bf28_cmp_07' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_07',date='2026-12-03',request=d['scope']))
        b.native.dump(p,d)
    common.append_once(ROOT/'AGENTS.md','BF28 CMP/07, 3 December:', '''BF28 CMP/07, 3 December: current offline source is
out/ship_design/bw_family/freighter/prototypes/bf28_cmp_07. All geometry, engine
shape and Cons/Animation exact CMP06; only front-hump return UV fixed in physical
surface coordinates. Current user review has 59 HP. Preserve edited Contrail03/04
on Root and new Contrail05/06 on bf28_crown_lod1, with exact trees and owners.
Only Engine01/02/03 and EngineGlow positions moved to actual aft grille +0.005.
55 other HP exact. Do not restore the older 57-point set. Source review SHA
c6b730a32678db45870ffa4660faf476ec1715828cbfe2491938979c8504e341.
Check current CMP07 review_open before further changes. Offline LOD0 only;
final LOD/SUR/damage/wire and deployment remain separate stages.
''')


def register():
    v=read('validation.json');assert v['reopened']
    assert v['blend_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    assert b.u.digest(ROOT/m['editable_scene']['path'])==m['editable_scene']['sha256']
    if m['editable_scene']['path']!=common.row(OUT/'bw_pir_freighter_bf28.blend')['path']:
        for field in ('editable_scene','hardpoint_source','hardpoint_provenance'):m['previous_'+field]=m[field]
    m.update(editable_scene=common.row(OUT/'bw_pir_freighter_bf28.blend'),hardpoint_source=common.row(OUT/'authoring_controls.json'),
        hardpoint_provenance=common.row(OUT/'bw_pir_freighter_animated.cmp'),manual_review_cmp=common.row(OUT/'bw_pir_freighter_review_open.cmp'),
        pinned_user_hp_source=common.row(b.USER),status='active_uninstalled_bf28_cmp_07_review',
        notes='Physical front-hump rim UV; all geometry/animation unchanged. Current user 59 HP: Contrail03/04 Root, new Contrail05/06 crown exact. Only Engine01/02/03/Glow moved to aft grilles. Offline LOD0.')
    b.native.dump(p,d)


def archive_receipt():
    packed=json.loads((ROOT/'assets/design/packed_ship_sources.json').read_text('utf8'))
    row=next(s for s in packed['scenes'] if s['model']=='bw_pir_freighter' and s['role']=='main')
    assert row['source']==common.row(OUT/'bw_pir_freighter_bf28.blend')['path']
    assert row['source_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert row['external_image_dependencies']==0 and row['original_unchanged']
    path=ROOT/'assets/design/files'/row['path']
    note=f'## CMP/07 — архивная проверка\n\nBlender упакован и заново открыт; геометрия, UV, rig, анимация и пиксели сохранены. 23 изображения встроены. Рабочий оригинал неизменён.\n\n[{path}]({path.as_posix()}), SHA256 `{row["sha256"]}`. Локальное хранение в проекте, не установка и не off-disk backup.\n'
    for path in (OUT/'README.md',ROOT/'docs/ru/ship_design/model_work_experience.md'):
        common.append_once(path,'## CMP/07 — архивная проверка',note)


if __name__=='__main__':
    if '--register' in sys.argv:register()
    elif '--archive' in sys.argv:archive_receipt()
    else:docs()
