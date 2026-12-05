"""Record the straight-edge review and preserve its editable source."""
import json
import sys
import bw_freighter_bactrian_cmp_06 as b
import bw_freighter_bactrian_cmp_03_record as common

ROOT,OUT=b.ROOT,b.OUT
TITLE='# BF28 — Бактриан CMP/06: прямые края кормы при неизменном торце сопла'


def read(name):return json.loads((OUT/name).read_text('utf8'))


def docs():
    v=read('validation.json');c=read('native_check.json')
    assert v['reopened'] and v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    note=TITLE+'''

3 декабря 2026. Офлайн-прототип LOD0, художественное принятие ещё не получено.

## Запрос и авторитетный источник

CMP/05 отклонён: проверка симметрии самого двигателя пропустила подъём и повторный
выступ нижнего корпуса перед двигателем. Пользователь потребовал прямые линии
сужения сверху, снизу и в плане. Последнее уточнение: пропорции конечного сопла
не менять, изменять окружающие края. Поэтому весь торец, включая рамку, отверстие,
стенки, решётку и их UV, сохранён точно из CMP/05.

Источник — CMP/05 geometry.json и текущий review_open.cmp. Его SHA256:
`e62433655de98c58eb00d56a28e48c8705a74c3c271a174f3e61792ba86b0048`.
Ручные HP закреплены отдельной исходной копией. Центр, перенесённый в CMP/04,
сохранён: дополнительного переноса модели нет. Координаты ниже — старые авторские,
для текущих координат CMP прибавляется 3,7075 к Z.

## Геометрия, UV и контроль силуэта

От Z=6,32 через стык Z=8,17 до торца Z=10,245 верх, низ и боковые края идут
по прямым. Кормовые сечения взяты из фактической исходной сетки. Обшивка и ниши
преобразованы вместе; выступающая кормовая площадка сохранена как отдельный рельеф.
На границе начала деформации пересекающие треугольники разделены с интерполяцией UV,
чтобы ранние длинные грани не смещали начало перехода. Боковые двигатели и их
кронштейны не менялись. Главный двигатель сохраняет самостоятельного владельца
main_engine и закрытую монтажную грань.

Торец сопла: 3,19488 по ширине, 4,0128 по высоте. Полная геометрия, нормали,
UV и материалы объекта оконтовки/внутреннего сопла побайтно равны CMP/05.
Полосатый кожух пересобран по прямому переходу; направление UV вычислено на
целой грани, не начинается заново на отдельных треугольниках. Используются
существующие внешние материалы shared MAT. Новых библиотек нет.

Осмотрены строгие ортографические engine_top.png, engine_side.png и общий
engine_join.png. Низ больше не образует возвратный выступ; в плане боковые края
продолжают обвод корпуса до торца. Проверено 61 фактическое поперечное сечение
готовой геометрии, а не только расчётные точки нового двигателя. Поднятая площадка
и пилоны исключены из проверки основного обвода, но остаются видны на рендерах.

## HP, экспорт и исходник

Сохранены все 57 HP и их владельцы. 51 точка полностью неизменна. HpThruster01/02
и HpTurret04/05 перенесены вместе с соответствующими жёсткими площадками; сами
площадки не искривлялись. HpRunningLight07 и HpContrail03 следуют изменённой коже
главного двигателя. Все ориентации, оси, Min/Max сохранены. HpEngine03 и HpEngineGlow
на неизменном торце остались прежними. Изменения перечислены в hardpoint_changes.json.
Native Cons и Animation побайтно равны CMP/05. Крылья и раскрытие трюма прежние.

Три CMP имеют свежие индивидуальные export salts и проверены обратным чтением.
Проверены конечные ненулевые UV, пределы индексов, shared MAT и сохранность остальных
поверхностей. Проверка 81 положения каждого механизма не обнаружила неожиданных
пересечений. Проверены лучами стенки трюма и нижние поверхности створок.
Blender сохранён и заново открыт: 57 HP, редактируемая геометрия, анимация,
отдельная статическая BASE-сцена и 23 упакованных изображения. Рендер — OptiX,
NVIDIA GeForce RTX 5080.

## Отвергнутые технические попытки и ограничения

Первый вариант радиального масштабирования оставлял отклонение нижнего края около
0,06 единицы. Замена его преобразованием по реальной высоте и ширине сечения
устранила кривизну. Для выступающей площадки координату расчёта ширины нужно
ограничивать краем несущего сечения: экстраполяция за него сначала создала огромные
координаты; ошибка поймана обратным чтением и устранена до выдачи. Пограничные
треугольники нужно делить в начале деформации, иначе изменение дальних вершин
сдвигает и начало контура. Неудачный экспорт отмечен failed_attempt_manifest.json.

Это не финальная игровая сборка: окончательных LOD, SUR, damage и wire пока нет.
Выборочные проверки движения не являются непрерывным доказательством зазоров;
оружие отдельными мешами не проверялось. DATA, Pythonlancer и shared MAT не менялись,
игра не запускалась. Исходный out оставлен целиком. Следующий этап начинать с
CMP/06 Blender и актуального review_open, предварительно сверив новые ручные HP.
Не менять размеры/пропорции торца без нового указания пользователя.
'''
    note+=f'\nLOD0: {v["triangles"]} треугольников. Ошибка обвода {c["whole_stern_outline_error"]:.3g}; {len(c["unchanged_objects"])} объектов неизменны.\n'
    for path in (b.USER,OUT/'bw_pir_freighter_review_open.cmp',OUT/'bw_pir_freighter_animated.cmp',
                 OUT/'bw_pir_freighter_bf28.blend',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    common.append_once(ROOT/'docs/ru/ship_design/model_work_experience.md',TITLE,note)
    lesson='''## BF28 CMP/06 — прямой переход и фиксированное сопло, 3 декабря 2026

Симметрия двигателя не доказывает правильность силуэта всего стыка. CMP/05 был
отклонён за нижний возвратный выступ. Проверять весь переход корпус–двигатель
строго сбоку и сверху, включая участок до монтажного шва. При просьбе сохранить
пропорции конечного сопла закреплять весь его торец и UV, менять края перед ним.
Полярное масштабирование сложных сечений может оставлять выгнутый низ даже при
правильных опорных точках. Сверять экстремумы реальной сетки по промежуточным
сечениям. Делить грани на границе деформации; для навесных площадок ограничивать
координату вычисления ширины несущим контуром. Пилоны переносить жёстко вместе
с HP, не деформировать их. Сохранение формы и сохранение контроля HP/анимации
проверяются отдельно. Численные проверки не заменяют художественный просмотр.
'''
    common.append_once(ROOT/'docs/ru/ship_design/model_review_lessons.md','## BF28 CMP/06',lesson)
    table='# CMP/06 — хардпоинты\n\n51 HP неизменен; шесть перенесены вместе с площадками или обшивкой.\n\n| HP | Владелец | X / Y / Z |\n|---|---|---|\n'
    for h in sorted(read('hardpoint_proposal.json'),key=lambda h:h['name'].lower()):
        pos=' / '.join(f'{v:.5f}' for v in h['values']['Position'])
        table+=f'| {h["name"]} | {h["owner"]} | {pos} |\n'
    (OUT/'hardpoints.md').write_text(table,encoding='utf8')
    labels=[('engine_top','Прямое сужение в плане'),('engine_side','Прямой верх и низ'),
        ('engine_join','Стык корпуса с двигателем'),('engine_rear','Неизменный торец сопла'),
        ('side_profile','Общий профиль'),('flight','Общий вид'),('base','Доковая поза'),
        ('rear_belly','Нижняя корма'),('cargo_full','Открытый трюм'),('side_frame','Боковая UV сохранена')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/06</title>
<style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан CMP/06</h1><p>Края кормы сведены прямыми линиями к соплу сверху, снизу и по бокам. Торец сопла, его отверстие и UV сохранены. Офлайн-прототип LOD0.</p>'''
    for name in ('bw_pir_freighter_review_open.cmp','bw_pir_freighter_animated.cmp','bw_pir_freighter_review_bay_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html+=f'<p><a href="{name}">{OUT/name}</a></p>'
    html+='<div class="grid">'
    for name,label in labels:
        assert (OUT/(name+'.png')).exists()
        html+=f'<figure><a href="{name}.png"><img src="{name}.png"></a><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div>',encoding='utf8')
    intro=f'**3 декабря: BF28 CMP/06 — прямые края кормы, фиксированный торец сопла.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        common.common.prepend(p,'**3 декабря: BF28 CMP/06',intro)
    for name in ('selection.json','design_direction.json'):
        p=b.native.TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_cmp_06_review',scope='Straight stern edges in side and plan views; terminal nozzle unchanged')
        if not any(h['stage']=='bf28_cmp_06' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_06',date='2026-12-03',request=d['scope']))
        b.native.dump(p,d)
    common.append_once(ROOT/'AGENTS.md','BF28 CMP/06, 3 December:', '''BF28 CMP/06, 3 December: CMP05 stern silhouette was rejected despite symmetry.
Current offline source is out/ship_design/bw_family/freighter/prototypes/bf28_cmp_06.
Straight hull-to-engine edges start at authoring Z=6.32 and converge through the
seam at 8.17 to the fixed nozzle at 10.245. Terminal nozzle geometry/UV/materials
remain byte-exact CMP05 (width 3.19488, height 4.0128); do not change its aspect.
Upper aft platform remains raised. Side engines/brackets and CMP04 origin intact.
All 57 HP retained; six move with changed pads/skin, all orientations/limits and
Cons/Animation exact. Review_open is the next HP authority. Actual side/top
silhouette checked, not merely the engine's isolated symmetry. Offline LOD0;
final LOD/SUR/damage/wire and deployment remain separate stages.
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
        pinned_user_hp_source=common.row(b.USER),status='active_uninstalled_bf28_cmp_06_review',
        notes='Straight stern edges in side/top views. Terminal nozzle geometry/UV exact CMP05. Origin and side engines/brackets preserved. 57 HP; six follow mounts/skin. Native Cons/Animation exact. Offline LOD0.')
    b.native.dump(p,d)


def archive_receipt():
    packed=json.loads((ROOT/'assets/design/packed_ship_sources.json').read_text('utf8'))
    row=next(s for s in packed['scenes'] if s['model']=='bw_pir_freighter' and s['role']=='main')
    assert row['source']==common.row(OUT/'bw_pir_freighter_bf28.blend')['path']
    assert row['source_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert row['external_image_dependencies']==0 and row['original_unchanged']
    note='## CMP/06 — архивная проверка\n\nУпакованная копия повторно открыта: геометрия, UV, нормали, rig, анимация и текстуры сохранены. 23 изображения встроены, внешних зависимостей нет. Рабочий оригинал неизменён.\n\n'
    path=ROOT/'assets/design/files'/row['path']
    note+=f'Локальный архив: [{path}]({path.as_posix()}), SHA256 `{row["sha256"]}`. Это хранение в проекте, не установка и не off-disk backup.\n'
    for path in (OUT/'README.md',ROOT/'docs/ru/ship_design/model_work_experience.md'):
        common.append_once(path,'## CMP/06 — архивная проверка',note)


if __name__=='__main__':
    if '--register' in sys.argv:register()
    elif '--archive' in sys.argv:archive_receipt()
    else:docs()
