"""Journal, review gallery and explicit registration of this offline source."""
import json
import sys
import bw_freighter_bactrian_03 as build
import bw_freighter_bf28_forebody_04_record as registry

OUT, ROOT = build.OUT, build.ROOT
TOPIC = OUT.parent.parent


def docs():
    check=json.loads((OUT/'preservation_check.json').read_text('utf8'))
    note='''# BF28 — Бактриан /03: нижний профиль, двигатель, пилоны и UV

2 декабря 2026. Исходник — bf28_bactrian_02, проверенный по хешам Blend и
geometry.json до начала работ. Предыдущий прототип остаётся целиком в out.
Исторический authoring_controls.json сохранён точно; финальный игровой риг
и новые хардпоинты пока не собирались. Это художественный офлайн-прототип.

## Запрос и форма

Две неглубокие выемки с плоской вершиной подрезают днище по разметке пользователя.
Кормовой низ поднимается к основному двигателю. Основной двигатель уменьшается
симметрично по X и относительно Y=1.05 вместе с кормовой обшивкой; толщина
его существующих стенок уменьшается пропорционально, полость сохраняется.
Боковые двигатели не подрезаются: проверяются все исходные вершины.
Выступающая платформа за задним горбом сохранена, опущена и наклонена по корме.
Верхний профиль двух символических горбов и форма носа/кабины сохраняются.

Семь визуальных пилонов: по одному на крыльях и боках кабины, два на кормовой
площадке, один за кабиной. Они следуют bw_pir_elite: квадратное основание,
квадратная верхняя площадка 76% ширины, низкая усечённая пирамида, weaponplate2.
Основание пересекает обшивку на 0.012, проверены 169 точек каждой опоры и
пересечение поверхностей в Blender. Это расположение для ревью, не новые HP.
Попытка поставить кормовой пилон перед существующей площадкой отвергнута
проверкой попадания в поверхность; он перенесён на сплошные боковые поля.

## UV и материалы

Пользователь отклонил повторяющиеся фрагменты, смешанные направления и крупные
размазанные панели на скосах и бортах. Новый проход использует небольшие
согласованные физические поля 128/256; соседние поля получают разные участки
атласа. Длинные борта выделены более тёплым тёмным вариантом panel128D, верхние
выступы остаются светлее. Изменения UV добавляют только разрезы в существующих
плоскостях; они не меняют форму кабины, крыльев и носа.
Внутренние стенки сопел прежде брали крошечный участок текстуры с масштабом
0.004 и выглядели чёрными. Теперь используются читаемые полосы pir_bw_engine
по реальным граням и engine_grill01 на существующем дне полости. Геометрических
решёток внутри не добавлено. Это новое уточнение отменяет прежний отказ от
рисунка решётки, но не требует перекрывать отверстия дополнительными планками.
Внешние полосы обоих типов двигателей выровнены по фактическим граням.
Новые MAT не создаются; внешний metal не используется; общий MAT не меняется.

## Внутренние итерации и уроки

Первый просмотр показал повторение крупного знака со стрелкой из 128 и слишком
крупные соты в узких нишах. Эти варианты отвергнуты: знак исключён из обычных
полей обшивки, соты заменены вентиляцией с более высоким физическим масштабом.
Соседние полосы плеч различаются: трубки на внутренней полосе, рёбра вентиляции
на наружной. Парные детали получают одинаковый рецепт независимо от номера
объекта в списке. Сплошная череда вентиляций на внешней боковой полосе также
отвергнута; там оставлены спокойные потемнённые панели.
Вызов PolygonBuilder.face с явными UV всё равно применяет uvbox. Для полного
weaponplate2 нужен uvbox=(0,0,1,1); иначе рисунок оказывается обрезанным. Это
исправлено и проверено по диапазону UV каждой площадки, а не только по её имени.
Первоначальная посадка платформы закрывала дно ниши на 0.016; платформа поднята
на 0.05, видимость перепроверена лучами. Нижнее формообразование использует
кусочно-линейный переход с дополнительным разрезом на границе ограничения,
чтобы старая UV-триангуляция не раскрывала щели в новых впадинах.
В Blender-скрипте нельзя импортировать весь генератор ради одной функции:
цепочка подтягивает PIL, которого нет в штатном Blender. Проверка профиля читает
явные станции из отчёта, а не импортирует авторские зависимости.

## Проверки и следующий шаг

Проверены конечные координаты, площадь и нормали, отсутствие вырожденных UV,
неизменность формы боковых двигателей/крыльев/носа и точность исходной кабины.
Blender проверяет входы боковых двигателей, контакт опор и платформы, пилоны,
реальный профиль крыши/днища лучами, видимость утопленного поля платформы.
Сцена сохраняется с упакованными текстурами, исходной геометрией, контролами,
разметками и журналом, затем повторно открывается. Рендеры — OptiX на NVIDIA.
Художественное принятие пользователем ещё не получено; следующий шаг — ревью /03.
CMP, SUR, LOD, разрушения, Pythonlancer и игровая DATA в этой стадии не меняются.
Исходный out не очищается. Выбранная Blend сохраняется отдельно в архиве проекта.
'''
    note+=f'\nТреугольников в прототипе: {check["triangles"]}; значительная часть — UV-разрезы.\n'
    for path in (build.SOURCE/'geometry.json',build.SOURCE/'bw_pir_freighter_bf28.blend',OUT/'geometry.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{build.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Бактриан /03</title>
<style>body{background:#27323c;color:#eee;font:17px system-ui;max-width:1450px;margin:25px auto;padding:20px}a{color:#9ddcff;overflow-wrap:anywhere}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}figcaption{padding:12px}@media(max-width:750px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан /03</h1><p>Нижние выемки, суженная корма и основной двигатель. Пилоны по схеме elite. Новая UV боковин и текстуры внутри сопел.</p>'''
    html+=f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p><img src="front_quarter.png"><div class="grid">'
    for name,label in [('user_bactrian_lower_profile','Разметка'),('profile','Новый профиль'),('before_profile','Предыдущая геометрия'),('clay_profile','Новая геометрия'),('cabin_close','Борт и скосы кабины'),('shoulder_close','UV плеч и ниш'),('pylon_close','Крыльевой пилон'),('engine_rear','Основное сопло'),('small_engine','Боковое сопло'),('stern_detail','Кормовая площадка'),('hump_other_side','Второй борт'),('belly_detail','Нижние вырезы'),('textured_bottom','Днище'),('rear_quarter','Общая корма')]:
        html+=f'<figure><img src="{name}.png"><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div><a href="README.md">Журнал и проверки</a></html>',encoding='utf8')


def register():
    registry.OUT=OUT;registry.register()
    path=ROOT/'assets/design/retained_models.json'
    data=json.loads(path.read_text('utf8'))
    model=next(m for m in data['models'] if m['model']=='bw_pir_freighter')
    model.update(status='active_uninstalled_bf28_bactrian_03_review',
        notes='Lower twin notches; symmetric smaller stern/nozzle; elite square pads; native UV review. Historical controls, offline.')
    registry.save(path,data)


def index():
    marker='**2 декабря: BF28 Бактриан /03'
    intro=f'{marker} — нижний профиль, суженная корма, пилоны elite и проход UV.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for path in (TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md'):
        registry.prepend(path,marker,intro)
    path=ROOT/'docs/ru/ship_design/model_work_experience.md'
    text=path.read_text('utf8');note=(OUT/'README.md').read_text('utf8')
    if '# BF28 — Бактриан /03:' not in text:path.write_text(text+'\n\n'+note,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        path=TOPIC/name;data=json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
                    model_status='offline_bf28_bactrian_03_review',scope='Lower notches, smaller stern, fitted elite pylons, native panel UV and textured engine interiors.')
        if not any(row['stage']=='bf28_bactrian_03' for row in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_bactrian_03',date='2026-12-02',request=data['scope']))
        registry.save(path,data)


if __name__=='__main__':
    if '--register' in sys.argv:register()
    elif '--index' in sys.argv:index()
    else:docs()
