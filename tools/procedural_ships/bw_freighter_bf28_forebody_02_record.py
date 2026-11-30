"""Document the rejected interpretation and the corrected cabin-side trough."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/freighter'
OUT=TOPIC/'prototypes/bf28_forebody_02'
PREVIOUS=OUT.parent/'bf28_forebody_01'
ART=ROOT/'out/ship_design/bw_family/concepts/round_07/bw_freighter_BF28_sheet.png'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def prepend(p,marker,note):
    s=p.read_text('utf8')
    if marker not in s:
        head,rest=s.split('\n',1)
        p.write_text(head+'\n\n'+note+'\n\n'+rest.lstrip('\n'),encoding='utf8')


def docs():
    g=json.loads((OUT/'geometry_check.json').read_text('utf8'))
    c=json.loads((OUT/'preservation_check.json').read_text('utf8'))
    assert digest(OUT/'geometry.json')==c['geometry_sha256']
    notes='''# BF28 forebody/02 — желоб сбоку от кабины

29 ноября 2026. Офлайн-прототип формы, художественное ревью ещё не получено.

## Что исправляет этот этап

Пользователь отклонил forebody/01: «это интересный желоб сбоку от кабины»,
а предыдущая работа ошибочно усложнила геометрию ПЕРЕД окном. Ступень на кончике
носа и поперечный излом перед кабиной из /01 убраны. Этот прежний анализ не считается
правильным прочтением BF28 и не должен служить заданием следующему агенту.

В BF28 надо читать три связанные поверхности рядом с кабиной: приподнятое основание
кабины, пониженную продольную полосу и наружный борт со скосом. Полоса продолжается
назад к переднему подъёму грузового корпуса. Это вогнутое сечение; один выпуклый
профиль щёк /01 не мог воспроизвести его. Проверены общий BF28 и его FRONT 3/4,
SIDE, TOP, REAR и REAR 3/4; основное свидетельство для желоба — FRONT 3/4 и TOP.

## Геометрия

- Два продольных желоба рядом с нативной кабиной: внутренняя стенка, дно, наклонная
  наружная стенка и узкая верхняя кромка. Они входят в саму обшивку корпуса.
- Желоб начинается у переднего основания окна, расширяется за ним и поднимается
  к прежней кормовой границе морды. Рабочая глубина 0,30–0,50 единицы.
- Перед окном оставлен спокойный низкий нос со скосами; отклонённые ступени /01 удалены.
- Сохранён полезный ремонт задней оболочки окна из /01: её передняя граница совпадает
  с реальным наклонным краем нативной рамы и не оставляет треугольных дыр.

Вне локальной передней обшивки точно сохранены 48 объектов UV/06 и 823 треугольника
общего корпуса от Z=-8,2: крыша, боковины, крылья, киль и двигатели. Нативное окно,
рама, их UV и нормали не менялись. Ни чужой повреждённый меш, ни новый материал не
использованы. Полная модель — 9091 треугольник.

## Проверки и ограничения

Проверены профиль, план, оба борта, низ и крупный вид желоба без текстур, а затем
общий текстурированный вид. В галерее есть сравнение /01 и /02 одинаковыми камерами.
Обшивка имеет согласованный обход и открытую границу только на старом стыке Z=-8,2.
Задний кожух кабины замкнут. Все четыре нижние точки нативной рамы входят в основание;
корень киля входит в корпус по 31 сечению. Сохраняются проверенные контакты крыльев,
опор и двигателей; посторонних пересечений в воздухозаборниках нет.

UV новых граней предварительная: непрерывные продольные карты внутри желобов и
отдельные непрерывные полосы внешних бортов. Переход через вогнутый профиль не должен
тащить накопленную ширину дна на нижнюю боковину: это давало сдвиг карты в начале
желоба. У каждой внешней боковины теперь собственная опорная кромка. Площадь UV
ненулевая; площадей с отношением растяжения более 4:1 нет. Численная проверка не
означает художественного одобрения UV. Полная раскладка носа и ранее отложенный
частый тайлинг грузовой боковины остаются отдельной работой после ревью формы.

Blender повторно открыт после сохранения; референсы и текстуры упакованы. Исторические
authoring_controls сохранены без изменений: это ещё не подогнанный игровой риг.
CMP, SUR, игровые анимации, LOD и разрушаемость на этом этапе не собирались.

## Воспроизведение

```powershell
python tools/procedural_ships/bw_freighter_bf28_forebody_02.py
python tools/procedural_ships/bw_freighter_bf28_forebody_02_check.py
python tools/procedural_ships/bw_freighter_bf28_forebody_02_record.py
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_freighter_bf28_forebody_02_blender.py
```

Генератор проверяет хеши UV/06 и /01 до чтения. Для продолжения ручной работы открыть
текущий Blender; не перегенерировать его поверх ручных правок. /01 хранится как
отклонённая история, UV/06 — как сохранённая база остального корабля.
'''
    notes+='\n## Исходники\n\n'
    for row in g['sources']:
        p=Path(row['path'])/'bw_pir_freighter_bf28.blend'
        notes+=f'- [{p}]({p.as_posix()}), SHA256 `{row["blend_sha256"]}`.\n'
    notes+=f'- Арт: [{ART}]({ART.as_posix()}), SHA256 `{digest(ART)}`.\n'
    notes+=f'\nТекущая геометрия: SHA256 `{digest(OUT/"geometry.json")}`. Хеш итогового Blender находится в validation.json рядом с ним.\n'
    (OUT/'README.md').write_text(notes,encoding='utf8')

    comparisons=''
    for key,title in [('quarter','Общий ракурс'),('top','План'),('side','Профиль')]:
        comparisons+=f'''<h3>{title}</h3><div class="compare"><img src="before_{key}.png" alt="Отклонённая форма /01">
<img class="after" src="clay_{key}.png" alt="Желоб /02"><b class="left">/01 — отклонён</b><b class="right">/02</b></div>
<label>Сравнение <input type="range" min="0" max="100" value="50" oninput="this.parentElement.previousElementSibling.querySelector('.after').style.clipPath='inset(0 0 0 '+this.value+'%)'"></label>'''
    art='../../analysis/bf28_volume_04/front_source.png'
    cards=''.join(f'<figure><img src="{name}.png" alt="{label}"><figcaption>{label}</figcaption></figure>' for name,label in
        [('clay_other_side','Противоположный борт'),('clay_bottom','Низ и корень киля'),('texture_quarter','Предварительная UV новых поверхностей'),('front_quarter','В составе корабля')])
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BF28 — желоб рядом с кабиной</title>
<style>body{font:16px/1.5 system-ui;background:#1c242c;color:#e8edf2;max-width:1280px;margin:30px auto;padding:0 22px}a{color:#9cd8ff}img,svg{width:100%;display:block}figure{margin:0;background:#303d48}figcaption{padding:12px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.compare{position:relative;background:#303d48}.after{position:absolute;inset:0;clip-path:inset(0 0 0 50%)}.left,.right{position:absolute;top:10px;background:#111c;padding:5px 9px}.left{left:10px}.right{right:10px}input{width:75%;margin:16px}.path{overflow-wrap:anywhere}@media(max-width:760px){.grid{grid-template-columns:1fr}}</style>
<h1>BF28 — желоб рядом с кабиной</h1><p>Продольная впадина между основанием кабины и наружным бортом. Дно и обе стенки сформированы в обшивке. Ошибочные ступени перед окном из /01 убраны.</p>
'''+f'<p class="path"><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p>'+f'''
<h2>Область арта и новая форма</h2><div class="grid"><figure><svg viewBox="160 170 245 120" role="img" aria-label="Увеличенный участок BF28 рядом с кабиной"><image href="{art}" width="788" height="385"/></svg><figcaption>BF28: область рядом с кабиной, исходный арт увеличен без перерисовки.</figcaption></figure>
<figure><img src="clay_gutter.png" alt="Дно и стенки бокового желоба"><figcaption>Новый желоб, вид сверху под углом без текстур.</figcaption></figure></div>
<details><summary>Исходные виды целиком</summary><div class="grid"><img src="{art}" alt="BF28 передний вид"><img src="../../analysis/bf28_volume_04/top_source.png" alt="BF28 план"></div></details>
<h2>Изменение формы</h2>'''+comparisons+'''<h2>Другие ракурсы</h2><div class="grid">'''+cards+'''</div>
<p>Офлайн-прототип формы. UV новых граней предварительная; полный проход текстурирования ещё впереди.</p><p><a href="README.md">Журнал, источники и проверки</a></p></html>'''
    (OUT/'index.html').write_text(html,encoding='utf8')

    marker='**29 ноября: BF28 forebody/02'
    intro=f'''{marker} — желоб рядом с кабиной.**
Forebody/01 отклонён: работа ошибочно ушла в ступени перед окном. В /02 построено
вогнутое продольное сечение по обоим бокам кабины; прежние ступени удалены.
Нативное окно и остальная UV/06 сохранены. Форма ожидает ревью, новая UV предварительная.
[{OUT/'index.html'}]({(OUT/'index.html').as_posix()}).'''
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    rejection='**Forebody/01 отклонён пользователем 29 ноября.**'
    prepend(PREVIOUS/'README.md',rejection,rejection+' Нужен желоб сбоку от кабины; усложнение носа перед окном было неверным прочтением арта. См. ../bf28_forebody_02/README.md. История ниже сохранена, но её трактовка формы не является текущим заданием.')
    p=ROOT/'docs/ru/ship_design/model_work_experience.md'
    s=p.read_text('utf8')
    if '### BF28 forebody/02:' not in s:
        s+='''

### BF28 forebody/02: вогнутый желоб сбоку кабины, а не ступени перед ней

29 ноября. Forebody/01 отклонён: агент изменил не ту область. Указание о связи с артом
надо проверять по конкретной поверхности: пользователь имел в виду желоб рядом с
кабиной. Поперечный излом и ступенька носа не решают эту задачу. Сохранять полезную
починку оболочки окна, но убрать неверные добавления перед ним.

Использовано вогнутое поперечное сечение с приподнятым основанием кабины, дном,
наружной наклонной стенкой и узким бортом. Оно проходит вдоль окна и поднимается
в старую границу корпуса сзади. Выпуклый общий loft не может дать такой желоб.
Не класть полосу поверх прежней выпуклой обшивки: старая поверхность закроет дно.

У concave-профиля нельзя ориентировать грани нормалью от центра сечения: она
разворачивает внутреннюю стенку. Задать согласованный порядок вершин. У неплоской
закрывающей рампы две треугольные грани должны иметь собственные нормали; средняя
нормаль четырёхугольника развернула 6 рёбер в первой попытке. Исправлено до ревью.
Проверять winding и реальные открытые края, затем смотреть дно желоба сверху под
углом с backface culling. Один профиль скрывает глубину за наружной стенкой.

Не начинать одну и ту же UV-полосу на каждой грани. Провести непрерывную координату
по внутреннему сечению желоба. Внешнюю боковину начать от её собственной наружной
кромки: иначе быстро растущая глубина желоба смещает всю боковую карту по диагонали.
UV пока предварительная; хорошие численные отношения не означают красивую фактуру.
Данные сравнения: 48 объектов и 823 кормовых треугольника сохранены точно; всего 9091.
Нативное остекление/рама и исторические controls сохранены; игрового экспорта нет.
'''+f'\nЖурнал: [{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).\n'
        p.write_text(s,encoding='utf8')
    scope='Integrated longitudinal cabin-side troughs from BF28; remove rejected fore-nose steps. Native window and UV06 elsewhere exact; local UV provisional.'
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_forebody_02_cabin_trough_review',scope=scope,
            previous_review=dict(prototype='bf28_forebody_01',result='Rejected: user requested a trough beside the cockpit, not stepped geometry ahead of it.'))
        history=d.setdefault('local_review_history',[])
        for h in history:
            if h['stage']=='bf28_forebody_01':h['result']='Rejected for incorrect region and form interpretation.'
        if not any(h['stage']=='bf28_forebody_02' for h in history):
            history.append(dict(stage='bf28_forebody_02',date='2026-11-29',request=scope))
        rejected=d.setdefault('rejected_prototypes',[])
        if not any(h['path']==PREVIOUS.as_posix() for h in rejected):
            rejected.append(dict(path=PREVIOUS.as_posix(),reason=d['previous_review']['result'],date='2026-11-29'))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 forebody/02 supersedes /01:' not in s:
        pos=s.index('\nBefore ship redesigns,')
        s=s[:pos]+'''
BF28 forebody/02 supersedes /01: the user rejected the invented steps ahead of
the cockpit. The reference feature is a longitudinal trough BESIDE the cabin,
continuing to the cargo-body front slope. Use an integrated concave hull section:
inner wall, floor, outer sloped wall and narrow rim. Remove the /01 nose-tip step
and transverse dip; preserve the repaired cover along the native rear frame.
Keep UV06 elsewhere and the native glazing/frame exact. The current offline
shape review is freighter/prototypes/bf28_forebody_02; new UV is provisional.
The preceding /01 interpretation is rejected history, not a modeling instruction.
For concave lofts use consistent loop winding and per-triangle normals, never
centroid-radial orientation. Inspect trough floors from above, both flanks and
the underside; profile alone hides depth behind the rim.
'''+s[pos:]
        p.write_text(s,encoding='utf8')


def register():
    r=json.loads((OUT/'validation.json').read_text('utf8'));blend=OUT/'bw_pir_freighter_bf28.blend'
    assert r['reopened'] and not r['intake_intersections'] and r['supports_touch_both_wings_and_pods']
    assert digest(blend)==r['blend_sha256'] and digest(OUT/'geometry.json')==r['geometry_sha256']
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    model=next(m for m in d['models'] if m['model']=='bw_pir_freighter');old=model['editable_scene']
    assert digest(ROOT/old['path'])==old['sha256'],'Registered source changed; inspect manual edits.'
    new=dict(path=blend.relative_to(ROOT).as_posix(),sha256=digest(blend),bytes=blend.stat().st_size)
    if old['path']!=new['path']:model['previous_editable_scene']=old
    c=OUT/'authoring_controls.json'
    model.update(editable_scene=new,status='active_uninstalled_bf28_forebody_02_cabin_trough_review',
        hardpoint_source=dict(path=c.relative_to(ROOT).as_posix(),sha256=digest(c),bytes=c.stat().st_size),
        notes='Integrated troughs beside the native cockpit. Forebody01 steps rejected. UV06 elsewhere exact; local UV provisional. Historical controls, no game rig. Offline shape review.')
    save(p,d);print(json.dumps(new))


if __name__=='__main__':
    if '--register' in sys.argv:register()
    else:docs()
