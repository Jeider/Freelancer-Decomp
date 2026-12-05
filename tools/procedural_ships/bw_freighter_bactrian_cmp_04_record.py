"""Record the reviewed offline geometry and preserve its editable source."""
import json
import sys

import bw_freighter_bactrian_cmp_04 as b
import bw_freighter_bactrian_cmp_03_record as previous

ROOT, OUT = b.ROOT, b.OUT
TITLE = '# BF28 — Бактриан CMP/04: цельная корма, окантовки и новый центр'


def read(name):
    return json.loads((OUT/name).read_text('utf8'))


def docs():
    manifest, check, valid = read('manifest.json'), read('native_check.json'), read('validation.json')
    assert valid['reopened'] and valid['geometry_sha256'] == b.u.digest(OUT/'geometry.json')
    assert valid['blend_sha256'] == b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    note = TITLE + '''

2 декабря 2026. Офлайн-прототип LOD0 для следующего визуального просмотра.
Художественное принятие этой версии пользователем ещё не получено.

## Исходник и решения

Исходник — CMP/03 geometry.json и текущий CMP/03 review_open. Его копия сохранена
в source/user_review_open.cmp; SHA256 проверяется перед экспортом. Не брать более
старые координаты вручную поставленных HP из исходного генератора.

Пользователь подтвердил исправление прежних дефектов геометрии и UV, но отверг
посадку главного двигателя и слишком большую синюю область под передним горбом.
Предыдущая проверка «двигатель помещается внутри кормового контура» была недостаточна:
вокруг маленького двигателя оставалась большая плоская стенка. Это не цельный переход.
Широкое окрашивание рамы и части задника в graphite тоже не соответствовало просьбе
выделить только край. Эти решения CMP/03 считаются заменёнными, история сохранена.

## Двигатель

Главный двигатель построен заново от фактического десятигранного сечения корпуса
на старой координате Z=8,17. Его корневой контур совпадает с обшивкой, начало кожуха
продолжает её наклон. Продольный профиль плавно сужается до 80% корневого сечения
на выходе. Длина остаётся короткой: 2,075; это не возврат прежнего длинного двигателя.
Внешний габарит теперь определяется корпусом, а не произвольным уменьшением старого
восьмигранника. На стыке нет торчащего воротника и открытой плоской стенки вокруг сопла.

У основания — спокойная окрашенная полоса panel128. Дальше идёт штатная полосатая
текстура двигателя. U рассчитана в физических координатах каждой полной грани;
на продольных сегментах и треугольниках направление не перезапускается. V следует
длине профиля. Толстый выходной торец светлый, внутренние стенки полосатые, задник
с решёткой. Материалы и текстуры только из существующего shared BW MAT.

main_engine остаётся самостоятельным компонентом. Приёмная переборка на Root
сохранена за стыком. Боковые двигатели остаются уменьшенными до 70%, их крепления
и взаимное расположение неизменны. Главный двигатель проверен сбоку и сзади под углом.

## Боковая рама

На обеих сторонах под передним горбом выделены три зоны: узкая внешняя окантовка
graphite шириной 0,065, светлое обрамление panel128 и коричневое поле panel256D внутри.
Graphite занимает около 7,5% площади обрабатываемой рамки с задником вместо заливки
всего объекта. UV обрамления следует его рёбрам, внутренний задник имеет отдельную
общую карту. Короткая диагональная ветвь тоже возвращена к светлой наружной фактуре.
Общий тёмный пояс корпуса сохранён. Контуры и глубины принятой боковой геометрии
не менялись; новые разрезы нужны только для границ материалов/UV. Осмотрены оба борта.

## Центр, HP и анимация

Продольный центр перенесён вперёд на 3,7075 — в середину первой плоской вершины горба.
Её прежний диапазон Z=[−4,865; −2,55] теперь Z=[−1,1575; +1,1575]. X и Y не меняются.
Правило координат: new_position = old_position − (0, 0, −3,7075).
Согласованно преобразованы геометрия, HP и native Cons; ключи анимации сохранены.
Нельзя применять этот перенос повторно при следующем экспорте.

Все 57 имён и владельцев HP сохранены. Для 52 HP взаимное положение относительно
корабля неизменно, меняется только система координат. Четыре HP главного двигателя
и DpMainEngine01 подогнаны к новому соплу/стыку перед общим переносом. Все ориентации,
Axis и ограничения Min/Max сохранены. Точные значения — hardpoints.md и
engine_hardpoint_changes.json. Ручные Mine/CM на боковых двигателях не переставлялись.

Конъюгация трансформаций проверена для трёх native scripts, 81 фазы и 14 компонентов:
3402 матрицы. Разница с ожидаемым общим переносом — ноль. Скалярные ключи байт-в-байт
равны CMP/03. Сохранены нулевая доковая поза, одновременное движение крыльев и люк:
подъём 0,19, затем скольжение наружу 1,23, без поворота и внешних рельсов.

## Проверки и ограничения

Повторно прочитаны все три CMP, проверены 57 HP, свежая индивидуальная соль ресурсов,
внешние материалы, конечные невырожденные UV, совпадение корня двигателя с корпусом.
98 объектов сохраняют исходные поверхности/UV/нормали/материалы после общего переноса.
При проверке учтено, что float32-перенос может удалить микроскопические старые UV-осколки
по штатному порогу вырожденности экспортёра; это не изменение силуэта.
Проверка 81 положения каждого механизма не нашла неожиданных контактов. Проверены
лучи внутренней обшивки трюма и нижних поверхностей створок. Рендеры сделаны OptiX
на NVIDIA GeForce RTX 5080. Blend сохранён и повторно открыт: 23 упакованных изображения,
57 HP, отдельная сцена нулевой базовой позы и встроенные native authoring controls.

Это локальные проверки, не результат в игре. Финальные LOD, SUR, раны разрушения и
wire для этой версии ещё не сделаны. DATA, Pythonlancer и shared MAT не изменялись;
игра не запускалась. Следующий исходник — CMP/04 Blend и актуальный review_open:
сначала сверить возможные новые ручные HP. Исходный out не очищался.
'''
    note += f'\nLOD0: {valid["triangles"]} треугольников. Максимальная ошибка CMP readback: {check["exports"][0]["readback_max_error"]:.9g}.\n'
    for path in (b.USER, OUT/'bw_pir_freighter_review_open.cmp', OUT/'bw_pir_freighter_animated.cmp',
                 OUT/'bw_pir_freighter_review_bay_open.cmp', OUT/'bw_pir_freighter_bf28.blend', OUT/'authoring_controls.json'):
        note += f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note, encoding='utf8')
    previous.append_once(ROOT/'docs/ru/ship_design/model_work_experience.md', TITLE, note)
    lesson = '''## BF28 CMP/04 — стык по корпусу и ширина окрашенной кромки, 2 декабря 2026

Вписанный внутрь стенки двигатель ещё не является продолжением корпуса. Для цельного
перехода брать реальное сечение обшивки и её входящий наклон; проверять вид сбоку,
сзади и в три четверти. Произвольный общий scale старого двигателя оставляет площадку
вокруг него. Короткую длину сохранять отдельно от площади корневого контура.

Просьба о тёмном крае не означает окраску всей рамы или задника. Выделять геометрически
узкую полосу, затем светлую рамку и самостоятельный внутренний материал. Проверять долю
тёмной площади и оба борта. Проекция по ближайшему ребру подходит рамке, но не её заднику.
Невырожденность UV сама по себе не подтверждает хорошее цветовое разделение.

Перенос начала координат должен охватывать HP и Cons, а не только вершины. Для матриц
проверять t_new=t_old+R*offset−offset по всем фазам. Ключи и ограничения сохранять.
Отдельно перечислять HP, действительно подогнанные к новой геометрии, и общий перенос.
Записывать прежние и новые координаты выбранного ориентира, чтобы не выполнить сдвиг дважды.
Сохранять текущий ручной review CMP как источник; итоговый Blend упаковывать и переоткрывать.
'''
    previous.append_once(ROOT/'docs/ru/ship_design/model_review_lessons.md', '## BF28 CMP/04', lesson)
    table = '# CMP/04 — хардпоинты\n\nНовый центр уже применён. 52 HP сохраняют относительные позиции; 5 HP главного двигателя подогнаны к новому контуру. Ориентации и ограничения сохранены.\n\n| HP | Владелец | X / Y / Z |\n|---|---|---|\n'
    for h in sorted(read('hardpoint_proposal.json'), key=lambda h:h['name'].lower()):
        pos = ' / '.join(f'{v:.5f}' for v in h['values']['Position'])
        table += f'| {h["name"]} | {h["owner"]} | {pos} |\n'
    (OUT/'hardpoints.md').write_text(table, encoding='utf8')
    labels = [('engine_join','Стык двигателя и корпуса'), ('engine_side','Профиль кормы'),
        ('side_frame','Левый борт: кромка, светлая рама, внутреннее поле'), ('starboard_frame','Правый борт'),
        ('flight','Полёт'), ('base','Нулевая базовая поза'), ('engines','Все двигатели'),
        ('cargo_full','Открытый трюм'), ('cargo_half','Промежуточный ход'),
        ('cargo_low','Створки над корпусом'), ('cargo_open','Внутренняя обшивка'),
        ('rear_belly','Днище'), ('main_engine_removed','Приёмная переборка без main_engine')]
    html = '''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/04</title>
<style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан CMP/04</h1><p>Двигатель продолжает контур корпуса. Под передним горбом — узкая синяя кромка, светлая рама, коричневая ниша. Центр перенесён вперёд на 3,7075. Офлайн-прототип LOD0.</p>'''
    for name in ('bw_pir_freighter_review_open.cmp','bw_pir_freighter_animated.cmp',
                 'bw_pir_freighter_review_bay_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html += f'<p><a href="{name}">{OUT/name}</a></p>'
    html += '<div class="grid">'
    for name,label in labels:
        assert (OUT/(name+'.png')).exists()
        html += f'<figure><a href="{name}.png"><img src="{name}.png"></a><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div>', encoding='utf8')
    intro = f'**2 декабря: BF28 CMP/04 — цельная корма, узкая синяя окантовка и центр у первого горба.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        previous.common.prepend(p,'**2 декабря: BF28 CMP/04',intro)
    for name in ('selection.json','design_direction.json'):
        p=b.native.TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_cmp_04_review',scope='Hull-derived short main engine, narrow blue trim, forward origin')
        if not any(h['stage']=='bf28_cmp_04' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_04',date='2026-12-02',request=d['scope']))
        b.native.dump(p,d)
    previous.append_once(ROOT/'AGENTS.md','BF28 CMP/04, 2 December:', '''BF28 CMP/04, 2 December: current offline source is
out/ship_design/bw_family/freighter/prototypes/bf28_cmp_04. CMP/03's small engine
inside a large flat stern wall and broad blue flank were rejected. Main engine
now starts at the actual ten-sided hull section and follows its incoming tangent;
length remains 2.075. Narrow graphite edge only; pale panel128 frame and brown
panel256D bed. Side pods/brackets and accepted flank shape stay unchanged.
Origin moved forward to the middle of the first hump plateau: old offset
(0,0,-3.7075), new=old-offset. Geometry, HP and Cons ALREADY rebased; never repeat.
All 57 HP retained; 52 relative positions exact, five main-engine HP refitted.
All orientations/limits and native scalar keys preserved; 3402 matrix samples
verify the origin conjugation. Preserve the current review_open as HP authority.
Separate main_engine, closed hold, rail-free sliding lids and native dock pose
remain. Offline LOD0 only; no final LOD/SUR/damage or DATA deployment yet.
''')


def register():
    v=read('validation.json')
    assert v['reopened'] and v['blend_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    assert not read('motion_check.json')['contacts']
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    assert b.u.digest(ROOT/m['editable_scene']['path'])==m['editable_scene']['sha256']
    if m['editable_scene']['path']!=previous.row(OUT/'bw_pir_freighter_bf28.blend')['path']:
        for field in ('editable_scene','hardpoint_source','hardpoint_provenance'):
            m['previous_'+field]=m[field]
    m.update(editable_scene=previous.row(OUT/'bw_pir_freighter_bf28.blend'),
        hardpoint_source=previous.row(OUT/'authoring_controls.json'),
        hardpoint_provenance=previous.row(OUT/'bw_pir_freighter_animated.cmp'),
        manual_review_cmp=previous.row(OUT/'bw_pir_freighter_review_open.cmp'),
        pinned_user_hp_source=previous.row(b.USER),status='active_uninstalled_bf28_cmp_04_review',
        notes='Hull-derived main engine, narrow blue flank trim. Origin already shifted forward 3.7075; 57 HP, 52 relative placements unchanged and 5 refitted. Native motion preserved. Offline LOD0.')
    b.native.dump(p,d)


if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
