"""Evidence-bound journal and retained editable source registration."""
import json
import sys
import bw_freighter_final as d


def row(path):
    return dict(path=path.relative_to(d.ROOT).as_posix(),sha256=d.f.digest(path),bytes=path.stat().st_size)


def append(path,marker,text):
    before=path.read_text('utf8') if path.exists() else ''
    if marker not in before:path.write_text(before.rstrip()+'\n\n'+text.strip()+'\n',encoding='utf8')


def docs():
    build=d.read('build.json');validation=d.read('validation.json');blend=d.read('blend_check.json')
    assert build['cmp_sha256']==validation['cmp_sha256']==blend['cmp_sha256']
    installed=(d.OUT/'installation.json').exists()
    state='Файлы установлены и сверены по SHA256; исходники Pythonlancer обновлены.' if installed else 'Комплект проверен офлайн и подготовлен к явно разрешённой установке.'
    fractions={z:round(v['retained_plan_fraction']*100,1) for z,v in d.read('damage_geometry_check.json').items() if 'retained_plan_fraction' in v}
    text=f'''# BF28 Бактриан — финализация CMP/07, 3 декабря 2026

Пользователь принял текущую форму и прямо разрешил установку игровых файлов и обновление Pythonlancer.
{state} Художественное принятие относится к CMP/07; технические проверки не заменяют просмотр в игре.

## Исходники и сохранённые решения

Основа: `{d.prototype.OUT}`. Авторитет HP — текущий review_open,
SHA256 `14e5615aa7e908c6e93fa4fa7aa949264f401ee040a4ce62806fd369b5bc2fed`.
Все 59 HP сохранены, включая исправленные Contrail03/04 на Root, новые Contrail05/06 на crown,
двигательные точки у задних решёток, ориентации, оси и углы оружия. Уже принятую переднюю центровку не сдвигали повторно.
LOD0, материалы, UV, нормали и Cons/Animation сохранены. Нативная нулевая поза остаётся базовой;
крылья выдвигаются, створки поднимаются и расходятся вдоль корпуса без рельсов.

## Готовая модель

- LOD0 / LOD1 / LOD2: {build['lod_triangles']}; переключение 0 / 250 / 750 / 10000.
- Только существующие внешние `bw_pir_ships.mat` и `envmapbasic.mat`. Новый MAT или атлас не создавался.
- Пять независимых CollisionGroup: port/star wing, port/star engine, main_engine.
- Пять survivor-only damage 3DB, каждый с тремя LOD и своим SUR. Никаких group_dmg_*.
- Повреждения вырезаны из текущих целых частей. Крылья сохраняют {fractions} процентов площади
  без отогнутых полос. У двигателей остаются крепления, передняя обойма и рваная продольная полуоболочка.
- SUR содержит статическую полётную форму, пять отделяемых зон, 14 настоящих объёмов оборудования
  из исходного bw_freighter и заново рассчитанную оболочку щита HpMount. Единственный !fxd — Root.
- Wire имеет отдельные контуры корпуса, крыльев и трёх двигателей; на движущихся дочерних узлах он пустой.
- Все внутренние ресурсы CMP/3DB/VMS/wire получили свежую соль; semantic Object и HP не переименованы.

## Проверки и исправления этапа

Повторно разобраны финальные CMP, 3DB и SUR. Проверены 16-битные лимиты, CRC/ссылки/материалы,
точное сохранение LOD0 и HP, байты Cons/Animation, 243 положения движения, наследование отлома крыльев,
замкнутость и winding всех damage LOD. Сопоставлены текстурированные общие виды LOD и повреждённых сборок.
Blender сохранён и заново открыт: принятая анимация, отдельная сцена без playback, три экспортированных
LOD и пять сборок повреждений; текстуры упакованы. Рендер — OptiX, NVIDIA GeForce RTX 5080.

Первый запуск Blender не нашёл соседний модуль: в sys.path требуется tools/procedural_ships, а не только tools.
Старый квадратичный поиск T-junctions оказался слишком медленным; заменён локальным поиском KDTree.
Крыло нельзя считать замкнутым по одной внешней коже — нужно включить отдельные задники вырезов.
У повреждённого крепления двигателя UV-only разрезы создавали микротреугольники при сериализации.
Их устранили в связной геометрии до экспорта; контроль замкнутости выполнен на прочитанных 3DB, а не только BMesh.
Плоским фаскам для SUR добавлена толщина 0,01 в отдельных продольных секциях; это не визуальная деформация.
Первоначальный LOD2 на 6466 треугольников слишком агрессивно упростил двойной нос; он отклонён.
Для носа, двигателей и крыльев оставлено больше геометрии. Общий силуэт и нативные материалы сохранены.
Первое сохранение final Blend пропустило ещё не загруженные изображения: упаковка исправлена на чтение
исходных файлов, затем файл повторно открыт и проверен.

## Pythonlancer и установка

Отдельный SHIPARCH_TEMPLATE у PirateDromader; исходный bw_freighter.ini не меняется.
Изменяется только bw_freighter_pir, остальные 155 кораблей и прежние Simple неизменны.
Главный двигатель использует уже существующую bwfr.eng3 для здоровья. Прежний баланс и оборудование не менялись.
Добавлены пять Simple с внешним общим MAT. Публикуются 12 моделей/SUR в DATA и assets Pythonlancer.
Все записи DATA проходят через tools.data_folder.DataFolder. Общий MAT и активный shiparch.ini не меняются.
Пользователь запускает обычную генерацию Pythonlancer, чтобы применить новые LODranges и CollisionGroup.
Игра и FLServer не запускались. Не выдавать офлайн-проверку за игровой тест.

## Продолжение работы

Редактируемый финал: [{d.OUT/d.NAME}.blend]({(d.OUT/(d.NAME+'.blend')).as_posix()}).
Новые ручные HP править в [{d.OUT/(d.NAME+'_review_open.cmp')}]({(d.OUT/(d.NAME+'_review_open.cmp')).as_posix()})
и согласовывать перед следующим экспортом. Авторитет нативных контролов — authoring_controls.json.
Проверки: validation.json, damage_export_check.json, sur_check.json, blend_check.json,
pythonlancer_check.json; соль и private resources — build.json; установка — installation.json.
Сцены LOD и повреждений доступны как обычная редактируемая геометрия, а не только CMP/JSON.
Исходные out-прототипы и предыдущие бэкапы не удаляются. Архив использует whitelist; новые результаты — только Blend.
'''
    (d.OUT/'README.md').write_text(text,encoding='utf8')
    journal=d.ROOT/'docs/ru/ship_design/bw_freighter_final.md';journal.write_text(text,encoding='utf8')
    marker='## BF28 final — 3 декабря 2026'
    append(d.ROOT/'docs/ru/ship_design/model_work_experience.md',marker,marker+'\n\n'+text)
    append(d.ROOT/'docs/ru/ship_design/model_review_lessons.md',marker,marker+'''

Собирать целую поверхность вместе с задниками вырезов до boolean. Стыковать UV-only T-junctions
через KDTree. Замкнутость проверять после сериализации в 3DB: BMesh сам по себе недостаточен.
Не упрощать тонкий двойной нос тем же коэффициентом, что большие UV-разбитые плоскости корпуса.
Настоящие equipment hulls переносить по новым HP, сохраняя физического владельца. Тонким плоским
деталям SUR нужна ограниченная толщина, а не маркерный куб или общая выпуклая заглушка корабля.
Новые изображения упаковывать независимо от has_data; проверять сохранённый/reopened Blend.
''')
    images=['lod0','lod1','lod2','damage_port_wing','damage_star_wing','damage_port_engine','damage_star_engine','damage_main_engine']
    html='<!doctype html><meta charset="utf-8"><title>BF28 final</title><style>body{background:#20252a;color:#eee;font:18px sans-serif}img{width:100%;max-width:1100px}figure{margin:20px}</style><h1>BF28 — финальный комплект</h1>'
    for name in images:html+='<figure><figcaption>'+name+'</figcaption><a href="'+name+'.png"><img src="'+name+'.png"></a></figure>'
    (d.OUT/'index.html').write_text(html,encoding='utf8')


