"""Record the rejected roof flattening and the scoped BF28 UV/05 correction."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/freighter'
OUT=TOPIC/'prototypes/bf28_uv_05'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def main():
    report=json.loads((OUT/'validation.json').read_text('utf8'))
    blend=OUT/'bw_pir_freighter_bf28.blend'
    assert report['reopened'] and report['intake_intersections']==0
    assert report['supports_touch_both_wings_and_pods']
    assert digest(blend)==report['blend_sha256']
    assert digest(OUT/'geometry.json')==report['geometry_sha256']
    frames=''.join(f'<figure><a href="{name}.png"><img src="{name}.png" alt="{label}"></a><figcaption>{label}</figcaption></figure>'
                   for name,label in [('front_quarter','Общий вид'),('rear_quarter','Сзади'),
                                      ('roof_uv','Ступени крышки'),('opposite_flank','Противоположная сторона')])
    (OUT/'index.html').write_text('''<!doctype html><html lang="ru"><meta charset="utf-8">
<title>BF28 UV/05 — крыша восстановлена</title>
<style>body{font:16px/1.5 system-ui;background:#191c20;color:#e4e7eb;max-width:1180px;margin:32px auto;padding:0 20px}
a{color:#9fd8ff}img{display:block;width:100%;height:auto}.compare{position:relative;background:#33383d}
.after{position:absolute;inset:0;clip-path:inset(0 0 0 50%);background:#33383d}
.label{position:absolute;top:12px;background:#16191de0;padding:5px 12px}.old{left:12px}.new{right:12px}
input{width:75%;margin:16px;vertical-align:middle}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
figure{margin:0;background:#33383d}figcaption{padding:12px}.path{overflow-wrap:anywhere}
@media(max-width:700px){.grid{grid-template-columns:1fr}}</style>
<h1>BF28 UV/05 — крыша восстановлена</h1>
<p>Крышка, внутренние скосы и площадки полностью возвращены из UV/03.
Подрезана только наружная скула ниже площадки. Изменение двигателей UV/04 сохранено.</p>
<p>Все 11 частей профиля крыши совпадают с UV/03, три двигателя — с UV/04.
Blender повторно открыт, текстуры упакованы. Это офлайн-коррекция для ревью.</p>
'''+f'<p class="path"><a href="{blend.as_posix()}">{blend}</a></p>'+'''
<h2>UV/03 и исправленный UV/05</h2><div class="compare">
<img src="shoulders_before.png" alt="UV/03"><img class="after" src="shoulders_front.png" alt="UV/05">
<span class="label old">UV/03</span><span class="label new">UV/05</span></div>
<label>Сравнить <input type="range" min="0" max="100" value="50" aria-label="Сравнение скул"
oninput="document.querySelector('.after').style.clipPath='inset(0 0 0 '+this.value+'%)'"></label>
<p>Верхние ступени сохранены, наружный выступ под ними срезан внутрь.</p>
<h2>Исправленный вариант</h2><div class="grid">'''+frames+'''</div>
<p>Отклонённый UV/04 сохранён в истории. Его сглаженная крыша больше не является исходной формой.</p></html>''',encoding='utf8')

    intro=f'''**29 ноября: BF28 UV/05 — вернуть крышу, срезать только скулы.**
Сглаживание крыши в UV/04 отклонено. 11 частей крышки, внутренних скосов и площадок
восстановлены точно из UV/03; срез касается наружного выступа ниже площадки.
Три двигателя целиком сохранены из UV/04. Офлайн-версия ожидает ревью.
[{OUT/'index.html'}]({(OUT/'index.html').as_posix()}) ·
[{OUT/'README.md'}]({(OUT/'README.md').as_posix()}).

'''
    for path in (TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md'):
        text=path.read_text('utf8')
        if '**29 ноября: BF28 UV/05' not in text:
            first,rest=text.split('\n',1)
            path.write_text(first+'\n\n'+intro+rest.lstrip('\n'),encoding='utf8')

    path=ROOT/'docs/ru/ship_design/model_work_experience.md'
    text=path.read_text('utf8')
    if '### BF28 UV/05:' not in text:
        text+='''

### BF28 UV/05: отклонено сглаживание крыши; срезать только наружную скулу

29 ноября 2026. Пользователь: «ты зачем верхушку сгладил» и «я просил скулы срезать.
а ты мне крышу убрал». В UV/04 агент неверно понял разметку, сведя все три полосы
плеча в общую поверхность. Сохранение формально названных объектов Lid не означало
сохранение всей воспринимаемой крыши. Это была ошибка интерпретации, а не новое
пользовательское правило об отмене площадки. UV/04 в этой части отклонён.

Исправление UV/05: все семь Lid-объектов, оба внутренних скоса и обе промежуточные
площадки взяты точно из UV/03. Только наружный скос ниже площадки и примыкающая
боковина подрезаны по X внутрь до наклонной линии от площадки к низкой боковине
на Y=1,95. Высоты и продольные координаты сохранены. Максимальное смещение 0,391525
с каждой стороны; подрезка исчезает у продольных торцов и нижнего края.
Все слои боковых углублений получают одинаковый поперечный сдвиг при одинаковых
Y/Z: глубины и металлические жалюзи сохраняются, новые отверстия не добавляются.
Не выравнивать существующие ступени верхушки ради более простой боковой линии.

Три двигателя целиком взяты из UV/04: их новое сужение не откатывалось. Остальные
23 объекта совпадают с UV/03, включая нос, кабину, днище, крылья и опоры. UV верхушки
и двигателей точные; на подрезанных гранях сохранён прежний маппинг, при разрезах
по станциям координаты интерполируются. 6 864 треугольника. Исторические HP-controls
сохранены неизменными; ручных правок HP в этом этапе не было.

Источники: UV/03 geometry SHA256
f8fb6b02acfefbe7fdeb2161b2c3200e8a992501b75bfde7782fc3131235e54a;
UV/04 geometry SHA256
8bac75b9bbc199def91c4001ef265f989da85ff0808b867cb3f4a49881466391.
Проверены исходные хеши Blender: изменений пользователя между этапами не обнаружено.

Проверки: отдельное сравнение подтверждает точное совпадение всех 11 частей профиля
крыши с UV/03 и трёх двигателей с UV/04. Просмотрены совпадающее сравнение спереди,
общий передний вид, верхний ракурс и противоположная боковина с отсечением обратных
граней. Сохранённая сцена повторно открыта; текстуры упакованы. Пересечений передних
входов со сборкой нет, обе опоры контактируют с крыльями и двигателями.

Урок: численные проверки и сохранение объектов по их именам не подтверждают правильный
объём задачи. Крышка включает видимый ступенчатый профиль вокруг именованных Lid.
Сначала отделять сохраняемый профиль от наружной скулы, затем проверять оба в одном
ракурсе. Не записывать собственную неверную трактовку как предпочтение пользователя.

Следующий исходник — bf28_uv_05/bw_pir_freighter_bf28.blend. Художественное принятие
остаётся за пользователем. Это локальный прототип; финальная экспортная топология,
риг, LOD, SUR и разрушения не выполнялись. DATA и общие материалы не менялись.
Рабочие UV/03 и UV/04 сохранены. Архив обновлён на новый Blender и весь MD-опыт;
ошибочный проход остаётся в истории с объяснением причины отклонения.
'''+f'\n[{OUT/"README.md"}]({(OUT/"README.md").as_posix()}).\n'
        path.write_text(text,encoding='utf8')

    scope='Restore all 11 UV03 lid/inner bevel/shelf objects exactly; trim only the outer cheek below the shelf; retain exact UV04 engines. Offline review.'
    for name in ('selection.json','design_direction.json'):
        path=TOPIC/name;data=json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_uv_05_restored_roof_cheek_cut_pending_review',scope=scope,
            previous_review=dict(prototype='bf28_uv_04',result='Roof flattening rejected: user wanted ONLY outer cheek cuts; keep engine update.'))
        if not any(h['stage']=='bf28_uv_05' for h in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_uv_05',date='2026-11-29',request=scope))
        save(path,data)

    path=ROOT/'assets/design/retained_models.json';data=json.loads(path.read_text('utf8'))
    model=next(m for m in data['models'] if m['model']=='bw_pir_freighter');old=model['editable_scene']
    assert digest(ROOT/old['path'])==old['sha256'],'Registered scene changed; preserve manual work first.'
    new=dict(path=blend.relative_to(ROOT).as_posix(),sha256=digest(blend),bytes=blend.stat().st_size)
    if old['path']!=new['path']:model['previous_editable_scene']=old
    controls=OUT/'authoring_controls.json'
    model.update(editable_scene=new,status='active_uninstalled_restored_roof_cheek_cut_uv_05_review',
        hardpoint_source=dict(path=controls.relative_to(ROOT).as_posix(),sha256=digest(controls),bytes=controls.stat().st_size),
        notes=scope+' 6864 triangles, 38 objects; seven native materials. Saved/reopened, images packed. Historical controls only.')
    save(path,data)
    print(json.dumps(new))


if __name__=='__main__':main()
