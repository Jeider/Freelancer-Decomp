"""Journal and source registration for the continuous cabin roof and stepped nose."""
import json
import sys
import re
import bw_freighter_bf28_forebody_04_record as registry
from bw_freighter_bf28_forebody_04_record import ROOT,TOPIC,digest,save,prepend

OUT=TOPIC/'prototypes/bf28_forebody_06'

def docs():
    note='''# BF28 forebody/06 — продолжение крыши и последовательные выступы носа

29 ноября 2026. Уточнение пользователя: первый выступ на кончике носа должен
заканчиваться и переходить во второй выступающий нос. Крыша за кокпитом не должна
обрываться вниз: нужно продолжение непосредственно от её верха.

Верхний нос пересобран одной замкнутой оболочкой. Его передний участок заканчивается
короткой фаской к Z=-18,28. Далее идёт связанный переход к более широкому и высокому
второму выступу (начало Z=-18,12), который продолжается к кабине. Это два
последовательных участка с реальным переходом вместо прежней длинной ровной накладки.
Оболочка по-прежнему посажена в нижний нос; отдельные висящие детали не добавлены.

Новая крыша идёт от верхних задних вершин рамы на Y=2,38 без прежнего снижения до
Y=1,78. Верхняя поверхность продолжается назад к подъёму большого корпуса; её
заднее сечение Z=-8,2 входит под существующий подъём. Боковые фаски связаны с
посадкой кабины. Стекло, рама, узкие скулы /05, нижний нос и остальная сборка точны.

Источник — /05, исходный крупный фрагмент BF28 и UV06 для неизменной сборки.
В текущем проходе меняются только два объекта: верхний нос и крыша позади кабины.
Проверки: замкнутость этих двух оболочек и согласованный winding; ненулевые UV;
сохранение остальных объектов и исторических controls. 9077 треугольников.
Рендеры ревью: профиль, план, оба борта и низ с backface culling. Результат
повторного открытия сохранённого Blender и хеши фиксирует validation.json.

UV новой формы предварительная, художественное ревью ожидается. Controls пока
исторические, не финальный игровой риг. CMP, SUR, LOD, MAT и установка не относятся
к этому проходу. Исходные варианты не удалены; Blender и опыт архивируются.

Воспроизведение: bw_freighter_bf28_forebody_06.py, затем _check.py и _record.py;
рендер через tools/blender_workspace.py --topic ship_design --script
tools/procedural_ships/bw_freighter_bf28_forebody_06_blender.py.
'''
    for p in [OUT/'geometry.json',OUT.parent/'bf28_forebody_05/bw_pir_freighter_bf28.blend',OUT/'user_flank_reference.png']:
        note+=f'\n[{p}]({p.as_posix()}), SHA256 `{digest(p)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    html=(OUT.parent/'bf28_forebody_05/index.html').read_text('utf8')
    html=html.replace('forebody_05','forebody_06').replace('/05','/06').replace('/04','/05')
    html=re.sub(r'<h1>.*?</h1><p>.*?</p>','<h1>Продолжение крыши и два выступа носа</h1><p>Крыша продолжается от верха кокпита. Первый выступ носа заканчивается и переходит во второй. UV предварительная.</p>',html)
    html=html.replace('носовая форма /06','крыша и нос /06').replace('широкие боковины','прежняя крыша и нос').replace('узкие скулы','новая крыша и нос')
    html=html.replace('<h2>Сравнение</h2><div class="grid">',
        '<h2>Профиль: /05 и /06</h2><img src="before_side.png" alt="Прежний профиль"><img src="clay_side.png" alt="Непрерывная крыша и два носовых выступа"><h2>Другие виды</h2><div class="grid">')
    (OUT/'index.html').write_text(html,encoding='utf8')
    marker='**29 ноября: BF28 forebody/06'
    intro=f'{marker} — непрерывная крыша от верха кокпита и два последовательных выступа носа.** Узкие скулы /05 сохранены. Ревью формы, UV предварительная. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    p=ROOT/'docs/ru/ship_design/model_work_experience.md';s=p.read_text('utf8')
    if '# BF28 forebody/06' not in s:p.write_text(s+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_forebody_06_roof_nose_review',scope='Continue roof directly from canopy crown; end the forward nose projection and transition to a second projecting nose.',
            previous_review=dict(prototype='bf28_forebody_05',result='Keep narrow shoulders and canopy; revise long single nose overlay and dropped aft roof.'))
        if not any(h['stage']=='bf28_forebody_06' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_forebody_06',date='2026-11-29',request=d['scope']))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 forebody/06:' not in s:
        s=s.replace('\nBefore ship redesigns,','\nBF28 forebody/06: preserve /05 narrow shoulders and canopy. Continue the roof\nfrom the canopy crown (Y=2.38), without the old drop to the aft deck. The first\nforward nose projection must end and transition to a second projecting section.\nCurrent offline review: freighter/prototypes/bf28_forebody_06; UV provisional.\n\nBefore ship redesigns,',1)
        p.write_text(s,encoding='utf8')

def register():
    registry.OUT=OUT;registry.register()
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    m['status']='active_uninstalled_bf28_forebody_06_roof_nose_review'
    m['notes']='Continuous roof from canopy crown; two successive nose projections. Narrow /05 shoulders and native canopy exact. UV provisional, historical controls; offline review.'
    save(p,d)

if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
