"""Readback clearance checks and the offline SCALE02 review package."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import depot_terminal_scale as build
from depot_terminal_lod_reference import write

OUT = build.OUT
ROOT = build.wire.ROOT


def link(path, label=None):
    return f'[{label or str(path)}]({path.as_posix()})'


def main():
    manifest = json.loads((OUT / 'manifest.json').read_text('utf8'))
    levels, _ = build.read_levels(Path(manifest['cmp']))
    reference = json.loads((build.wire.TOPIC / 'analysis/lod_reference/outpost_lod0.json').read_text('utf8'))['groups']
    old = []
    for g in reference:
        a = np.array(g['corners'])
        mask = ((a[:,:,1] < -38) & (abs(a[:,:,0]) < 70) & (abs(a[:,:,2]) < 60)).all(1)
        old.extend(a[mask].reshape(-1, 8))
    old = np.array(old)
    lo, hi = old[:,:3].min(0), old[:,:3].max(0)
    old[:,0] -= (lo[0]+hi[0])/2
    old[:,2] -= (lo[2]+hi[2])/2
    old[:,1] -= hi[1]
    native_scale = build.LOWER_SCALE * 26 / 115.3925666809082
    old[:,:3] *= native_scale
    old[:,1] += build.LOWER_TOP
    actual = np.concatenate([g['corners'].reshape(-1,8) for g in levels[0] if g['part']=='lower_tower'])
    distance = cKDTree(old[:,[0,1,2,6,7]]).query(actual[:,[0,1,2,6,7]])[0].max()
    normal_distance = cKDTree(old).query(actual)[0].max()
    assert len(actual)==len(old)==1012*3 and distance < .00008
    assert normal_distance < .001  # Small inherited Blender normal quantization.
    routes = json.loads((OUT / 'container_routes.json').read_text('utf8'))
    root = np.concatenate([g['corners'][...,:3] for g in levels[0] if g['part']=='Root'])
    floors = root[np.max(abs(root[:,:,1]-routes['floor_y']),axis=1)<.0001]
    checks = []
    length, height, width = 30.068431854248047, 9.959045886993408, 9.959041595458984
    for route in routes['routes']:
        x,y,z = route['bottom_position']
        q = floors[(np.sign(floors[:,:,0].mean(1))==np.sign(x)) &
                   (abs(floors[:,:,2]-z).max(1)<6.58)]
        low, high = q.min((0,1)), q.max((0,1))
        margin = [min(x-length/2-low[0],high[0]-x-length/2),
                  min(z-width/2-low[2],high[2]-z-width/2)]
        clearance = y-height/2-high[1]
        assert min(margin)>1.5 and abs(clearance-.12)<.0001
        hidden = route['hidden_position']
        assert hidden[0]==0 and hidden[1:]==[y,z]
        assert length/2<21 and y-height/2>-30 and y+height/2<0
        checks.append(dict(receiver=route['receiver'], floor_bounds=[low,high],
                           longitudinal_clearance_each_side=margin[0], transverse_clearance_each_side=margin[1],
                           bottom_clearance=clearance, hidden_center_in_solid_spine=True))
    report = dict(cmp_sha256=manifest['cmp_sha256'], lower_native_triangles=1012,
                  lower_native_geometry_uv_max_error=float(distance), inherited_normal_error=float(normal_distance), lower_native_scale=native_scale,
                  containers_native_size=[length,height,width], bays=checks, shared_mat_not_written_by_stage=True)
    write(OUT / 'clearance_check.json', report)
    # Actual decoded CMP wire, compared to the native outpost at HUD scale.
    donor = build.source.DATA / 'solar/dockable/trading_outpost_lod.cmp'
    _, nodes = build.source.mesh.read_tree(donor.read_bytes())
    reference_wire = build.wire.decode_wire(nodes)
    _, nodes = build.source.mesh.read_tree(Path(manifest['cmp']).read_bytes())
    build.wire.OUT = OUT
    build.wire.preview(reference_wire, build.wire.decode_wire(nodes))
    native = json.loads((OUT / 'native_loader_check.json').read_text('utf8'))
    dll = build.source.DATA.parent / 'bin/RendComp.dll'
    native['dlls']['RendComp.dll'] = dict(path=str(dll), sha256=build.source.sha(dll))
    native['wire_check_scope'] = 'Native IVMeshWire through QueryEngineComponent(archetype); no RenderManager/window/game'
    write(OUT / 'native_loader_check.json', native)
    shared = build.source.DATA / 'solar/solar_mat_dockable02.mat'
    _, current_nodes = build.source.mesh.read_tree(shared.read_bytes())
    _, test_nodes = build.source.mesh.read_tree((OUT / 'assets/depot_terminal_lod_test.mat').read_bytes())
    current_flat = {p.lower():n.blob for p,n in build.source.mesh.walk(current_nodes)}
    assert all(current_flat.get(p.lower())==n.blob for p,n in build.source.mesh.walk(test_nodes) if n.blob)
    materials = build.source.audit.material_table([shared, build.source.DATA / 'solar/solar_mat_misc01.mat', build.source.DATA / 'fx/envmapbasic.mat'])
    used = {g['material'] for groups in levels.values() for g in groups}
    assert used <= materials.keys() and all(materials[k]['image'] is not None for k in used)
    write(OUT / 'material_check.json', dict(shared_path=str(shared), shared_sha256=build.source.sha(shared),
          current_shared_already_contains_exact_test_atlas=True, all_materials_and_textures_resolved=True,
          materials=len(used), shared_mat_not_written=True))
    rows = '\n'.join(f"| {r['receiver']} | {r['bottom']} | {r['hidden']} | "
                     + ', '.join(f'{v:.4f}' for v in r['bottom_position']) + ' | '
                     + ', '.join(f'{v:.4f}' for v in r['hidden_position']) + ' |' for r in routes['routes'])
    text = f'''# DT16 SCALE02 — нижний модуль ×2 от WIRE01, корпус +20%, маршруты контейнеров

4 декабря 2026. Только офлайн-результат, художественная оценка ожидается.

## Файлы

- Галерея: {link(OUT / 'index.html')}.
- CMP: {link(OUT / 'assets/depot_terminal.cmp')}.
- Обновлённый SUR: {link(OUT / 'assets/depot_terminal.sur')}.
- Тестовый MAT: {link(OUT / 'assets/depot_terminal_lod_test.mat')}.
- Рабочий Blender: {link(Path(manifest['source']['working_blend']))}.
- Координаты маршрутов: {link(OUT / 'container_routes.json')}.

## Изменения и источники

Источник — WIRE01 CMP `f526369a…` и Blend `f22dcb14…`; перед заменой проверены
их полные SHA256. Перед поправкой прочитан пользовательский файл
`D:\\Games\\FL_MOD\\DATA\\solar\\DOCKABLE\\depot_terminal.cmp`: он точно совпал
с SCALE01 `0c583f78…`, включая все 70 HP. Ручных отличий нет.
Пользователь подтвердил, что вайрфрейм работает: раньше смотрел другой файл.
Схема 149 линий сохранена; изменён только размер контура нижнего модуля.
В DATA эта стадия ничего не записывает; SCALE01 оставлен целиком.

Корпус, ячейки, верхняя башня и доковые узлы увеличены равномерно ×1.2.
Контейнеры сохранены в исходном размере. Теперь ячейка около 38.00 × 13.15 м
при контейнере 30.07 × 9.96 м: запас с каждой стороны около 3.97 и 1.60 м.
Пользователь отверг родной размер 1:1 в SCALE01 как слишком крупный и уточнил:
**вдвое больше прежней уменьшенной версии по всем осям**, а не только выше.
Нижний модуль теперь ×2 относительно WIRE01, то есть 0.4506356 от native outpost:
**52.000 × 125.334 × 44.865 м**. Это весь выбранный нижний элемент со шпилем.
Его 1012 треугольников, UV и нормали сверены
с исходным trading_outpost; максимальная ошибка {distance:.8f} м.
Нормали сохраняют небольшое прежнее отклонение Blender от донора (<0.001);
это не новая правка нормалей в SCALE02.
Верх шейки установлен на Y=−30, с заходом в корпус. На дальних родных LOD
короткий срез шейки продолжен до этого стыка, чтобы не было щели.

На передних створках только участок STANUMS с цифрой 2 заменён соседним
участком 1 (U−0.25), во всех четырёх LOD. Остальные части STANUMS не сдвигались.
На заднем доке осталась 2. Остальные UV сохранены. Размеры тайлов остаются
пропорциональными геометрии, растяжения одной оси не добавлено.
Существующий LOD-атлас подходит: корпус и каждая башня имеют отдельные
проекционные области, и каждая изменена равномерно. Створки не входят в атлас.
Тестовый MAT — точная копия явно запрошенного WIRE01 MAT; новых материалов нет.
При финальной проверке текущий shared solar MAT уже содержит точные узлы
этого материала и атласа. Его SHA256 отличается от старого WIRE01 baseline,
поэтому не следует считать старый hash актуальным или восстанавливать библиотеку.
Все материалы четырёх LOD разрешены через текущие shared библиотеки;
подробности в material_check.json. Эта стадия shared MAT не записывает.

Четыре LOD: **11171 / 7237 / 2142 / 520** треугольников, 11 semantic частей.
Свежая соль private 3db/vms/wire: `{manifest['salt']}`; mapping в manifest.json.
Все прежние HP перенесены ×1.2, ориентации сохранены. Ход двух независимых
доковых клипов теперь ±15.6 м за 80/24 с; обратное закрытие проверено.
SUR перестроен по новым размерам каждой части, Root не содержит неподвижных
дубликатов створок. Прежние out, shared MAT, INI и Pythonlancer не менялись.

## Точки контейнеров

Добавлены **24 Fixed HP**, по два для каждого из 12 мест. Всего теперь 70 HP.
`HpReceiveNN_bottom` — геометрический центр контейнера в нижнем положении:
пол Y=−21.6, центр Y=−16.500477, зазор под контейнером 0.12 м.
Это не точка касания пола и не equipment HpConnect.
`HpReceiveNN_hidden` — тот же Y/Z, но X=0 внутри центральной стенки.
У противоположных ячеек координаты скрытых точек совпадают, ориентации разные:
локальный +Z направлен внутрь. Для вылета путь hidden → bottom → entry,
для приёма entry → bottom → hidden. Entry с Y=16.8 записан в container_routes.json.
Номера 01–06 идут по X−, 07–12 по X+, от переднего края к башне.
Прежние HpReceive и черновые HpCargoIn/Out оставлены как масштабированные
старые контролы; для новых маршрутов используйте именно суффиксы bottom/hidden.

| Приём | Нижняя точка | Скрытая точка | XYZ внизу | XYZ внутри |
|---|---|---|---|---|
{rows}

Точки задают будущий маршрут, сама игровая доставка/очередь контейнеров не
реализована. Контейнер условно входит в сплошную стенку, как согласовано ранее;
реального внутреннего канала нет. Для equipment нужно компенсировать родной
HpConnect контейнера, а runtime должен управлять видимостью и столкновениями.

## Проверки и ограничения

Native EngBase/Hardpoint загрузили все 11 частей и 70 HP. Оба дока проверены
закрытыми, наполовину открытыми, открытыми и после обратного хода. Common/IVP
загрузил все SUR части. Native RendComp/IVMeshWire разрешил backing VMesh и
149 линий: Root 42, верхняя башня 65, нижняя 42. Контуры не содержат отсеков,
панельной нарезки или мелких деталей. Проверка не создаёт окно и не запускает игру.

Первый вариант расширенного standalone-проверяющего кода упал при QueryInstance:
в нём отсутствует глобальный RenderManager/G_Engine. Исправлен сам проверяющий
код: QueryEngineComponent по archetype получает тот же IVMeshWire без renderer.
После исправления native загрузка/индексы/координаты прошли проверку.
Первый запуск Blender-проверки остановился из-за отсутствия scipy в Blender;
заменён на встроенный mathutils.KDTree, зависимости не устанавливались.

Рабочий Blend сохранён и открыт повторно. Все четыре LOD сверены с CMP по
позициям, UV, материалам и числу треугольников. Есть редактируемая сцена HUD,
packed текстуры, текущие controls и маршруты. Пять превью созданы на OptiX
RTX 5080. В этом проходе инструмент просмотра изображений отклонил выдачу
картинок из-за лимита сессии; прямой визуальный просмотр новых рендеров агентом
не состоялся. Численные проверки не заменяют пользовательскую оценку масштаба.
Исправленный размер нижнего модуля ожидает визуального одобрения.

CMP SHA256: `{manifest['cmp_sha256']}`.
SUR SHA256: `{manifest['sur']['sha256']}`.
Архив/snapshot не создавался. Установки и запуска игры не было.
Следующая точка продолжения — этот CMP и рабочий Blend; перед новым экспортом
ещё раз сверить пользовательские HP и текущий installed файл.
'''
    (OUT / 'README.md').write_text(text, encoding='utf8')
    pictures = [('whole.png','Нижний модуль ×2 относительно WIRE01'), ('base.png','Корпус +20%; контейнеры исходного размера'),
                ('front_dock_1.png','Передний док 1'), ('rear_dock_2.png','Задний док 2'),
                ('lower_join.png','Стык нижнего модуля'), ('wire_comparison.png','Контуры CMP и родной trading_outpost')]
    html = '<!doctype html><meta charset="utf-8"><title>DT16 SCALE02</title><style>body{background:#15202b;color:#e5edf5;font:18px Arial;margin:24px}img{max-width:100%;display:block}a{color:#8ed4ff}figure{margin:30px 0}</style>'
    html += '<h1>DT16 SCALE02</h1><p>Корпус +20% · контейнеры 1:1 · нижний модуль ×2 от WIRE01 · 70 HP · 149 линий HUD · офлайн</p>'
    html += ''.join(f'<p><a href="{(OUT / p).as_uri()}">{OUT / p}</a></p>' for p in ['README.md','assets/depot_terminal.cmp','assets/depot_terminal.sur','assets/depot_terminal_lod_test.mat','depot_terminal_scaled.blend'])
    html += ''.join(f'<figure><figcaption>{label}</figcaption><a href="{(OUT/file).as_uri()}"><img src="{(OUT/file).as_uri()}"></a></figure>' for file,label in pictures)
    (OUT / 'index.html').write_text(html, encoding='utf8')
    journal = ROOT / 'docs/ru/ship_design/model_work_experience.md'
    entry = f'''## 4 декабря: DT16 SCALE02 — поправка размера нижнего модуля, wire подтверждён пользователем

По запросу корпус/ячейки увеличены ×1.2, контейнеры оставлены 1:1; ячейка
38.00×13.15 м, запас с каждой стороны 3.97/1.60 м. Native 1:1 нижнего модуля
SCALE01 отвергнут как слишком крупный. Пользователь исправил «вдвое выше» на
«вдвое больше»: теперь равномерно ×2 от WIRE01, 52.000×125.334×44.865 м,
0.4506356 от оригинала. UV/материалы/1012 треугольников сохранены, дальние шейки
продолжены до стыка. Новый отдельный SCALE02 сохраняет SCALE01 для сравнения.
Передний номер STANUMS 2 заменён на 1 во всех LOD только в нужной области UV.
Пользователь подтвердил работоспособность wire и сообщил, что смотрел другой
файл. Теперь DATA/solar/DOCKABLE/depot_terminal.cmp точно совпал с SCALE01
0c583f78…; его 70 HP проверены без ручных отличий. Схема 149 линий сохранена.
Добавлены HpReceive01–12_bottom и _hidden: центр native контейнера на 0.12 м
над полом, затем X=0 на той же высоте/глубине. 70 HP, без реальной cargo анимации.
Старая HpReceive-нумерация сохранена; новые маршруты используют явные суффиксы.

Четыре LOD 11171/7237/2142/520, 11 частей, UV/материалы сохранены кроме цифры.
Равномерное независимое масштабирование трёх областей атласа не требует rebake.
Тестовый MAT переиспользован точно. SUR и Cons/движение доков (±15.6 м) обновлены.
Native загрузчики проверили все HP, доки, IVP и доступность IVMeshWire/backing.
Прямой QueryInstance в headless checker упал без RenderManager/G_Engine:
правильный headless путь — QueryEngineComponent по archetype; данные те же.
Не путать наличие wire-узла с успешным разрешением backing VMesh в RendComp.
В Blender отсутствует scipy: для повторного чтения использован mathutils.KDTree.
Рабочий Blend открыт повторно, четыре LOD/UV сверены с CMP. Пять OptiX-превью
созданы, но image-tool отклонил просмотр из-за лимита сессии: художественное
одобрение не заявляется. Новый размер нижнего модуля ждёт оценки пользователя.
Полный журнал, точные хеши, маршрутные точки, ограничения и исходники:
{link(OUT / 'README.md')}.
Ни установки, ни INI/Pythonlancer/shared MAT правок, ни архивного snapshot нет.
Прежний out цел. Следующий источник — SCALE02, с повторной сверкой ручных HP.

'''
    old = journal.read_text('utf8')
    if '## 4 декабря: DT16 SCALE02' not in old:
        pos = old.index('\n')+1
        journal.write_text(old[:pos]+'\n'+entry+old[pos:].lstrip('\n'), encoding='utf8')
    topic = build.wire.TOPIC / 'README.md'
    old = topic.read_text('utf8')
    if '**4 декабря, SCALE02' not in old:
        pos = old.index('\n')+1
        intro = f'\n**4 декабря, SCALE02 — текущий офлайн результат.** Нижний модуль ×2 от WIRE01\nпо всем осям; SCALE01 с родным 1:1 отклонён. Корпус +20%, передний док 1,\n70 HP с маршрутами, 4 LOD и 149 линий HUD сохранены. Wire подтверждён пользователем.\nНовой установки и архива нет.\n{link(OUT / "index.html")} · {link(OUT / "README.md")}.\n\n'
        topic.write_text(old[:pos]+intro+old[pos:].lstrip('\n'), encoding='utf8')
    print('Native lower module, all 12 clearances and review documents checked.')


if __name__ == '__main__':
    main()
