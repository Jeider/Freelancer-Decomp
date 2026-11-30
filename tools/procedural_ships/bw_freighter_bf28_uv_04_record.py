"""Register the local BF28 UV/04 review and retain its modeling decisions."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT/'out/ship_design/bw_family/freighter'
OUT = TOPIC/'prototypes/bf28_uv_04'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def main():
    validation = json.loads((OUT/'validation.json').read_text('utf8'))
    assert validation['reopened'] and validation['intake_intersections'] == 0
    assert validation['supports_touch_both_wings_and_pods']
    assert digest(OUT/'geometry.json') == validation['geometry_sha256']
    blend = OUT/'bw_pir_freighter_bf28.blend'
    assert digest(blend) == validation['blend_sha256']

    comparisons = [
        ('Плечи крышки', 'shoulders_before.png', 'shoulders_front.png'),
        ('Вид сбоку', '../bf28_uv_03/side.png', 'side.png'),
        ('Главный двигатель', '../bf28_uv_03/main_engine.png', 'main_engine.png'),
        ('Боковой двигатель', '../bf28_uv_03/small_exhaust.png', 'small_exhaust.png'),
    ]
    panels = ''
    for title, before, after in comparisons:
        panels += f'''<section><h2>{title}</h2><div class="compare">
<img src="{before}" alt="UV/03"><img class="after" src="{after}" alt="UV/04">
<span class="old">UV/03</span><span class="new">UV/04</span></div>
<label>Сравнить <input type="range" min="0" max="100" value="50" aria-label="{title}"
oninput="this.closest('section').querySelector('.after').style.clipPath='inset(0 0 0 '+this.value+'%)'"></label></section>'''
    frames = ''.join(f'<figure><a href="{name}.png"><img src="{name}.png" alt="{label}"></a><figcaption>{label}</figcaption></figure>'
                     for name, label in [('front_quarter', 'Общий вид спереди'), ('rear_quarter', 'Общий вид сзади'),
                         ('engine_profile', 'Усиленный скос сопел'), ('front_profile', 'Передний контур'),
                         ('central_exhaust', 'Главное сопло'), ('small_exhaust', 'Боковое сопло')])
    html = '''<!doctype html><html lang="ru"><meta charset="utf-8">
<title>BF28 UV/04 — скос сопел и плечи крышки</title>
<style>
body{font:16px/1.5 system-ui;color:#e4e7eb;background:#191c20;max-width:1180px;margin:32px auto;padding:0 20px}
h1,h2{font-weight:600}a{color:#9fd8ff}section{margin:36px 0}.compare{position:relative;background:#33383d}
img{display:block;width:100%;height:auto}.compare .after{position:absolute;inset:0;clip-path:inset(0 0 0 50%);background:#33383d}
.old,.new{position:absolute;top:12px;background:#16191de0;padding:5px 12px;border-radius:4px}.old{left:12px}.new{right:12px}
input{width:70%;vertical-align:middle;margin:16px}figure{margin:0;background:#33383d}figcaption{padding:12px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.path{overflow-wrap:anywhere}small{color:#b7bec5}
@media(max-width:700px){.grid{grid-template-columns:1fr}}
</style><h1>BF28 UV/04</h1>
<p>Усилен наружный скос трёх двигателей, отверстия выхлопа сохранены. У крышки убрана
горизонтальная ступень на плечах: теперь от крыши к боковине идёт общий скос.</p>
<p>29 остальных объектов сохранены точно. 5 886 треугольников, прежние нативные материалы.
Blender повторно открыт; передние входы свободны, опоры соединены с крыльями и двигателями.</p>
'''+f'<p class="path"><a href="{blend.as_posix()}">{blend}</a></p>'+panels+'<h2>Новый вариант</h2><div class="grid">'+frames+'</div>'+'''
<p><small>Офлайн-прототип для следующего ревью. Архив исходников содержит Blender и опыт этапа;
предыдущий UV/03 сохранён. Форма ещё не является финальным игровым экспортом.</small></p></html>'''
    (OUT/'index.html').write_text(html, encoding='utf8')

    intro = f'''**29 ноября: BF28 UV/04 — наружный скос двигателей и плечи крышки.**
Сопла сильнее сужены снаружи при сохранении отверстий и каналов UV/03.
Убрана горизонтальная ступень плеч крышки. Остальные 29 объектов сохранены точно.
Новый офлайн-прототип ожидает визуального ревью.
[{OUT/'index.html'}]({(OUT/'index.html').as_posix()}) ·
[{OUT/'README.md'}]({(OUT/'README.md').as_posix()}).

'''
    for path in (TOPIC/'README.md', ROOT/'docs/ru/ship_design/README.md'):
        text = path.read_text('utf8')
        if '**29 ноября: BF28 UV/04' not in text:
            first, rest = text.split('\n', 1)
            path.write_text(first+'\n\n'+intro+rest.lstrip('\n'), encoding='utf8')

    path = ROOT/'docs/ru/ship_design/model_work_experience.md'
    text = path.read_text('utf8')
    if '### BF28 UV/04:' not in text:
        text += '''

### BF28 UV/04: наружное сужение сопел и снятие плечевой ступени

29 ноября 2026. Пользователь оставляет остальной UV/03 и просит два локальных изменения:
более сильный наружный скос двигателей к соплам и удаление боковых «скул» крышки.
Разметки сохранены в новом рабочем каталоге и упакованы в Blender. Это меняет прежнее
требование сохранять наружный двигатель и горизонтальную полку плеча, но не разрешает
заново менять корпус, вырезы или весь UV. Нос, рама и остекление остаются точными.

Источник — bf28_uv_03/geometry.json, SHA256
f8fb6b02acfefbe7fdeb2161b2c3200e8a992501b75bfde7782fc3131235e54a.
Исходный UV/03 Blender проверен неизменным. Исторические authoring_controls.json
сохранены; это не актуализированный игровой риг. Ручных HP-правок здесь не делалось.

Сопла: сохранены внутренние каналы и их текстуры, а внешний торец уменьшен относительно
осей двигателей — боковые ×0,854918, главный ×0,871162. Переход от прежнего основания
скоса к уменьшенному торцу продолжается без небольшого конечного расширения.
Оставлено не менее 55% толщины кромки UV/03; сокращение отверстия ещё раз не выполнялось.
Передние входы и опоры сохранены. Текстура на внешних деформированных гранях прежняя;
новые торцы используют ортогональные карты panel 256 с общей фазой по периметру.

Плечи: сама узкая крыша и граница боковины сохранены. Три промежуточные полосы сведены
на общий скос. Для корректного переноса вершин восстановлены исходные координаты плеч
до двух предыдущих сужений. Это устраняет горизонтальную ступень, не упрощая
многоуровневые боковые поля. Повторное сужение одной верхней плоскости здесь не помогло бы.

Проверено: 29 из 38 объектов совпадают целиком, 5 886 треугольников с ненулевыми
площадями. Все 46/46/64 треугольника внутренних каналов трёх двигателей сохранены
точно, включая UV и нормали. Передние входы не пересекают сборку, обе опоры касаются
своего крыла и двигателя. Просмотрены передний и задний виды, оба сопла, боковой
профиль и совпадающее сравнение плеч до/после с отсечением обратных граней.
Blender повторно открыт; 12 изображений упакованы, используются прежние семь материалов,
сверены хеши исходных CMP/MAT. Рендер: OptiX / RTX 5080.

Ограничения: это локальный этап формы, не художественное принятие пользователем и не
готовый экспорт. Финальная сварка топологии, LOD, SUR, анимация, разрушения и подгонка
HP остаются отдельной работой. Ничего не устанавливалось в DATA; общий MAT не менялся.
Следующая исходная сцена — bf28_uv_04/bw_pir_freighter_bf28.blend. Оригинальный out и
все предыдущие рабочие версии оставлены. Архив сохраняет Blender и весь MD-опыт;
превью и отдельные дампы мешей в отбор результатов не добавляются.
'''+f'\n[{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).\n'
        path.write_text(text, encoding='utf8')

    scope = ('Stronger external nozzle taper with exact UV/03 exhaust channels; remove lid shoulder shelf, '
             'keeping roof and flank boundaries. Other 29 objects and native UVs retained. Offline review only.')
    for name in ('selection.json', 'design_direction.json'):
        path = TOPIC/name
        data = json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(), current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_uv_04_taper_shoulders_pending_review', scope=scope,
            previous_review=dict(prototype='bf28_uv_03', result='Keep the rest; stronger outer engine taper and remove lid cheeks.'))
        if not any(h['stage'] == 'bf28_uv_04' for h in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_uv_04', date='2026-11-29', request=scope))
        save_json(path, data)

    path = ROOT/'assets/design/retained_models.json'
    data = json.loads(path.read_text('utf8'))
    model = next(m for m in data['models'] if m['model'] == 'bw_pir_freighter')
    old = model['editable_scene']
    assert digest(ROOT/old['path']) == old['sha256'], 'Registered source changed; preserve manual work first.'
    new = dict(path=blend.relative_to(ROOT).as_posix(), sha256=digest(blend), bytes=blend.stat().st_size)
    if old['path'] != new['path']:
        model['previous_editable_scene'] = old
    controls = OUT/'authoring_controls.json'
    model.update(editable_scene=new, status='active_uninstalled_taper_shoulders_uv_04_review',
        hardpoint_source=dict(path=controls.relative_to(ROOT).as_posix(), sha256=digest(controls), bytes=controls.stat().st_size),
        notes=scope+' 5886 triangles, 38 mesh objects, seven existing materials, 12 packed images. '
                    'Saved/reopened Blender; historical controls only. Previous out sources retained.')
    save_json(path, data)
    print(json.dumps(new))


if __name__ == '__main__':
    main()
