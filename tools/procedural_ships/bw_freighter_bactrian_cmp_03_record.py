"""Record the local review, its limitations and the next editable source."""
import json
import sys
import bw_freighter_bactrian_cmp_03 as b
import bw_freighter_bf28_forebody_04_record as common

ROOT, OUT = b.ROOT, b.OUT
TITLE = '# BF28 — Бактриан CMP/03: компактные двигатели, люк без рельсов и UV'


def row(path):
    return dict(path=path.relative_to(ROOT).as_posix(),sha256=b.u.digest(path),bytes=path.stat().st_size)


def append_once(path, marker, text):
    source=path.read_text('utf8')
    if marker not in source:path.write_text(source+'\n\n'+text+'\n',encoding='utf8')


def docs():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    check=json.loads((OUT/'native_check.json').read_text('utf8'))
    motion=json.loads((OUT/'motion_check.json').read_text('utf8'))
    fit=json.loads((OUT/'engine_fit.json').read_text('utf8'))
    hp=json.loads((OUT/'hardpoint_proposal.json').read_text('utf8'))
    validation=json.loads((OUT/'validation.json').read_text('utf8'))
    assert validation['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    note=TITLE+'''

2 декабря 2026. Только офлайн-прототип. Художественное принятие пользователем ещё
не получено. Ничего не установлено в DATA/Pythonlancer; общий MAT не изменён.

## Что отвергнуто и что сохранено

CMP/02 добавил внешние рельсы, башмаки и телескопические опоры после слишком
буквального прочтения просьбы о направляющей. Пользователь отверг эту механику:
её геометрия полностью удалена, отверстия в плечевой обшивке восстановлены из
Bactrian/05. Закрытый трюм, внутренние стенки и нижние поверхности створок сохранены.
Люк открывается в стороны без поворота: первоначальный подъём наружу/вверх 0,19
вместо 0,42, затем боковой ход 1,23. Полный боковой ход каждой створки 1,42.
Два родительских Pris остаются чистыми узлами преобразования без меша: никаких
невидимых подставных кубиков или новых деталей. Открытая крышка идёт над плечом
корпуса с небольшим зазором; это новая версия для визуальной оценки.

## Двигатели и крепления

Главный main_engine сохранён отдельной самостоятельной деталью. Сечение уменьшено
до 72%, длина до 50%: 4,15 → 2,075. Передняя грань теперь Z=8,14, монтажная
переборка Z=8,145: стык перекрыт на 0,005. Весь передний восьмиугольник помещается
в фактический контур монтажной переборки, включая нижние скосы.

Боковые двигатели имеют ровно 70% исходных размеров. Их кронштейны не менялись:
вершины, нормали, UV, материалы, принадлежность компонентам совпадают с CMP/02.
Масштабирование выполнено вокруг конца крепления X=±4,38, Y=−0,72, Z=4,13,
чтобы соединение не распалось. Пробное уменьшение вокруг центра двигателя давало
слишком узкое перекрытие нижнего края подвеса; оно заменено привязкой к стыку.
Продольные сечения проверяют реальное проникновение конца подвеса в корпус пода.
После деформации нормали пересчитаны обратным масштабом; полосатые поверхности
развёрнуты в ортогональных координатах каждого восьмиугольного сектора.

## UV

Треугольные пятна в передних боковых нишах происходили от ошибочного включения
задника в развёртку рамки по ближайшему ребру. Внутренние плоскости обоих бортов
получили собственную общую карту, отделённую от рам. Тёмная окраска рам сохранена.
Кормовые диагонали и нижний кормовой скат переразложены в общей системе координат
поверхности. Продольное направление на боковине идёт по скосу; днище использует
знаковые поперечные координаты, без сворачивания X через abs(). Слишком узкие
полосовые crops первого локального прохода давали мелкую сетку — заменены более
спокойными полями native panel128. Ниши сохраняют panel256, новый MAT не создан.
Крупные планы обоих бортов, кормы и освещённого снизу днища просмотрены.

## Источник хардпоинтов и проверки

Авторитетный источник — CMP/02 review_open, сохранённый в source/user_review_open.cmp.
Его SHA сверяется перед экспортом. Все 57 HP сохранены по именам и владельцам.
49 HP побайтно неизменны. Только позиции 8 HP, принадлежащих двигателям, получили
ровно то же преобразование, что соответствующий двигатель. Включены вручную
поставленные HpMine01 и HpCM01: они не переустановлены по старым центрам пилонов.
Их ориентации, тип, Min/Max и остальные поля сохранены. DpMainEngine01 на Root
не перемещён. Точные исходные/новые координаты — engine_hardpoint_changes.json.

Проверены: повторное чтение всех трёх CMP, новая уникальная соль private ресурсов
каждого экспорта, внешние shared материалы, все HP, непрерывные native каналы,
нулевая базовая поза, 81 положение крыльев и 81 положение трюма без найденных
пересечений, 69 внутренних лучей трюма и 56 лучей нижней поверхности створок.
Трансформные компоненты допускаются движком без визуального меша: EngBase создаёт
handle независимо от результата RendComp; RenderManager::CreateArchetype при
отсутствии MultiLevel/плагина просто не создаёт визуальное представление. Это
проверка локального кода, не запуск игры. Прототип в игре пользователем ещё не проверен.
Blender сохранён и заново открыт, текстуры упакованы. Рендер: OptiX, RTX 5080.

## Ограничения и следующий шаг

Это LOD0, не финальный игровой комплект. Окончательные LOD, SUR, damage-cap меши
и wire ещё не созданы. Сохранены независимый main_engine и раздельные двигатели/
крылья для последующей разрушаемости. Проверка 81 фазы — выборочная проверка
треугольников, не математическое доказательство непрерывного swept volume.
Оборудование не загружалось: зазоры пушек требуют отдельной проверки.

Следующий исходник — CMP/03 Blend и текущий review_open. Перед новой сборкой
снова извлечь ручные HP из review_open и сверить SHA. Не возвращать рельсы,
старые размеры двигателей или старый UV-проектор задников. Старые out-версии
сохранены, текущая работа отдельно зарегистрирована как неопубликованная.
'''
    note+=f'\nLOD0: {sum(manifest["exports"][0]["triangles"].values())} треугольников. Минимальный запас главного стыка по контуру: {fit["min_radial_clearance"]:.6f}.\n'
    for path in (b.USER,OUT/'bw_pir_freighter_animated.cmp',OUT/'bw_pir_freighter_review_open.cmp',
                 OUT/'bw_pir_freighter_review_bay_open.cmp',OUT/'bw_pir_freighter_bf28.blend',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    append_once(ROOT/'docs/ru/ship_design/model_work_experience.md',TITLE,note)
    lesson='''## BF28 CMP/03 — уменьшение подов без изменения подвесов, 2 декабря 2026

Пользователь отверг буквальные внешние рельсы. Не превращать замечание о плавном
прилегании люка в добавление механического декора. Сохранять минимальный подъём,
нужный для прохождения бортика, затем сдвигать створку; проверять полный ход.
Чистый узел Pris не требует видимого меша. Не заменять пустой компонент фиктивной
геометрией ради ограничений экспортёра; экспортировать только реальные VMesh.

Когда крепление должно остаться прежним, уменьшать двигатель относительно его
монтажного стыка. Уменьшение вокруг центра оставляет лишь узкую полоску контакта.
Проверять контуры реальных сечений, не только общие bounding boxes. Монтажные HP
на двигателе масштабировать тем же преобразованием; остальные пользовательские
HP сохранять побайтно. Записывать полный список изменённых координат.

Развёртка рамки по ближайшему ребру применима к кольцу, но не к внутреннему
заднику. Иначе на плоскости остаются диагональные смены направления, даже если
геометрия замкнута и UV нигде не вырождена. Плоскость должна иметь общую карту.
На широком кормовом скате узкие crops дают пёструю сетку; использовать более
широкие спокойные atlas-поля при физически согласованном масштабе. Сохранить
направление длинных рам и знаковые координаты нижней поверхности. Тёмный рендер
днища недостаточен: нужен отдельный освещённый крупный план.

Все эти проверки офлайн. Художественное принятие, native in-game playback и
финальная разрушаемость остаются отдельными этапами.
'''
    append_once(ROOT/'docs/ru/ship_design/model_review_lessons.md','## BF28 CMP/03',lesson)
    table='# CMP/03 — хардпоинты\n\n49 HP неизменны; позиции 8 HP следуют уменьшенным двигателям. Ориентации и остальные поля сохранены.\n\n| HP | Владелец | X / Y / Z |\n|---|---|---|\n'
    for h in sorted(hp,key=lambda h:h['name'].lower()):
        pos=' / '.join(f'{v:.5f}' for v in h['values']['Position'])
        table+=f'| {h["name"]} | {h["owner"]} | {pos} |\n'
    (OUT/'hardpoints.md').write_text(table,encoding='utf8')
    labels=[('flight','Полёт'),('base','Базовая поза'),('cargo_full','Открытый трюм'),
        ('cargo_half','Промежуточный ход'),('cargo_low','Створки над корпусом без рельсов'),
        ('cargo_open','Пол и стенки трюма'),('side_frame','Левый борт: внутренняя UV'),
        ('starboard_frame','Правый борт'),('rear_flank','Кормовой скос'),
        ('rear_belly','Днище с дополнительным светом'),('engines','Новые размеры двигателей'),
        ('main_engine_removed','Монтажная переборка при скрытом main_engine')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/03</title>
<style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан CMP/03</h1><p>Боковые двигатели −30%, прежние крепления. Главный двигатель: сечение 72%, длина 50%. Люк без внешних рельсов. Исправленные UV. Офлайн-прототип LOD0.</p>'''
    for name in ('bw_pir_freighter_animated.cmp','bw_pir_freighter_review_open.cmp',
                 'bw_pir_freighter_review_bay_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html+=f'<p><a href="{name}">{OUT/name}</a></p>'
    html+='<div class="grid">'
    for name,label in labels:
        assert (OUT/(name+'.png')).exists()
        html+=f'<figure><a href="{name}.png"><img src="{name}.png"></a><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div>',encoding='utf8')
    intro=f'**2 декабря: BF28 CMP/03 — компактные двигатели, прежние подвесы, люк без рельсов, исправление UV.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        common.prepend(p,'**2 декабря: BF28 CMP/03',intro)
    for name in ('selection.json','design_direction.json'):
        p=b.native.TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_cmp_03_review',scope='Compact engines, unchanged brackets, close sliding cargo without rails; repaired UV')
        if not any(h['stage']=='bf28_cmp_03' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_03',date='2026-12-02',request=d['scope']))
        b.native.dump(p,d)
    append_once(ROOT/'AGENTS.md','BF28 CMP/03, 2 December:', '''BF28 CMP/03, 2 December: current offline source is
out/ship_design/bw_family/freighter/prototypes/bf28_cmp_03. CMP/02 external cargo
rails, shoes and sleeves were rejected and removed; shoulder sockets restored.
Lids lift 0.19 up/out, then slide 1.23 outward without rotation. The lift parents
are meshless native transform components. Preserve the closed hold and leaf skins.
Main engine section is 72%, length 50%, front seam Z=8.14 into wall Z=8.145.
Side engine pods are 70% about bracket tips (X +/-4.38, Y -0.72, Z 4.13).
Both bracket meshes/UV remain byte-exact. All 57 HP retained: only positions of
8 engine-owned HP follow those transforms; other 49 trees and all orientations
are unchanged. Read engine_hardpoint_changes.json; do not restore old Mine/CM.
Inner flank beds have separate continuous UV, not the frame's miter projection.
Rear flank/underside charts use calmer panels. Reconcile current review_open
before further exports. This is LOD0 review, no final LOD/SUR/damage or deployment.
''')


def register():
    v=json.loads((OUT/'validation.json').read_text('utf8'))
    assert v['reopened'] and v['blend_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    assert not json.loads((OUT/'motion_check.json').read_text('utf8'))['contacts']
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    assert b.u.digest(ROOT/m['editable_scene']['path'])==m['editable_scene']['sha256']
    if m['editable_scene']['path']!=row(OUT/'bw_pir_freighter_bf28.blend')['path']:
        m['previous_editable_scene']=m['editable_scene']
        m['previous_hardpoint_provenance']=m['hardpoint_provenance']
    m.update(editable_scene=row(OUT/'bw_pir_freighter_bf28.blend'),hardpoint_source=row(OUT/'authoring_controls.json'),
        hardpoint_provenance=row(OUT/'bw_pir_freighter_animated.cmp'),manual_review_cmp=row(OUT/'bw_pir_freighter_review_open.cmp'),
        pinned_user_hp_source=row(b.USER),status='active_uninstalled_bf28_cmp_03_review',
        notes='57 HP retained: 49 byte-exact, 8 engine positions affine-transformed. Smaller pods, unchanged brackets, no cargo rails. Offline LOD0 only.')
    b.native.dump(p,d)


if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
