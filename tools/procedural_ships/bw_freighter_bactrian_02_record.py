"""Record the local Bactrian review and register its editable Blender source."""
import json
import sys
import bw_freighter_bactrian_02 as build
import bw_freighter_bf28_forebody_04_record as registry

OUT = build.OUT
ROOT = build.ROOT
TOPIC = OUT.parent.parent


def docs():
    check = json.loads((OUT/'preservation_check.json').read_text('utf8'))
    note = '''# BF28 — Бактриан /02: неглубокие горбы и нижняя ниша

2 декабря 2026. Пользователь уточнил профиль: вместо глубокого V нужна небольшая
впадина с плоским дном. Линии панелей должны поддерживать форму, а углубления
заканчиваться у скатов. Треугольный вырез на нижней боковине отклонён.

## Источник и решения

Рабочий источник — Бактриан /01; его Blend и geometry.json проверены по хешам
перед изменением. Для локального восстановления прежних ровных участков крыши
используется сохранённая UV/07. Все восемь нижних ниш /01, кормовая площадка,
небольшая подрезка передней пяты, двигатели, крылья, кабина и нос сохраняются.
Исторический authoring_controls.json скопирован точно; это не финальный игровой риг.

Предыдущая глубокая V-образная форма и перегнутые через её склоны каналы теперь
исторический вариант. Их нельзя возвращать из /01 при следующем экспорте.
Новый профиль: Z=-2.55/-1.80/-0.32/1.05, Y=5.80/5.00/5.00/5.80.
Два горба сохраняют плоские вершины. Глубина меньше прежней: 0.80 вместо 1.40.

## Геометрия и UV

Старые восемь ниш на плечах и две длинные ниши крыши удалены вместе с дном и
стенками. Обшивка восстановлена на фактических плоскостях; новые углубления
разделены между горбами. Их окончания согласованы с началом склонов, с отступом
0.18. На склонах остаётся цельная обшивка. Всего заново построено 12 верхних ниш:
четыре на крыше и восемь на двух полосах плеч. Глубина 0.11 и 0.085 соответственно.
Новая форма непрерывно переходит в нижнюю боковину; пересекающие грани разделены
до деформации, чтобы не оставлять старую крышу внутри новой формы.
Первый clay показал чрезмерное сжатие рамки большой боковой ниши. Переход
поднят до Y=4.10, максимальное сжатие уменьшено с 85% до 50%; профиль вершины
не изменён. Ниже Y=4.10 корпус больше не деформируется этой впадиной.

Нижний треугольник заменён с обоих бортов на широкий сервисный вырез глубиной
0.20 с фаской 0.12. Его передний край наклонён по форме нижней скулы, дно плоское,
углы срезаны; рисунок panel256 содержит механические элементы. Старая ниша
удалена полностью. Её заполнение сохраняет фактическую ломаную границу:
первый пробный convex hull заполнял лишнюю площадь и перекрывал обшивку; этот
вариант отвергнут численной проверкой покрытия. Исправление использует исходные
треугольники дна, поднятые в прежнем направлении X до плоскости корпуса.

Внешняя крыша и плечи получают продольные карты по реальной длине поверхности.
На крутой наружной полосе применяется непрерывная проекция Z/Y, разделённая
по двум вершинам и впадине. Выбор крайних X после клиппинга давал вырожденную
поперечную ось на мелких треугольниках; такой промежуточный UV отвергнут.
Новые ниши используют существующий panel256, стены — материал корпуса.
MAT не создаётся и не меняется; семейство metal снаружи не используется.

## Проверки и ограничения

Площади всех 22 создаваемых/сохраняемых ниш сверены с удалённой обшивкой.
Проверены конечные координаты, площадь треугольников, нормали, UV, точность
сохранения 22 частей и control-данных. Верхние ниши заканчиваются перед скатами.
Blender проверяет полный силуэт лучами, видимость дна новых ниш в сборке,
входы двигателей, опоры и контакт кормовой площадки. Итог — validation.json,
assembly_check.json и well_visibility.json с привязкой к хешу геометрии.
Визуальное ревью включает профиль, оба борта, крышу и днище, текстуры и clay.

Это офлайн-версия LOD0 для художественного ревью. Техническая проверка не означает
принятие формы пользователем. CMP/SUR, LOD, разрушения и игровая DATA не меняются.
Оригинальные out-файлы сохраняются. Новая Blend-сцена содержит упакованные текстуры,
обе разметки пользователя, исходные данные и этот журнал; архивная копия отдельно
проверяется повторным открытием, сравнением геометрии, UV, нормалей и пикселей.

Следующая точка продолжения — bf28_bactrian_02 после ревью формы и панельных линий.
'''
    note += f'\nТреугольников: {check["triangles"]}.\n'
    for path in (build.SOURCE/'geometry.json',build.SOURCE/'bw_pir_freighter_bf28.blend',OUT/'geometry.json'):
        note += f'\n[{path}]({path.as_posix()}), SHA256 `{build.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    html = '''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Бактриан /02</title>