def register():
    path=d.ROOT/'assets/design/retained_models.json';data=json.loads(path.read_text('utf8'))
    model=next(m for m in data['models'] if m['model']==d.NAME)
    assert d.f.digest(d.ROOT/model['editable_scene']['path'])==model['editable_scene']['sha256']
    source=d.OUT/(d.NAME+'.blend');assert d.f.digest(source)==d.read('blend_check.json')['sha256']
    if model['editable_scene']['path']!=row(source)['path']:
        for key in ('editable_scene','hardpoint_source','hardpoint_provenance'):model['previous_'+key]=model[key]
    installed=(d.OUT/'installation.json').exists()
    model.update(editable_scene=row(source),hardpoint_source=row(d.OUT/'authoring_controls.json'),
        hardpoint_provenance=row(d.OUT/'authoring_animated.cmp'),manual_review_cmp=row(d.OUT/(d.NAME+'_review_open.cmp')),
        status='installed_bf28_cmp07_final' if installed else 'validated_bf28_cmp07_release',
        release_evidence=row(d.OUT/'installation.json' if installed else d.OUT/'validation.json'),
        notes='Accepted CMP07; 59 user HP; three native-texture LODs; five survivor damage assemblies. All editable in final Blend. Original out preserved.')
    d.prototype.native.dump(path,data)


def merge_pack():
    store=d.ROOT/'assets/design';probe=json.loads((store/'packed_ship_probe.json').read_text('utf8'))
    data=json.loads((store/'packed_ship_sources.json').read_text('utf8'))
    assert all(r['model']==d.NAME for r in probe['scenes'])
    keys={(r['model'],r['role']) for r in probe['scenes']}
    data['scenes']=[r for r in data['scenes'] if (r['model'],r['role']) not in keys]+probe['scenes']
    d.prototype.native.dump(store/'packed_ship_sources.json',data)


