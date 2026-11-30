"""Matched timing comparison and editable offline animation deliverables."""
import html, json
from pathlib import Path
from PIL import Image
import bw_elite2_b04_06 as p


def link(path):
    return '['+str(path)+']('+path.as_posix()+')'


def main():
    out=p.OUT
    m=p.read(out/'manifest.json'); check=p.read(out/'export_validation.json')
    motion=p.read(out/'motion_check.json'); blend=p.read(out/'blend_validation.json')
    for r in (check,motion,blend):assert r['cmp_sha256']==m['animated_export']['sha256']
    assert not motion['collisions'] and blend['reopened']
    for r in (m['export'],m['animated_export'],blend):assert p.f.digest(Path(r.get('path',r.get('blend'))))==r['sha256']
    frames=[Image.open(out/'review'/f'motion_{i:02}.png').convert('RGB') for i in range(13)]
    seq=frames+frames[-2:0:-1]
    frames[0].save(out/'review/motion.webp',save_all=True,append_images=seq[1:],duration=[800]+[167]*11+[800]+[167]*11,loop=0,quality=92)
    files=[out/p.ANIMATED,out/'bw_pir_elite2_b04.blend',out/p.REVIEW]
    md=f'''# BW ELITE2 B04/06 — балка раньше следует за нижним крылом

27 ноября 2026. Пользователь принял форму B04/05 и попросил раньше поднимать балки.
Геометрия, UV, материалы всех 40 объектов и все 57 HP сохранены.

{link(out/'index.html')} — синхронное сравнение прежней и новой анимации.

{chr(10).join('- '+link(x) for x in files)}

После короткого выхода из полного стыка балка быстро догоняет фазу нижнего крыла.
Переход ускорения занимает 0.28–0.44 с; дальше относительная фаза подъёма совпадает с нижним крылом.
Начало движения остаётся одновременным. В середине хода угол балки теперь 13.48° вместо 7.10°.
Полный ход — 2 с, конечный угол балки 24°, нижнего крыла 90°. Верхние крылья по-прежнему уходят внутрь на 0.85.
Конечные положения и все остальные каналы оставлены прежними; исправлен и обратный launch.

Более ранняя попытка сразу повторять темп крыла цепляла его торец в первые 0.33 с и не используется.
Текущая кривая проверена в 241 положении: пересечений балок с корпусом и нижними крыльями нет,
контакт верхних и нижних корней сохраняется. Минимальная выборочная дистанция вершины балки до крыла
{motion['minimum_bar_vertex_to_lower_wing_distance']:.5f}. Установленное оружие отдельно не моделировалось.

Blender сохранён в полёте (61); 91 — середина, 121 — сложено. Повторное открытие и сверка геометрии/UV/матриц выполнены.
Рендер: {blend['render_device']['backend']} / {', '.join(blend['render_device']['devices'])}.
Исходные review_open, animated, geometry и manifest B04/05 закреплены с SHA256:
{link(p.REF/'sources.json')}. Новые приватные экспортные соли: {link(out/'manifest.json')}.
Проверки: {link(out/'export_validation.json')}, {link(out/'motion_check.json')}, {link(out/'blend_validation.json')}.

Общий MAT сохранён; новых MAT и установки в DATA нет. Это офлайн-прототип, форма B04/05 принята,
обновлённая анимация ожидает визуального ревью. Финальные разрушения/LOD/SUR этого ELITE2 ещё не выпускались.

## Повторение

```powershell
python -B tools/procedural_ships/bw_elite2_b04_06.py
python -B tools/procedural_ships/bw_elite2_b04_06.py --check
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_elite2_b04_06_blender.py
python -B tools/procedural_ships/bw_elite2_b04_06_review.py
```
'''
    (out/'README.md').write_text(md,encoding='utf8')
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BW ELITE2 · B04/06</title>
<style>body{font:16px system-ui;background:#181f26;color:#e3e9ef;max-width:1600px;margin:32px auto;padding:0 24px}a{color:#a5d6ff;overflow-wrap:anywhere}p{line-height:1.6}.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:16px}figure{margin:0;background:#222b33}img{width:100%;display:block}figcaption{padding:12px}button{background:#344857;color:white;border:1px solid #7893a6;padding:10px 16px;margin-right:14px;font:inherit;cursor:pointer}input{width:65%}</style>
<h1>BW ELITE2 — балка быстрее следует за нижним крылом</h1><p>Принятая форма B04/05 сохранена. Балка быстро набирает ход после выхода из стыка, затем следует фазе нижнего крыла. Полное складывание — 2 секунды.</p>
<div class="pair"><figure><img id="before" alt="Прежняя фаза балки"><figcaption>B04/05 — прежний медленный разгон</figcaption></figure><figure><img id="after" alt="Новая фаза балки"><figcaption>B04/06 — более ранний подъём</figcaption></figure></div>
<p><button id="play">Воспроизвести</button><input id="time" type="range" min="0" max="12" step="1" value="3" aria-label="Фаза складывания"></p><p id="phase"></p>
<h2>Файлы</h2>__FILES__<script>const old=__OLD__,fresh=__NEW__,slider=document.querySelector('#time'),phase=document.querySelector('#phase'),button=document.querySelector('#play');let timer=null,forward=true;
function show(i){slider.value=i;document.querySelector('#before').src=old[i];document.querySelector('#after').src=fresh[i];phase.textContent=(i/6).toFixed(2)+' с / 2 с';}
slider.addEventListener('input',()=>show(+slider.value));button.addEventListener('click',()=>{if(timer){clearTimeout(timer);timer=null;button.textContent='Воспроизвести';return;}button.textContent='Пауза';function tick(){let i=+slider.value+(forward?1:-1);if(i>12){forward=false;i=11;}if(i<0){forward=true;i=1;}show(i);timer=setTimeout(tick,i===0||i===12?800:167);}timer=setTimeout(tick,167);});show(3);</script></html>'''
    values={'__FILES__':''.join('<p><a href="'+x.as_uri()+'">'+html.escape(str(x))+'</a></p>' for x in [*files,out/'README.md',out/'review/motion.webp']),
        '__OLD__':json.dumps([(p.prev.OUT/'review'/f'motion_{i:02}.png').as_uri() for i in range(13)]),
        '__NEW__':json.dumps([(out/'review'/f'motion_{i:02}.png').as_uri() for i in range(13)])}
    for k,v in values.items():page=page.replace(k,v)
    (out/'index.html').write_text(page,encoding='utf8')
    p.d.dump(out/'previews.json',dict(cmp_sha256=m['animated_export']['sha256'],validated_blend_sha256=blend['sha256'],
        images={x.name:p.f.digest(x) for x in sorted((out/'review').iterdir()) if x.suffix in ('.png','.webp')}))
    print(out/'index.html')


if __name__=='__main__':main()
