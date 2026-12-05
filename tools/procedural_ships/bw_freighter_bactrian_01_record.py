"""Keep Bactrian authoring decisions and editable-source selection in the project."""
import json
import sys
import bw_freighter_bactrian_01 as build
import bw_freighter_bf28_forebody_04_record as registry

OUT = build.OUT
ROOT = build.ROOT
TOPIC = OUT.parent.parent


def docs():
    check = json.loads((OUT/'geometry_check.json').read_text('utf8'))
    note = '''# BF28 — Бактриан /01

2 декабря 2026. Пользователь возобновил работу после паузы и попросил разделить
горб вырезом на крышке, дополнить днище и корму рельефом и разнообразными участками
panel 256. Последующая красная разметка уточнила именно V-образную впадину между
двумя плоскими верхушками и небольшую подрезку выступа перед подъёмом горба.

## Исходники и сохранение

Основа — BF28 UV/07; её Blend и JSON сверены с validation.json и реестром.
Форма вне локальной правки крыши и нижних ниш сохранена. Окно/рёбра кокпита,
три двигателя, крылья, опоры и передние носовые объёмы сохранены точно.
Ручные control-данные копируются без изменений; это исторический источник,
а не завершённый игровой риг. Прежний out остаётся нетронутым.

## Геометрия и UV

Вырез крыши: начало Z=-1.65, нижняя точка Z=-0.55, конец Z=1.05;
высота верхушек Y=5.80, дно V Y=4.40. Координаты Freelancer, нос направлен в -Z.
Ниже Y=3.80 вырез не деформирует корпус. На всех пересекающих его панелях,
рамках и нишах применяется одно непрерывное кусочно-аффинное преобразование.
Треугольники разрезаются по плоскостям смены преобразования ДО смещения;
это сохраняет общие границы и не оставляет старую стенку за новой крышей.
Нижняя переходная часть сохраняет положительную толщину, без схлопывания.
Передняя пята подъёма подрезана примерно на 0.246 по длине, с затуханием
у палубы и выше по скосу; сама кабина и нос не перемещены.

Добавлены восемь настоящих ниш: два крупных скошенных поля на нижних бортах,
два кормовых нижних вентиляционных кармана, два сервисных поля на переднем
скосе днища, один канал на нижней оси и один карман под кормой. Их проёмы
вырезаны из фактической кожи, добавлены стенки и дно. Светлые кромки сохраняются.
Внутри используются разные механические области panel256: соты, трубки,
поперечные вентиляционные секции и рамки. Старые треугольные нижние углубления,
задний скос крышки и существующие кормовые сервисные ниши также перемаплены.
Общая библиотека MAT не меняется. Семейство metal снаружи не используется.

Проверка первого рендера выявила старую проблему кормовой площадки: её дно
скрывалось за целым кожухом двигателя на 0.10–0.12 единицы и оболочкой корпуса.
Вся существующая толстая сервисная площадка поднята на 0.20; её нижняя часть
по-прежнему входит в задний скат/корпус. Это делает механическую нишу видимой,
не меняя двигатель. Скрытый старый карман нижнего возврата не используется как
доказательство новой UV: panel256 перенесён на его видимый верхний пояс.

Перед запуском Blender восстановлены 2663 отсутствовавшие архивные копии из
рабочих исходников, только после точного совпадения SHA256 с манифестом.
Историю и манифесты не подменяли. Полная проверка восстановленного архива прошла.

UV изменённых граней крыши пересчитана по реальной плоскости; прежний рисунок
не растягивается вместе с V. Вне выбранных областей сохранена UV/07. Ровные
полосы всех трёх сопел остаются исходными. Полная унификация старых тайлов
не входит в эту локальную итерацию.

## Проверки и границы результата

Численные проверки: точное сохранение перечисленных частей и control-данных,
совпадение площади вырезов с удалённой кожей, конечные координаты, ненулевая UV,
нормали и положительный якобиан деформации. Blender проверяет входы двигателей,
контакт их опор и видимость дна новых ниш в полной сборке. Итоговые результаты
и хеши находятся в preservation_check.json, well_visibility.json и validation.json.
Для оценки сохранены профиль по разметке, вид сверху/под углом, корма и днище,
а также геометрия без текстур с отсечением обратных граней.

Это офлайн-прототип для художественного ревью. Технические проверки не означают
одобрение формы пользователем. Новый игровой риг, LOD, SUR, разрушения и CMP
не собирались; игровая DATA не менялась. Сцена сохраняется с упакованными
текстурами, разметкой пользователя и журналом, затем повторно открывается.

Воспроизведение: bw_freighter_bactrian_01.py, _check.py, _record.py;
Blender через tools/blender_workspace.py --topic ship_design --script
tools/procedural_ships/bw_freighter_bactrian_01_blender.py.
'''
    note += f'\nТреугольников: {check["triangles"]}.\n'
    for path in (build.SOURCE/'geometry.json', build.SOURCE/'bw_pir_freighter_bf28.blend', OUT/'geometry.json', OUT/'user_bactrian_profile.png'):
        note += f'\n[{path}]({path.as_posix()}), SHA256 `{build.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note, encoding='utf8')
    html = '''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Бактриан /01</title>
<style>body{background:#27323c;color:#eee;font:17px system-ui;max-width:1400px;margin:25px auto;padding:20px}a{color:#9ddcff;overflow-wrap:anywhere}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}figcaption{padding:12px}@media(max-width:750px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан /01</h1><p>V-образный вырез между двумя верхушками, подрезка переднего выступа, рельеф днища и механические поля panel256 на корме.</p>'''
    html += f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p><img src="front_quarter.png"><div class="grid">'
    for name,caption in [('user_bactrian_profile','Разметка пользователя'),('profile','Новый профиль'),('before_profile','Прежний профиль'),('clay_profile','Новая форма без текстур'),('valley','Впадина крупно'),('hump_other_side','Противоположный борт'),('belly_detail','Нижние механические ниши'),('textured_bottom','Днище целиком'),('stern_detail','Рельеф и текстуры кормы'),('rear_quarter','Корма в сборке'),('clay_underside','Рельеф днища без текстур')]:
        html += f'<figure><img src="{name}.png"><figcaption>{caption}</figcaption></figure>'
    html += '</div><p><a href="README.md">Журнал работы и проверки</a></p></html>'
    (OUT/'index.html').write_text(html, encoding='utf8')


