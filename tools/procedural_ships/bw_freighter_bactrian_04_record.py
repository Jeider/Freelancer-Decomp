"""Record the local review and explicitly register its editable source."""
import json
import sys
from pathlib import Path
import bw_freighter_bactrian_04 as build
import bw_freighter_bf28_forebody_04_record as registry

ROOT,OUT,SOURCE=build.ROOT,build.OUT,build.SOURCE
TOPIC=OUT.parent.parent


def docs():
    check=json.loads((OUT/'geometry_check.json').read_text('utf8'))
    validated=json.loads((OUT/'preservation_check.json').read_text('utf8'))
    note='''# BF28 — Бактриан /04: пилоны, контрастный пояс и стык бокового скоса

2 декабря 2026. Локальное офлайн-ревью поверх /03. Художественное принятие
пользователем ещё не получено. Это редактируемый прототип, не игровой релиз.

## Запрос и источник

Пользователь перенёс крыльевой пилон стрелкой к наружному кормовому краю,
попросил парные пилоны на кормовых боках, исправление перекоса двух пилонов
задней площадки, контрастный продольный пояс и выступающую геометрию на
переднем диагональном обрамлении боковой ниши. Пять разметок сохранены в сцене.
Исходник — bf28_bactrian_03. Все прежние формы горбов, днища, крыльев,
носа, кабины и двигателей сохранены за пределами указанного локального стыка.
authoring_controls.json побайтно совпадает с /03. Это исторические native
контролы; новые визуальные пилоны пока не являются готовыми игровыми HP.

## Пилоны и материалы

Крыльевые площадки перенесены симметрично: |X|=6.15, Z=0.88 → |X|=8.05,
Z=4.10. Они находятся на сплошной наружной полосе, не поверх выреза.
Два кормовых бортовых пилона стоят на Y=0.90, Z=7.30 перед основным соплом.
Всего теперь девять визуальных пилонов. Остальные три прежних пилона точные.
Кормовые верхние площадки сохраняют центры |X|=1.43, Z=7.18, но их основания
и верхушки теперь параллельны наклонной поверхности полки. У каждого из шести
изменённых пилонов квадратная верхушка в собственной касательной плоскости,
низкая усечённая пирамида и целый рисунок weaponplate2. Посадка проверяется
по 169 точкам опоры; основание входит в поверхность на 0.012. Небольшие
локальные неплоскости крыла учитываются высотой опоры, а не вытянутой пирамидой.

Пользователь разрешил новый контрастный материал, но подходящий холодный
графит уже существует в общем bw_pir_ships.mat: b04_review_graphite,
Dc=(0.28, 0.38, 0.45), pir_bw_panel_256.tga. Использован этот общий материал.
Продольный пояс размечен в единой фазе Z/Y, со спокойными фрагментами 256
и одинаковой плотностью; ржаво-красные внутренности ниш не перекрашены.
MAT не создавался и не изменялся. Внешний metal не используется.

## Диагональный стык

Разделение деталей цветами и проверка пересечений не подтвердили наложенных
или пересекающихся треугольников в отмеченной передней зоне. Обнаружено другое:
старая узкая переходная грань и её соседи интерполировали общий край по разным
станциям, что оставляло мелкие открытые/приподнятые швы. Старый передний
переход удалён на Z=-7.32…-4.544 с обеих сторон. Новый скос соединяет реальные
края сохранённой обшивки и сохранённой ниши по общему набору станций.
Наложенная крышка не добавлялась. UV узкой грани следует длине диагонали,
а не начинается заново на каждом треугольнике. Чисто UV-узлы на прямых
участках удалены из новой геометрии, настоящие изгибы обеих границ сохранены.
Это локальная коррекция соединения, не новый дизайн всей боковой ниши.

## Проверки и опыт

Проверены квадратность и прямые углы площадок, плоскости верхушек, полные UV
weaponplate2, конечные координаты, нормали, ненулевые площади геометрии/UV.
Неправившиеся объекты сравнены целиком, включая материалы и UV; у деталей
с новым поясом дополнительно сохранены площадь и границы прежней формы.
Blender проверяет фактические контакты пилонов с опорами, платформу, входы
боковых двигателей, опоры крыльев, видимость трёх сопловых решёток и профили
горбов/днища. Сцена сохраняется и повторно открывается с упакованными текстурами.
Просмотрены обе стороны стыка, пояс, крыльевой пилон, кормовые боковые и
верхние крепления. Рендер — OptiX, NVIDIA GeForce RTX 5080.

Урок: проверки контакта опоры с корпусом недостаточно для хорошей посадки.
Нужно строить квадрат в касательной плоскости опоры и проверять верхушку
в физических координатах. Горизонтальная площадка на наклонной полке даёт
разную высоту стенок даже при формально успешной проверке пересечения.
Для разошедшихся тонких швов проверка пересечений тоже недостаточна:
нужно сравнивать фактические соседние края между вершинами, а не только их
конечные точки. Не следует объяснять каждый видимый дефект z-fighting.

Первая техническая версия перехода содержала лишние станции от UV-разбивки;
они сокращены только там, где оба края коллинеарны. В этой же локальной
правке UV диагонали сдвинута внутрь полного спокойного поля, чтобы не
пересекать границу атласа. Остальные принятые UV /03 сохранены.

Следующий шаг — пользовательское ревью /04. Нативный rig, LOD, SUR, разрушения
и окончательные HP ещё требуют отдельной финализации. CMP не экспортировался,
Pythonlancer и игровая DATA не изменялись. Оригинальный out сохранён целиком.
Выбранная Blender-сцена и опыт сохраняются в локальном архиве проекта;
это не off-disk backup и не Git commit/push.
'''
    note+=f"\nТреугольников: {validated['triangles']}. Полностью неизменных объектов: {len(validated['exact_parts'])}.\n"
    for r in check['flank_repairs']:
        note+=f"\n{r['name']}: {r['removed_triangles']} старых треугольников перехода, {r['stations']} согласованных станций; максимальная поправка внутренней границы {r['maximum_old_inner_mismatch']:.7f}.\n"
    for path in (SOURCE/'geometry.json',SOURCE/'bw_pir_freighter_bf28.blend',OUT/'geometry.json',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{build.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    labels=[('front_quarter','Общий вид'),('belt_side','Непрерывный графитовый пояс'),
            ('belt_other_side','Второй борт'),('wing_pad','Новый крыльевой пилон'),
            ('aft_flank_pad','Кормовой боковой пилон'),('shelf_pads','Посадка на наклонную полку'),
            ('flank_repair','Пересобранный диагональный стык'),('flank_repair_other','Стык другого борта'),
            ('clay_flank_repair','Геометрия стыка без текстуры'),('rear_quarter','Корма'),
            ('textured_bottom','Сохранённое днище')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан /04</title>
<style>body{background:#20252b;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}figure{background:#2d333b;margin:0}figcaption{padding:14px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан /04</h1><p>Перенос и посадка пилонов, пара кормовых боковых креплений, холодный пояс и исправленный передний стык ниши. Офлайн-ревью.</p>'''
    html+=f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p><div class="grid">'
    for name,label in labels:html+=f'<figure><img src="{name}.png"><figcaption>{label}</figcaption></figure>'
    html+='</div><p><a href="README.md">Журнал, проверки и ограничения</a></p>'
    (OUT/'index.html').write_text(html,encoding='utf8')


def register():
    registry.OUT=OUT
    registry.register()
    path=ROOT/'assets/design/retained_models.json'
    data=json.loads(path.read_text('utf8'));model=next(m for m in data['models'] if m['model']=='bw_pir_freighter')
    model.update(status='active_uninstalled_bf28_bactrian_04_review',
        notes='Relocated wing pads; tangent-mounted rear shelf pads; paired aft flank pads; shared graphite belt; repaired front return. Offline review, historical controls unchanged.')
    registry.save(path,data)


def index():
    marker='**2 декабря: BF28 Бактриан /04'
    intro=f'{marker} — выровненные и перенесённые пилоны, графитовый пояс, стык переднего скоса.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for path in (TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md'):
        registry.prepend(path,marker,intro)
    path=ROOT/'docs/ru/ship_design/model_work_experience.md'
    text=path.read_text('utf8');note=(OUT/'README.md').read_text('utf8')
    if '# BF28 — Бактриан /04:' not in text:path.write_text(text+'\n\n'+note,encoding='utf8')
    path=ROOT/'docs/ru/ship_design/model_review_lessons.md'
    text=path.read_text('utf8')
    marker='## BF28 Бактриан /04 — касательная посадка пилона, 2 декабря 2026'
    if marker not in text:
        text+='\n\n'+marker+'\n\nКвадратную площадку нужно строить в касательной плоскости опоры: горизонтальная верхушка на наклонной полке даёт перекос, хотя контакт с обшивкой формально проходит. Проверять физические стороны/углы, 169 точек опоры, полный weaponplate2 и крупный план.\n\nТонкий ломаный стык может быть разошедшейся интерполяцией двух границ, даже когда проверка пересечений и дубликатов проходит. Перестраивать переход по фактическим общим станциям соседних краёв; не прятать проблему свободной накладкой. Сохранять настоящие изгибы, но удалять лишние коллинеарные станции от UV-разбивки.\n\nКонтрастный пояс использует уже существующий общий b04_review_graphite; разрешение на новый материал не требует создания ещё одной MAT-библиотеки. Ржавые механические ниши остаются отдельным тоном.\n'
        path.write_text(text,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        path=TOPIC/name;data=json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
                    model_status='offline_bf28_bactrian_04_review',scope='Relocated and tangent-fitted pylons, aft flank pads, cold side belt, front frame return repair.')
        if not any(row['stage']=='bf28_bactrian_04' for row in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_bactrian_04',date='2026-12-02',request=data['scope']))
        registry.save(path,data)


if __name__=='__main__':
    if '--register' in sys.argv:register()
    elif '--index' in sys.argv:index()
    else:docs()
