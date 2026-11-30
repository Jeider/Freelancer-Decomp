"""Document BF28 UV/06 and register its validated editable source."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/freighter'
OUT=TOPIC/'prototypes/bf28_uv_06'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def docs():
    checks=json.loads((OUT/'geometry_check.json').read_text('utf8'))
    size=json.loads((OUT/'size_comparison.json').read_text('utf8'))
    notes='''# BF28 UV/06 — крупные ниши и развёртка

29 ноября 2026. Офлайн-прототип для визуального ревью. Исходник — принятая
для дальнейшей работы форма UV/05. Нативная рама и остекление сохранены точно.
Крыша сохраняет внутренний скос, горизонтальную площадку и внешний скос;
отклонённое сглаживание UV/04 не возвращалось.

## Размеры

Сравнён реальный `bw_freighter.cmp`, а не масштаб картинок. Его раскрытая поза
взята из `Sc_extend wing` при t=0. До правки BF28 был длиннее на 22,05%, ширина
основного пояса — 7,878 против 6,775 у оригинала. Высота BF28 при этом меньше.
Укорочен только продольный участок от Z=-10,4 до -0,75 на 20%: снято 1,93 единицы,
общая длина 35,0625 → 33,1325 (−5,50%). Все задние узлы смещены вместе,
опоры не растянуты. Нос и нативное окно неизменны. Длина по-прежнему на 15,33%
больше оригинала; широкие крылья и концептуальный объём BF28 сохранены.

| Размер | Нативный bw_freighter | UV/05 | UV/06 |
|---|---:|---:|---:|
| Размах | 13,8510 | 18,2780 | 18,2780 |
| Высота | 11,6598 | 9,9500 | 9,9500 |
| Длина | 28,7280 | 35,0625 | 33,1325 |

Сравнение в галерее использует одну камеру и одинаковый масштаб. Подробные
границы и хеш оригинала — `size_comparison.json`.

## Геометрия

- По две угловатые ниши сверху каждого крыла и по одной снизу снаружи опор.
- По дополнительной ступени с механизмами в передней большой боковой нише.
- Два длинных приёмных окна в нижнем поясе корпуса.
- Два сервисных канала снизу, разделённые сохранённым центральным ребром.
- Существующие длинные поля крыши углублены до 0,19, без изменения профиля плеч.

Всего 12 новых замкнутых ниш глубиной 0,14–0,23. Отверстия вырезаны из исходной
поверхности, у каждого есть скосы и дно. Проверка площади подтверждает полное
попадание выреза в нужную грань. Нет наложенных поверх целой обшивки коробок.
Жалюзи концепта, толстые сопла и свободные устья двигателей сохранены.

## Материалы и UV

Использованы существующие внешние `pir_bw_panel_128`, его тёмная версия,
`pir_bw_panel_256`/`D` и `pir_bw_engine`. Новые MAT и текстуры не создавались.
Крупные светлые поля сочетаются с тёмными механическими углублениями. Узкие
полосы панелей оставлены на промежуточных площадках, а не на всех скосах сразу.
Внутри новых ниш размещены целевые области вентиляции, труб и сот из panel 256.
На стенках — спокойная обшивка. Внешний `metal` не используется.

Крыша и плечи развёрнуты по длине реальной поверхности и ширине поперечного
сечения. Соседние треугольники не получают отдельную нормализованную картинку.
Нос использует общую продольную проекцию по станциям. Крупные панели различаются
по участкам, без мелкой сетки одинакового полного атласа. Естественное повторение
полос сопла и панельного ряда намеренно, это не уникальная нарисованная текстура.

Полосы всех трёх задних сопел используют общую развёртку по восьми секторам.
Один сектор продолжается через старые кольца и диагонали, без перезапуска UV
при небольшом изменении нормали. Полосатый скошенный край добавлен обоим малым
двигателям; внутренние каналы остались свободными, без решёток.

## Проверки и ограничения

Сцена сохраняется и повторно открывается в Blender; изображения упакованы.
Рендеры Cycles OptiX проверяют обе стороны и днище, с отсечением обратных граней.
Передние входы малых двигателей не пересекаются с остальной сборкой. Опоры
контактируют с крыльями и кожухами. Нативные CMP/MAT проверены по хешам.
Все UV имеют ненулевую площадь; нет участков с отношением масштабов больше 4:1.
Максимум около 3,065 сохраняется на прежней скрытой передней части основного
двигателя. Численные показатели не заменяют художественное ревью.

Исторические controls перенесены без правок и НЕ являются подогнанным игровым
ригом: после укорочения корпуса HP/механизмы ещё предстоит согласовать при
финализации. Это визуальный прототип, не игровой экспорт. CMP/SUR/LOD,
разрушения и установка не выполнялись. Исходный out и предыдущие этапы сохранены.
'''
    notes+=f'\nТреугольников: **{checks["triangles"]}**. Исходный UV/05 geometry SHA256: `{checks["source_sha256"]}`.\n'
    notes+=f'\nBlender: [{OUT/"bw_pir_freighter_bf28.blend"}]({(OUT/"bw_pir_freighter_bf28.blend").as_posix()}).\n'
    (OUT/'README.md').write_text(notes,encoding='utf8')
    frames=[('front_quarter','Общий вид'),('rear_quarter','Сзади'),('wing_volume','Ниши в крыле'),
            ('main_engine','Полосы основного сопла'),('small_exhaust','Полосатый край малого сопла'),
            ('roof_uv','Крыша и её ступени'),('opposite_flank','Противоположный борт'),
            ('underside','Днище и нижние вырезы'),('engine_profile','Профиль двигателей')]
    cards=''.join(f'<figure><a href="{n}.png"><img src="{n}.png" alt="{t}" loading="lazy"></a><figcaption>{t}</figcaption></figure>' for n,t in frames)
    (OUT/'index.html').write_text('''<!doctype html><html lang="ru"><meta charset="utf-8">
<title>BF28 UV/06 — ниши и UV</title><style>
body{font:16px/1.55 system-ui;background:#171b20;color:#e5e9ed;max-width:1280px;margin:30px auto;padding:0 20px}
a{color:#9fd8ff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
figure{margin:0;background:#303840}figcaption{padding:12px}.compare{position:relative;background:#303840}
.after{position:absolute;inset:0;clip-path:inset(0 0 0 50%);background:#303840}
.label{position:absolute;top:10px;padding:4px 10px;background:#111c}.left{left:10px}.right{right:10px}
input{width:75%;margin:15px}p.path{overflow-wrap:anywhere}@media(max-width:700px){.grid{grid-template-columns:1fr}}
</style><h1>BF28 UV/06 — ниши и UV</h1>
<p>Корпус укорочен перед крыльями на 1,93 единицы. Ступенчатая крыша и родное окно сохранены.
Добавлены 12 настоящих ниш; полосы выровнены на всех трёх соплах.</p>
'''+f'<p class="path"><a href="{(OUT/"bw_pir_freighter_bf28.blend").as_posix()}">{OUT/"bw_pir_freighter_bf28.blend"}</a></p>'+
'''<p>Офлайн-прототип для ревью. <a href="README.md">Описание правок и проверок</a>.</p>
<h2>До и после — одна камера</h2><div class="compare"><img src="front_before.png" alt="UV/05">
<img class="after" src="front_quarter.png" alt="UV/06"><span class="label left">UV/05</span><span class="label right">UV/06</span></div>
<label>Сравнить <input type="range" min="0" max="100" value="50" oninput="document.querySelector('.after').style.clipPath='inset(0 0 0 '+this.value+'%)'"></label>
<h2>Новый вариант</h2><div class="grid">'''+cards+'''</div>
<h2>Размер относительно оригинала</h2><p>Одинаковый масштаб, без подгонки каждой модели к картинке.
Длина BF28 теперь 33,13 против 28,73 у нативного корабля; размах сохранён по концепту.</p>
<figure><img src="size_native.png" alt="Нативный bw_freighter"><figcaption>Нативный bw_freighter</figcaption></figure>
<figure><img src="size_new.png" alt="BF28 UV/06"><figcaption>BF28 UV/06</figcaption></figure></html>''',encoding='utf8')

    intro=f'''**29 ноября: BF28 UV/06 — размер, крупные ниши и UV.**
Форма UV/05 принята для дальнейшей работы. Участок перед крыльями укорочен на 20%
(−1,93 единицы общей длины); нос, окно и ступенчатый профиль крыши сохранены.
Добавлены 12 замкнутых ниш, развёртка крыши идёт по поверхности, полосы сопел
выровнены и добавлены малым двигателям. Новый офлайн-вариант ожидает ревью.
[{OUT/'index.html'}]({(OUT/'index.html').as_posix()}) ·
[{OUT/'README.md'}]({(OUT/'README.md').as_posix()}).

'''
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md']:
        s=p.read_text('utf8')
        if '**29 ноября: BF28 UV/06' not in s:
            first,rest=s.split('\n',1);p.write_text(first+'\n\n'+intro+rest.lstrip('\n'),encoding='utf8')
    p=ROOT/'docs/ru/ship_design/model_work_experience.md';s=p.read_text('utf8')
    if '### BF28 UV/06:' not in s:
        s+='''

### BF28 UV/06: локальное укорочение, крупные ниши и непрерывные charts

29 ноября 2026. Пользователь оставил форму UV/05 и теперь разрешил крупные вырезы
и полноценный UV-проход. Ранее действовавший запрет новых ниш относится к прошлым
этапам. Крышу вновь не сглаживать. Сравнивать размеры с действительным нативным
CMP в раскрытой позе, а не с артами разного масштаба. BF28 был длиннее на 22,05%,
основной пояс шире на 16,28%. Убрано 1,93 по Z только между -10,4 и -0,75:
весь задний блок едет вместе, нос и окно точные. Новый корабль всё ещё длиннее
оригинала на 15,33%, это не приведение к одинаковым габаритам.

Двенадцать ниш вычитаются из фактических плоских полигонов UV/05: площадь
удалённой поверхности обязана совпасть с площадью контура. Затем добавляются
замкнутые скосы и дно. Нижние вырезы крыла расположены снаружи несущих опор.
Сильный рисунок дают разные глубины и крупные поля, не геометрические заклёпки.

Первый пробный UV в этом проходе вновь показал слабость отдельных chart по каждой
нормали: на сложных скосах рисунок сбрасывался, несмотря на хорошую локальную
метрику. Исправлено непрерывной длиной loft-поверхности и поперечным сечением.
Для носа используются общие станции и знак поперечной координаты. Панельный ряд
на всех трёх полосах плеч получался чрезмерно шумным: оставлен только на площадке,
крупные скосы возвращены к спокойной panel128. Не путать одинаковую текстуру
на всех деталях с единым продуманным рисунком.

У сопел нельзя обрезать V через clamp: это схлопывает целые UV-треугольники.
Нельзя также нормализовать V на каждом маленьком участке деформированной грани:
получается растяжение 12:1. Используется один физический chart на весь сектор
восьмиугольного скоса через все старые кольца. Получены прямые полосы на основном
и обоих малых двигателях. Все UV ненулевые; площадь с растяжением >4:1 равна нулю.
Сохранены реальные свободные устья: внутренних решёток нет.

Нативные CMP/MAT проверяются по хешам. Входы малыx двигателей проверяются против
всей сборки, опоры — на контакт с обоими соседями. Рассмотрены общие передний/задний
виды, обе боковины, крыша, низ и крупные планы сопел/крыла. Сцена повторно открыта;
изображения упакованы. Это не проверка игрового рига: старые controls хранятся как
источник, но после укорочения корпуса требуют согласования при финализации.
Новый вариант остаётся художественным ревью, не объявлять его принятым за пользователя.
'''+f'\nИсходник и полный журнал: [{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).\n'
        p.write_text(s,encoding='utf8')
    scope='UV05 form retained; shorten fore-wing body 20%, add 12 closed wells, coherent native charts and straight ribs on three nozzles. Offline review.'
    for name in ['selection.json','design_direction.json']:
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
                 model_status='offline_bf28_uv_06_structural_recess_uv_review',scope=scope,
                 cockpit_policy='Exact native glazing/frame and nose ahead of Z=-10.4; permitted pre-wing body compression.',
                 previous_review=dict(prototype='bf28_uv_05',result='Form accepted for continuation; user authorizes size comparison, local shortening, large cuts and UV pass.'))
        if not any(h['stage']=='bf28_uv_06' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_uv_06',date='2026-11-29',request=scope))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 UV/06, 29 November:' not in s:
        pos=s.index('\nBefore ship redesigns,',s.index('BF28 UV/05 correction:'))
        s=s[:pos]+'''
BF28 UV/06, 29 November: UV/05 form is accepted for continuation. The user now
explicitly requests large structural recesses and a serious UV pass. Actual native
bw_freighter comparison shows BF28 was 22% longer; compress only Z=-10.4..-0.75
by 20%, translating the aft assemblies together (1.93 removed). Preserve native
window and the stepped roof; do not restore UV/04 flattening. Twelve closed wells
are authored on both wing surfaces, upper flank, lower waist and belly. Keep pale
128 outer skin, dark 256 mechanisms, quiet well walls. Use continuous surface
charts across the compound roof and a shared nose projection, not per-triangle
or per-normal atlas resets. Engine ribs use one physical chart per octagonal
sector across all old rings; do not clamp V or normalize every tiny facet. Both
small engines receive the ribbed aft taper. Native exhausts remain ungrilled.
Current offline source: freighter/prototypes/bf28_uv_06; awaiting visual review.
Controls are historical, not a fitted rig after body shortening. No game export.
''' +s[pos:]
        p.write_text(s,encoding='utf8')
    p=ROOT/'docs/ru/design_sources.md';s=p.read_text('utf8')
    marker='**BF28 UV/06, 29 ноября:**'
    if marker not in s:
        first,rest=s.split('\n',1)
        s=first+'\n\n'+marker+' новый редактируемый источник с нишами и UV: '+f'[{OUT/"bw_pir_freighter_bf28.blend"}]({(OUT/"bw_pir_freighter_bf28.blend").as_posix()}). '+ 'Офлайн-ревью; предыдущие этапы и весь опыт сохранены.\n\n'+rest.lstrip('\n')
        p.write_text(s,encoding='utf8')


def register():
    r=json.loads((OUT/'validation.json').read_text('utf8'));blend=OUT/'bw_pir_freighter_bf28.blend'
    assert r['reopened'] and not r['intake_intersections'] and r['supports_touch_both_wings_and_pods']
    assert digest(blend)==r['blend_sha256'] and digest(OUT/'geometry.json')==r['geometry_sha256']
    p=ROOT/'assets/design/retained_models.json';data=json.loads(p.read_text('utf8'))
    model=next(m for m in data['models'] if m['model']=='bw_pir_freighter');old=model['editable_scene']
    assert digest(ROOT/old['path'])==old['sha256'],'Registered editable scene changed; inspect user work first.'
    new=dict(path=blend.relative_to(ROOT).as_posix(),sha256=digest(blend),bytes=blend.stat().st_size)
    if old['path']!=new['path']:model['previous_editable_scene']=old
    c=OUT/'authoring_controls.json'
    model.update(editable_scene=new,status='active_uninstalled_bf28_uv_06_structural_recess_uv_review',
                 hardpoint_source=dict(path=c.relative_to(ROOT).as_posix(),sha256=digest(c),bytes=c.stat().st_size),
                 notes='UV05 form continued: local shortening, 12 closed wells, native UV and three straight-rib nozzles. Historical controls are not a fitted game rig. Offline visual review, packed images.')
    save(p,data);print(json.dumps(new))


if __name__=='__main__':
    if '--register' in sys.argv:register()
    else:docs()
