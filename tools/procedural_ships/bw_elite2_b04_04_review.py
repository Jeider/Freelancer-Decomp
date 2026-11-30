"""Review of the expanded ribbed lower wing and its full-length beam joint."""
import html
import json
from pathlib import Path
from PIL import Image
import bw_elite2_b04_04 as p


def link(path):return '['+str(path)+']('+path.as_posix()+')'
def anchor(path):return '<a href="'+path.as_uri()+'">'+html.escape(str(path))+'</a>'
def card(path,label):
    return '<figure><a href="'+path.as_uri()+'"><img loading="lazy" src="'+path.as_uri()+'" alt="'+html.escape(label)+'"></a><figcaption>'+html.escape(label)+'</figcaption></figure>'


def main():
    out=p.OUT;m=p.read(out/'manifest.json');motion=p.read(out/'motion_check.json');blend=p.read(out/'blend_validation.json')
    check=p.read(out/'export_validation.json');join=p.read(out/'attachment_check.json')
    for r in (motion,blend,check,join):assert r['cmp_sha256']==m['animated_export']['sha256']
    assert not motion['collisions'] and blend['reopened'] and check['all_six_joints_move_at_first_sample']
    for r in (m['export'],m['animated_export'],blend):assert p.f.digest(Path(r.get('path',r.get('blend'))))==r['sha256']
    frames=[Image.open(out/'review'/f'motion_{i:02}.png').convert('RGB') for i in range(13)]
    sequence=frames+frames[-2:0:-1]
    frames[0].save(out/'review/motion.webp',save_all=True,append_images=sequence[1:],duration=[800]+[167]*11+[800]+[167]*11,loop=0,quality=92)
    files=[out/p.REVIEW,out/'bw_pir_elite2_b04.blend',out/p.ANIMATED]
    growth=(m['lower_plan_area_after']/m['lower_plan_area_before']-1)*100
    brief=f'Нижнее крыло увеличено на {growth:.0f}% по площади. К балке подходит широкая торцевая грань длиной 1.17; передняя часть и корневая площадка вытянуты. Сохранены ступени по заднему краю, добавлены рёбра и глубокие механические поля с обеих сторон.'
    md=f'''# BW ELITE2 B04/04 — широкое ребристое нижнее крыло

27 ноября 2026. Офлайн-прототип LOD0 для визуального ревью. Предыдущее соединение B04/03 только кончиком отвергнуто.
Пользователь потребовал увеличить саму геометрию крыла до балки, разрешил изменить нижнее крепление
и будущие точки разрушения; отдельно потребовал сохранить и усилить ребристость и вызывающую форму.

{brief}

{link(out/'index.html')} — сравнение B04/03 и B04/04, крупные виды стыка, верх/низ и просмотр фаз движения.

{chr(10).join('- '+link(path) for path in files)}

Blender сохранён в полёте на кадре 61. Кадр 91 — середина складывания, 121 — сложено.
Кадры 1–61 показывают обратное раскрытие, 61–121 складывание, 30 кадров/с.
review_open — статичный CMP для осмотра и ручных HP, animated — нативный механизм.

## Источник и форма

Схема пользователя: {link(p.REF/'wide_lower_join.png')}.
Закреплены текущие B04/03 review_open и animated; их исходные пути и SHA256: {link(p.REF/'sources.json')}.
Контрольные суммы совпадали с манифестом B04/03 до начала работы; HP прочитаны из текущего review_open.
Предыдущая база: {link(p.prev.OUT/'README.md')}.
Построение боковины по обычному `bw_vheavy_fighter` остаётся: аудит фактических геометрии и каналов
{link(p.REF.parent/'elite2_b04_01/source_audit.json')}, пути/хеши исходников
{link(p.REF.parent/'elite2_b04_01/sources.json')}. Это источник текущего мода, не подтверждённый retail.

Передний контур нижнего крыла продлён с Z −2.65 до −3.27, а конец вместо острого кончика имеет
прямую грань Z −2.40…−1.23. Площадь одной консоли в плане: {m['lower_plan_area_before']:.3f} → {m['lower_plan_area_after']:.3f}.
Внешний размах практически прежний: увеличение сделано вперёд и по ширине стыкуемого края.
Нижний конец боковины расширен под весь этот край и имеет прямую внутреннюю посадочную поверхность.
Два нижних корневых крепления заменены тонкими скошенными площадками, переходящими от передней части гондолы в крыло.
Основной объём гондолы не увеличен.

На каждой стороне каждого крыла теперь шесть настоящих углублений вместо четырёх.
На расширенном участке появились два новых поля, разделённые диагональным ребром; сохранены длинный косой канал,
корневая механическая ниша, малые угловые поля и ступени задней кромки. Глубина полей 0.090–0.105 вместо 0.055–0.075.
Обшивка вокруг них образует рёбра, стенки тёмные, края имеют фаски. Оружейные площадки остались на цельной обшивке.
Зеркальная пара, верх и низ построены полноценно; мелкие декоративные заклёпки не моделировались.

Светлая обшивка — panel128, кромки и механические поля — фрагменты panel256; направление длинного канала следует его оси.
Новые поверхности используют только внешние материалы общего MAT, без семейства metal.
{link(p.d.MAT)} и {link(p.d.ENV)} не изменялись, новых MAT нет.

Точно сохранены 34 прежних объекта с их геометрией и UV: верхний корпус, кабина, двигатели, арки, верхние крылья,
центральная гондола и существующие пилоны. Заменены две нижние консоли, два их корневых крепления и две боковины.
Все 57 HP сохранены с координатами, ориентациями и владельцами. Всего {m['triangles']} треугольников.

## Стык и движение

Боковины по-прежнему принадлежат только верхним wingX01 через собственные Rev; нижние wingX02 независимы.
В полёте новая торцевая грань крыла подходит к внутренней стороне балки по всей длине с небольшим швом.
25 лучевых проб на каждой стороне проверили фактические поверхности на Z −2.38…−1.25:
зазор {join['lower_seam_gap_range'][0]:.4f}…{join['lower_seam_gap_range'][1]:.4f} единицы модели.
Это проверка протяжённого стыка; одного сближения двух кончиков было недостаточно.
Также проверены прежний полный верхний стык, корни новых крыльев в нижнем блоке и посадка обоих оружейных пилонов.

Все шесть владельцев начинают движение сразу. Нижние крылья идут вверх на 90°, верхние внутрь на 0.85,
боковины внутрь на 30°. Плавные скорости подстроены: нижнее крыло быстрее освобождает стык,
боковина начинает медленно и ускоряется. Задержки или последовательного запуска нет.
`Sc_extend wing`: полёт → сложено за 0–2 с. `Sc_launch extend`: пауза 0–5 с и обратное движение за 5–7 с.
Проверено движение всех шести деталей в первом интервале действительных CMP-каналов и совпадение конца launch с полётом.
Cargo-каналы сохранены.

В 121 положении не обнаружены пересечения боковин с корпусом и нижними крыльями, а новых нижних крыльев —
с корпусом вне собственного нижнего крепления. Верхние и нижние корневые стыки сохраняются во всём проверенном ходе.
Минимальное измеренное расстояние от вершины боковины до нижнего крыла во время хода:
{motion['minimum_bar_vertex_to_lower_wing_distance']:.4f}. Проверка дискретная, габариты установленного оружия отдельно не проверялись.
Все шесть новых оболочек замкнуты, имеют положительный объём и согласованное направление граней.

После чтения CMP максимальная ошибка координат/нормалей/UV {check['whole_export_max_geometry_normal_uv_error']:.3g}.
Blender сохранён и повторно открыт; сверены матрицы, геометрия, UV и материалы.
Рендер: {blend['render_device']['backend']} / {', '.join(blend['render_device']['devices'])}, с отсечением обратных граней.
Проверены общая композиция, крупный стык и отдельные верх/низ нижнего яруса.

Отчёты: {link(out/'manifest.json')}, {link(out/'export_validation.json')}, {link(out/'motion_check.json')},
{link(out/'attachment_check.json')}, {link(out/'blend_validation.json')}, {link(out/'previews.json')}.
Манифест содержит свежую соль экспортных 3DB/VMS, таблицу ресурсов и SHA256; семантические имена частей сохранены.

Разрушения и их посадки должны быть заново подогнаны к принятому нижнему крылу на следующем соответствующем этапе.
Старые damage caps не ограничивали эту форму; в данном прототипе разрушения, финальные LOD, SUR и HUD-wire не выпускались.
DATA и Pythonlancer не менялись, установка не выполнялась, игра не запускалась.

## Воспроизведение

{link(p.ROOT/'tools/procedural_ships/bw_elite2_b04_04.py')}
{link(p.ROOT/'tools/procedural_ships/bw_elite2_b04_04_blender.py')}
{link(p.ROOT/'tools/procedural_ships/bw_elite2_b04_04_review.py')}

Из D:\\work\\Freelancer-Decomp:

```powershell
python -B tools/procedural_ships/bw_elite2_b04_04.py
python -B tools/procedural_ships/bw_elite2_b04_04.py --check
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_elite2_b04_04_blender.py
python -B tools/procedural_ships/bw_elite2_b04_04_review.py
```
'''
    (out/'README.md').write_text(md,encoding='utf8')
    photos=[('lower_delta_detail','Широкая передняя часть и новый стык'),('lower_join_close','Стык с внутренней стороны балки — нижний ярус отдельно'),
        ('lower_plan_isolated','Нижний ярус отдельно — рёбра и вырезы сверху'),('lower_bottom_isolated','Нижний ярус отдельно — рёбра и вырезы снизу'),
        ('flight_front','Общий полётный силуэт'),('flight_side','Профиль'),('flight_rear','Общий вид сзади'),('flight_bottom','Полная модель снизу'),
        ('flight_front_straight','Полёт спереди'),('half_folded','Половина времени складывания'),
        ('folded_front','Сложено спереди'),('folded_three_quarter','Сложено, три четверти'),('folded_rear','Сложено сзади')]
    cards=''.join(card(out/'review'/(name+'.png'),label) for name,label in photos)
    compare=card(p.prev.OUT/'review/lower_delta_detail.png','B04/03 — прежнее крыло с острым концом')+card(out/'review/lower_delta_detail.png','B04/04 — расширенное ребристое крыло')
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BW ELITE2 · B04/04</title>
<style>body{font:16px system-ui;background:#181f26;color:#e3e9ef;max-width:1450px;margin:32px auto;padding:0 24px}a{color:#a5d6ff;overflow-wrap:anywhere}p{line-height:1.6}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:16px}figure{margin:0;background:#222b33}img{width:100%;display:block}figcaption{padding:12px}.motion{max-width:1000px;margin:25px auto}button{background:#344857;color:white;border:1px solid #7893a6;padding:10px 16px;margin-right:14px;font:inherit;cursor:pointer}input{width:65%}small{color:#aec1cf}#phase{min-height:30px}</style>
<h1>BW ELITE2 — увеличенное ребристое нижнее крыло</h1><p>__BRIEF__</p><small>B04/04 · офлайн LOD0 · 57 сохранённых HP · __TRIS__ треугольников</small>
<h2>Файлы для ревью</h2>__FILES__<h2>До и после</h2><main>__COMPARE__</main>
<h2>Одновременное складывание</h2><section class="motion"><img id="motion" alt="Фаза складывания"><p><button id="play">Воспроизвести</button><input id="time" type="range" min="0" max="12" step="1" value="0" aria-label="Фаза складывания"></p><p id="phase"></p></section>
<h2>Стык, рёбра и общий силуэт</h2><main>__CARDS__</main><h2>Уточнение пользователя</h2>__REFERENCE__
<script>const frames=__URLS__,image=document.querySelector('#motion'),slider=document.querySelector('#time'),phase=document.querySelector('#phase'),button=document.querySelector('#play');let timer=null,forward=true;
for(const src of frames){const img=new Image;img.src=src;}
function show(i){slider.value=i;image.src=frames[i];phase.textContent=i===0?'Полёт: длинная грань крыла у балки':i===12?'Сложено':Math.round(i/12*100)+'% времени — все части движутся одновременно';}
slider.addEventListener('input',()=>show(+slider.value));button.addEventListener('click',()=>{if(timer){clearTimeout(timer);timer=null;button.textContent='Воспроизвести';return;}button.textContent='Пауза';function tick(){let i=+slider.value+(forward?1:-1);if(i>12){forward=false;i=11;}if(i<0){forward=true;i=1;}show(i);timer=setTimeout(tick,i===0||i===12?800:167);}timer=setTimeout(tick,167);});show(0);</script></html>'''
    values={'__BRIEF__':brief,'__TRIS__':str(m['triangles']),'__FILES__':''.join('<p>'+anchor(x)+'</p>' for x in [*files,out/'README.md',out/'review/motion.webp']),
        '__COMPARE__':compare,'__CARDS__':cards,'__REFERENCE__':card(p.REF/'wide_lower_join.png','Расширение самого крыла до балки; ребристость сохраняется'),
        '__URLS__':json.dumps([(out/'review'/f'motion_{i:02}.png').as_uri() for i in range(13)])}
    for key,value in values.items():page=page.replace(key,value)
    (out/'index.html').write_text(page,encoding='utf8')
    p.d.dump(out/'previews.json',dict(cmp_sha256=m['animated_export']['sha256'],validated_blend_sha256=blend['sha256'],
        images={x.name:p.f.digest(x) for x in sorted((out/'review').iterdir()) if x.suffix in ('.png','.webp')}))
    print('ELITE2 B04/04 review:',out/'index.html',flush=True)


if __name__=='__main__':main()
