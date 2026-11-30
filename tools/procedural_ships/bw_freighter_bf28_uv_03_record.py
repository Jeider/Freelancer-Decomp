"""Record the completed offline BF28 roof/nozzle review, without deployment."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT/'out/ship_design/bw_family/freighter'
OUT = TOPIC/'prototypes/bf28_uv_03'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def main():
    validation = json.loads((OUT/'validation.json').read_text('utf8'))
    assert validation['reopened'] and validation['intake_intersections']==0
    assert validation['supports_touch_both_wings_and_pods']
    assert digest(OUT/'geometry.json')==validation['geometry_sha256']
    assert digest(OUT/'bw_pir_freighter_bf28.blend')==validation['blend_sha256']

    gallery = (OUT.parent/'bf28_uv_02/index.html').read_text('utf8')
    gallery = gallery.replace('UV/02', 'UV/03').replace('UV/01', 'UV/02')
    gallery = gallery.replace('../bf28_uv_01/', '../bf28_uv_02/')
    gallery = gallery.replace('более узкий корпус', 'узкая верхушка и толстые стенки сопел')
    start = gallery.index('<p>Средний пояс')
    end = gallery.index('</p>', start)+4
    gallery = gallery[:start]+('<p>Верхняя плоскость стала ещё на 25% уже. Стенки трёх задних сопел '
        'утолщены втрое внутрь: наружные кожухи сохраняют размер. Нос, кабина, днище, '
        'крылья и опоры прежние. Входы боковых двигателей не менялись.</p>')+gallery[end:]
    start = gallery.index('<div class="metrics">')
    end = gallery.index('<h2>', start)
    gallery = gallery[:start]+('<div class="metrics"><div><strong>3,41 → 2,56</strong>ширина крыши</div>'
        '<div><strong>×3 внутрь</strong>толщина кромок сопел</div>'
        '<div><strong>51% / 59%</strong>оставшаяся площадь отверстий: боковые / главное</div></div>\n')+gallery[end:]
    gallery = gallery.replace('Новые пропорции и стыки', 'Верхняя часть и новые сопла')
    gallery = gallery.replace('small_engine.png', 'small_exhaust.png')
    gallery = gallery.replace('Меньший боковой двигатель и подогнанная опора', 'Толстая кромка бокового сопла')
    gallery = gallery.replace('Главное сопло согласовано с новой шириной корпуса', 'Главное сопло с меньшим внутренним отверстием')
    gallery = gallery.replace('Более узкий нижний клин', 'Нижний клин сохранён из UV/02')
    gallery = gallery.replace('5 254', '5 874')
    gallery = gallery.replace('<div class="grid">', '<div class="grid">\n'
        '<figure><a href="central_exhaust.png"><img src="central_exhaust.png" alt="Главное сопло">'
        '</a><figcaption>Главное сопло крупно: наружная граница прежняя</figcaption></figure>')
    (OUT/'index.html').write_text(gallery, encoding='utf8')

    intro = r'''**29 ноября: BF28 UV/03 — верхушка ещё уже, стенки сопел толще.**
Верхняя плоскость сужена ещё на 25%. Стенки трёх задних сопел увеличены втрое
за счёт отверстий; наружные кожухи, нос, кабина, дно, крылья и опоры сохранены.
Кромки получили ровную развёртку прежнего panel 256. Новая офлайн-сцена готова
для ревью, с сравнением UV/02 и UV/03 при одинаковой камере.
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_03\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_03/index.html) ·
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_03\README.md](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_03/README.md).

'''
    for path in (TOPIC/'README.md', ROOT/'docs/ru/ship_design/README.md'):
        text = path.read_text('utf8')
        if '**29 ноября: BF28 UV/03' not in text:
            first, rest = text.split('\n',1)
            text = first+'\n\n'+intro+rest.lstrip('\n')
            text = text.replace('**28 ноября: BF28 UV/02', '**Предыдущий этап, 28 ноября: BF28 UV/02')
            path.write_text(text, encoding='utf8')

    path = ROOT/'docs/ru/ship_design/model_work_experience.md'
    text = path.read_text('utf8')
    if '### BF28 UV/03:' not in text:
        text += r'''

### BF28 UV/03: утолщать стенки внутрь, сохраняя наружный двигатель

28–29 ноября. Пользователь просит ещё более узкую верхушку и втрое более толстые
стенки двигателей за счёт отверстия выхлопа. Изменены только верх выше Y=4,10 и
три задних устья. Крыша 3,4136 → 2,5602; нос, кабина, нижний корпус, крылья,
опоры, наружные треугольники двигателей и передние входы совпадают с UV/02.

Нельзя просто уменьшить двигатель целиком или умножить старый исходный inset:
предыдущая деформация уже изменила физическую толщину разных граней. Из текущего
наружного контура и текущего отверстия измерены перпендикулярные расстояния по
каждой грани. Новое отверстие ограничено смещениями ×3 внутрь. Малые сопла имеют
ровно тройные стенки, на коротких переходных гранях главного возникает до ×3,22
из-за пересечения соседних ограничений. Наружный профиль сохраняется точно.
Отверстия занимают 51,46% и 58,53% прежней площади; каналы сохраняют глубину.

Первая UV-проба новых широких кромок косила текстуру радиальными координатами.
Исправление: ортогональная локальная проекция каждой плоской грани с общей фазой
по наружному периметру. Это сохраняет масштаб и не растягивает тонкую прежнюю
полосу на утроенную ширину. Используется прежний panel 256, внутри — тёмная
текстура двигателя; решётки внутри сопел по-прежнему исключены.

Проверки: 17 объектов сохранены точно; оставшиеся наружные треугольники двигателей
с UV и нормалями скопированы без изменений; площади и UV ненулевые. Проверены
свободные передние входы и контакт опор. Просмотрены задний вид, верх, оба
трёхчетвертных вида и крупные планы сопел с прозрачными обратными гранями.
Сцена повторно открыта, десять изображений упакованы; GPU OptiX / RTX 5080.
Художественное принятие остаётся за пользователем, это не игровой экспорт.

Дополнительная проба замкнутости: после временного разрезания T-стыков оба малых
двигателя имеют ноль граничных рёбер, неманифолдных рёбер и ошибок обхода.
У главного строгий счёт рёбер с округлением уже в UV/02 давал 4 границы/8
неманифолдных рёбер; UV/03 — 1/15, без ошибок обхода. Такая численная сварка
не является доказательством готовой экспортной топологии главного двигателя;
перед финализацией потребуется согласовать вершины разрезов. Ради этого
визуального этапа точные сохранённые наружные треугольники не перестраивались.

При исправлении UV переменная плоскости кромки затёрла булеву маску с тем же
именем. Развести имена маски и геометрии. Запуск Blender должен зависеть от
успешного кода завершения генератора; иначе он отрисует предыдущий JSON.
Перед передачей сверять хеш геометрии в validation с фактическим файлом.

Сохранены Blender, все исходные рабочие варианты и MD-опыт. Архив содержит
выбранную редактируемую сцену, без добавления рендеров и готовых игровых моделей.
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_03\README.md](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_03/README.md).
'''
        path.write_text(text, encoding='utf8')

    scope = ('Roof another 25% narrower (3.4136 to 2.5602); three rear nozzle walls 3x inward. '
             'Preserve UV/02 nose, cabin, belly, wings, mounts, exterior engine surfaces and front intakes. '
             'No new grilles, lid work or game export.')
    for name in ('selection.json', 'design_direction.json'):
        path = TOPIC/name
        data = json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_uv_03_roof_nozzles_pending_review',scope=scope,
            previous_review=dict(prototype='bf28_uv_02',result='User requests a still narrower roof and three-times thicker nozzle walls inward.'))
        if not any(h['stage']=='bf28_uv_03' for h in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_uv_03',date='2026-11-29',request=scope))
        save_json(path,data)

    path = ROOT/'assets/design/retained_models.json'
    data = json.loads(path.read_text('utf8'))
    model = next(m for m in data['models'] if m['model']=='bw_pir_freighter')
    old = model['editable_scene']
    assert digest(ROOT/old['path'])==old['sha256'], 'Registered scene changed; preserve manual edits first.'
    blend = OUT/'bw_pir_freighter_bf28.blend'
    new = dict(path=blend.relative_to(ROOT).as_posix(),sha256=digest(blend),bytes=blend.stat().st_size)
    if old['path']!=new['path']:
        model['previous_editable_scene']=old
    controls = OUT/'authoring_controls.json'
    model.update(editable_scene=new,status='active_uninstalled_roof_nozzles_uv_03_review',
        hardpoint_source=dict(path=controls.relative_to(ROOT).as_posix(),sha256=digest(controls),bytes=controls.stat().st_size),
        notes=scope+' 5874 triangles, 38 objects, seven existing materials. Saved/reopened packed Blender. '
                    'Historical controls only. Previous out sources retained; pending visual review.')
    save_json(path,data)
    print(json.dumps(new))


if __name__=='__main__':
    main()
