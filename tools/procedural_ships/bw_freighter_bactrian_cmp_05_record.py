"""Journal and register the fifth offline CMP review."""
import json
import re
import sys
import bw_freighter_bactrian_cmp_05 as b
import bw_freighter_bactrian_cmp_03_record as common

ROOT,OUT=b.ROOT,b.OUT
TITLE='# BF28 — Бактриан CMP/05: симметричный двигатель и разнообразие боковой UV'


def read(name):return json.loads((OUT/name).read_text('utf8'))


def docs():
    v=read('validation.json');c=read('native_check.json');m=read('manifest.json')
    assert v['reopened'] and v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    # Repair the prior shell-written note: its Cyrillic was lost before Python
    # received stdin. Keep the actual CMP04 archival result as dated history.
    repair='''\n## CMP/04 — проверка сохранённого Blender

Упакованная копия повторно открыта: геометрия, UV, нормали, rig, ключи анимации
и пиксели текстур совпали с рабочим исходником. 23 изображения встроены, внешних
зависимостей нет. Рабочий оригинал не изменён. Исторический SHA256 архивной копии
CMP/04: `458aeae515a521a68f14c606ddbd140da4db0b4c0a31037de7c272002dfa0b8a`.
Это локальное хранение в проекте, не off-disk backup и не публикация.
'''
    for path in (b.SOURCE/'README.md',ROOT/'docs/ru/ship_design/model_work_experience.md'):
        text=path.read_text('utf8')
        fixed=re.sub(r'\n## CMP/04 \?.*?(?=\n# BF28|\Z)',lambda _:repair,text,flags=re.S)
        if fixed!=text:path.write_text(fixed,encoding='utf8')
    note=TITLE+'''

2 декабря 2026. Только офлайн-ревью LOD0. Художественное принятие пользователем ещё
не получено. DATA, Pythonlancer и shared MAT не изменены; игра не запускалась.

## Запрос и исходник

После CMP/04 пользователь попросил разнообразить явно повторяющиеся UV боковины,
увеличить главный двигатель вниз для симметрии, сильнее сузить сопло и изучить
UV/окантовку оригинального bw_freighter. Источник геометрии — CMP/04 geometry.json,
авторитетный HP — текущий CMP/04 review_open, сохранённый в source/user_review_open.cmp.
Его SHA сверяется перед экспортом. Принятый центр у середины переднего горба уже
применён в исходнике: дополнительный перенос в этой версии НЕ выполняется.

Оригинальный bw_freighter прочитан непосредственно из CMP вместе с bw_ships.mat.
Изучены реальные вершины, UV и материалы центрального двигателя, а также его виды
сзади и сбоку. В native_reference.json сохранены идентичность источника и геометрия
для воспроизводимого сравнения; native_rear.png показывает нативное сочетание.
Native двигатель сужается примерно до 66% ширины, имеет полосатый наружный кожух,
тонкую светлую кромку, широкую тёмную рамку panel128D и утопленные стенки panel256D.
Это использовано как конструктивный ориентир, чужой двигатель целиком не вставлялся.

## Главный двигатель и стык

Верхняя половина корневого сечения сохранена; нижняя отражена относительно Y=0,21 —
середины бокового пояса. Корневой низ опущен с −0,622 до −2,83, верх остаётся Y=3,25.
Все сечения главного двигателя теперь симметричны вверх/вниз. Продольная длина 2,075
сохранена. Выход кожуха сужен до 64% ширины и 66% высоты корня, внутреннее отверстие
занимает 59% этого выходного сечения. Кожух имеет сильный прямой скос по образцу native.

Чтобы увеличенный вниз двигатель не оказался висящим отдельно, нижняя кормовая
обшивка перестроена от старой Z=6,32 до Z=8,17. Начало и боковые границы соединены
с прежним корпусом, задний контур совпадает с новым двигателем. Приёмная переборка
Root расширена соответственно. Верхняя корма, её ниши и пилоны не деформировались.
main_engine остаётся самостоятельным компонентом для будущего разрушения.

UV полосатого кожуха рассчитывается по физической поперечной координате каждой
полной грани, без изменения направления на отдельных треугольниках. Используется
полная высота native engine texture, включая окрашенную полосу у основания.
Край сопла: тонкий светлый panel128, широкая рамка panel128D с направленным вдоль
контура рисунком, panel256D внутри и существующая решётка задника. Никаких новых MAT.

## Боковая UV

У верхнего поля и нижнего пояса под передним горбом теперь отдельные явно заданные
карты из разных областей panel256. Вместо повторения двух одинаковых crops по сетке
использованы три различные области на каждом уровне: жалюзи, сотовая решётка,
механические трубы, спокойные поля и заклёпанный пояс. Одинаковые решётки больше
не стоят друг над другом. Существующие светлые рамы и узкий graphite край сохранены.
Обе боковины обработаны одинаково по структуре; геометрический силуэт и глубины
ниш не менялись. Разрезы только UV, площади поверхностей сверены до/после.

## HP, анимация и проверки

Сохранены все 57 HP и их владельцы. 52 HP полностью неизменны. Пять HP главного
двигателя/стыка перенесены к новому центру сопла, все их ориентации, оси, ограничения
и остальные поля сохранены. Изменения перечислены в engine_hardpoint_changes.json.
Текущие координаты — hardpoints.md. Ручные HP боковых двигателей не переставлялись.
Native Animation и Cons побайтно равны CMP/04: центр, доковая поза, сдвижные крылья
и люк без внешних рельсов сохранены. Боковые двигатели и их крепления неизменны.

Проверены все три freshly salted CMP обратным чтением, внешние shared материалы,
все HP, конечные невырожденные UV, совпадение кормового стыка и симметрия двигателя.
96 объектов сохранены побайтно по геометрии, UV, нормалям и материалам. В экспортёре
проверяется реальный консервативный предел 16-bit: triangles*3 < 65535 для каждого
компонента, вместо прежнего произвольного 21000. UV-разрезы crown дали 21150 граней,
то есть максимум 63450 независимых вершин; обратное чтение индексов успешно.
Проверены 81 положение каждого механизма, лучи обшивки трюма и нижних стенок створок:
неожиданных контактов не найдено. Рендеры — OptiX, RTX 5080. Blend сохранён и заново
открыт, 23 изображения упакованы. В нём editable mesh, HP, анимация и отдельная BASE сцена.

Технические промежуточные ошибки исправлены до выдачи: почти коллинеарные quad нижней
кормы заменены явными треугольниками; её X/Z-проекция вырождалась на вертикальной
части, поэтому заменена непрерывной картой длины поперечного контура. Проверено,
что преобразование координат применяется к сохранённым groups, а не временной
копии результата builder.groups(). Эти неудачные попытки не являются принятыми версиями.

## Ограничения и продолжение

Это визуальный прототип, не финальный игровой комплект. Окончательные LOD, SUR,
повреждения и wire пока отсутствуют. Исходный out оставлен целиком. Следующий этап
начинать с CMP/05 Blend и актуального review_open, сначала сверяя ручные правки HP.
Центр повторно не двигать. Художественную оценку отделять от перечисленных проверок.
'''
    note+=f'\nLOD0: {v["triangles"]} треугольников. Ошибка симметрии {c["engine_symmetry_error"]:.3g}, кормового стыка {c["lower_stern_join_error"]:.3g}.\n'
    for path in (b.USER,OUT/'bw_pir_freighter_review_open.cmp',OUT/'bw_pir_freighter_animated.cmp',
                 OUT/'bw_pir_freighter_review_bay_open.cmp',OUT/'bw_pir_freighter_bf28.blend',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    common.append_once(ROOT/'docs/ru/ship_design/model_work_experience.md',TITLE,note)
    lesson='''## BF28 CMP/05 — симметрия и нативная окантовка сопла, 2 декабря 2026

Симметрию двигателя оценивать относительно бокового пояса и самих сечений, а не
только центра bounding box. Увеличение вниз требует перестроить принимающий нижний
корпус и переборку, иначе возникает отдельная нависающая деталь. Сверять контуры
стыков в реальных координатах; сохранять кронштейны боковых двигателей.

Нативный двигатель изучать по mesh/UV, а не памяти: у bw_freighter широкая тёмная
рамка и маленькое отверстие, светлая кромка тонкая. Разные физические грани могут
иметь разные charts, но направление полос не должно перезапускаться по треугольникам.
Для боковины не чередовать два одинаковых crop по сетке: отдельно назначить рисунок
верхнему и нижнему полю, проверить отсутствие одинаковых решёток одна над другой.

Поперечную карту новой нижней обшивки вести по длине контура: X/Z collapse на почти
вертикальных гранях. При изломанном loft использовать явные треугольники и проверять
их UV. builder.groups() может возвращать новую копию: трансформировать именно тот
массив, который будет записан. Native Cons/Animation при локальных правках должны
оставаться точными, если пользователь не менял механизм. Начало координат CMP/04
уже перенесено; повторный сдвиг недопустим.
'''
    common.append_once(ROOT/'docs/ru/ship_design/model_review_lessons.md','## BF28 CMP/05',lesson)
    table='# CMP/05 — хардпоинты\n\n52 HP неизменны; пять точек главного двигателя следуют новому центру. Общий центр корабля прежний.\n\n| HP | Владелец | X / Y / Z |\n|---|---|---|\n'
    for h in sorted(read('hardpoint_proposal.json'),key=lambda h:h['name'].lower()):
        pos=' / '.join(f'{v:.5f}' for v in h['values']['Position'])
        table+=f'| {h["name"]} | {h["owner"]} | {pos} |\n'
    (OUT/'hardpoints.md').write_text(table,encoding='utf8')
    labels=[('engine_join','Главный двигатель: сужение и окантовка'),('engine_rear','Симметрия сзади'),
        ('engine_side','Профиль и нижний стык'),('native_rear','Оригинальный bw_freighter — образец'),
        ('side_frame','Разные UV верхнего и нижнего полей'),('starboard_frame','Второй борт'),
        ('flight','Полёт'),('flight_rear','Сзади'),('base','Доковая поза'),('rear_belly','Днище'),
        ('cargo_full','Открытый трюм'),('cargo_half','Промежуточный ход')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/05</title>
<style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан CMP/05</h1><p>Двигатель увеличен вниз для симметрии, сопло сильнее сужено. Окантовка по схеме оригинального bw_freighter. На боковине разные UV верхнего и нижнего полей. Центр, боковые двигатели, крепления и анимации сохранены. Офлайн LOD0.</p>'''
    for name in ('bw_pir_freighter_review_open.cmp','bw_pir_freighter_animated.cmp','bw_pir_freighter_review_bay_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html+=f'<p><a href="{name}">{OUT/name}</a></p>'
    html+='<div class="grid">'
    for name,label in labels:
        assert (OUT/(name+'.png')).exists()
        html+=f'<figure><a href="{name}.png"><img src="{name}.png"></a><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div>',encoding='utf8')
    intro=f'**2 декабря: BF28 CMP/05 — симметричный вниз двигатель, суженное сопло и разные боковые UV.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        common.common.prepend(p,'**2 декабря: BF28 CMP/05',intro)
    for name in ('selection.json','design_direction.json'):
        p=b.native.TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_cmp_05_review',scope='Symmetric lower stern, tighter native-style nozzle and varied flank UV')
        if not any(h['stage']=='bf28_cmp_05' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_05',date='2026-12-02',request=d['scope']))
        b.native.dump(p,d)
    common.append_once(ROOT/'AGENTS.md','BF28 CMP/05, 2 December:', '''BF28 CMP/05, 2 December: current offline source is
out/ship_design/bw_family/freighter/prototypes/bf28_cmp_05. Main engine lower
half now mirrors the upper about waist Y=0.21; root Y range [-2.83,3.25].
Lower receiving hull and bulkhead follow it. Nozzle outer exit is 64% root
width / 66% height, opening 59% exit size; length 2.075 preserved. Native
bw_freighter mesh/UV informed thin pale lip, dark panel128D rim, panel256D
interior and ribbed shell. Upper/lower forward flank fields use different
explicit crops; retain narrow blue trim and pale frames. Side pods/brackets
and CMP04 origin unchanged. Preserve all 57 HP; only five main-engine HP
positions refitted. Cons/Animation byte-exact. Review_open is the next HP
authority. Offline LOD0 only, no final LOD/SUR/damage or DATA deployment.
''')


def register():
    v=read('validation.json');assert v['reopened']
    assert v['blend_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    assert not read('motion_check.json')['contacts']
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    assert b.u.digest(ROOT/m['editable_scene']['path'])==m['editable_scene']['sha256']
    if m['editable_scene']['path']!=common.row(OUT/'bw_pir_freighter_bf28.blend')['path']:
        for field in ('editable_scene','hardpoint_source','hardpoint_provenance'):m['previous_'+field]=m[field]
    m.update(editable_scene=common.row(OUT/'bw_pir_freighter_bf28.blend'),hardpoint_source=common.row(OUT/'authoring_controls.json'),
        hardpoint_provenance=common.row(OUT/'bw_pir_freighter_animated.cmp'),manual_review_cmp=common.row(OUT/'bw_pir_freighter_review_open.cmp'),
        pinned_user_hp_source=common.row(b.USER),status='active_uninstalled_bf28_cmp_05_review',
        notes='Symmetric lower main engine and native-style narrower nozzle; varied flank UV. Origin, side pods/brackets and native motion unchanged. 57 HP, 52 unchanged, 5 engine points refitted. Offline LOD0.')
    b.native.dump(p,d)


def archive_receipt():
    packed=json.loads((ROOT/'assets/design/packed_ship_sources.json').read_text('utf8'))
    row=next(s for s in packed['scenes'] if s['model']=='bw_pir_freighter' and s['role']=='main')
    assert row['source']==common.row(OUT/'bw_pir_freighter_bf28.blend')['path']
    assert row['source_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert row['external_image_dependencies']==0 and row['original_unchanged']
    note='## CMP/05 — архивная проверка\n\nУпакованная копия повторно открыта: геометрия, UV, нормали, rig, анимация и текстуры сохранены. 23 изображения встроены, внешних зависимостей нет. Рабочий оригинал неизменён.\n\n'
    path=ROOT/'assets/design/files'/row['path']
    note+=f'Локальный архив: [{path}]({path.as_posix()}), SHA256 `{row["sha256"]}`. Это хранение в проекте, не установка и не off-disk backup.\n'
    for path in (OUT/'README.md',ROOT/'docs/ru/ship_design/model_work_experience.md'):
        common.append_once(path,'## CMP/05 — архивная проверка',note)


if __name__=='__main__':
    if '--register' in sys.argv:register()
    elif '--archive' in sys.argv:archive_receipt()
    else:docs()
