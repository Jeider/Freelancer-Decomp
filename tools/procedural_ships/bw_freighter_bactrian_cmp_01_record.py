"""Record the first Bactrian CMP proposal and register its editable source."""
import json
from pathlib import Path
import sys

import bw_freighter_bactrian_cmp_01 as b
import bw_freighter_bf28_forebody_04_record as common

ROOT,OUT=b.ROOT,b.OUT
TITLE='# BF28 — Бактриан CMP/01: хардпоинты и механизмы'


def save(path,data):
    b.native.dump(path,data)


def docs():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    qa=json.loads((OUT/'native_check.json').read_text('utf8'))
    hp=json.loads((OUT/'hardpoint_proposal.json').read_text('utf8'))
    note=TITLE+'''

2 декабря 2026. По запросу пользователя подготовлена первая пробная CMP текущей
формы bf28_bactrian_05. Это офлайн-предложение кинематики и автоматических HP;
художественное принятие и проверка установленного оборудования ещё впереди.

## Источник и авторство контролов

Геометрия/UV взяты из /05, а не из устаревшей CMP BF28/02. Сохранены два горба,
силуэт, текущие пилоны, отдельные опоры и сдвинутые внутрь боковые двигатели.
Старый authoring_controls.json был историческим и не соответствовал этой форме.
Пользователь явно разрешил автоматическую расстановку. Теперь авторитетны
новый authoring_controls.json и текущая animated CMP. Все 55 исходных имён HP
сохранены; добавлен HpHardware01, предусмотренный конфигурацией корабля.
Ручных поправок пользователя к этим 56 HP пока нет.

Два выходных файла: animated — настоящий native rig; review_open — фиксированная
полётная поза для осмотра и ручной правки HP. «Open» здесь означает выдвинутые
крылья, не открытый трюм. Перед следующим экспортом проверять хэш review_open:
ручные правки пользователя переносить в новую систему, не перегенерировать.

## Предложение анимации

Крылья одновременно втягиваются строго по X на 2.15 каждое за 1.5 секунды.
Они несут свои пилоны, HpTurret02/03, огни и следы. Двигатели и их крепления
не движутся вместе с крыльями. Сохранены native имена Sc_extend wing и
Sc_launch extend, включая пятисекундную задержку выпуска при старте.
Нативная нулевая поза без проигрывания — крылья убраны, трюм закрыт.

Sc_open baydoor раскрывает две продольные створки над грузовым отсеком.
Первые 0.6 секунды они приподнимаются и расходятся на 0.42 вверх/наружу,
затем поворачиваются на 65 градусов; общая длительность 3.333333 секунды.
Короткие скошенные каретки соединяются с петлями. У створок есть внутренняя
обшивка и скошенные торцы; у трюма — пол Y=2.50 и четыре внутренние стенки.
Они используют тёмный panel256 из существующего shared MAT.

Для крыльев вырезаны реальные боковые карманы по выпуклой оболочке полного
хода с зазором 0.035. Они имеют тёмную внутреннюю облицовку и наружную тонкую
обшивку с замкнутой кромкой входа. Верхняя часть трюма отделена от карманов.
Локально подрезаны нижние элементы боковой ниши, попадавшие в ход крыла.
Это необходимые изменения механизма, не новый общий дизайн/UV-проход.

## HP

Девять пилонов измерены по реальным полигонам weaponplate2: позиция — центр
квадрата, локальная +Y — его наружная нормаль. Главные пушки — HpWeapon02/03
по бокам кабины; HpWeapon01 — передняя площадка. Крыльевые HpTurret02/03
ориентированы вперёд и ограничены 15° внутрь / 60° наружу. HpTurret04/05
на кормовой полке ориентированы назад. HpThruster01/02 — строго боковые
кормовые пилоны, с выхлопом назад. Остальные корпусные служебные/резервные HP
сохранены и подогнаны по назначению; огни и нижние точки посажены лучами на
текущую поверхность. Три HpEngine стоят в центрах выходных срезов сопел.
DpPort/Star_eng и DpPort/Star_wing пока только ориентиры будущего разрушения.

## Проверки и неудачные промежуточные варианты

Простой поворот створок вокруг верхних продольных петель оказался неверным:
углублённая центральная часть профиля проходила через противоположную створку.
Он заменён предварительным разведением. Прямоугольные нижние торцы также
задевали плечо; вместо расширения отверстия добавлены скошенные торцы.
Ранняя облицовка кармана по двум крайним сечениям пересекала крыло между ними:
выпуклый объём меняет плоскости внутри диапазона. Итог использует все вершины
пересечения полупространств. Первая облицовка обрывалась глубже наружного борта,
что давало видимые просветы; она доведена до устья и получила наружную кожу.
Изолированные короткие каретки выглядели висящими: заменены скошенными опорами
до оси петли. Для их полного хода добавлены короткие посадочные пазы в плечах,
а не исключение реальных пересечений из проверки. Эти попытки — история,
не принятые пользователем варианты.

Проверены 41 положение крыльев и 41 положение створок: нет пересечений движущейся
обшивки с неподвижной моделью или с противоположной створкой/крылом. Собственные
соединения каретки и створки рассматриваются как шарнир. Лучи из трюма находят
пол и все внутренние стенки с правильной стороной. Нативные матрицы прочитанной
CMP совпадают с предложенной кинематикой, zero pose совпадает с концом посадки
и началом старта. Проверены CRC/VMesh, HP владельцы, нормали монтажных площадок,
ортонормальность HP, длины каналов и родители Cons. Для двух экспортов разные
свежие соли приватных 3DB/VMS. Семантические Object names и shared MAT сохранены.
Внешняя геометрия 82 объектов сохранена точно за исключением треугольников,
вырождающихся при переводе в обязательный float32. Отчёт перечисляет их отдельно;
это не упрощение поверхностей. UV конечны и не схлопнуты.

Blender сохранён и повторно открыт с упакованными текстурами, HP empties и
редактируемыми анимациями: 1 — полёт, 46 — база, 90 — полёт, 190 — трюм открыт,
290 — закрыт. Отдельная сцена BASE показывает нулевую native позу без actions.
Рендер: OptiX, NVIDIA GeForce RTX 5080. Осмотрены общие виды, открытый трюм и
крупный план кармана; численные проверки не означают художественного принятия.

## Ограничения и следующий старт

Это LOD0-прототип. Финальные LOD, SUR, damage caps и HUD wire не изготовлены.
Оборудование на HP не смонтировано: его зазоры, включая поворот орудий, ещё не
сертифицированы. Проверка движения дискретная, не непрерывное доказательство
для замкнутых объёмов. Следующий шаг — ревью CMP и выбранных анимаций/HP.
DATA, Pythonlancer, исходная CMP и shared MAT не изменялись. Новая MAT не создана.
Старый out сохранён целиком. Blend, controls и Markdown зарегистрированы
в локальном проектном архиве; это не off-disk backup, commit или push.
'''
    for path in (b.SOURCE/'geometry.json',OUT/'bw_pir_freighter_animated.cmp',OUT/'bw_pir_freighter_review_open.cmp',OUT/'bw_pir_freighter_bf28.blend',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    note+=f'\nВсего LOD0: {sum(manifest["exports"][0]["triangles"].values())} треугольников.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    table='# Bactrian CMP/01 — предложение хардпоинтов\n\nКоординаты в полётной позе: X поперёк, Y вверх, −Z нос.\n\n'
    table+='| HP | Владелец | X / Y / Z | Назначение / привязка |\n|---|---|---|---|\n'
    for h in sorted(hp,key=lambda h:h['name'].lower()):
        pos=' / '.join(f'{v:.4f}' for v in h['values']['Position'])
        table+=f'| {h["name"]} | {h["owner"]} | {pos} | {h.get("pad",h["method"])} |\n'
    (OUT/'hardpoints.md').write_text(table,encoding='utf8')
    labels=[('flight','Полёт'),('base','База — крылья убраны'),('flight_rear','Полёт с кормы'),('base_rear','База с кормы'),
        ('cargo_full','Две створки раскрыты'),('cargo_half','Промежуточное раскрытие'),('cargo_open','Пол и стенки трюма'),('receiver','Облицовка кармана крыла')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/01</title>
<style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан — пробная CMP/01</h1><p>56 HP. Крылья втягиваются одновременно; створки сначала приподнимаются и расходятся, затем раскрываются на 65°. LOD0, офлайн-прототип.</p>'''
    for name in ('bw_pir_freighter_animated.cmp','bw_pir_freighter_review_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html+=f'<p><a href="{name}">{OUT/name}</a></p>'
    html+='<div class="grid">'
    for name,label in labels:
        assert (OUT/(name+'.png')).exists()
        html+=f'<figure><img src="{name}.png"><figcaption>{label}</figcaption></figure>'
    html+='</div>'
    (OUT/'index.html').write_text(html,encoding='utf8')
    for path in (ROOT/'docs/ru/ship_design/model_work_experience.md',):
        text=path.read_text('utf8')
        if TITLE not in text:
            path.write_text(text+'\n\n'+note,encoding='utf8')
    lessons=ROOT/'docs/ru/ship_design/model_review_lessons.md'
    marker='## BF28 CMP/01 — механизм по полному ходу, 2 декабря 2026'
    text=lessons.read_text('utf8')
    if marker not in text:
        text+='\n\n'+marker+'''\n\nУглублённая крыша не равна плоским створкам: при повороте
провалившийся профиль может пройти через соседнюю створку. Сначала проверить
весь ход; при необходимости дать короткое разведение/подъём и скос нижних торцов.
Приёмный карман строить из полного swept hull, сохраняя внутренние вершины между
крайними сечениями. Труба по двум сечениям может пересечь движущуюся деталь.
Облицовка должна доходить до наружной поверхности и иметь наружную кожу/торец:
чистый collision test не обнаруживает видимый зазор вокруг заглублённого входа.
Проверять настоящую нулевую позу CMP без playback. Расставлять HP по реальным
полигонам монтажных квадратов; учитывать направление оружия на кормовых площадках.
Исторический controls не становится авторитетом текущей формы автоматически.
После разрешённой автоматической расстановки явно отметить новый источник и
оставить static flight CMP для будущих ручных поправок пользователя.
'''
        lessons.write_text(text,encoding='utf8')
    marker='**2 декабря: BF28 Бактриан CMP/01'
    intro=f'{marker} — пробная CMP, 56 HP, втягивание крыльев и двухступенчатое раскрытие трюма.** Офлайн. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for path in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        common.prepend(path,marker,intro)
    for name in ('selection.json','design_direction.json'):
        path=b.native.TOPIC/name;d=json.loads(path.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
                 model_status='offline_bf28_cmp_01_mechanism_review',scope='First current-form CMP; automatic HP and wing/cargo motion proposal.')
        if not any(h['stage']=='bf28_cmp_01' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_01',date='2026-12-02',request=d['scope']))
        save(path,d)
    agents=ROOT/'AGENTS.md';text=agents.read_text('utf8')
    marker='BF28 CMP/01, 2 December:'
    if marker not in text:
        text+='\n\n'+marker+''' current offline editable source is
out/ship_design/bw_family/freighter/prototypes/bf28_cmp_01. Geometry is based on
Bactrian/05, not the obsolete BF28/02 CMP. The user authorized automatic HP and
wing/cargo animation proposals. Preserve all 56 current HP (55 original names
plus HpHardware01), engine nozzle placements and wing ownership. Native zero
pose has stowed wings; two roof leaves lift/spread before rotating. Real wing
receiver and cargo hinge sockets are present. Read this stage README and
authoring_controls.json; inspect review_open.cmp for user changes before any
regeneration. It is LOD0-only and uninstalled, without final SUR/damage/wire.
This proposal is not final artistic or equipment-clearance acceptance.
'''
        agents.write_text(text,encoding='utf8')


def register():
    validation=json.loads((OUT/'validation.json').read_text('utf8'))
    assert validation['reopened'] and validation['blend_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert validation['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    check=json.loads((OUT/'native_check.json').read_text('utf8'))
    assert check['geometry_sha256']==validation['geometry_sha256']
    path=ROOT/'assets/design/retained_models.json';d=json.loads(path.read_text('utf8'))
    model=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    assert b.u.digest(ROOT/model['editable_scene']['path'])==model['editable_scene']['sha256']
    def row(path):
        return dict(path=path.relative_to(ROOT).as_posix(),sha256=b.u.digest(path),bytes=path.stat().st_size)
    if model['editable_scene']['path']!=row(OUT/'bw_pir_freighter_bf28.blend')['path']:
        model['previous_editable_scene']=model['editable_scene']
        model['previous_hardpoint_provenance']=model['hardpoint_provenance']
    model.update(editable_scene=row(OUT/'bw_pir_freighter_bf28.blend'),
        hardpoint_source=row(OUT/'authoring_controls.json'),hardpoint_provenance=row(OUT/'bw_pir_freighter_animated.cmp'),
        manual_review_cmp=row(OUT/'bw_pir_freighter_review_open.cmp'),status='active_uninstalled_bf28_cmp_01_review',
        notes='First current-form CMP; 56 automatically fitted HP; simultaneous wing sliders; lifting 65-degree roof leaves; LOD0 only. Native zero pose checked. No deployment.')
    save(path,d)


if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
