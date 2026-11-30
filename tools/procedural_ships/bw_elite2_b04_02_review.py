"""Offline handoff for the shaped ELITE2 sides and simultaneous animation."""
import html
import json
from pathlib import Path
from PIL import Image
import bw_elite2_b04_02 as p


def link(path):return '['+str(path)+']('+path.as_posix()+')'
def anchor(path,label=None):return '<a href="'+path.as_uri()+'">'+html.escape(label or str(path))+'</a>'


def main():
    out=p.OUT;m=p.read(out/'manifest.json');motion=p.read(out/'motion_check.json');blend=p.read(out/'blend_validation.json')
    assert motion['cmp_sha256']==blend['cmp_sha256']==m['animated_export']['sha256']
    assert not motion['collisions'] and blend['reopened'] and m['simultaneous_start']
    for e in (m['export'],m['animated_export'],blend):
        assert p.f.digest(Path(e.get('path',e.get('blend'))))==e['sha256']
    images=[Image.open(out/'review'/f'motion_{i:02}.png').convert('RGB') for i in range(13)]
    frames=images+images[-2:0:-1]
    images[0].save(out/'review/motion.webp',save_all=True,append_images=frames[1:],duration=[800]+[167]*11+[800]+[167]*11,loop=0,quality=92)
    files=[out/p.REVIEW,out/p.ANIMATED,out/'bw_pir_elite2_b04.blend']
    brief='Верхний блок, ступенчатое колено с выступами и сужающаяся нижняя лопасть — по конструкции обычного bw_vheavy_fighter. Нижние крылья поднимаются на 90°, верхние втягиваются, боковины поворачиваются внутрь: всё одновременно, за 2 секунды.'
    md=f'''# BW ELITE2 B04/02 — боковые секции и одновременное складывание

27 ноября 2026. Офлайн-прототип LOD0 для визуального ревью. Пользователь отклонил простые стойки и последовательную анимацию B04/01; новая версия ещё ожидает художественного принятия.

{brief}

{link(out/'index.html')} — галерея с управлением фазами.

{chr(10).join('- '+link(path) for path in files)}

Blender сохранён в полётной позе, кадр 61. Кадр 91 — половина одновременного движения, 121 — сложено. Кадры 1–61 показывают обратное раскрытие, 61–121 — складывание; 30 кадров/с.
В CMP `Sc_extend wing` идёт от полёта к сложенному состоянию за 0–2 с. `Sc_launch extend` сохраняет штатную паузу 0–5 с, затем одновременно раскрывает детали за 5–7 с.

## Референс и форма

Изучена именно обычная модель `bw_vheavy_fighter`, включая её настоящую геометрию, родительские связи и ключи. Это текущий mod-исходник, а не подтверждённый retail. Контрольные пути и хеши: {link(p.p.REF/'sources.json')}. Аудит частей и каналов: {link(p.p.REF/'source_audit.json')}.

Крупные виды оригинальной верхней секции: {link(p.REF/'native_side_detail.jpg')}.

В оригинале верхнее крыло переходит в прямой широкий участок; ниже находится развитое угловатое колено с передним и задним выступами, затем диагональная лопасть. В B04/01 сохранился лишь ломаный контур. В B04/02 заново построены все три объёма в принятой пиратской фактуре: фаски, ступени колена, интегрированный выступ брони, утопленные механические панели с обеих сторон. Каждая боковина — одна замкнутая оболочка из 356 треугольников, без отдельных висящих деталей. Всего корабль: {m['triangles']} треугольников.

Боковина имеет собственный Rev под соответствующим верхним `wingX01`; нижний конец свободен. Нижние `wingX02` сохраняют подъём на 90°, верхние — втягивание на 0.85. Боковины поворачиваются внутрь на 38°. Все шесть владельцев начинают движение в первый же интервал, без задержек или последовательных этапов.

Светлая оболочка использует panel128, кромки и механические поля — panel256; стенки углублений выделены тёмным внешним материалом. Развёртка новых кромок следует физической длине каждой кромки через расширения колена. На выступах длина развёртки не подменяется длиной осевой линии. Новых MAT нет. Библиотеки: {link(p.d.MAT)} и {link(p.d.ENV)}.

## Сохранение основы и проверки

Исходный принятый elite, его корпус, кабина, двигатели, обе пары крыльев и прежние UV сохранены. Максимальная ошибка геометрии/UV после экспорта: {m['original_geometry_uv_max_error']:.2g}. Все 57 пользовательских HP сохранены, включая владельцев и ориентации; максимальная ошибка: {m['hardpoint_max_error']:.2g}. Cargo-каналы не менялись. Внутренние имена 3DB/VMS имеют новую соль при каждом экспорте; семантические имена деталей стабильны. Карта ресурсов и SHA256: {link(out/'manifest.json')}.

Проверена {motion['sampled_poses']} поза одновременного складывания. Новые боковые секции не пересекают неподвижный корпус или нижние крылья и остаются в контакте с собственным верхним крылом у корня. Минимальное измеренное расстояние от вершины боковины до поверхности нижнего крыла: {motion['minimum_bar_vertex_to_lower_wing_distance']:.3f}. Это дискретная проверка поверхностей; габариты установленного оружия отдельно не проверялись. Обе оболочки замкнуты, без неманифолдных рёбер и несогласованного winding, с положительным объёмом.

Blender сохранён и повторно открыт. Сверены матрицы владельцев, каждая вершина, UV и материал сохранённых деталей. Рендер: {blend['render_device']['backend']} / {', '.join(blend['render_device']['devices'])}, с отсечением обратных граней. В галерее общие виды и отдельные, явно обозначенные изолированные крупные виды боковины.

{link(out/'motion_check.json')} · {link(out/'blend_validation.json')} · {link(out/'previews.json')}.

Это визуальный прототип LOD0. Финальные LOD, SUR, HUD-wire и разрушения ELITE2 здесь не выпускались. DATA, Pythonlancer и общий MAT не менялись; игра не запускалась.
'''
    (out/'README.md').write_text(md,encoding='utf8')
    photos=[('flight_front','Полёт — новая форма боковин'),('flight_front_straight','Силуэт спереди'),
        ('flight_rear','Полёт сзади'),('flight_side','Профиль'),('half_folded','Половина одновременного движения'),
        ('folded_front','Сложено'),('folded_three_quarter','Сложено, три четверти'),('folded_rear','Сложено сзади'),
        ('side_assembly_front','Стыковка в полной модели'),('side_assembly_inside','Левая секция в полной модели'),
        ('side_detail_outside','Правая секция отдельно — снаружи'),('side_detail_inside','Правая секция отдельно — изнутри')]
    cards=''.join('<figure><a href="'+(out/'review'/(name+'.png')).as_uri()+'"><img loading="lazy" src="'+(out/'review'/(name+'.png')).as_uri()+'" alt="'+label+'"></a><figcaption>'+label+'</figcaption></figure>' for name,label in photos)
    paths=[*files,out/'README.md',out/'review/motion.webp']
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BW ELITE2 · B04/02</title>
<style>body{font:16px system-ui;background:#181f26;color:#e3e9ef;max-width:1450px;margin:32px auto;padding:0 24px}a{color:#a5d6ff;overflow-wrap:anywhere}p{line-height:1.6}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:16px}figure{margin:0;background:#222b33}img{width:100%;display:block}figcaption{padding:12px}.motion{max-width:1000px;margin:25px auto}button{background:#344857;color:#fff;border:1px solid #7893a6;padding:10px 16px;margin-right:14px;font:inherit;cursor:pointer}input{width:65%}small{color:#aec1cf}#phase{min-height:30px}</style>
<h1>BW ELITE2 — новые боковые секции</h1><p>__BRIEF__</p><small>B04/02 · 57 сохранённых HP · 11 440 треугольников · боковины закреплены только на верхних крыльях</small>
<section class="motion"><img id="motion" alt="Фаза складывания"><p><button id="play">Воспроизвести</button><input id="time" type="range" min="0" max="12" step="1" value="0" aria-label="Фаза складывания"></p><p id="phase"></p></section>
<h2>Файлы</h2>__FILES__<h2>Виды</h2><main>__CARDS__</main><h2>Оригинальная конструкция</h2><p>__REFERENCE__</p>
<script>const frames=__URLS__,image=document.querySelector('#motion'),slider=document.querySelector('#time'),phase=document.querySelector('#phase'),button=document.querySelector('#play');let timer=null,forward=true;
for(const src of frames){const img=new Image;img.src=src;}
function show(i){slider.value=i;image.src=frames[i];phase.textContent=i===0?'Полёт':i===12?'Сложено':Math.round(i/12*100)+'% — нижние крылья вверх, верхние внутрь, боковины внутрь';}
slider.addEventListener('input',()=>show(+slider.value));button.addEventListener('click',()=>{if(timer){clearTimeout(timer);timer=null;button.textContent='Воспроизвести';return;}button.textContent='Пауза';function tick(){let i=+slider.value+(forward?1:-1);if(i>12){forward=false;i=11;}if(i<0){forward=true;i=1;}show(i);timer=setTimeout(tick,i===0||i===12?800:167);}timer=setTimeout(tick,167);});show(0);</script></html>'''
    page=page.replace('__BRIEF__',brief).replace('__FILES__',''.join('<p>'+anchor(x)+'</p>' for x in paths)).replace('__CARDS__',cards)
    page=page.replace('__URLS__',json.dumps([(out/'review'/f'motion_{i:02}.png').as_uri() for i in range(13)]))
    page=page.replace('__REFERENCE__',anchor(p.REF/'native_side_detail.jpg')+' · '+anchor(p.p.REF/'user_concept.png'))
    (out/'index.html').write_text(page,encoding='utf8')
    previews={x.name:p.f.digest(x) for x in sorted((out/'review').iterdir()) if x.suffix in ('.png','.webp')}
    p.d.dump(out/'previews.json',dict(cmp_sha256=m['animated_export']['sha256'],blend_sha256=blend['sha256'],images=previews))
    print('ELITE2 B04/02 review:',out/'index.html',flush=True)


if __name__=='__main__':main()
