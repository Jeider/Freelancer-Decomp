"""Review page and reproducible prototype handoff, no deployment."""
import html
import json
from pathlib import Path
from PIL import Image
import bw_elite2_b04_01 as p


def link(path):return '['+str(path)+']('+path.as_posix()+')'
def anchor(path,label=None):return '<a href="'+path.as_uri()+'">'+html.escape(label or str(path))+'</a>'


def main():
    m=p.read(p.OUT/'manifest.json');motion=p.read(p.OUT/'motion_check.json');blend=p.read(p.OUT/'blend_validation.json')
    assert motion['cmp_sha256']==blend['cmp_sha256']==m['animated_export']['sha256']
    assert not motion['collisions'] and blend['reopened']
    for e in (m['export'],m['animated_export'],blend):assert p.f.digest(Path(e.get('path',e.get('blend'))))==e['sha256']
    images=[]
    for i in range(13):
        name=p.OUT/'review'/('motion_'+str(i).zfill(2)+'.png');images.append(Image.open(name).convert('RGB'))
    # Preserve the sampled timing, with a pause at each end; reverse the same path.
    frames=images+images[-2:0:-1];durations=[800]+[250]*11+[800]+[250]*11
    images[0].save(p.OUT/'review/motion.webp',save_all=True,append_images=frames[1:],duration=durations,loop=0,quality=90)
    paths=[p.OUT/p.REVIEW,p.OUT/p.ANIMATED,p.OUT/'bw_pir_elite2_b04.blend']
    brief='Нижние крылья поднимаются на 90°. Затем стойки поворачиваются внутрь на 38°, а верхние крылья втягиваются на прежние 0.85. Стойки закреплены только сверху; снизу остаётся зазор.'
    md=f'''# BW ELITE2 B04/01 — боковые стойки

27 ноября 2026. Первый офлайн-прототип по новой схеме пользователя; художественное принятие ожидается.

{brief}

Галерея и просмотр фаз: {link(p.OUT/'index.html')}

{chr(10).join('- '+link(x) for x in paths)}

Blender сохранён в полёте, кадр 61. Кадр 91: нижние крылья подняты, стойки ещё снаружи.
Кадр 121: всё сложено. Кадры 1–61 показывают обратное раскрытие; 61–121 — складывание.
Основной CMP-скрипт `Sc_extend wing`: 0–1.5 с нижние крылья, 1.5–3 с стойки и верхние крылья.
`Sc_launch extend`: обратный порядок после пятисекундной паузы; полёт в 8 с.

## Исходная форма и новые детали

Корпус, кокпит, обе пары крыльев, два двигателя, арки, все прежние UV и 57 HP
взяты из принятого elite. Добавлены только две закрытые ломаные стойки, по 20
треугольников. Итого LOD0: {m['triangles']} треугольников. Геометрия и UV прежних
деталей после экспорта совпадают с источником с ошибкой {m['original_geometry_uv_max_error']:.2g}.

Прямой референс — **обычный установленный bw_vheavy_fighter**, отдельно от pirate
и от неподтверждённого retail. Прочитаны его части, родительские связи и реальные
ключи: боковые обводы принадлежат верхним `wingX01`, исходное движение — Pris.
Для новой схемы каждый обвод получает собственный Rev под верхним wingX01.
Нижние wingX02 не являются его родителями. Нативные верхние вертикальные участки
и наклонные нижние участки послужили формой; лишние пилоны/декор не переносились.

{link(p.REF/'user_concept.png')}

{link(p.REF/'native_regular.jpg')}

Источники, SHA256 и полностью разобранные конструкции/каналы:
{link(p.REF/'sources.json')} · {link(p.REF/'source_audit.json')}.

Новые стойки используют существующие `pir_bw_panel_256`, `pir_bw_panel_256D` и
`pir_bw_panel_128` из общего BW MAT. Продольная UV идёт непрерывно через излом
по физической длине, узкая кромка выделена полосой panel256. Новых MAT нет.
Внешние библиотеки: {link(p.d.MAT)} и {link(p.d.ENV)}.

## Проверка и границы прототипа

Проверена 61 поза складывания: обе стойки остаются в пересечении со своим верхним
крылом у корня, не пересекают неподвижный корпус и нижние крылья. Наименьшее
измеренное расстояние от вершины стойки до нижнего крыла: {motion['minimum_bar_vertex_to_lower_wing_distance']:.3f}.
Это выборочная проверка поверхности, не непрерывная гарантия расстояния.
Обе новые оболочки замкнуты, winding согласован, объём положителен.
Реальные габариты установленного оружия ещё не проверялись; HP наследованы от elite.
Створки и родные cargo-каналы сохранены.

Сохранённый Blender открыт повторно; проверены матрицы, геометрия и UV.
Рендер: OptiX / RTX 5080, с отсечением обратных граней.
Внутренние экспортные имена .3db/.vms имеют свежую соль и согласованные CRC.
Семантические владельцы и HP стабильны. Карта имён: {link(p.OUT/'manifest.json')}.

{link(p.OUT/'motion_check.json')} · {link(p.OUT/'blend_validation.json')}.

Стадия LOD0: финальные LOD, SUR, wire и разрушения ELITE2 ещё не выпускались.
DATA, Pythonlancer и общий MAT не изменялись; игра не запускалась.
'''
    (p.OUT/'README.md').write_text(md,encoding='utf8')
    photos=[('flight_front','Полёт'),('flight_front_straight','Силуэт спереди'),('flight_rear','Сзади'),('flight_side','Профиль'),
        ('lower_folded','Нижние крылья подняты'),('folded_three_quarter','Сложено'),('bar_attachment','Крепление и UV стойки')]
    cards=''.join('<figure>'+anchor(p.OUT/'review'/(name+'.png'),'<placeholder>')+'<figcaption>'+label+'</figcaption></figure>' for name,label in photos)
    for name,label in photos:
        cards=cards.replace('&lt;placeholder&gt;','<img loading="lazy" src="'+(p.OUT/'review'/(name+'.png')).as_uri()+'" alt="'+label+'">',1)
    urls=[(p.OUT/'review'/('motion_'+str(i).zfill(2)+'.png')).as_uri() for i in range(13)]
    files=''.join('<p>'+anchor(path)+'</p>' for path in [*paths,p.OUT/'README.md',p.OUT/'review/motion.webp'])
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BW ELITE2 · B04/01</title>
<style>body{font:16px system-ui;background:#181f26;color:#e3e9ef;max-width:1450px;margin:32px auto;padding:0 24px}a{color:#a5d6ff;overflow-wrap:anywhere}p{line-height:1.6}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:16px}figure{margin:0;background:#222b33}img{width:100%;display:block}figcaption{padding:12px}.motion{max-width:1000px;margin:25px auto}button{background:#344857;color:#fff;border:1px solid #7893a6;padding:10px 16px;margin-right:14px;font:inherit;cursor:pointer}input{width:65%}small{color:#aec1cf}#phase{min-height:30px}</style>
<h1>BW ELITE2 — боковые стойки</h1><p>__BRIEF__</p><small>Первый прототип · только две новые стойки · 57 сохранённых HP · 10 768 треугольников</small>
<section class="motion"><img id="motion" alt="Фаза складывания"><p><button id="play">Воспроизвести</button><input id="time" type="range" min="0" max="12" step="1" value="0" aria-label="Фаза складывания"></p><p id="phase"></p></section>
<h2>Файлы</h2>__FILES__<h2>Виды</h2><main>__CARDS__</main><h2>Основа</h2><p>__REFERENCE__</p>
<script>const frames=__URLS__,image=document.querySelector('#motion'),slider=document.querySelector('#time'),phase=document.querySelector('#phase'),button=document.querySelector('#play');let timer=null,forward=true;
for(const src of frames){const img=new Image;img.src=src;}
function show(i){slider.value=i;image.src=frames[i];phase.textContent=i===0?'Полёт':i<6?'1. Нижние крылья поднимаются':i===6?'Нижние крылья подняты. Начинают складываться стойки':i<12?'2. Стойки уходят внутрь, верхние крылья втягиваются':'Сложено';}
slider.addEventListener('input',()=>show(+slider.value));button.addEventListener('click',()=>{if(timer){clearTimeout(timer);timer=null;button.textContent='Воспроизвести';return;}button.textContent='Пауза';function tick(){let i=+slider.value+(forward?1:-1);if(i>12){forward=false;i=11;}if(i<0){forward=true;i=1;}show(i);timer=setTimeout(tick,i===0||i===12?1000:250);}timer=setTimeout(tick,250);});show(0);</script></html>'''
    page=page.replace('__BRIEF__',brief).replace('__FILES__',files).replace('__CARDS__',cards).replace('__URLS__',json.dumps(urls))
    page=page.replace('__REFERENCE__',anchor(p.REF/'native_regular.jpg')+' · '+anchor(p.REF/'user_concept.png'))
    (p.OUT/'index.html').write_text(page,encoding='utf8')
    previews={x.name:p.f.digest(x) for x in sorted((p.OUT/'review').iterdir()) if x.suffix in ('.png','.webp')}
    p.d.dump(p.OUT/'previews.json',dict(cmp_sha256=m['animated_export']['sha256'],blend_sha256=blend['sha256'],images=previews,visually_inspected=['flight_front','folded_front','flight_rear','bar_attachment']))
    print('ELITE2 REVIEW READY:',p.OUT/'index.html',flush=True)


if __name__=='__main__':main()
