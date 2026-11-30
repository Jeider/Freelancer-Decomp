"""Keep UV07 review, source authority and modeling lessons in the project."""
import json
import sys
from pathlib import Path
import bw_freighter_bf28_forebody_04_record as registry
from bw_freighter_bf28_forebody_04_record import ROOT,TOPIC,digest,save,prepend

OUT=TOPIC/'prototypes/bf28_uv_07'

def docs():
    check=json.loads((OUT/'geometry_check.json').read_text('utf8'))
    note='''# BF28 UV/07 — новая развертка и дополнительные вырезы

29 ноября 2026. Пользователь разрешил доработать текущую forebody/06 текстурами
и значительно большим количеством геометрических вырезов, отдельно запросил
вырез на боку верхнего горба. Прежнее ограничение короткого ревью только формы
для этого прохода отменено. Силуэт, узкие скулы, два выступа носа и непрерывная
крыша /06 остаются основой.

Добавлены 18 реальных углублений: восемь продольных ниш на двух скосах верхнего
горба (по четыре на сторону), два боковых кармана за кабиной, два углубления на
её крыше, два кормовых сервисных кармана, один вырез второго носового выступа,
два канала на днище у кабины и одно дополнительное поле на переднем подъёме горба.
Старые вырезы UV06 сохранены. Новые отверстия вычтены из существующих треугольников,
вставлены скошенные стенки и дно. Не использованы накладные чёрные прямоугольники.

Палитра — существующие pir_bw_panel_128/128D и panel_256/256D. Светлая обшивка,
тёмные механические участки в нишах; кромки не окрашиваются вентиляционными полосами.
Новые поля носа идут общими проекциями через соседние грани, с несколькими сменами
нативных участков по длине, а не отдельной растянутой картой на каждую грань.
Верхние полосы горба используют непрерывную координату по длине лофта. Родные
двигатели с уже исправленными полосами и стекло/рама не менялись.

Проверки: покрытие каждого отверстия исходной кожей проверено по площади при
вырезании. Габариты каждой исходной детали сохранены. UV ненулевые; участков с
растяжением более 4:1 по площади нет (это не заменяет визуальную оценку).
Материалы только внешние нативные, семейство metal не используется. Исходные
CMP/MAT сверяются по ранее зафиксированным хешам. Controls исторические, точные.

Дополнительно лучи из проёма к центрам треугольников дна проверяют всю сборку.
Первый вариант кормовых карманов перекрывался центральным двигателем: обнаружено
не по именам или габаритам, а фактическим первым пересечением луча. Карманы перенесены
в верхнюю часть тех же боковых граней. После исправления все образцы дна доступны;
результаты — well_visibility.json. Проверять такую взаимную геометрию обязательно:
одна только замкнутость отдельной ниши не гарантирует её видимость.

Рендеры охватывают горб с обоих бортов, нос, днище, корму, а также геометрию без
текстур с backface culling. Blender сохраняется с упакованными картинками и повторно
открывается. Фактические хеши и GPU-проверки — validation.json. Художественное
одобрение этого UV-прохода ещё не получено. LOD/риг/SUR/разрушения и экспорт в игру
не выполнялись. Предыдущие исходники остаются в out; текущий Blender и опыт архивируются.

Воспроизведение: bw_freighter_bf28_uv_07.py, _check.py, _record.py; затем
python tools/blender_workspace.py --topic ship_design --script
tools/procedural_ships/bw_freighter_bf28_uv_07_blender.py.
'''
    note+=f'\nВсего {check["triangles"]} треугольников.\n'
    for p in [OUT/'geometry.json',OUT.parent/'bf28_forebody_06/bw_pir_freighter_bf28.blend']:
        note+=f'\n[{p}]({p.as_posix()}), SHA256 `{digest(p)}`.\n'
    note+='\n## Новые вырезы\n\n'+''.join(f'- {c["name"]}: глубина {c["depth"]:.3f}, площадь {c["opening_area"]:.3f}.\n' for c in check['new_wells'])
    (OUT/'README.md').write_text(note,encoding='utf8')
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BF28 UV07 — вырезы и нативные панели</title><style>body{font:17px system-ui;color:#eee;background:#27323c;max-width:1400px;margin:25px auto;padding:20px}a{color:#9ddcff;overflow-wrap:anywhere}img{display:block;width:100%}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}figcaption{padding:12px}@media(max-width:750px){.grid{grid-template-columns:1fr}}</style><h1>BF28 UV07</h1><p>18 новых геометрических вырезов, включая обе боковины верхнего горба. Светлые нативные панели снаружи, механические участки в глубине ниш.</p>'''
    html+=f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p><img src="front_quarter.png"><div class="grid">'
    for f,c in [('hump_side','Горб — левый борт'),('hump_other_side','Горб — правый борт'),('texture_quarter','Нос и кабина'),('texture_top','Нос сверху'),('rear_quarter','Корма'),('textured_bottom','Днище'),('clay_hump','Реальная глубина вырезов'),('clay_quarter','Нос без текстуры')]:
        html+=f'<figure><img src="{f}.png"><figcaption>{c}</figcaption></figure>'
    html+='</div><p><a href="README.md">Журнал и проверки</a></p></html>'
    (OUT/'index.html').write_text(html,encoding='utf8')
    marker='**29 ноября: BF28 UV/07'
    intro=f'{marker} — дополнительные вырезы и нативная UV.** Основа forebody/06; 18 новых ниш, в том числе на боках верхнего горба. Ревью ещё не принято. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    p=ROOT/'docs/ru/ship_design/model_work_experience.md';s=p.read_text('utf8')
    if '# BF28 UV/07' not in s:p.write_text(s+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),model_status='offline_bf28_uv_07_review',scope='Native texture pass and substantially more actual recesses, explicitly on upper hump flanks; retain forebody/06 form.')
        if not any(h['stage']=='bf28_uv_07' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_uv_07',date='2026-11-29',request=d['scope']))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 UV/07:' not in s:
        s=s.replace('\nBefore ship redesigns,','\nBF28 UV/07: the user now authorizes a full native-UV pass and many more actual\nrecesses, explicitly on upper hump flanks. Start from forebody/06. Current trial\nhas 18 additional wells; pale native 128 outside, mechanical 256 beds inside.\nPreserve the accepted silhouette, native panes/frame and engine mapping. Check\nwell backing visibility against the complete assembly: aft pockets initially\nintersected the engine collar and were moved up. Offline prototype bf28_uv_07;\nmaterial/artistic review pending. Historical controls are not a final game rig.\n\nBefore ship redesigns,',1)
        p.write_text(s,encoding='utf8')

def register():
    registry.OUT=OUT;registry.register()
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    m['status']='active_uninstalled_bf28_uv_07_review'
    m['notes']='Forebody/06 form, 18 additional structural wells, native material UV pass. Native cockpit and engines exact. Historical controls; offline material review.'
    save(p,d)

if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