def installed_notes():
    receipt=d.read('installation.json');assert receipt['installed_hashes_verified']
    marker='## BF28 — установка финального комплекта 3 декабря 2026'
    note=marker+f'''

По прямому разрешению пользователя установлены 12 файлов CMP/SUR/3DB в
`{receipt['game_directory']}` и зеркальные assets Pythonlancer. Применены отдельный
шаблон bw_pir_freighter.ini и SHIPARCH_TEMPLATE у PirateDromader. Генерация из уже
применённых исходников побайтно совпала с проверенным staged-результатом.
Все 12 игровых файлов и копии исходных assets сверены по SHA256. Активный shiparch.ini,
общий BW MAT и envmapbasic.mat остались неизменны. Для новых параметров LOD и пятой
группы разрушения пользователь выполняет обычный билд Pythonlancer. Игру не запускали.

Удалены только новые промежуточные бинарники этого релиза после проверки установки.
Исходные out, старые прототипы/бэкапы, рабочий Blender и review CMP сохранены.
Доказательства: [{d.OUT/'installation.json'}]({(d.OUT/'installation.json').as_posix()})
и source_readback.json. Рабочий финал выбран в retained_models, содержит все LOD и пять
повреждённых сборок как редактируемую Blender-геометрию.
'''
    for path in (d.OUT/'README.md',d.ROOT/'docs/ru/ship_design/bw_freighter_final.md',
                 d.ROOT/'docs/ru/ship_design/model_work_experience.md'):
        append(path,marker,note)
    marker='BF28 final installation, 3 December 2026:'
    append(d.ROOT/'AGENTS.md',marker,'''BF28 final installation, 3 December 2026: user accepted CMP07 and explicitly
authorized this game installation and Pythonlancer update. Current final source:
out/ship_design/bw_family/freighter/bw_pir_freighter/bw_pir_freighter.blend.
It contains the accepted animated source, static native base scene, all three
exported LODs (42585/14629/7539 triangles) and five editable survivor assemblies.
Preserve all 59 user HP, Contrail03/04 Root and Contrail05/06 crown, exact native
animation and forward origin. Check current final review_open before new export.
Five destruction groups: two wing parents with moving child wings, two side
engines, independent main_engine; DpMainEngine01 was already present. Survivor
caps only, shared BW MAT unchanged, no new material library. Actual equipment
hulls and HpMount shield were rebuilt. Installed 12 files into DATA and matching
Pythonlancer assets; source template/class updated. See installation.json and
source_readback.json. Active shiparch.ini was NOT changed: normal user build
must emit the new LOD ranges and five CollisionGroups. No game launch.
This completed authorization does not permit future unrelated installations.
The final Blend includes the damage/LOD geometry missing from the old hold_repair
scene, so a separate auxiliary freighter Blend is no longer necessary.
''')


def archive_notes():
    receipt=d.read('installation.json')
    assert receipt['installed_hashes_verified']
    for name in ('selection.json','design_direction.json'):
        path=d.OUT.parent/name
        data=json.loads(path.read_text('utf8'))
        data.update(current_prototype=d.OUT.as_posix(),model_status='installed_bf28_cmp07_final',
            current_stage_notes=(d.OUT/'README.md').as_posix(),
            installation_authorized=True,installation_authorization_date='2026-12-03',
            installation_evidence=(d.OUT/'installation.json').as_posix(),
            active_ini_update='Normal user Pythonlancer build pending')
        history=data.setdefault('local_review_history',[])
        if not any(r.get('stage')=='bf28_final' for r in history):
            history.append(dict(stage='bf28_final',date='2026-12-03',
                request='Accepted CMP07; three LODs, five damage groups, game assets installed and Pythonlancer sources updated'))
        d.prototype.native.dump(path,data)
    packed=json.loads((d.ROOT/'assets/design/packed_ship_sources.json').read_text('utf8'))
    scene=next(r for r in packed['scenes'] if r['model']==d.NAME and r['role']=='main')
    marker='## BF28 — сохранение финального исходника 3 декабря 2026'
    note=marker+f'''

Финальный установленный исходник выбран в retained_models.json. Упакованная копия
Blender повторно открыта: геометрия, UV, нормали, rig, анимация и использованные
пиксели текстур совпали с рабочим файлом. Архивный SHA256: `{scene['sha256']}`.
Файл: [D:\\work\\Freelancer-Decomp\\assets\\design\\files\\out\\ship_design\\source_preservation\\blender\\bw_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_freighter.blend).
Вся геометрия LOD и пяти повреждённых сборок находится в этом редактируемом Blender.
Это локальное проектное хранение; внешняя копия или Git-публикация не выполнялись.
'''
    for path in (d.OUT/'README.md',d.ROOT/'docs/ru/ship_design/bw_freighter_final.md',
                 d.ROOT/'docs/ru/ship_design/model_work_experience.md'):
        append(path,marker,note)


if __name__=='__main__':
    {'docs':docs,'register':register,'merge-pack':merge_pack,'installed-notes':installed_notes,
     'archive-notes':archive_notes}[sys.argv[1]]()
