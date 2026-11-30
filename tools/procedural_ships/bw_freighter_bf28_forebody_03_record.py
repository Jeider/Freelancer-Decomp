"""Record the art-first forebody and limited native canopy fit, with review views."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/freighter'
OUT=TOPIC/'prototypes/bf28_forebody_03'
PREVIOUS=OUT.parent/'bf28_forebody_02'
ART=ROOT/'out/ship_design/bw_family/concepts/round_07/bw_freighter_BF28_sheet.png'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def prepend(p,marker,note):
    s=p.read_text('utf8')
    if marker not in s:
        head,rest=s.split('\n',1)
        p.write_text(head+'\n\n'+note+'\n\n'+rest.lstrip('\n'),encoding='utf8')


def docs():
    check=json.loads((OUT/'preservation_check.json').read_text('utf8'))
    geom=json.loads((OUT/'geometry_check.json').read_text('utf8'))
    widths=json.loads((OUT/'width_comparison.json').read_text('utf8'))
    assert check['geometry_sha256']==digest(OUT/'geometry.json')
    notes='''# BF28 forebody/03 — сначала форма арта, затем стекло и рама

29 ноября 2026. Офлайн-ревью геометрии. Художественного одобрения этого варианта нет.

## Уточнение пользователя и отклонённый подход

Forebody/02 отклонён. От кокпита «Дромадера» нужны только стекло и рёбра рамы;
вся окружающая оболочка свободна. Пользователь требует сначала построить геометрию
из арта и затем вписать окно. Дополнительное уточнение: дать больше пространства
сбоку, не сохранять прежний слишком узкий нос.

Прежние узкая канавка и длинный треугольный переход за окном не используются.
Передняя и верхняя проекции BF28 задают широкие боковые площадки, наружный борт
со скосом и отдельную низкую морду. SIDE подтверждает короткую пониженную палубу
за стеклом. Обе перспективы проверяют связь площадок с подъёмом большого корпуса.
Пять исходных видов просмотрены; не используется отдельная деформация под каждый вид.

## Построенная форма

Новая основная обшивка создана независимо от нативного окна: широкий низкий нос,
продольные скосы, широкое дно боковых желобов и наружный борт. За кабиной находится
новая низкая плоская палуба со скошенными боками; её задний конец входит в подъём
грузового корпуса. В первой внутренней попытке эта площадка была слишком высокой:
опущена с Y=2,18 до 1,78, добавлен второй наклонный участок бокового профиля.

Затем вписаны только 54 треугольника нативной рамы и 18 стекла. Их топология,
назначения материалов и UV сохранены. Положение и общий масштаб подогнаны к заранее
заданному габариту новой кабины: X ×1,098717, Y ×1,009182, Z ×1,001733; перенос
(0,006141; -0,329354; -0,432431). Это небольшая подгонка самого остекления к новому
корпусу, а не сохранение старой окружающей оболочки. Нормали преобразованы обратным
масштабом и нормализованы. В галерее отдельно показаны форма до подгонки и результат.

46 остальных объектов UV/06 и 823 кормовых треугольника общего корпуса сохранены
точно. Крыша, боковые грузовые ниши, крылья и двигатели этого этапа не менялись.
'''
    notes+='\n## Измеренная ширина\n\n| Сечение Z | Forebody/02 | Forebody/03 |\n|---|---:|---:|\n'
    for r in widths:notes+=f'| {r["z"]:.2f} | {r["old_width"]:.3f} | {r["new_width"]:.3f} |\n'
    notes+='''
Это ширина сечения реальных треугольников, а не оценка ограничивающего бокса.
Рядом с задней частью окна корпус расширен примерно на 48%; передний нос — сильнее.
Кормовой стык сохранён прежним, поэтому расширение локальное.

## Проверки и границы этапа

Согласованный обход основной обшивки; открытые рёбра только на прежнем кормовом
стыке Z=-8,2. Новая задняя палуба замкнута. Четыре нижних угла рамы входят в дно
на 0,004–0,010 единицы; рядом с задними углами рамы остаётся почти единица ровного
бокового пола с каждой стороны до наружного скоса.

Проверены крупные clay-виды, оба борта, план и низ с отсечением обратных граней.
У чернового сплошного макета остекления были обратные грани: исправлено до выдачи,
замкнутость и положительный ориентированный объём проверены. Торец новой палубы
содержит коллинеарные точки: триангуляция от крайней вершины теряла такие рёбра;
выполнена триангуляция от внутренней точки выпуклого торца. Не применять это к
произвольному вогнутому контуру.

UV новых поверхностей предварительная. Изменённые грани имеют ненулевые карты;
площадей с отношением растяжения выше 4:1 нет. Это не оценка красоты текстурирования.
Blender открывается в solid-режиме на морде, чтобы оценивать форму. Изображения
упакованы; сохранённая сцена повторно открыта. Габаритный макет до нативного окна
сохранён отдельным скрытым объектом и в art_form.json. Итоговые хеши — validation.json.

Controls исторические и сохранены без изменений. Перед игровым экспортом необходимо
согласовать положение кокпита/HP и риг; текущая работа не собирает CMP, LOD, SUR,
разрушаемость и не устанавливает корабль. Текстурирование продолжать после ревью
формы. Прежние прототипы и их журналы остаются в исходном out.

## Воспроизведение

```powershell
python tools/procedural_ships/bw_freighter_bf28_forebody_03.py
python tools/procedural_ships/bw_freighter_bf28_forebody_03_check.py
python tools/procedural_ships/bw_freighter_bf28_forebody_03_record.py
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_freighter_bf28_forebody_03_blender.py
```

Генератор проверяет зарегистрированный Blender перед изменением источника; ручные
правки нельзя перекрывать обновлением хеша без разбора. Новый источник продолжения —
Blender этого каталога; не переносить обратно длинную оболочку кокпита из /01 или /02.
'''
    notes+=f'\nПолная модель: {geom["triangles"]} треугольника. Геометрия SHA256 `{digest(OUT/"geometry.json")}`.\n\n## Источники\n\n'
    for r in geom['sources']:
        p=Path(r['path'])/'bw_pir_freighter_bf28.blend'
        notes+=f'- [{p}]({p.as_posix()}), SHA256 `{r["blend_sha256"]}`.\n'
    notes+=f'- BF28: [{ART}]({ART.as_posix()}), SHA256 `{digest(ART)}`.\n'
    (OUT/'README.md').write_text(notes,encoding='utf8')

    def card(f,caption):return f'<figure><img src="{f}.png" alt="{caption}"><figcaption>{caption}</figcaption></figure>'
    views=''.join(card(f,c) for f,c in [('clay_gutter','Широкие боковые площадки'),('clay_top','Вид сверху'),('clay_side','Профиль'),('clay_other_side','Второй борт'),('clay_bottom','Низ'),('front_quarter','Общий вид; UV новых поверхностей предварительная')])
    compare=''
    for key,title in [('quarter','Общий ракурс'),('top','Ширина в плане')]:
        compare+=f'<h3>{title}</h3><div class="compare"><img src="before_{key}.png"><img class="after" src="clay_{key}.png"><b class="left">/02 — отклонён</b><b class="right">/03</b></div><label>Сравнение <input type="range" value="50" oninput="this.parentElement.previousElementSibling.querySelector(\'.after\').style.clipPath=\'inset(0 0 0 \'+this.value+\'%)\'"></label>'
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BF28 — широкий нос и форма до кокпита</title>
<style>body{font:16px/1.5 system-ui;background:#1c242c;color:#e8edf2;max-width:1280px;margin:30px auto;padding:0 22px}a{color:#9cd8ff}img{width:100%;display:block}figure{margin:0;background:#303d48}figcaption{padding:12px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.compare{position:relative;background:#303d48}.after{position:absolute;inset:0;clip-path:inset(0 0 0 50%)}.left,.right{position:absolute;top:10px;background:#111c;padding:5px 9px}.left{left:10px}.right{right:10px}input{width:75%;margin:16px}.path{overflow-wrap:anywhere}@media(max-width:760px){.grid{grid-template-columns:1fr}}</style>
<h1>BF28 — сначала форма арта</h1><p>Более широкий плоский нос, боковые площадки и низкая палуба за кабиной. От «Дромадера» использованы только стекло и рёбра рамы, вписанные после построения корпуса.</p>
'''+f'<p class="path"><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p>'+'''
<h2>Арт</h2><div class="grid"><img src="../../analysis/bf28_volume_04/front_source.png" alt="BF28 передний ракурс"><img src="../../analysis/bf28_volume_04/top_source.png" alt="BF28 вид сверху"></div>
<h2>Форма и подгонка остекления</h2><div class="grid">'''+card('art_form_quarter','Новый объём до нативного стекла и рамы')+card('clay_quarter','На него вписаны стекло и рёбра')+'''</div><h2>Сравнение с /02</h2>'''+compare+'''<h2>Проверка формы</h2><div class="grid">'''+views+'''</div><p><a href="README.md">Журнал и проверки</a>. Офлайн-прототип, форма ожидает ревью.</p></html>'''
    (OUT/'index.html').write_text(html,encoding='utf8')
    marker='**29 ноября: BF28 forebody/03'
    intro=f'''{marker} — широкая форма арта перед подгонкой окна.**
/02 отклонён. Только стекло и рёбра «Дромадера» используются как исходная деталь;
носовая обшивка, широкие боковые площадки и низкая палуба построены заново.
Остальная UV/06 сохранена. Форма ожидает ревью; новая UV предварительная.
[{OUT/'index.html'}]({(OUT/'index.html').as_posix()}).'''
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    marker='**Forebody/02 отклонён пользователем 29 ноября.**'
    prepend(PREVIOUS/'README.md',marker,marker+' Нос слишком узкий, форма вокруг окна не соответствует арту. Следующий этап строит объём сначала и вписывает только остекление/рёбра. '+f'[{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).')
    p=ROOT/'docs/ru/ship_design/model_work_experience.md';s=p.read_text('utf8')
    if '### BF28 forebody/03:' not in s:
        s+='''

### BF28 forebody/03: свобода окружающего корпуса, ширина и порядок работы

29 ноября. /02 снова отклонён. От Дромадера нужна только зона стекла и рёбер;
не надо переносить его окружающую оболочку или сохранять пропорции прежнего носа.
Пользователь прямо разрешил больше места сбоку и более широкий нос. Сначала задать
форму арта, показать её в clay без нативных окон, затем вписать только стекло/раму.

Широкая боковая площадка между кабиной и наружным скосом не равна узкой канавке.
Смотреть FRONT 3/4 совместно с TOP, профиль использовать для высоты задней палубы.
Длинный треугольный переход за окном был удалён. Первая новая палуба вышла слишком
высокой; понижена с 2,18 до 1,78 и получила два боковых наклона. Не добавлять
случайные вырезы для компенсации неправильной основной формы.

В этом варианте корпус у заднего края окна расширен с 4,31 до 6,36. Нативные 54
треугольника рамы и 18 стекла вписаны одним общим масштабом по осям и переносом;
материалы/UV/топология не менялись. Это явно отличать от точного сохранения координат.
46 остальных объектов и 823 кормовых треугольника остались точными. Исторические
controls пока не подогнаны к перемещённой кабине, их нельзя выдавать за финальный риг.

У отдельного сплошного макета окна проверять winding как у итоговой геометрии:
backface culling выявил обратные грани. На выпуклых торцах с коллинеарными точками
нужна триангуляция, сохраняющая все граничные рёбра; веер от угла может пропустить
коллинеарный сегмент. Эти проблемы устранены до выдачи. Открытие Blender — solid
и крупно на морде; временные текстуры не должны подменять ревью формы.
'''+f'\nЖурнал: [{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).\n'
        p.write_text(s,encoding='utf8')
    scope='Build broad BF28 nose/side terraces first, then fit only Dromedary glazing and ribs. Replace all old surrounding cockpit geometry; UV provisional.'
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),scope=scope,
            model_status='offline_bf28_forebody_03_art_first_review',
            cockpit_policy='Only native panes and frame are reused; fit them to an independently authored broad art hull.',
            previous_review=dict(prototype='bf28_forebody_02',result='Rejected: too narrow; old cockpit-driven surrounding volume still wrong. Art volume first, native glazing/frame second.'))
        for h in d['local_review_history']:
            if h['stage']=='bf28_forebody_02':h['result']=d['previous_review']['result']
        if not any(h['stage']=='bf28_forebody_03' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_forebody_03',date='2026-11-29',request=scope))
        if not any(h['path']==PREVIOUS.as_posix() for h in d['rejected_prototypes']):
            d['rejected_prototypes'].append(dict(path=PREVIOUS.as_posix(),date='2026-11-29',reason=d['previous_review']['result']))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 forebody/03 supersedes /02:' not in s:
        pos=s.index('\nBefore ship redesigns,')
        s=s[:pos]+'''
BF28 forebody/03 supersedes /02: /02 is rejected. The user reiterates that ONLY
Dromedary glazing and its ribs are the source detail; all surrounding cockpit
geometry is free. Build the BF28 art hull FIRST, then fit that small native detail.
The user explicitly requests more space beside the cabin and a wider nose.
Current trial replaces the narrow ditch/long neck with a broad flat nose, wide
side terraces, outer chines and a lower short aft deck. Only panes/frame are
fitted by a modest common affine transform; native topology/UV/materials remain.
Coordinates therefore differ; historical HP controls are not a finalized rig.
Keep the remaining UV06 assembly; default Blender to solid shape review. Current
offline source: freighter/prototypes/bf28_forebody_03, artistic review pending.
''' +s[pos:]
        p.write_text(s,encoding='utf8')


def register():
    v=json.loads((OUT/'validation.json').read_text('utf8'));blend=OUT/'bw_pir_freighter_bf28.blend'
    assert v['reopened'] and v['blend_sha256']==digest(blend) and v['geometry_sha256']==digest(OUT/'geometry.json')
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter');old=m['editable_scene']
    assert digest(ROOT/old['path'])==old['sha256'],'Registered source edited; inspect before replacing'
    new=dict(path=blend.relative_to(ROOT).as_posix(),sha256=digest(blend),bytes=blend.stat().st_size)
    if new['path']!=old['path']:m['previous_editable_scene']=old
    control=OUT/'authoring_controls.json'
    m.update(editable_scene=new,status='active_uninstalled_bf28_forebody_03_art_first_review',
        hardpoint_source=dict(path=control.relative_to(ROOT).as_posix(),sha256=digest(control),bytes=control.stat().st_size),
        notes='Broad art forebody built before fitting only native panes and ribs. 46 other UV06 objects exact. Provisional UV; historical controls need refit; no game rig or export.')
    save(p,d);print(json.dumps(new))


if __name__=='__main__':
    if '--register' in sys.argv:register()
    else:docs()
