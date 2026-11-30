"""Record narrower cabin cheeks and the two-level nose review."""
import json
import sys
import bw_freighter_bf28_forebody_04_record as previous
from bw_freighter_bf28_forebody_04_record import ROOT,TOPIC,digest,save,prepend

OUT=TOPIC/'prototypes/bf28_forebody_05'

def docs():
    note='''# BF28 forebody/05 — узкие скулы и двухуровневый нос

29 ноября 2026. /04 понравился больше, но пользователь уточнил: слишком широк
именно объём СБОКУ от кабины. Это не просьба сузить остекление или весь корабль.
Также запросил уточнить двойной нос и окончания скул, разрешил немного вытянуть
саму модель кокпита вверх, ближе к нативному виду.

Ширина на сечении Z=-12,9 уменьшена с 6,36 до 4,84 (24%). Посадочная площадка
рамы оставлена, наружный спуск сужен. Передние скулы сходят в отдельное короткое
косое окончание через сечение Z=-15,75. Кончик нижнего носа сохранён. Добавлена
низкая верхняя оболочка носа с более коротким концом и фасками: два уровня
различаются геометрией, а не нарисованной линией. Её низ входит в основную кожу.

Высота стекла/рамы над посадочной плоскостью выросла с 1,13 до 1,33 (+18%);
нижний край остался на Y=1,05. Ширина и длина кокпита прежние. Нативная топология,
материалы и UV стекла/рамы сохранены; нормали скорректированы. Задний край нового
кокпита состыкован с передней частью палубы. Остальная палуба сохранена.

Источник — /04 и пользовательский крупный фрагмент BF28; остальной корабль UV06.
46 объектов и 823 кормовых треугольника точны. Итог 9041 треугольник. Проверены
согласованность winding, отсутствие открытых рёбер кроме прежнего кормового
стыка основной обшивки, замкнутость палубы и верхнего носа, посадка четырёх углов
рамы. Запас до начала скоса у рамы теперь 0,19–0,20. UV ненулевые, предварительные.
Галерея содержит сравнение /04–/05, оба борта, профиль и низ с backface culling.
Фактический результат повторного открытия Blender и хеши находятся в validation.json.

Controls исторические и неизменные, их окончательная подгонка относится к будущему
игровому ригу. Форма ожидает ревью. На этом этапе нет CMP, MAT, DATA-инсталляции.
Первые варианты не удалены. Опыт и текущий Blender сохраняются в проектном архиве.

Воспроизведение: bw_freighter_bf28_forebody_05.py, затем _check.py и _record.py.
Blender запускать через tools/blender_workspace.py --topic ship_design --script
tools/procedural_ships/bw_freighter_bf28_forebody_05_blender.py.
'''
    for p in [OUT/'geometry.json',OUT.parent/'bf28_forebody_04/bw_pir_freighter_bf28.blend',OUT/'user_flank_reference.png']:
        note+=f'\n[{p}]({p.as_posix()}): SHA256 `{digest(p)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    html=(OUT.parent/'bf28_forebody_04/index.html').read_text('utf8')
    html=html.replace('forebody_04','forebody_05').replace('/04','/05').replace('/03','/04')
    html=html.replace('Спуск от кабины к борту','Узкие скулы и двухуровневый нос').replace('боковой спуск /05','носовая форма /05')
    html=html.replace('Широкий скос вместо борозды с наружным бортиком. Ширина носа сохранена.','Сужены боковины у кабины. Уточнены окончания скул, верхний нос короче нижнего. Кокпит выше.')
    html=html.replace('прежний бортик','широкие боковины').replace('спуск наружу','узкие скулы')
    (OUT/'index.html').write_text(html,encoding='utf8')
    marker='**29 ноября: BF28 forebody/05'
    intro=f'{marker} — уже боковины у кабины, два уровня носа и выше остекление.** Форма ожидает ревью, новая UV предварительная. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in [TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md']:
        prepend(p,marker,intro)
    p=ROOT/'docs/ru/ship_design/model_work_experience.md';s=p.read_text('utf8')
    if '# BF28 forebody/05' not in s:p.write_text(s+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        p=TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_forebody_05_cheeks_review',scope='Narrow geometry BESIDE cabin; resolve cheek ends and double nose; modest vertical canopy stretch.',
            previous_review=dict(prototype='bf28_forebody_04',result='Improved slope; shoulders too wide. Narrow beside cockpit, refine double nose and cheek ends.'))
        if not any(h['stage']=='bf28_forebody_05' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_forebody_05',date='2026-11-29',request=d['scope']))
        save(p,d)
    p=ROOT/'AGENTS.md';s=p.read_text('utf8')
    if 'BF28 forebody/05:' not in s:
        s=s.replace('\nBefore ship redesigns,','\nBF28 forebody/05: narrow only the shoulder mass BESIDE the cockpit, retaining\nthe descending flank. Refine the two-level prow and swept cheek terminations.\nThe user permits stretching the actual canopy upwards; current trial is +18%\nin height above its unchanged foot. Current offline source is forebody_05;\nUV provisional and artistic review pending. Do not restore the broad /04 cheeks.\n\nBefore ship redesigns,',1)
        p.write_text(s,encoding='utf8')

def register():
    previous.OUT=OUT
    previous.register()
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    m['status']='active_uninstalled_bf28_forebody_05_cheeks_review'
    m['notes']='Narrowed cabin shoulders, double prow, swept cheek ends; native glazing/frame stretched upward. UV provisional, controls historical; offline geometry review.'
    save(p,d)

if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
