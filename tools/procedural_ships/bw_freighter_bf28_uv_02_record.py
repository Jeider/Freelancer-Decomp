"""Record the completed offline BF28 slender-body review; never deploy assets."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT/'out/ship_design/bw_family/freighter'
OUT = TOPIC/'prototypes/bf28_uv_02'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def file_record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=digest(path), bytes=path.stat().st_size)


def main():
    report = json.loads((OUT/'validation.json').read_text('utf8'))
    assert report['reopened'] and report['intake_intersections'] == 0
    assert report['supports_touch_both_wings_and_pods']
    assert report['geometry_sha256'] == digest(OUT/'geometry.json')
    assert report['blend_sha256'] == digest(OUT/'bw_pir_freighter_bf28.blend')

    intro = r'''**28 ноября: BF28 UV/02 — корпус уже, боковые двигатели меньше.**
    Средний пояс сужен на 22%; крыша и днище сильнее сведены к оси по новой разметке.
    Нос и кабина UV/01 сохранены. Боковые двигатели уменьшены на 22%, крылья и
    опоры подведены ближе. Рисунок UV и многоуровневые ниши сохранены. Новый Blender
    и сравнение при прежних камерах готовы для ревью; игровой экспорт не выполнялся.
    [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_02\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_02/index.html) ·
    [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_02\README.md](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_02/README.md).

    **Предыдущий этап, 28 ноября: BF28 UV/01 — первый проход родных материалов.**
    Освобождены устья малых двигателей, их сужение стало положе; главное сопло
    сужено на 13%. Изучены UV обычного и пиратского bw_freighter. Использованы
    родные panel 128/256 и engine, без нового MAT. Подробный опыт сохранён:
    [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_01\README.md](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_01/README.md).

    '''
    intro = '\n'.join(line.removeprefix('    ') for line in intro.splitlines())+'\n'
    for path in (ROOT/'docs/ru/ship_design/README.md', TOPIC/'README.md'):
        text = path.read_text('utf8')
        if '**28 ноября: BF28 UV/02' in text:
            continue
        # Correct the preceding PowerShell pipe's lossy Cyrillic encoding.
        start = text.find('**28 ??????: BF28 UV/01')
        if start >= 0:
            end = text.index('\n**', start+2)
            text = text[:start]+text[end+1:]
        first, rest = text.split('\n', 1)
        text = first+'\n\n'+intro+rest.lstrip('\n')
        if path == TOPIC/'README.md':
            text = text.replace('**28 ноября: /06 «гораздо лучше»; текущая локальная правка — BF28/07.**',
                                '**История, 28 ноября: /06 «гораздо лучше»; затем BF28/07.**')
            text = text.replace('Нужен отзыв о новых локальных объёмах /07.',
                                'Последующие отзывы и правки — в UV/01 и UV/02 выше.')
        path.write_text(text, encoding='utf8')

    path = ROOT/'docs/ru/ship_design/model_work_experience.md'
    text = path.read_text('utf8')
    start = text.find('### BF28 UV/01: ?')
    if start >= 0:
        end = text.find('\n### ', start+1)
        if end < 0:
            end = len(text)
        original = (TOPIC/'prototypes/bf28_uv_01/README.md').read_text('utf8')
        # The intact per-stage Markdown holds the complete lost prose.
        restored = original.replace('# BF28 UV/01 — ', '### BF28 UV/01 — ', 1)
        restored = restored.replace('\n## ', '\n#### ')
        restored += '''\nДополнение об исходных материалах: размещение UV обычного и пиратского грузовика
совпадает, но родная Dc-палитра различается. Для тёмных полей обычного MAT
используется примерно 0,54/0,51/0,44, для пиратского — 0,82/0,74/0,73.
Не подменять эти материалы выдуманным затемнением всего атласа.\n\n'''
        text = text[:start]+restored+text[end:]
    if '### BF28 UV/02:' not in text:
        text += r'''

### BF28 UV/02: поперечное сужение без потери носа и боковых глубин

28 ноября. Пользователь счёл первый текстурный результат средним, но пригодным
для продолжения. Новый запрос касается пропорций: весь грузовой корпус уже,
верхний и нижний контуры ещё сильнее к оси; нос и кабину исключить из изменения.
Малые двигатели уменьшить. Это явное уточнение выбранного арта, а не повод
переделывать текстуры или возвращать отвергнутые ранние оболочки.

По исходной геометрии ширина корпуса UV/01 около 10,10 против 6,78 у обычного
bw_freighter. Новая ширина среднего пояса 7,878, плоской крыши 3,414 и днища 2,388.
Высота и длина сохранены. Деформация начинается за Z=−7,65: весь длинный нос,
кабина и передний киль остаются прежними. Боковые двигатели равномерно 78%
прежнего размера; оси и крылья передвинуты внутрь на 1,111 с каждой стороны.
Поддержки заново сопряжены с крыльями и уменьшенными двигателями.

Урок построения: общее масштабирование X не усиливает нужный скос крыши и дна.
Здесь нужны разные поперечные смещения по высоте, но одна непрерывная функция
для всех соседних полей. Выбрана кусочно-линейная функция и заранее разрезаны
плоскости её перегибов: это сохраняет плоские грани и совпадающие стыки.
UV интерполируются из прежних треугольников. На перемещённых крыльях и равномерно
уменьшенных двигателях координаты UV остаются точными. Изменение числа треугольников
2 912 → 5 254 не означает новые вырезы или детализацию. Наследованные таблицы
старых сечений помечены как исторические, чтобы не принять их за текущие размеры.

Проверка отдельных замкнутых объектов недостаточна: важны пустое устье двигателя
и реальный контакт опоры с обеими деталями. BVH проверяет переднюю полость против
всей сборки, отдельно подтверждает заглубление каждой опоры в крыло и двигатель.
Обе стороны показаны на текстурных ракурсах, дно проверено отдельно. Сравнение
UV/01 и UV/02 использует прежние камеры; автоматический новый масштаб кадра
мог бы скрыть реальное сужение. Blender сохранён, повторно открыт, текстуры,
пять исходных видов, лист и пользовательская разметка упакованы.

Опыт записи: кириллица, переданная через PowerShell here-string в stdin Python,
может превратиться в вопросительные знаки до записи UTF-8. Русские MD и скрипты
создавать через apply_patch либо явный UTF-8 файл, затем перечитывать результат.
Повреждённые строки опыта UV/01 восстановлены из его целого README.

Это незавершённый офлайн-прототип. Крышка, риг, HP, LOD, SUR и игровой экспорт
не выполнялись. Сохраняются новая рабочая Blender-сцена и весь опыт; исходный out
не очищается. Рендеры не добавляются в сфокусированный архив.
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_02\README.md](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_02/README.md).
'''
    path.write_text(text, encoding='utf8')

    scope = ('Narrower cargo body: waist -22%, roof -32%, bottom -46%; side pods uniformly -22%. '
             'Preserve UV/01 nose/cabin ahead of Z=-7.65 and existing UV composition. '
             'Move wings/pods inward and refit saddles; no new cuts, lid work or game export.')
    for name in ('selection.json', 'design_direction.json'):
        path = TOPIC/name
        data = json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(), current_stage_notes=(OUT/'README.md').as_posix(),
                    model_status='offline_bf28_uv_02_slender_body_pending_review',scope=scope,
                    cockpit_policy='Current narrowing excludes the whole UV/01 nose and cabin ahead of Z=-7.65.',
                    previous_review=dict(prototype='bf28_uv_01',
                        result='User calls it average but acceptable for continuing; requests a slimmer body and smaller side engines.'))
        if not any(h['stage']=='bf28_uv_02' for h in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_uv_02', date='2026-11-28',
                request='Narrow the cargo hull, especially upper and lower contours; exclude nose and cabin; reduce side engine size.'))
        write_json(path, data)

    path = ROOT/'assets/design/retained_models.json'
    data = json.loads(path.read_text('utf8'))
    model = next(m for m in data['models'] if m['model']=='bw_pir_freighter')
    old = model['editable_scene']
    assert digest(ROOT/old['path']) == old['sha256'], 'Registered working scene changed; preserve manual edits first.'
    new = file_record(OUT/'bw_pir_freighter_bf28.blend')
    if old['path'] != new['path']:
        model['previous_editable_scene'] = old
    model.update(editable_scene=new, hardpoint_source=file_record(OUT/'authoring_controls.json'),
                 status='active_uninstalled_slender_uv_02_review',
                 notes=scope+' 5254 triangles, 38 objects, seven existing materials. '
                       'Intakes clear and supports touch both wings and pods. Saved/reopened packed Blender. '
                       'Historical controls only, not a fitted rig. Original out retained; pending visual review.')
    write_json(path, data)
    print(json.dumps(dict(recorded='bf28_uv_02', editable_scene=new)))


if __name__ == '__main__':
    main()
