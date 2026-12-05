"""Journal, offline review links and explicit editable-source registration."""
import json
import sys
import bw_freighter_bactrian_cmp_02 as b
import bw_freighter_bf28_forebody_04_record as common

ROOT,OUT=b.ROOT,b.OUT
TITLE='# BF28 — Бактриан CMP/02: раздвижной трюм и отдельный главный двигатель'


def row(path):
    return dict(path=path.relative_to(ROOT).as_posix(),sha256=b.u.digest(path),bytes=path.stat().st_size)


def docs():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    motion=json.loads((OUT/'motion_check.json').read_text('utf8'))
    hp=json.loads((OUT/'hardpoint_proposal.json').read_text('utf8'))
    note=TITLE+'''

2 декабря 2026. Офлайн-правка CMP/01 по пользовательскому ревью. Подъём створок
понравился; их поворот отвергнут в пользу бокового сдвига. Пользователь указал
просветы внутри, короткие висящие направляющие, светлый дефект на диагонали,
попросил графитовую UV выступающей рамы и самостоятельный главный двигатель.
Новое художественное принятие ещё не получено.

## Авторитет хардпоинтов

Перед работой закреплена отредактированная пользователем CMP/01 review_open,
SHA256 1f0bd961f6ea107cd84fff1a62952f9ec148f95ea72c603256f5c834cdb21c61.
Оригинал не перезаписан. Изменены семь HP: HpMine01, HpCM01, HpMount,
HpShield01, HpWeapon01, HpWeapon04, HpTurret01. Приняты все 56 пользовательских
HP, включая владельцев мины/CM на отдельных двигателях, ориентации, Min/Max
и остальные бинарные значения. Автоматическая расстановка CMP/01 не запускалась.
Пользовательские controls сохранены и упакованы отдельным архивным checkpoint
до смены выбранной Blender-сцены.

HpTurret01 перенесён с упразднённого boards на Root с точным сохранением
мировой матрицы. HpEngine03, HpEngineGlow, HpRunningLight07 и HpContrail03
теперь принадлежат main_engine; их значения тоже побайтно сохранены, поскольку
новая локальная система совпадает с прежней. Добавлен только DpMainEngine01
на принимающей переборке Root. Итого 57 HP; это не автоматическое изменение
пользовательских монтажных координат.

## Трюм и направляющие

Начальные 0.6 секунды сохранены: по 0.42 вверх и наружу. Затем каждая створка
уходит ещё на 1.0 в свою сторону, без вращения. Общая длительность 3.333333 с,
native имя Sc_open baydoor. Вместо Rev теперь дочерние Pris на поднимающихся
каретках. Нулевая поза закрытая; прежние крыльевые каналы, задержка старта и
втягивание на 2.15 сохранены.

Четыре поперечные рельсы проходят вдоль полного хода башмаков. У них настоящие
диагональные телескопические опоры с полой неподвижной втулкой, а у створок —
П-образные захваты. На полном подъёме остаётся более 0.12 перекрытия поршня
со втулкой; башмак всегда охватывает 0.28 длины рельса. В плечах вырезано
только отверстие под внутренний канал втулки. Его окружает сама втулка;
старые прорези коротких шарниров восстановлены из /05.

Вместо прежних неполных стенок — связанная внутренняя оболочка: пол Y=2.50,
четыре переборки до профиля горбов, толщина и верхний край, соединённый с плечом.
Створки получили непрерывную нижнюю обшивку и торцы; верхние панели и их ниши
сохранены. Подрезка нижнего наружного края позволяет пройти первоначальный
диагональный подъём. Торцевые переборки стоят снаружи габарита движущихся торцов.
Материал внутри — существующий тёмный panel256, отдельная MAT не создана.

## Боковая рама

Диагностический вид с одноцветными материалами не выявил пересекающихся
оболочек на отмеченной диагонали. Светлая полоска возникала на узкой грани
из-за несогласованных UV-проекций. Теперь у неё непрерывная карта по физической
длине диагонали. Выступающий периметр верхнего поля и короткая нисходящая
ветка получили существующий b04_review_graphite, как боковой пояс.
Сохранены recess depths и общий силуэт; это локальная UV/материальная правка.
Проверены текстурированные крупные планы обоих бортов.

## Главный двигатель и boards

main_engine — самостоятельный неподвижный компонент CMP с собственным мешем,
двигательными HP и закрытой монтажной гранью. Стык находится на Z=8.17.
Удалена скрытая передняя часть прежнего моторного кожуха, заходившая внутрь
корпуса. Старый корпусной задник на том же месте заменён одной утопленной
принимающей переборкой. Вторая оболочка двигателя за снятой деталью не остаётся.
Боковые двигатели, их крепления и пользовательские HP неизменны.

bw_boards_lod1 больше нет в Cmpnd: нижняя обшивка относится к Root.
Верхние боковые рамы относятся к неподвижной части bf28_crown_lod1, вместе
с плечами. Это реальная разбивка корпуса, позволяющая сохранить ограничение
16-битных индексов VMesh без самостоятельной фиктивной детали boards.
Разделение готовит главный двигатель под CollisionGroup; окончательные
damage caps, SUR и игровая конфигурация относятся к следующему этапу.
Снимок без двигателя показывает целую монтажную переборку, не damage-модель.

## Проверки и промежуточные ошибки

Первый вариант внутренних торцов совпадал с плоскостью переборок и пересекался
в начале хода; переборки вынесены на 0.015 за край створки. Диагональные поршни
проходили через плечо: выполнены реальные отверстия внутри габарита втулок,
а не исключены эти пересечения из проверки. У нижнего края сохранён фасетный
скос; прямоугольная толщина мешала начальному подъёму.

Прочитаны все экспортированные CMP: 56 пользовательских деревьев HP побайтно
равны закреплённому источнику, владельцы согласованы. Нативные матрицы проверены
в 81 фазе; вращение створок отсутствует. Нулевая поза без проигрывания совпадает
с базой. Blender проверяет 81 положение каждого механизма, настоящие пересечения
со всеми неподвижными поверхностями и с соседней створкой: неожиданных контактов
нет. Дополнительно лучами проверены пол/стенки по высоте и низ каждой створки,
а также перекрытие башмаков/рельсов и поршней/втулок на полном ходе.

Свежие соли приватных 3DB/VMS у каждого экспорта; семантические имена компонентов
и внешние shared MAT identities сохранены. Геометрия/UV прочитаны обратно из CMP.
Blender сохранён и повторно открыт, текстуры упакованы, HP и анимации редактируемы.
OptiX / NVIDIA GeForce RTX 5080. Крупные планы трюма, обеих рам и снятого двигателя
просмотрены; технические проверки не заменяют пользовательское принятие дизайна.

## Ограничения и следующий старт

Это LOD0-прототип. Финальные LOD, SUR, раны разрушения и HUD wire ещё не сделаны.
Оборудование не смонтировано: полный ход орудий и габариты нагруженных HP не
сертифицированы. Пересечения проверены дискретно, не непрерывным доказательством.
DATA, Pythonlancer, исходная пользовательская CMP и общий MAT не изменялись.

Для анимаций — bw_pir_freighter_animated.cmp. Для новой ручной правки HP —
bw_pir_freighter_review_open.cmp: крылья в полёте, трюм закрыт.
bw_pir_freighter_review_bay_open.cmp показывает открытый трюм без playback.
Проверять новые пользовательские изменения в review_open перед любой регенерацией.
Текущий Blend — редактируемый источник; controls, provenance и весь опыт сохранены
в локальном проектном архиве. Это не внешний backup, не commit и не push.
'''
    note+=f'\nLOD0: {manifest["exports"][0]["triangles"]}.\n'
    note+=f'\nПроверено внутренних лучей: {len(motion["cargo_inward_rays"])}; нижних поверхностей створок: {len(motion["leaf_underside_rays"])}.\n'
    for path in (b.USER,OUT/'bw_pir_freighter_animated.cmp',OUT/'bw_pir_freighter_review_open.cmp',OUT/'bw_pir_freighter_review_bay_open.cmp',OUT/'bw_pir_freighter_bf28.blend',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{b.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    p=ROOT/'docs/ru/ship_design/model_work_experience.md'
    text=p.read_text('utf8')
    if TITLE not in text:
        p.write_text(text+'\n\n'+note,encoding='utf8')
    p=ROOT/'docs/ru/ship_design/model_review_lessons.md';text=p.read_text('utf8')
    marker='## BF28 CMP/02 — рельсы, внутренние торцы и ручные HP, 2 декабря 2026'
    if marker not in text:
        p.write_text(text+'\n\n'+marker+'''

Закреплять все пользовательские HP до перестройки Cmpnd; сравнивать исходные
байты, не только приблизительные координаты. Перенос в другую деталь допустим
с сохранением мировой матрицы и явным журналом владельцев. Старый boards не
означает самостоятельный конструктивный узел. Главный двигатель должен иметь
собственную обшивку/HP и явный стык, без дублирующей старой базы внутри корпуса.

Проверка нескольких лучей по середине трюма не ловит отверстия у верхнего края
и торцов. Нужны высокие, угловые лучи, низ створок и текстурированный низкий ракурс.
Рельс должен сохранять реальное перекрытие с башмаком на полном ходе. Телескоп
нуждается в полой втулке и отверстии в плечевой обшивке, а не в скрытом пересечении.
Совпадающая плоскость торца створки и неподвижной переборки — это пересечение;
следует разнести их, сохранив закрытый внешний край. У двухступенчатого сдвига
проверять диагональный подъём отдельно от горизонтального хода.

Светлая полоса может быть ошибкой UV-проекции, даже когда рёбра геометрии сведены.
Диагностика одноцветных частей отличает разрыв текстуры от пересечения оболочек.
UV узкой грани вести по полной диагонали; выбранный тёмный материал переносить
на связанный выступ целиком, включая короткую ветку в месте соединения рам.
''',encoding='utf8')
    intro=f'**2 декабря: BF28 CMP/02 — пользовательские HP, раздвижной трюм, длинные рельсы, графитовая рама и main_engine.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for p in (b.native.TOPIC/'README.md',ROOT/'docs/ru/design_sources.md',ROOT/'docs/ru/ship_design/README.md'):
        common.prepend(p,'**2 декабря: BF28 CMP/02',intro)
    for name in ('selection.json','design_direction.json'):
        p=b.native.TOPIC/name;d=json.loads(p.read_text('utf8'))
        d.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),model_status='offline_bf28_cmp_02_review',scope='User HP preserved; translating cargo, longer rails, dark frame and independent main engine')
        if not any(h['stage']=='bf28_cmp_02' for h in d['local_review_history']):
            d['local_review_history'].append(dict(stage='bf28_cmp_02',date='2026-12-02',request=d['scope']))
        b.native.dump(p,d)
    table='# CMP/02 — сохранённые пользовательские хардпоинты\n\nВсе 56 исходных HP сохранены побайтно. Добавлен DpMainEngine01. Координаты в полёте: X поперёк, Y вверх, −Z нос.\n\n| HP | Владелец | X / Y / Z |\n|---|---|---|\n'
    for h in sorted(hp,key=lambda h:h['name'].lower()):
        pos=' / '.join(f'{v:.5f}' for v in h['values']['Position'])
        table+=f'| {h["name"]} | {h["owner"]} | {pos} |\n'
    (OUT/'hardpoints.md').write_text(table,encoding='utf8')
    labels=[('flight','Полёт'),('base','База без проигрывания'),('cargo_full','Открытый трюм'),('cargo_half','Промежуточный ход'),('cargo_open','Пол и переборки'),('cargo_low','Створки и длинные направляющие'),('side_frame','Левая графитовая рама'),('starboard_frame','Правая рама'),('flight_rear','Корма'),('main_engine_removed','main_engine скрыт: монтажная переборка, не damage cap')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан CMP/02</title><style>body{background:#24292f;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}figure{background:#333a42;margin:0}figcaption{padding:12px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style><h1>Бактриан CMP/02</h1><p>Ваши 56 HP сохранены. Подъём, затем боковое раздвижение створок. Отдельный main_engine. LOD0, офлайн-прототип.</p>'''
    for name in ('bw_pir_freighter_animated.cmp','bw_pir_freighter_review_open.cmp','bw_pir_freighter_review_bay_open.cmp','bw_pir_freighter_bf28.blend','hardpoints.md','README.md'):
        html+=f'<p><a href="{name}">{OUT/name}</a></p>'
    html+='<div class="grid">'
    for name,label in labels:
        assert (OUT/(name+'.png')).exists()
        html+=f'<figure><img src="{name}.png"><figcaption>{label}</figcaption></figure>'
    (OUT/'index.html').write_text(html+'</div>',encoding='utf8')
    p=ROOT/'AGENTS.md';text=p.read_text('utf8');marker='BF28 CMP/02, 2 December:'
    if marker not in text:
        p.write_text(text+'\n\n'+marker+''' current offline editable prototype is
out/ship_design/bw_family/freighter/prototypes/bf28_cmp_02. This supersedes CMP/01
cargo rotation: retain its initial 0.42 up/out lift, then translate each leaf
1.0 outward without rotation. Four long rails have hollow fixed sleeves and
real swept openings; the hold has continuous inward walls and leaf undersides.
All 56 user HP from pinned source/user_review_open.cmp are byte-exact. Seven were
edited by the user; never refit them from old pylon centers. DpMainEngine01 is new.
main_engine is independent, with its own Engine03/Glow/RunningLight07/Contrail03.
boards is removed: its hull belongs to Root, its HpTurret01 world matrix preserved.
The engine begins at Z=8.17; remove the obsolete buried motor front shell and old
hull rear cap. Raised upper flank frame/branch use existing b04_review_graphite.
Check CMP/02 review_open for further user edits before regeneration. Static
review_bay_open shows the hold without playback. LOD0 prototype, no final LOD,
SUR, damage caps or deployment. Read the stage README and authoring_controls.
''',encoding='utf8')


def register():
    v=json.loads((OUT/'validation.json').read_text('utf8'))
    assert v['reopened'] and v['blend_sha256']==b.u.digest(OUT/'bw_pir_freighter_bf28.blend')
    assert v['geometry_sha256']==b.u.digest(OUT/'geometry.json')
    assert not json.loads((OUT/'motion_check.json').read_text('utf8'))['contacts']
    p=ROOT/'assets/design/retained_models.json';d=json.loads(p.read_text('utf8'))
    m=next(m for m in d['models'] if m['model']=='bw_pir_freighter')
    assert b.u.digest(ROOT/m['editable_scene']['path'])==m['editable_scene']['sha256']
    if m['editable_scene']['path']!=row(OUT/'bw_pir_freighter_bf28.blend')['path']:
        m['previous_editable_scene']=m['editable_scene']
        m['previous_hardpoint_provenance']=m['hardpoint_provenance']
    m.update(editable_scene=row(OUT/'bw_pir_freighter_bf28.blend'),hardpoint_source=row(OUT/'authoring_controls.json'),
        hardpoint_provenance=row(OUT/'bw_pir_freighter_animated.cmp'),manual_review_cmp=row(OUT/'bw_pir_freighter_review_open.cmp'),
        pinned_user_hp_source=row(b.USER),status='active_uninstalled_bf28_cmp_02_review',
        notes='56 user HP byte-exact; one main engine damage receiver. Cargo lift then lateral slide. Main engine independent; boards removed. Offline LOD0 only.')
    b.native.dump(p,d)


if __name__=='__main__':
    register() if '--register' in sys.argv else docs()