def register():
    registry.OUT = OUT
    registry.register()
    p = ROOT/'assets/design/retained_models.json'
    d = json.loads(p.read_text('utf8'))
    m = next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    m['status'] = 'active_uninstalled_bf28_bactrian_01_review'
    m['notes'] = 'UV07 baseline, user-marked V roof and trimmed front foot; eight new lower wells, native panel256 stern. Historical controls; offline review.'
    registry.save(p,d)


def index():
    marker = '**2 декабря: BF28 Бактриан /01'
    intro = f'{marker} — V-образный вырез крыши, подрезка переднего выступа, рельеф днища и panel256 на корме.** Основа UV/07, новая форма по разметке пользователя. Офлайн-ревью ещё не принято. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for path in (TOPIC/'README.md', ROOT/'docs/ru/ship_design/README.md', ROOT/'docs/ru/design_sources.md'):
        registry.prepend(path,marker,intro)
    path = ROOT/'docs/ru/ship_design/model_work_experience.md'
    text = path.read_text('utf8')
    note = (OUT/'README.md').read_text('utf8')
    if '# BF28 — Бактриан /01' not in text:
        path.write_text(text+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        path = TOPIC/name
        data = json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
                    model_status='offline_bf28_bactrian_01_review',scope='User-marked V roof and modest front trim; belly and stern relief with native panel256.')
        if not any(row['stage']=='bf28_bactrian_01' for row in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_bactrian_01',date='2026-12-02',request=data['scope']))
        registry.save(path,data)


if __name__ == '__main__':
    if '--register' in sys.argv:
        register()
    elif '--index' in sys.argv:
        index()
    else:
        docs()