<style>body{background:#27323c;color:#eee;font:17px system-ui;max-width:1400px;margin:25px auto;padding:20px}a{color:#9ddcff;overflow-wrap:anywhere}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}figcaption{padding:12px}@media(max-width:750px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан /02</h1><p>Неглубокая впадина с плоским дном. Панельные ниши завершаются перед склонами. Нижний треугольник заменён угловатой сервисной нишей.</p>'''
    html += f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p><img src="front_quarter.png"><div class="grid">'
    for name,caption in [('user_bactrian_shallow_profile','Новая разметка'),('profile','Новый профиль'),('before_profile','Прежний глубокий V'),('clay_profile','Новая геометрия'),('valley','Согласованные окончания ниш'),('roof_top','Крыша сверху'),('clay_valley','Форма без текстур'),('hump_other_side','Второй борт'),('user_bactrian_lower_triangle','Отклонённый треугольник'),('clay_belly_detail','Новый нижний вырез'),('belly_detail','Нижняя обшивка'),('belly_other_side','Вырез на втором борту'),('textured_bottom','Днище'),('rear_quarter','Корма')]:
        html += f'<figure><img src="{name}.png"><figcaption>{caption}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div><a href="README.md">Журнал работы и проверки</a></html>',encoding='utf8')


def register():
    registry.OUT = OUT
    registry.register()
    path = ROOT/'assets/design/retained_models.json'
    data = json.loads(path.read_text('utf8'))
    model = next(m for m in data['models'] if m['model']=='bw_pir_freighter')
    model['status'] = 'active_uninstalled_bf28_bactrian_02_review'
    model['notes'] = 'Shallow flat-bottomed twin crowns; wells terminate before slopes. Framed lower chine bays replace triangles. Historical controls; offline review.'
    registry.save(path,data)


def index():
    marker = '**2 декабря: BF28 Бактриан /02'
    intro = f'{marker} — неглубокие горбы, согласованные окончания ниш и новая нижняя ниша вместо треугольника.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for path in (TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md'):
        registry.prepend(path,marker,intro)
    path = ROOT/'docs/ru/ship_design/model_work_experience.md'
    text = path.read_text('utf8')
    note = (OUT/'README.md').read_text('utf8')
    if '# BF28 — Бактриан /02:' not in text:
        path.write_text(text+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        path = TOPIC/name
        data = json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
                    model_status='offline_bf28_bactrian_02_review',scope='Shallow flat-bottomed crowns, aligned recess endings, framed belly wells.')
        if not any(row['stage']=='bf28_bactrian_02' for row in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_bactrian_02',date='2026-12-02',request=data['scope']))
        registry.save(path,data)


if __name__=='__main__':
    if '--register' in sys.argv:
        register()
    elif '--index' in sys.argv:
        index()
    else:
        docs()
