"""Record the corrected reading of BF28's visible flank, then register its blend."""
import json
import sys
from pathlib import Path
from bw_freighter_bf28_forebody_03_record import digest,save,prepend

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/bw_family/freighter'
OUT=TOPIC/'prototypes/bf28_forebody_04'

def docs():
    note='''# BF28 forebody/04 — спуск от кабины к борту

29 ноября 2026. Пользователь считает расширение /03 улучшением, но отвергает
борозду сбоку. Новый крупный фрагмент арта показывает нужную видимую сторону:
поверхность спускается от основания кабины к наружной стенке, без поднятого
бортика снаружи. Противоположную сторону арта нельзя принимать за желоб.

Изменены четыре поперечных сечения боковой обшивки у кабины. Узкая площадка
под рамой переходит в широкий наклонный участок, затем в фаску и стенку борта.
Наружный контур в плане и нижние скулы /03 сохранены. Поднятый внешний край
убран. Переход к грузовой рампе остаётся связан с прежним кормовым сечением.
Стекло, рама и низкая палуба позади них остаются как в /03.

Источник — /03 для ширины и посадки остекления, UV06 для остальной сборки;
геометрия воспроизводится через генератор /03 с новыми сечениями /04.
46 объектов UV06 и 823 кормовых треугольника точны. Controls исторические,
сохранены без изменения; финальная подгонка HP/рига остаётся будущим этапом.

Проверки: сечения убывают по высоте наружу; основная обшивка имеет согласованный
winding и открыта только на кормовом стыке. Палуба замкнута. Четыре угла рамы
входят в обшивку. UV ненулевая, но предварительная. Для ревью подготовлены оба
борта, план, профиль и низ с backface culling, сравнение /03–/04. Сохранённый
Blender повторно открывается; хеши и фактический результат — validation.json.
Художественное принятие ожидается. CMP/игровой экспорт на этом этапе не делается.

Исходный фрагмент пользователя сохранён как user_flank_reference.png и упакован
в Blender вместе с полным артом. Прежние варианты остаются в исходном out.

Воспроизведение: bw_freighter_bf28_forebody_04.py, затем _check.py, _record.py;
рендер — через tools/blender_workspace.py --topic ship_design --script
tools/procedural_ships/bw_freighter_bf28_forebody_04_blender.py.
'''
    for name in ('geometry.json','user_flank_reference.png'):
        note+=f'\n{name}: SHA256 `{digest(OUT/name)}`.\n'
    prior=OUT.parent/'bf28_forebody_03/bw_pir_freighter_bf28.blend'
    note+=f'\nИсходник /03: [{prior}]({prior.as_posix()}), SHA256 `{digest(prior)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BF28 — боковой спуск /04</title>
<style>body{background:#27323c;color:#eee;font:17px system-ui;max-width:1250px;margin:30px auto;padding:20px}a{color:#9ddcff;overflow-wrap:anywhere}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}figcaption{padding:12px}@media(max-width:700px){.grid{grid-template-columns:1fr}}</style>
<h1>Спуск от кабины к борту</h1><p>Широкий скос вместо борозды с наружным бортиком. Ширина носа сохранена. UV новых граней предварительная.</p>
'''
    html+=f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p>'
    html+='<img style="max-width:700px" src="user_flank_reference.png" alt="Видимый борт на фрагменте пользователя"><h2>Сравнение</h2><div class="grid">'
    for f,c in [('before_quarter','/03 — прежний бортик'),('clay_quarter','/04 — спуск наружу'),('before_top','/03 сверху'),('clay_top','/04 сверху'),('clay_gutter','Скос крупно'),('clay_other_side','Другой борт'),('clay_side','Профиль'),('clay_bottom','Снизу'),('front_quarter','Общий вид; UV предварительная')]:
        html+=f'<figure><img src="{f}.png"><figcaption>{c}</figcaption></figure>'
    html+='</div><p><a href="README.md">Журнал</a></p></html>'
    (OUT/'index.html').write_text(html,encoding='utf8')
    marker='**29 ноября: BF28 forebody/04'
    intro=f'{marker} — боковой спуск.** Ширина /03 сохранена, наружный бортик удалён; наклонная обшивка спускается к борту по видимой стороне арта. Форма ожидает ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    p=ROOT/'docs/ru/ship_design/model_work_experience.md'
    s=p.read_text('utf8')
    if '# BF28 forebody/04' not in s:p.write_text(s+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_forebody_04_descending_shoulders_review',
            scope='Preserve widened nose; replace trough rim by descending outer shoulder from visible user art flank.',
            previous_review=dict(prototype='bf28_forebody_03',result='Width improved; trough interpretation rejected, use visible descending flank.'))
        if not any(h['stage']=='bf28_forebody_04' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_forebody_04',date='2026-11-29',request=d['scope']))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 forebody/04:' not in s:
        s=s.replace('\nBefore ship redesigns,','\nBF28 forebody/04: /03 width is improved, but its raised trough rim is rejected.\nUse the visible flank in the user crop: broad skin DESCENDS outward from the\ncanopy foot to the flank. Preserve /03 width, panes/ribs and low aft deck.\nCurrent offline review is freighter/prototypes/bf28_forebody_04; UV provisional.\n\nBefore ship redesigns,',1)
        p.write_text(s,encoding='utf8')

def register():
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    v=json.loads((OUT/'validation.json').read_text('utf8'));blend=OUT/'bw_pir_freighter_bf28.blend'
    assert v['reopened'] and v['blend_sha256']==digest(blend) and v['geometry_sha256']==digest(OUT/'geometry.json')
    assert digest(ROOT/m['editable_scene']['path'])==m['editable_scene']['sha256']
    m['previous_editable_scene']=m['editable_scene']
    m['editable_scene']=dict(path=blend.relative_to(ROOT).as_posix(),sha256=digest(blend),bytes=blend.stat().st_size)
    m['status']='active_uninstalled_bf28_forebody_04_descending_shoulder_review'
    control=OUT/'authoring_controls.json'
    m['hardpoint_source']=dict(path=control.relative_to(ROOT).as_posix(),sha256=digest(control),bytes=control.stat().st_size)
    m['notes']='Widened forebody with descending shoulders replacing the rejected trough rim. Native panes/frame unchanged from /03. Provisional UV; historical controls, offline review.'
    save(p,d)

if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
