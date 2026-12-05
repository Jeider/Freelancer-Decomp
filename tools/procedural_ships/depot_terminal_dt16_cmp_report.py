"""Write the offline DT16 delivery notes from the verified native export."""
import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/prototypes/dt16_cmp_01'


def read(name):
    return json.loads((OUT / name).read_text('utf8'))


def link(path):
    path = Path(path)
    return f'[{path}]({path.as_posix()})'


def main():
    m = read('manifest.json')
    check = read('native_loader_check.json')
    preview = read('preview_check.json')
    receivers = read('receiver_hardpoints.json')['receivers']
    for path, digest in [(m['cmp'], m['cmp_sha256']), (m['sur']['path'], m['sur']['sha256'])]:
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    assert check['cmp_sha256'] == preview['cmp_sha256'] == m['cmp_sha256']
    assert check['sur_sha256'] == m['sur']['sha256']
    part_rows = '\n'.join(f"| {p['name']} | {p['triangles']} | {p['vertices']} | {p['indices']} |" for p in m['parts'])
    hp_rows = '\n'.join(f"| {r['name']} | {r['bay']} | " +
        ' | '.join(f'{v:.6f}' for v in r['center']) + ' |' for r in receivers)
    libraries = '\n'.join('- ' + link(p['path']) for p in read('material_dependencies.json')['libraries'])
    notes = f'''# DT16 CMP01 — офлайн-комплект терминала, 4 декабря 2026

Собран CMP из текущего DT16_06, разрезанный на семь неподвижных частей.
Верхняя и нижняя башни — отдельные submodel внутри одного CMP; положения
и поворот башни сохранены. Подготовлены упрощённый SUR и 12 центров приёма.
Пользователь разрешил экспорт, но запретил установку. Художественное принятие
экспортной версии отдельно не заявляется. DATA/Pythonlancer/MAT не изменялись.
Финальный архив и полный snapshot не выполнялись; это рабочий комплект.

## Файлы

- CMP: {link(m['cmp'])}
- SUR: {link(m['sur']['path'])}
- Редактируемый рабочий Blender: {link(m['source']['working_blend'])}
- Просмотр и схема точек: {link(OUT / 'index.html')}
- Точные координаты и ориентации: {link(OUT / 'receiver_hardpoints.json')}
- Полные native HP/Cmpnd: {link(OUT / 'authoring_controls.json')}
- Ресурсы, лимиты и хеши: {link(OUT / 'manifest.json')}

CMP SHA256: `{m['cmp_sha256']}`. SUR SHA256: `{m['sur']['sha256']}`.
Источник DT16_06 SHA256: `{m['source']['source_sha256']}` — не изменён.
Текущий рабочий Blend SHA256: `{m['source']['working_blend_sha256']}`.
Перед повторным экспортом перечитать рабочий CMP: будущие ручные изменения HP
пользователя имеют приоритет над сгенерированными координатами.

## Разбиение

| Семантическая часть | Треугольники | Вершины экспорта | Индексы |
|---|---:|---:|---:|
{part_rows}

Всего 9 195 треугольников, один Level0. Самая крупная часть — 2 807 треугольников,
5 251 вершина и 8 421 индекс; все части укладываются в 16-битные ограничения.
Модель не упрощалась для разбиения. Контейнеры-масштабники не включены в CMP.
Каждая часть имеет отдельный VMesh; шесть Fix-конструкций соединяют их с Root.
Свежая соль `{m['salt']}` добавлена ко всем внутренним .3db/.vms и их ссылкам/CRC;
Object names и внешние материалы сохранены. HUD wire, дальние LOD, разрушение
и анимации в этот первый экспорт не включены.

## Хардпоинты приёма — все 12 мест

`HpReceive01–12` — Fixed на Root, **геометрический центр контейнера в нижнем
положении**, а не крепление equipment через HpConnect. Native оси: Y вверх,
перед терминала +Z, башня сзади Z=−51. По X− номера 01–06, по X+ 07–12;
в каждом ряду номера идут от переднего края к башне. На схеме перед снизу.

| HP | Старый ID колодца | X | Y | Z |
|---|---|---:|---:|---:|
{hp_rows}

Ориентация каждой точки: локальная +Y вверх, локальная +Z внутрь центральной
стены. Для X− это мировой +X, для X+ мировой −X. Все матрицы ортонормальные,
det=+1. Верхний центр подхода имеет те же X/Z и Y=14, то есть локальный offset
от HpReceive `(0, 26.9, 0)`. После вертикального опускания движение идёт по
локальному +Z сквозь сплошную стену с последующим скрытием груза — условность
как в ge_miner. Реальной транспортной полости или анимации в CMP нет.

Прежние 24 черновые `HpCargoIn/Out01–06` и их `_bottom` сохранены точно.
Они задавали происхождение модели груза, а не его визуальный центр, поэтому
небольшое отличие X от новых HpReceive намеренно. Native HpConnect у
pod_rawmats расположен около `(−0.000528, 4.977363, 0.024355)`; если позднее
подключать контейнер как equipment, нужно компенсировать этот transform.
Нельзя просто объявить HpReceive готовым mount без этого пересчёта.

Текущий cargo_delivery runtime поддерживает прежнюю схему 1/2 мест; очередь
и конфигурация на 12 ещё не реализованы. На этом этапе подготовлена модель
с точками и соглашением координат, а не готовая игровая доставка.

## Материалы и SUR

21 исходный станционный материал с сохранёнными внешними CRC. Для просмотра
нужны существующие библиотеки (отдельный новый MAT не создавался):

{libraries}

Проверены сами материалы и наличие изображений; внешнее семейство metal не
используется. В 24 узких оконных кромках башни обнаружен отсутствовавший UV-слой;
добавлена метрическая развёртка 18 м. Прочие координаты, UV и материалы сохранены.
Нижний модуль и газовый люк остались с родной геометрией/UV.

SUR состоит из 12 грубых выпуклых оболочек, 336 треугольников в агрегате Root.
Корпус, две банки и два торца имеют по оболочке; верхняя башня разделена на
четыре вертикальных диапазона, нижняя на три. Оболочки построены по восьми
опорным направлениям XZ, с запасом 2 см. Колодцы и ниши намеренно заполнены
коллизией по разрешению пользователя. Захваченный груз должен обрабатываться
механикой доставки с обходом обычного контакта; свободного физического прохода
через колодцы этот SUR не обеспечивает. Отдельных equipment/shield оболочек нет.

## Проверки и опыт

- Рабочий Blender повторно открыт; текстуры упакованы, 36 HP сохранены.
- Записанный CMP прочитан обратно: все вершины, нормали, UV и материалы
  совпадают с экспортными float32; максимальная ошибка округления 0.000001526.
- EngBase офлайн загрузил семь частей; проверены их реальные rest positions
  и положения/матрицы всех 36 HP, включая 12 новых ненулевых центров.
- SUR прочитан Common/ReadFile/IVP: все семь part surfaces валидны; проверены
  выпуклость, ориентированные грани, обратные рёбра и bounds.
- Проверка 116 746 mesh samples (вершины, середины рёбер, центры треугольников)
  подтверждает покрытие своей и агрегатной оболочкой Root.
- Просмотрены перед, зад/низ и схема 12 точек по **декодированному CMP**;
  рендеры Cycles OptiX, RTX 5080. Геометрия после разбиения визуально совпадает.
  Это не тест в игре и не испытание движения/контактов.

Первый вариант SUR по почти копланарным вершинам визуальной сетки прошёл
Python-покрытие, но не native IVP: мелкие треугольники нарушали допуск выпуклости.
Его заменили простыми опорными призмами, затем повторили native проверку.
Не считать успешный convex hull в SciPy доказательством валидного SUR в игре.

При авторинге Blender нужно обновить depsgraph до чтения matrix_world новых
пустышек: без этого первый промежуточный экспорт давал нулевые HP. Добавлены
проверки соответствия плановым центрам и реального чтения через EngBase.
В native checker перед world transforms нужен UpdateInstance: конструкции
обновляются лениво. Эти промежуточные ошибки исправлены в выдаваемом комплекте.

Следующий старт — рабочий Blend CMP01 и пользовательская копия этого CMP,
если HP будут отредактированы. Дальнейшие задачи отдельно: игровые 12 мест,
LOD, нужные общестанционные HP/конфигурация и пользовательская установка.

## Воспроизведение

Из D:\\work\\Freelancer-Decomp:

```powershell
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/depot_terminal_dt16_cmp_blender.py
python tools/procedural_ships/depot_terminal_dt16_cmp.py
python tools/procedural_ships/check_depot_terminal_native.py
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/depot_terminal_dt16_cmp_preview.py
python tools/procedural_ships/depot_terminal_dt16_cmp_report.py
```

Повторная сборка выдаёт новую соль и новые хеши; перед запуском учитывать
ручные правки текущего CMP/Blend. Скрипты не устанавливают результат.
'''
    (OUT / 'README.md').write_text(notes, encoding='utf8')
    cards = ''.join(f'<figure><a href="{name}"><img src="{name}"></a><figcaption>{caption}</figcaption></figure>' for name, caption in [
        ('cmp_front.png', 'Собранный CMP — перед и верх'),
        ('cmp_rear.png', 'Собранный CMP — зад и днище'),
        ('receivers_top.png', 'HpReceive01–12. Перед +Z снизу, башня сзади сверху. Точки в центре нижнего положения контейнера.'),
        ('depot_terminal_collision.png', 'Упрощённая коллизия; полости намеренно заполнены.')])
    assets = ''.join(f'<li><a href="{Path(p).as_posix()}">{html.escape(str(p))}</a></li>' for p in [
        m['cmp'], m['sur']['path'], m['source']['working_blend'], OUT/'README.md', OUT/'receiver_hardpoints.json'])
    page = f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>DT16 CMP01</title>
<style>body{{margin:32px auto;max-width:1450px;padding:0 20px;background:#1d252c;color:#e4ebef;font:17px/1.5 system-ui}}a{{color:#99d9ff;overflow-wrap:anywhere}}img{{max-width:100%;border-radius:8px}}figure{{margin:30px 0}}figcaption{{padding:8px}}li{{margin:8px 0}}</style>
<h1>DT16 CMP01 — терминал контейнеров</h1><p>7 частей · 9 195 треугольников · 12 центров приёма · упрощённый SUR · один LOD.</p>
<p>Проверено через native загрузчики. В игру не установлено. Механика 12 мест пока не подключена.</p>
<ul>{assets}</ul>{cards}</html>'''
    (OUT / 'index.html').write_text(page, encoding='utf8')
    print(OUT / 'index.html')


if __name__ == '__main__':
    main()
