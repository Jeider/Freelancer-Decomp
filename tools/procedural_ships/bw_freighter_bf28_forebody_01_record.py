"""Keep the BF28 forebody review, source decision and model lessons together."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/freighter'
OUT=TOPIC/'prototypes/bf28_forebody_01'
ART=ROOT/'out/ship_design/bw_family/concepts/round_07/bw_freighter_BF28_sheet.png'
VIEWS=TOPIC/'analysis/bf28_volume_04'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def prepend(p,marker,note):
    s=p.read_text('utf8')
    if marker not in s:
        head,rest=s.split('\n',1);p.write_text(head+'\n\n'+note+'\n\n'+rest.lstrip('\n'),encoding='utf8')


def docs():
    check=json.loads((OUT/'preservation_check.json').read_text('utf8'))
    g=json.loads((OUT/'geometry_check.json').read_text('utf8'))
    notes='''# BF28 forebody/01 — форма носа по арту

29 ноября 2026. Офлайн-прототип для проверки формы. Пользователь считает боковину UV/06
приемлемой для продолжения, но откладывает частый тайлинг и отдельно отклоняет дизайн
морды: на BF28 видны иной плоский нос и скосы около кабины. Это не запрос новых ниш.

## Чтение арта и ошибка предыдущего варианта

Сопоставлены SIDE, TOP, FRONT 3/4, REAR 3/4 и REAR выбранного BF28. Нос на переднем
трёхчетвертном виде состоит из тонкого наконечника и более широкого низкого блока,
который оканчивается изломом перед кабиной. В профиле верхняя линия понижается у
перехода в кабину, затем поднимается к её боковым щекам. В плане видны расширение
щек и более узкая центральная площадка за стеклом. Нижнее ребро под кабиной сохраняет
объём; плоский нос не означает удалить всё дно.

Прежний анализ слишком буквально объединял всю переднюю часть в один расширяющийся
профиль. Общий клин убрал характерные ступени и боковые скосы. Сохранение нативного
окна ограничивает само остекление и раму, а не разрешает сохранять неверный корпус
вокруг них. Геометрия BF28, не дополнительная вентиляция, является целью правки.

## Что изменено

- Плоский носовой модуль с тонким наконечником, короткой передней ступенью, верхней
  плоскостью и скошенными продольными кромками. Перед окном — отдельный излом профиля.
- Боковые щеки кабины: широкие наклонные плоскости и ломаное верхнее ребро боковины.
- Более узкая приподнятая центральная площадка за окном; ниже неё остаются боковые плечи.
- Передний край задней обшивки кабины подогнан к фактическому наклонному краю нативной
  рамы. Старый вертикальный профиль оставлял треугольные просветы с боков.

Изменены только два прежних объекта: передний участок общего корпуса и переход за
окном. На их месте — три редактируемых объёма с общей границей носа и кабины. Задняя
часть корпуса от Z=-8,2, все 48 остальных объектов, их материалы, UV и нормали сохранены
точно. В том числе окно, киль, ступенчатая крыша UV/05, боковые ниши UV/06, крылья и
три двигателя. Новых декоративных вырезов здесь нет.

## Проверки

Сравнение UV/06 и нового варианта сделано одинаковыми камерами без текстур: профиль,
план и передний ракурс. Дополнительно осмотрены противоположный борт и низ. Существующая
двусторонняя рама остаётся двусторонней и в clay; новые наружные поверхности показываются
с отсечением обратных граней.

Проверены точное сохранение 48 объектов и 823 задних треугольников общего корпуса;
первичная обшивка замкнута везде, кроме её точного стыка с прежней кормовой частью.
Нос и кабина имеют общий контур, новый задний кожух замкнут с согласованным обходом.
Корень киля проверен сечениями реальных граней в 31 положении: он входит в корпус.
Проверка только отдельных UV-разрезанных вершин ошибочно принимала точки нижнего скоса
за верхний корень; использовать пересечение всей поверхности плоскостью сечения.
Сохранённая сцена повторно открывается, изображения упакованы. Источники CMP/MAT
не изменены. Все UV имеют ненулевую площадь; численный контроль не заменяет визуального.

## Границы этапа

UV новых поверхностей — предварительная продольная раскладка нативного panel128.
Полный UV-проход и частые повторы на старой боковине отложены. Не считать этот вариант
художественно принятым до ответа пользователя. Исторические controls сохранены как
источник, игровой риг после изменения корпуса ещё не подогнан. CMP/SUR/LOD и интеграция
в игру в этом проходе не выполняются. Предыдущие Blender и исходный out сохранены.
'''
    notes+=f'\nТреугольников: {g["triangles"]}.\n\nИсточник UV/06 geometry SHA256: `{g["source_geometry_sha256"]}`.\n'
    notes+=f'\nИсточник UV/06 Blender SHA256: `{g["source_blend_sha256"]}`.\n'
    notes+=f'\nАрт: [{ART}]({ART.as_posix()}), SHA256 `{digest(ART)}`.\n'
    notes+=f'\nBlender: [{OUT/"bw_pir_freighter_bf28.blend"}]({(OUT/"bw_pir_freighter_bf28.blend").as_posix()}).\n'
    notes+=f'\nГалерея: [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).\n'
    (OUT/'README.md').write_text(notes,encoding='utf8')
    cards=''.join(f'<figure><a href="{name}.png"><img src="{name}.png" alt="{title}"></a><figcaption>{title}</figcaption></figure>' for name,title in [
        ('clay_quarter','Новый нос: наконечник, плоский блок, щеки кабины'),('clay_side','Профиль и излом перед кабиной'),
        ('clay_top','План: боковые скосы и центральная площадка'),('clay_other_side','Противоположный борт'),
        ('clay_bottom','Низ и сохранённый киль'),('texture_quarter','Предварительная UV новых поверхностей')])
    comparisons=''
    for key,title in [('quarter','Объём'),('side','Профиль'),('top','План')]:
        comparisons+=f'''<h3>{title}</h3><div class="compare"><img src="before_{key}.png" alt="UV/06">
<img class="after" src="clay_{key}.png" alt="Новая форма"><span class="label left">UV/06</span><span class="label right">Новая форма</span></div>
<label>Сравнить <input type="range" min="0" max="100" value="50" oninput="this.parentElement.previousElementSibling.querySelector('.after').style.clipPath='inset(0 0 0 '+this.value+'%)'"></label>'''
    (OUT/'index.html').write_text('''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BF28 — форма носа</title>
<style>body{font:16px/1.55 system-ui;background:#171b20;color:#e5e9ed;max-width:1280px;margin:30px auto;padding:0 20px}a{color:#9fd8ff}
img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0;background:#303840}figcaption{padding:12px}
.compare{position:relative;background:#303840}.after{position:absolute;inset:0;clip-path:inset(0 0 0 50%);background:#303840}
.label{position:absolute;top:10px;padding:4px 10px;background:#111c}.left{left:10px}.right{right:10px}input{width:75%;margin:15px}
.path{overflow-wrap:anywhere}@media(max-width:700px){.grid{grid-template-columns:1fr}}</style>
<h1>BF28 — форма носа по арту</h1><p>Отдельный низкий носовой блок, излом перед кабиной и боковые скосы.
Главное в этом проходе — геометрия. UV новых поверхностей предварительная.</p>
'''+f'<p class="path"><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p>'+'''
<h2>Выбранный арт</h2><div class="grid">'''+''.join(f'<figure><img src="../../analysis/bf28_volume_04/{n}_source.png" alt="{n}"><figcaption>BF28 — {n}</figcaption></figure>' for n in ('front','side'))+'''
</div><h2>До и после — одна камера, без текстур</h2>'''+comparisons+'''<h2>Новая форма</h2><div class="grid">'''+cards+'''
</div><h2>В составе корабля</h2><figure><img src="front_quarter.png" alt="Корабль целиком"></figure>
<p><a href="README.md">Описание формы, источников и проверок</a>. Офлайн-прототип для ревью.</p></html>''',encoding='utf8')
    marker='**29 ноября: BF28 forebody/01'
    intro=f'''{marker} — нос и кабина по арту.**
Боковина UV/06 оставлена для продолжения; её частые тайлы отложены. Морда переработана:
низкий отдельный нос, скосы щек, узкая площадка за нативным окном. Остальная модель точная.
Офлайн-ревью формы; UV новых участков предварительная.
[{OUT/'index.html'}]({(OUT/'index.html').as_posix()}).'''
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    p=ROOT/'docs/ru/ship_design/model_work_experience.md';s=p.read_text('utf8')
    if '### BF28 forebody/01:' not in s:
        s+='''

### BF28 forebody/01: форма морды, а не новые вырезы

29 ноября. UV/06 получил условное одобрение боковины; тайлинг отложен. Морда отклонена
именно за несоответствие BF28. Не заменять ответ на такую критику новыми нишами или
панелями. На SIDE/FRONT/TOP читаются отдельный тонкий наконечник, плоский носовой блок,
понижение перед окном, широкие скосы щек и узкая площадка позади окна. Прежний общий
монотонно расширяющийся loft терял эти объёмы. Сохранять нативное остекление и раму,
но заново строить окружающую обшивку. Сравнивать одинаковыми камерами без текстур.

У нативной рамы задняя граница наклонена по Z: верх на -11,9469, низ около -12,434.
Вертикальный профиль крышки на -12,03 оставлял треугольные просветы. Подгонять кожух
к действительным вершинам, не к условной станции. При clay-рендере сохранять нативную
двусторонность рамы, одновременно проверяя новую обшивку с отсечением обратных граней.
Контакт киля проверять сечениями всей поверхности, а не верхними значениями отдельных
UV-разрезанных вершин. Нынешний проход сохраняет точно 48 объектов и 823 задних
треугольника общего корпуса; это локальная коррекция формы. UV новых деталей пока
предварительная, текущий вариант ожидает художественного ревью.
'''+f'\nЖурнал: [{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).\n'
        p.write_text(s,encoding='utf8')
    scope='Local BF28 forebody volumes: flat stepped prow, broken cabin chines, narrow raised neck. Preserve native window and UV06 elsewhere. New UV provisional.'
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_forebody_01_art_form_review',scope=scope,
            cockpit_policy='Native glazing and frame exact; surrounding hull redesigned to BF28 art.',
            previous_review=dict(prototype='bf28_uv_06',result='Flank provisionally retained. Frequent UV tiling deferred. Forebody rejected for art mismatch; form correction requested.'))
        if not any(h['stage']=='bf28_forebody_01' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_forebody_01',date='2026-11-29',request=scope))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 forebody/01, 29 November:' not in s:
        pos=s.index('\nBefore ship redesigns,')
        s=s[:pos]+'''
BF28 forebody/01, 29 November: the user provisionally retains the UV06 flank and
defers frequent tiling. The nose/cabin DESIGN is rejected for missing BF28 forms,
not missing recesses. Rebuild a flatter separate prow, its stepped tip and rear
profile break, broad cabin chines and narrow raised aft deck. Preserve the actual
native glazing/frame; their surrounding hull is explicitly editable. Keep the
48 other objects and aft hull at Z=-8.2 exact, including the restored stepped roof,
UV06 flank, wings and engines. Match the cabin cover to the native tilted rear
frame edge; a vertical station leaves triangular side holes. Compare SIDE/TOP/3/4
in clay, retaining native frame sidedness. Current source is
freighter/prototypes/bf28_forebody_01; shape review pending, new UV provisional.
Do not treat the provisional flank acceptance as acceptance of the whole UV pass.
''' +s[pos:]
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
    model.update(editable_scene=new,status='active_uninstalled_bf28_forebody_01_art_shape_review',
        hardpoint_source=dict(path=c.relative_to(ROOT).as_posix(),sha256=digest(c),bytes=c.stat().st_size),
        notes='UV06 forebody replaced locally to BF28 art: flat separate prow and cabin chines. Native window and 48 objects exact. New UV provisional. Historical controls, no game rig. Offline shape review.')
    save(p,d);print(json.dumps(new))


if __name__=='__main__':
    if '--register' in sys.argv:register()
    else:docs()
