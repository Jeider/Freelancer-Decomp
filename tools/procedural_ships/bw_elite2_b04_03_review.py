"""Offline visual handoff for ELITE2 B04/03 and its six simultaneous joints."""
import html
import json
from pathlib import Path
from PIL import Image
import bw_elite2_b04_03 as p


def link(path):return '['+str(path)+']('+path.as_posix()+')'
def anchor(path):return '<a href="'+path.as_uri()+'">'+html.escape(str(path))+'</a>'


def main():
    out=p.OUT;m=p.read(out/'manifest.json');motion=p.read(out/'motion_check.json')
    blend=p.read(out/'blend_validation.json');check=p.read(out/'export_validation.json');contact=p.read(out/'attachment_check.json')
    for report in (motion,blend,check,contact):assert report['cmp_sha256']==m['animated_export']['sha256']
    assert not motion['collisions'] and blend['reopened'] and check['all_six_joints_move_at_first_sample']
    for e in (m['export'],m['animated_export'],blend):
        assert p.f.digest(Path(e.get('path',e.get('blend'))))==e['sha256']
    images=[Image.open(out/'review'/f'motion_{i:02}.png').convert('RGB') for i in range(13)]
    frames=images+images[-2:0:-1]
    images[0].save(out/'review/motion.webp',save_all=True,append_images=frames[1:],duration=[800]+[167]*11+[800]+[167]*11,loop=0,quality=92)
    files=[out/'bw_pir_elite2_b04.blend',out/p.REVIEW,out/p.ANIMATED]
    brief='Широкое плечо принимает весь торец верхнего крыла. Ступенчатое колено переходит в диагональную секцию, а новая стреловидная нижняя консоль подходит к её свободной пятке. Вырезы, скосы и рисунок механических панелей сделаны с обеих сторон.'
    md=f'''# BW ELITE2 B04/03 — боковая рама и новые нижние крылья

27 ноября 2026. Офлайн-прототип LOD0 по двум новым схемам пользователя.
B04/02 оценён как улучшение и использован за основу. B04/03 ещё не получил художественного принятия.

{brief}

{link(out/'index.html')} — общие виды, крупные стыки и управление фазами складывания.

{chr(10).join('- '+link(path) for path in files)}

Blender сохранён в полётной позе, кадр 61. Кадр 91 — половина складывания, 121 — сложено.
Кадры 1–61 показывают раскрытие, 61–121 — складывание; 30 кадров/с.
Статический review_open предназначен для осмотра и ручных HP; анимированный CMP содержит нативные каналы.

## Источники и трактовка схемы

Зафиксированы обе пользовательские схемы: {link(p.REF/'side_scheme.png')} и {link(p.REF/'plan_scheme.png')}.
Список исходных и закреплённых путей с SHA256: {link(p.REF/'sources.json')}.
За основу взяты актуальные review_open и animated из B04/02; их хеши совпали с прежним манифестом.
Все 57 HP прочитаны из review_open, включая координаты, ориентации и владельцев.

Обычный `bw_vheavy_fighter` остаётся конструктивным референсом верхнего блока, широкого колена и наклонной нижней секции.
Это закреплённый исходник текущего мода, не подтверждённый retail.
Его аудит: {link(p.prev.p.REF/'source_audit.json')}; крупный вид: {link(p.prev.REF/'native_side_detail.jpg')}.
Путь и хеш нативной модели: {link(p.prev.p.REF/'sources.json')}.

Красная верхняя отметка прочитана как крепление по всей хорде торца верхнего крыла, а не узкий отдельный кронштейн.
Зелёный контур даёт широкую верхнюю секцию, передний и задний выступы колена и диагональную лопасть.
Жёлтые линии задают новый клиновидный план нижнего крыла. Внешний конец доведён до короткой пятки боковины;
между подвижными частями оставлен малый шов. Нижнее крыло не стало дочерней деталью балки.

## Форма и UV

Обе боковины заново выстроены единым замкнутым профилем: широкая голова под полным торцом крыла,
скошенные рёбра, ступенчатое колено, встроенный выступ брони, узкая диагональная секция с механической нишей и короткая пятка.
Пятка расположена чуть ниже нижней поверхности крыла: при начале складывания крыло уходит вверх свободно.

Нижние крылья получили новый стреловидный контур с изломом задней грани и острым внешним концом.
На каждой стороне четыре поля: крупная корневая ниша, длинный косой канал вдоль передней грани,
малое механическое поле у конца и отдельный задний вырез. Между ними оставлена цельная площадка существующего оружейного пилона.
Верх и низ построены полноценно, с толщиной, фасками и тёмными боковыми стенками углублений.

Светлая обшивка — общий panel128; механические поля и длинные кромки — осмысленные фрагменты panel256.
Продольный рисунок переднего канала направлен по его физической оси. Тёмные стенки используют внешний материал;
семейство metal на новой наружной геометрии отсутствует. Нет дополнительных MAT или новых текстур.
Используются {link(p.d.MAT)} и {link(p.d.ENV)}; общий MAT проверен по SHA256 и не менялся.

Корпус, кабина, нижний центральный блок, двигатели, верхние крылья и существующие пилоны сохранены.
Точно совпадают {check['unchanged_objects_exactly_preserved']} исходных объекта с их UV; заменены только две боковины и два нижних крыла.
Всего {m['triangles']} треугольников. Развёртка новых деталей не переносилась на ранее принятые поверхности.

## Механизм и проверки

Боковины принадлежат соответствующим верхним wingX01 через собственные Rev; нижние wingX02 независимы.
Все шесть деталей начинают движение сразу: верхние крылья втягиваются на 0.85, нижние поднимаются на 90°,
боковины поворачиваются внутрь на {m['bar_inward_degrees']:.0f}°. У боковин плавное ускорение без стартовой задержки.
Угол уменьшен с 38° до 30° из-за нового большего нижнего крыла; конец лопасти отведён вперёд и опущен под край крыла.
Это сохраняет сходящиеся края в полёте и освобождает траекторию подъёма.

`Sc_extend wing`: полёт → сложено за 0–2 с. `Sc_launch extend`: штатная пауза 0–5 с и обратное движение за 5–7 с.
Проверены действительные каналы экспортированного CMP: все шесть владельцев движутся уже в первом интервале,
обратное раскрытие совпадает с исходной полётной позой. Cargo-каналы сохранены.

В {motion['sampled_poses']} положениях новые боковины не пересекают корпус или нижние крылья и сохраняют крепление к верхним.
Минимальное измеренное расстояние от вершины боковины до поверхности нижнего крыла: {motion['minimum_bar_vertex_to_lower_wing_distance']:.4f} единицы модели.
Это дискретная проверка поверхностей, а не непрерывное доказательство или проверка габаритов установленного оружия.
По 25 пробам на каждой стороне проверен контакт головы по хорде верхнего крыла (Z −1.40…0.65).
Проверены корни нижних крыльев в нижнем корпусе и контакт существующих пилонов с новой обшивкой.
Все четыре новые оболочки замкнуты, с положительным объёмом и согласованным направлением граней.

CMP прочитан обратно: максимальная ошибка координат, нормалей и UV {check['whole_export_max_geometry_normal_uv_error']:.3g}.
Blender сохранён и повторно открыт: сверены материалы, UV, вершины и матрицы владельцев.
Рендер — {blend['render_device']['backend']} / {', '.join(blend['render_device']['devices'])}, с отсечением обратных граней.
Просмотрены общий вид, профиль, низ, нижнее крыло, внешняя сторона боковины и сложенная фронтальная поза.

Отчёты: {link(out/'manifest.json')}, {link(out/'export_validation.json')}, {link(out/'motion_check.json')},
{link(out/'attachment_check.json')}, {link(out/'blend_validation.json')}, {link(out/'previews.json')}.
В манифесте — свежая экспортная соль, таблица 3DB/VMS и контрольные суммы. Семантические имена и HP стабильны.

Это визуальный этап LOD0; финальные LOD, SUR, HUD-wire и разрушения ELITE2 ещё не выпускались.
DATA и Pythonlancer не менялись; корабль не установлен, игра не запускалась.

## Воспроизведение

Генератор: {link(p.ROOT/'tools/procedural_ships/bw_elite2_b04_03.py')}.
Рендер и проверки Blender: {link(p.ROOT/'tools/procedural_ships/bw_elite2_b04_03_blender.py')}.
Галерея: {link(p.ROOT/'tools/procedural_ships/bw_elite2_b04_03_review.py')}.

Из D:\\work\\Freelancer-Decomp:

```powershell
python -B tools/procedural_ships/bw_elite2_b04_03.py
python -B tools/procedural_ships/bw_elite2_b04_03.py --check
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_elite2_b04_03_blender.py
python -B tools/procedural_ships/bw_elite2_b04_03_review.py
```
'''
    (out/'README.md').write_text(md,encoding='utf8')
    photos=[('flight_front','Новый общий силуэт'),('flight_side','Профиль и широкая боковая секция'),
        ('lower_delta_detail','Нижнее крыло, его вырезы и соединение у пятки'),('flight_rear','Общий вид сзади'),
        ('flight_front_straight','Полёт спереди'),('flight_bottom','Нижние поверхности обеих пар крыльев'),
        ('flight_top','Вид сверху'),('half_folded','Половина одновременного движения'),
        ('folded_front','Сложенное состояние спереди'),('folded_three_quarter','Сложено, три четверти'),
        ('folded_rear','Сложено сзади'),('side_assembly_front','Стыки в полной модели'),
        ('side_assembly_inside','Левая боковая секция в полной модели'),
        ('side_detail_outside','Правая боковина отдельно — наружная сторона'),
        ('side_detail_inside','Правая боковина отдельно — внутренняя сторона')]
    def card(path,label):
        return '<figure><a href="'+path.as_uri()+'"><img loading="lazy" src="'+path.as_uri()+'" alt="'+html.escape(label)+'"></a><figcaption>'+html.escape(label)+'</figcaption></figure>'
    cards=''.join(card(out/'review'/(name+'.png'),label) for name,label in photos)
    refs=card(p.REF/'side_scheme.png','Пользовательская схема сбоку')+card(p.REF/'plan_scheme.png','Пользовательская схема под углом')
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BW ELITE2 · B04/03</title>
<style>body{font:16px system-ui;background:#181f26;color:#e3e9ef;max-width:1450px;margin:32px auto;padding:0 24px}a{color:#a5d6ff;overflow-wrap:anywhere}p{line-height:1.6}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:16px}figure{margin:0;background:#222b33}img{width:100%;display:block}figcaption{padding:12px}.motion{max-width:1000px;margin:25px auto}button{background:#344857;color:#fff;border:1px solid #7893a6;padding:10px 16px;margin-right:14px;font:inherit;cursor:pointer}input{width:65%}small{color:#aec1cf}#phase{min-height:30px}.hero{margin:22px 0}</style>
<h1>BW ELITE2 — широкая рама и новые нижние крылья</h1><p>__BRIEF__</p><small>B04/03 · офлайн-прототип · 57 сохранённых HP · __TRIS__ треугольников</small>
<div class="hero">__HERO__</div><h2>Файлы для ревью</h2>__FILES__
<h2>Одновременное складывание</h2><section class="motion"><img id="motion" alt="Фаза складывания"><p><button id="play">Воспроизвести</button><input id="time" type="range" min="0" max="12" step="1" value="0" aria-label="Фаза складывания"></p><p id="phase"></p></section>
<h2>Форма, стыки и UV</h2><main>__CARDS__</main><h2>Схемы пользователя</h2><main>__REFS__</main><p>Предыдущая версия: __BEFORE__</p>
<script>const frames=__URLS__,image=document.querySelector('#motion'),slider=document.querySelector('#time'),phase=document.querySelector('#phase'),button=document.querySelector('#play');let timer=null,forward=true;
for(const src of frames){const img=new Image;img.src=src;}
function show(i){slider.value=i;image.src=frames[i];phase.textContent=i===0?'Полёт: края сходятся у свободной пятки':i===12?'Сложено: нижние крылья вверх, боковины внутрь':Math.round(i/12*100)+'% — обе пары крыльев и боковые секции движутся одновременно';}
slider.addEventListener('input',()=>show(+slider.value));button.addEventListener('click',()=>{if(timer){clearTimeout(timer);timer=null;button.textContent='Воспроизвести';return;}button.textContent='Пауза';function tick(){let i=+slider.value+(forward?1:-1);if(i>12){forward=false;i=11;}if(i<0){forward=true;i=1;}show(i);timer=setTimeout(tick,i===0||i===12?800:167);}timer=setTimeout(tick,167);});show(0);</script></html>'''
    replace={'__BRIEF__':brief,'__TRIS__':str(m['triangles']),'__HERO__':card(out/'review/flight_front.png','Полётная поза'),
        '__FILES__':''.join('<p>'+anchor(x)+'</p>' for x in [*files,out/'README.md',out/'review/motion.webp']),
        '__CARDS__':cards,'__REFS__':refs,'__BEFORE__':anchor(p.prev.OUT/'index.html'),
        '__URLS__':json.dumps([(out/'review'/f'motion_{i:02}.png').as_uri() for i in range(13)])}
    for key,value in replace.items():page=page.replace(key,value)
    (out/'index.html').write_text(page,encoding='utf8')
    previews={x.name:p.f.digest(x) for x in sorted((out/'review').iterdir()) if x.suffix in ('.png','.webp')}
    p.d.dump(out/'previews.json',dict(cmp_sha256=m['animated_export']['sha256'],validated_blend_sha256=blend['sha256'],images=previews))
    print('ELITE2 B04/03 review:',out/'index.html',flush=True)


if __name__=='__main__':main()
