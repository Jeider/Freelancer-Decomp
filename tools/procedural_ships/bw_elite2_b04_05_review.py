"""Package the compact lower-tier review with matched rear views and motion."""
import html
import json
from pathlib import Path
from PIL import Image
import bw_elite2_b04_05 as p


def link(path):
    return '[' + str(path) + '](' + path.as_posix() + ')'


def anchor(path):
    return '<a href="' + path.as_uri() + '">' + html.escape(str(path)) + '</a>'


def card(path, label):
    return '<figure><a href="' + path.as_uri() + '"><img loading="lazy" src="' + path.as_uri() + '" alt="' + html.escape(label) + '"></a><figcaption>' + html.escape(label) + '</figcaption></figure>'


def main():
    out = p.OUT
    m, motion, blend, check, join = [p.read(out / name) for name in ('manifest.json', 'motion_check.json', 'blend_validation.json', 'export_validation.json', 'attachment_check.json')]
    for report in (motion, blend, check, join):
        assert report['cmp_sha256'] == m['animated_export']['sha256']
    assert not motion['collisions'] and blend['reopened'] and check['all_six_joints_move_at_first_sample']
    for report in (m['export'], m['animated_export'], blend):
        assert p.f.digest(Path(report.get('path', report.get('blend')))) == report['sha256']
    frames = [Image.open(out / 'review' / f'motion_{i:02}.png').convert('RGB') for i in range(13)]
    sequence = frames + frames[-2:0:-1]
    frames[0].save(out / 'review/motion.webp', save_all=True, append_images=sequence[1:], duration=[800]+[167]*11+[800]+[167]*11, loop=0, quality=92)
    files = [out / p.REVIEW, out / 'bw_pir_elite2_b04.blend', out / p.ANIMATED]
    reduction = (1 - m['lower_pair_span_after'] / m['lower_pair_span_before']) * 100
    brief = f'Нижний размах уменьшен на {reduction:.0f}%, концы балок сведены к корпусу на 0.65 с каждой стороны. Верхние крепления сохранены. Нижние крылья сохраняют ступенчатый край, шесть глубоких полей с каждой стороны и полный стык с балкой.'
    moved = '\n'.join('- `' + name + '`: ' + ', '.join(f'{x:.5f}' for x in info['before']) + ' → ' + ', '.join(f'{x:.5f}' for x in info['after']) for name, info in m['moved_hardpoints'].items())
    md = f'''# BW ELITE2 B04/05 — более узкий нижний ярус

27 ноября 2026. Офлайн-прототип LOD0, визуальное принятие ожидается.

{brief}

{link(out / 'index.html')} — одинаковые ракурсы до/после, общий вид, стык, обе стороны крыльев и анимация.

{chr(10).join('- ' + link(path) for path in files)}

Blender сохранён в полёте на кадре 61; 91 — промежуточное положение, 121 — сложено.
Кадры 1–61 — раскрытие, 61–121 — складывание. Статичный review_open предназначен для осмотра и ручных HP.

## Источник и точечная правка

База — фактические B04/04 review_open и animated, исходная авторская геометрия B04/04.
До начала работы их CMP-хеши совпали с прежним манифестом. HP прочитаны из review_open.
Пути и SHA256 закреплены в {link(p.REF / 'sources.json')}.
Схема пользователя: {link(p.REF / 'narrow_lower_tier.png')}.
Предыдущая версия: {link(p.prev.OUT / 'README.md')}.
Референс боковой конструкции — обычный bw_vheavy_fighter текущего мода:
{link(p.REF.parent / 'elite2_b04_01/source_audit.json')},
{link(p.REF.parent / 'elite2_b04_01/sources.json')}.

Красные линии прочитаны как сужение нижней пары и перенос нижних концов диагоналей:
верхний ярус, верхние головы балок и их колена остаются прежними. Корпус и гондола не расширяются.
Размах нижней пары: {m['lower_pair_span_before']:.2f} → {m['lower_pair_span_after']:.2f}; конец каждой консоли X ±5.43 → ±4.78.
Локальный вылет консоли относительно корня сокращён на {(1-m['lower_span_scale'])*100:.1f}%.
Наклон диагоналей увеличен ниже Y −2.44, нижняя пятка целиком перемещена внутрь.
Длина примыкающего края 1.17 сохранена. Верх/низ крыла изменены одинаково.

Топология, число граней, все UV-координаты и назначения материалов сохранены, нормали изменённых оболочек пересчитаны.
Шесть вырезов, угловые рёбра, фаски, ступенчатый задний край и глубина полей 0.090–0.105 сохранены.
34 прежних объекта полностью совпадают с B04/04; изменены две нижние консоли, две балки и положение двух нижних пилонов.
Пилоны перенесены без изменения их квадратной формы. Всего {m['triangles']} треугольника.
Применено только сужение существующей формы; художественная детализация не упрощалась.

## HP и движение

Все 57 имён, владельцев и ориентаций HP сохранены; 51 позиция не изменялась.
Шесть нижних HP перенесены вместе с крыльями. Оружейные HP сохраняют ручное смещение относительно своих пилонов;
огни и следы следуют сужению консоли. Координаты в полётной системе модели:

{moved}

Все шесть подвижных деталей начинают складываться одновременно за 2 с. Нижние крылья поворачиваются вверх на 90°,
верхние уходят внутрь на 0.85. Угол балок уменьшен с 30° до {m['bar_inward_degrees']:.0f}° для нового более узкого положения.
Родители сохранены: балки прикреплены к верхним крыльям, внизу механической связи с нижними крыльями нет.
Проверены действительные каналы CMP, начало движения и обратный launch; cargo-каналы не менялись.

121 дискретное положение прошло проверку пересечений и контакта корней.
Минимальная измеренная дистанция вершины балки до нижнего крыла в ходе: {motion['minimum_bar_vertex_to_lower_wing_distance']:.5f}.
25 проб каждой нижней кромки подтвердили полный стык, шов {join['lower_seam_gap_range'][0]:.5f}…{join['lower_seam_gap_range'][1]:.5f}.
Все проверенные оболочки замкнуты, с согласованным направлением граней и положительным объёмом.
Габариты установленного оборудования отдельно не проверялись.

Максимальная ошибка прочитанного обратно CMP: {check['whole_export_max_geometry_normal_uv_error']:.3g}.
Blender сохранён и повторно открыт; сверены геометрия, UV, материалы и матрицы движения.
Рендеры: {blend['render_device']['backend']} / {', '.join(blend['render_device']['devices'])}, с отсечением обратных граней.
В сравнении до/после камера, свет и материалы одинаковы; возвращены только исходные позиции вершин B04/04.

Общий MAT {link(p.d.MAT)} не менялся, новые MAT не создавались. На изменённых внешних деталях нет metal.
Свежие соли и переименования экспортных ресурсов: {link(out / 'manifest.json')}.
Проверки: {link(out / 'export_validation.json')}, {link(out / 'motion_check.json')},
{link(out / 'attachment_check.json')}, {link(out / 'blend_validation.json')}, {link(out / 'previews.json')}.

Разрушения/LOD/SUR/HUD-wire остаются следующим этапом после принятия формы.
Установка не выполнялась; DATA, Pythonlancer и установленный корабль не менялись. Игра не запускалась.

## Воспроизведение

{link(p.ROOT / 'tools/procedural_ships/bw_elite2_b04_05.py')}
{link(p.ROOT / 'tools/procedural_ships/bw_elite2_b04_05_blender.py')}
{link(p.ROOT / 'tools/procedural_ships/bw_elite2_b04_05_review.py')}

```powershell
python -B tools/procedural_ships/bw_elite2_b04_05.py
python -B tools/procedural_ships/bw_elite2_b04_05.py --check
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_elite2_b04_05_blender.py
python -B tools/procedural_ships/bw_elite2_b04_05_review.py
```
'''
    (out / 'README.md').write_text(md, encoding='utf8')
    photos = [('flight_front', 'Общий вид'), ('flight_rear', 'Сзади, три четверти'),
        ('lower_plan_isolated', 'Нижние крылья сверху, отдельно'), ('lower_bottom_isolated', 'Нижние крылья снизу, отдельно'),
        ('lower_join_close', 'Полный стык с балкой'), ('lower_delta_detail', 'Нижний ярус под углом'),
        ('flight_front_straight', 'Полёт спереди'), ('half_folded', 'Середина складывания'),
        ('folded_front', 'Сложено спереди'), ('folded_rear', 'Сложено сзади')]
    cards = ''.join(card(out / 'review' / (name + '.png'), label) for name, label in photos)
    compare = card(out / 'review/before_rear_straight.png', 'B04/04 — до сужения') + card(out / 'review/flight_rear_straight.png', 'B04/05 — более узкие нижние крылья, сведённые диагонали')
    page = '''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BW ELITE2 · B04/05</title>
<style>body{font:16px system-ui;background:#181f26;color:#e3e9ef;max-width:1500px;margin:32px auto;padding:0 24px}a{color:#a5d6ff;overflow-wrap:anywhere}p{line-height:1.6}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:16px}figure{margin:0;background:#222b33}img{width:100%;display:block}figcaption{padding:12px}.motion{max-width:1000px;margin:25px auto}button{background:#344857;color:white;border:1px solid #7893a6;padding:10px 16px;margin-right:14px;font:inherit;cursor:pointer}input{width:65%}small{color:#aec1cf}#phase{min-height:30px}</style>
<h1>BW ELITE2 — более узкий нижний ярус</h1><p>__BRIEF__</p><small>B04/05 · офлайн-прототип · __TRIS__ треугольника</small>
<h2>До и после — одинаковый ракурс</h2><main>__COMPARE__</main><h2>Файлы</h2>__FILES__
<h2>Одновременное складывание</h2><section class="motion"><img id="motion" alt="Фаза складывания"><p><button id="play">Воспроизвести</button><input id="time" type="range" min="0" max="12" step="1" value="0" aria-label="Фаза складывания"></p><p id="phase"></p></section>
<h2>Рёбра, стык и общий вид</h2><main>__CARDS__</main><h2>Схема пользователя</h2>__REFERENCE__
<script>const frames=__URLS__,image=document.querySelector('#motion'),slider=document.querySelector('#time'),phase=document.querySelector('#phase'),button=document.querySelector('#play');let timer=null,forward=true;
for(const src of frames){const img=new Image;img.src=src;}
function show(i){slider.value=i;image.src=frames[i];phase.textContent=i===0?'Полёт':i===12?'Сложено':Math.round(i/12*100)+'% — все детали движутся одновременно';}
slider.addEventListener('input',()=>show(+slider.value));button.addEventListener('click',()=>{if(timer){clearTimeout(timer);timer=null;button.textContent='Воспроизвести';return;}button.textContent='Пауза';function tick(){let i=+slider.value+(forward?1:-1);if(i>12){forward=false;i=11;}if(i<0){forward=true;i=1;}show(i);timer=setTimeout(tick,i===0||i===12?800:167);}timer=setTimeout(tick,167);});show(0);</script></html>'''
    values = {'__BRIEF__': brief, '__TRIS__': str(m['triangles']),
        '__COMPARE__': compare, '__CARDS__': cards,
        '__FILES__': ''.join('<p>'+anchor(path)+'</p>' for path in [*files, out / 'README.md', out / 'review/motion.webp']),
        '__REFERENCE__': card(p.REF / 'narrow_lower_tier.png', 'Сужение нижних крыльев и перенос диагоналей к корпусу'),
        '__URLS__': json.dumps([(out / 'review' / f'motion_{i:02}.png').as_uri() for i in range(13)])}
    for key, value in values.items():
        page = page.replace(key, value)
    (out / 'index.html').write_text(page, encoding='utf8')
    p.d.dump(out / 'previews.json', dict(cmp_sha256=m['animated_export']['sha256'], validated_blend_sha256=blend['sha256'],
        images={x.name: p.f.digest(x) for x in sorted((out / 'review').iterdir()) if x.suffix in ('.png', '.webp')}))
    print('B04/05 review:', out / 'index.html', flush=True)


if __name__ == '__main__':
    main()
