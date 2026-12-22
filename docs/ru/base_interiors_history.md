# ??????? ????? ???????? ?????????? ???

???????????? ?????? ????????? ????? ??????????? ??????????? ?? ??????.
??????? ????????? ???? ? ???????, ?? ????? ?????????? ????????? ??.

## out/base_interiors/depot_family/README.txt / 06cc9cfa9717

????????: D:\work\Freelancer-Decomp\out\base_interiors\depot_family\README.txt

SHA256: 06cc9cfa97174cf4eefed57bef66b1c5d55238d303b216a8d2237ac9cfc36d9d

````text
Regional depot deck relief: Liberty, Bretonia, Kusari.
Start with index.html for comparisons and links to the editable blends.

Authoring: manually traced RH panels and doors, matched to the actual regional atlas layouts.
Mapping source: tools/base_interiors/depot_family_features.py. No generated texture replacement.
Meshing and native export preserve UV interpolation, materials, textures, semantic part names, mechanisms and joints.
BR cleanup removes only two verified overlapping native companion-panel triangles (130/95 and 131/62 in room_03).

Per-region files:
  original_geometry.npz, sources.json, surfaces.json: pinned native baseline and source identities.
  modeled/features.json: authored contours, depths and regional bindings.
  modeled/exported_geometry.npz: decoded final native geometry.
  modeled/<region>_depot_deck_relief.blend: editable geometry with packed current diffuse textures.
  modeled/*validation.json and visual_review.json: checks bound to the exported CMP hash.
  modeled/installed.json: installation receipt; staged CMP removed after successful installation.

Source tools: tools/base_interiors/depot_family_*.py.
Blender entry points must run through tools/blender_workspace.py --topic base_interiors.
Do not rerun the initial audit against installed upgraded geometry: it intentionally requires the untouched native mesh baseline.
The saved sources and blends are retained for further editing. Game lighting must be reviewed by the user in Freelancer.
````

## out/base_interiors/rheinland_batch/README.txt / 013bc3f13e3c

????????: D:\work\Freelancer-Decomp\out\base_interiors\rheinland_batch\README.txt

SHA256: 013bc3f13e3c1270188ad8ed08fb0337d4efa0ddbbeb13847e3deb3761010407

````text
Rheinland interior relief — first batch, 2026-11-17

Review: index.html. All images are offline Blender inspections, not in-game captures.
Status: installed and verified on 2026-11-17 in D:\Games\FL_MOD.
The previously accepted Bismarck bar is untouched. All 37 staged payload files
were removed after installation verification. See installed.json for hashes.

Scope (native CMP filenames):
  rh_battleship_bar
  rh_berlin_bar
  rh_bremen_station_bar
  rh_stuttgart_bar
  rh_bizmark_equip
  rh_berlin_equip
  rh_stuttgart_equip
  rh_depot_deck
  rh_battleship_deck
Excluded: rh_depot_deck_commercial, generic and non-Rheinland room models.
Active base/room usage is recorded in room_usage.json and each source_scene.json.
Depot geometry is shared by 28 active room definitions; battleship deck by two.
Depot: 7,267 -> 12,137 triangles. Battleship deck: 5,775 -> 9,293 triangles.
27 normal/roughness maps are recomputed for the batch. Five depot identities
keep their existing maps because the unused commercial model shares them.

Method:
  Author convex structural contours from current embedded material images.
  Select existing planar wall placements, preserving curved and horizontal surfaces.
  Replace intersected native triangles; do not leave the old face underneath the relief.
  Preserve both UV sets using barycentric transfer; keep source material identities.
  Compute consistent depth per connected planar UV patch, avoiding diagonal cracks.
  Retain every native material/texture blob, existing joint and animation record.
  Retain original VMesh libraries so native wireframe references remain valid.
  Use existing room shader; recalculate only sidecar maps from current diffuse.
  Preserve all profile coefficients and check global material-identity collisions.

Reproducible tools (run from repository root, with the original source files still installed):
  python tools/base_interiors/rheinland_audit.py
  python tools/base_interiors/rheinland_features.py
  python tools/base_interiors/rheinland_decks_features.py
  python tools/base_interiors/rheinland_build.py
  python tools/base_interiors/rheinland_materials.py
  python tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/rheinland_preview.py
  python tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/rheinland_inspect.py
  python tools/base_interiors/rheinland_check.py
  python tools/base_interiors/rheinland_gallery.py

Dry-run installer: python tools/base_interiors/install.py --rheinland
Install, when requested: python tools/base_interiors/install.py --rheinland --apply
Rollback: python tools/base_interiors/install.py --rheinland --restore <backup-directory>
The installer verifies current source hashes and dependencies and refuses to run
while Freelancer/FLServer is active. DATA writes, staging, backup and restore all
use DataFolder. No binary or preference changes are part of this package.
After verified installation the staged payload is deleted. Original model backups
are retained for editing/rollback; renders and reports remain available for review.

Limits:
  This is selective structural relief, not reconstruction of every painted mark.
  Normals derived from diffuse are estimates; baked light in diffuse remains.
  Blender approximates original illumination/material composition. External room
  props, skies and characters are absent. Diagnostic details isolate a material
  group, with identical lighting and exposure before/after. Full saved scenes
  retain all native groups, with replaced originals hidden in viewport and render.
  The batch has not been tested inside the running game.
````

## out/base_interiors/rheinland_batch/rh_depot_deck/rework/modeled/README.txt / 6c20c30409ba

????????: D:\work\Freelancer-Decomp\out\base_interiors\rheinland_batch\rh_depot_deck\rework\modeled\README.txt

SHA256: 6c20c30409ba4c825e6eae554751a6883b324d7004936dca4ec058579b6d0004

````text
RH depot deck — modeled wall relief

Status: INSTALLED AND VERIFIED: D:\games\FL_MOD\DATA\BASES\RHEINLAND\rh_depot_deck.cmp
Original geometry: FL_ND, 7267 triangles.
Result: 21083 triangles, 7 changed material groups.
Materials/textures: current FL_MOD, byte-preserved in native CMP.
Cranes, props, semantic part names and native joints unchanged.

Open index.html for actual before/after comparisons.
rh_depot_deck_relief.blend opens with the improved geometry visible.
Original replaced wall surfaces are in the disabled ARCHIVE collection.

Authoring: tools/base_interiors/depot_relief_features.py
Door profiles: tools/base_interiors/depot_door_features.py
Editable contour data: features.json (768px image coordinates).
To use manual edits to features.json, run the mesh step without regenerating features.
All depths are native world units. No existing relief mesh is reused.
Door comparisons use the preceding modeled walls, not the FL_ND baseline.
That compact reference is in door_detail/before_geometry.npz (two groups only).
Both original-wall and previous-door archives are disabled in viewport/render.

Rebuild from repository root:
python -B tools/base_interiors/depot_relief_features.py
python -B tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/depot_relief_mesh.py
python -B tools/base_interiors/depot_relief_export.py
python -B tools/base_interiors/depot_relief_check.py
python -B tools/blender_workspace.py --topic base_interiors --script tools/base_interiors/depot_relief_preview.py
python -B tools/base_interiors/depot_relief_gallery.py

All DATA writes go through DataFolder. Installation is an explicit separate step.
After verification, the installed package CMP copy is removed; authoring files remain.
Export-private resources receive a fresh salt on every export.
See regional_transfer.json for original RH/KU/LI/BR inventory and transfer scope.
````

## 22 декабря 2026. Нарезка дверей ангаров

Сначала проверены сцены посадки и вылета, сделаны автономные пробы выходных
створок станций. В исходниках выход закреплён открытым. У Barbican его
68 треугольников находились в Root. В пробных копиях они выделены с местным
материалом и UV. На четырёх пробах добавлена нижняя вставка из 11 треугольников
собственной Door03. Эти опыты остались отдельно и в итоговую нарезку не входят.
Автор уточнил задачу. Использовать его готовые анимации по дверям, оставить
зазоры и складывание кораблей ему. Расчёты прохода не применять при нарезке.

Итоговый рабочий каталог —
[D:\work\Freelancer-Decomp\out\base_interiors\doors\by_door](D:/work/Freelancer-Decomp/out/base_interiors/doors/by_door).
В источниках 5 станций, включая Rockefeller, 4 аванпоста и 4 линкора.
Нарезаны 17 механизмов и 41 канал. В 9 комплектах закрытие взято из общего
клипа, в одном из Sc_close doors, в 7 сделан явно обозначенный обратный ход.
Имена, родительские связи, исходные ключи, пути и SHA256 сохранены в sources.json.
Сопоставление отдельных файлов с каналами в cuts.csv. Все отдельные дорожки
и сборки проверены на исходных моделях в EngBase по 101 позе, включая сравнение
прямого и обратного хода, затем проверено удержание ещё одну секунду.
Рабочий doors.blend открыт заново, проверены 17 сцен и 41 анимированный объект.
Цвета в просмотре условные. В игре результат не оценивался. Изменений DATA,
архивирования и установки нет. Следующий этап — управление готовыми клипами
при смене состояния комнаты.

## 22 декабря 2026. Рабочая диафрагма Бретонии

Задача автора — перенарезать дверь линкора по присланному эскизу разработчиков.
Оригинал рисунка хранится в
[D:\work\Freelancer-Decomp\out\base_interiors\doors\bretonia_iris\concept.jpg](D:/work/Freelancer-Decomp/out/base_interiors/doors/bretonia_iris/concept.jpg).
Исходник — установленный
[D:\Games\FL_MOD\DATA\BASES\BRETONIA\br_battleship_deck.cmp](D:/Games/FL_MOD/DATA/BASES/BRETONIA/br_battleship_deck.cmp),
SHA256 cd38f79d6764a351bc117e6a0318a03167f92a3b2c19e8f93d795e9d20f6cd85.
Две старые верхние створки вращались от близких точек, боковые уходили вниз.
За основу новой геометрии взяты положение, темп и материал авторской модели.
В исходнике нет HP. Остальные части, UV палубы и обе библиотеки сохранены.

Первая проба с шестью цельными лепестками и углом 63,5° дала правильное
шестигранное отверстие. При полном открытии концы вышли за корпус. Перенарезаны
все шесть лепестков, у каждого ведущая часть и две выдвижные секции. Поздняя
проверка выявила на каждой средней секции два перевёрнутых треугольника у оси.
Исправлен выбор начала веера и добавлена проверка направления обеих сторон.
При первом импорте общего помощника Blender побочно пересобралась прежняя
рабочая сцена doors.blend. Вызов её сборки теперь защищён проверкой __main__.
Отдельная библиотека нарезанных авторских дверей by_door сохранена.

Итоговый рабочий CMP имеет SHA256
1edeb6d9dd15b4e2f4ef24091f27ab7fe30d6844d6b06877ae13fa416a38a73c,
соль 2e46f7da44af. Таблица частных имён и контрольные суммы записаны в
[D:\work\Freelancer-Decomp\out\base_interiors\doors\bretonia_iris\manifest.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/bretonia_iris/manifest.json).
В механизме 25 632 треугольника, 37 подвижных объектов и корпус.
EngBase проиграл три встроенных клипа и внешнюю пару. На 201 позе проверены
прямой и обратный ход, удержание, слои и радиальные сечения с шагом 0,5°.
Внутри радиуса 14,9 м нет посторонних просветов. Максимальный радиус собранных
секций 22,011 м при внутреннем радиусе корпуса 22,13 м. Результаты — в
[D:\work\Freelancer-Decomp\out\base_interiors\doors\bretonia_iris\aperture.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/bretonia_iris/aperture.json).
Рабочая сцена br_iris.blend сохранена и открыта заново, матрицы и UV проверены.
Рендеры выполнены на RTX 5080 с OptiX. В игре модель не устанавливалась и
производительность не измерялась. Автор ещё не оценивал результат.
Следующий шаг — сверить вид и характер движения с его замыслом.

### 22 декабря 2026. Автор одобрил диафрагму

Автору понравилась анимация, вариант принят в работу целиком. Для линкора
Бретонии использовать проверенный выше CMP с шестью лепестками, подвижными
рычагами и кольцом. Обе фазы движения брать из этого же CMP. Нарезка на четыре
створки относится к предыдущей модели. Решение касается рабочего варианта.
Установка в игру и архивирование не выполнялись.

### 22 декабря 2026. Подключение анимации палуб

В исходниках клиента подключены три события FObjectShip. Начало посадки,
её завершение и начало вылета передаются владельцу комнаты. У старых CMP
сохраняется одноразовая анимация. Собрана версия Release Win32 RP9 с DX8 SDK
и библиотекой импорта из установленного Common.dll. Старая библиотека из bin
не разрешала 39 символов. SHA256 полученного клиента
9f85df5b82caaa4a83b8c51b8785baf8dc9075e342b353d9ac672d437947c15e.

Подготовлены 12 автономных CMP с новыми внутренними именами и использована
одобренная диафрагма с солью 2e46f7da44af без повторного экспорта. В каждой
новой копии проверены исходные полезные данные, имена объектов, ссылки сеток,
проволочные модели и координаты треугольников. Исходные UV, материалы, LOD,
точки, шарниры и фоновые клипы сохранены. У Кусари три узла стыковки без
внутреннего 3DB сохраняют свои ссылки. Изменений Blender, SUR и повреждений нет.
Манифест содержит пути, контрольные суммы и соответствие имён
[D:\work\Freelancer-Decomp\out\base_interiors\doors\runtime\manifest.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/runtime/manifest.json).

В автономном EngBase выполнено 1927 сравнений матриц с отдельными ANM для
74 каналов. Максимальное расхождение 0,0000104 при допуске 0,001. Проверены
стоянка, посадка, пропуск в трёх фазах, ранний вылет, повторная привязка
и независимые вентиляторы. Для 43 комнат обнаружено 12 подключённых моделей.
Тринадцатая, li_rockefeller_station_deck, проверена отдельно без действующего
PlayerShipPlacement со сценариями. На аванпосте посадка длится 19,093 с,
родной цикл завершается в 21 с. Повторный запуск закрытия в 19,093 с
дал бы скачок. Движение оставлено до конца. Клиент и CMP не установлены.

### 22 декабря 2026. Гул двигателя в статичных THN

Автор разрешил править статичные сценарии напрямую и выбрал характер rumble.
В 13 используемых сценариях заменена беззвучная ссылка engine_playership.
Выбрана существующая engine_playership_rumble. На вылете с линкора Рейнланда
исправлено крепление звука с dpengine01 на HpEngine01. В station_land
у звука не было SPATIAL. Исправлена и эта привязка. Одиннадцать двоичных
скриптов переведены в текст по исходным таблицам Lua 3.2, два текстовых
сценария аванпоста сохранили свои блоки движения. Архив, INI и общие
настройки звука не менялись.

В первом варианте Thorn начинал с 0 дБ и двигался к первому тихому ключу.
После предварительной установки уровня первый кадр звучит на −50 дБ при
посадке и −60 дБ при вылете. На каждом из 13 скриптов проверены один запуск,
одно завершение и отдельная остановка при пропуске посередине. При сравнении
с оригиналами совпали время и параметры 191 события вне звуковой дорожки
по типу, целям, флагам и длительности. Thorn меняет порядок перечисления
одновременных событий. На шагах 20 мс максимальная разница компонентов
трансформаций корабля и камер составила 0,00033736. Отклонение от заданной
громкости менее 0,000007 дБ.

По контрольным суммам проверены все 13 записанных THN, затем те же файлы
повторно проиграны через Thorn с перехватом ISoundControl. Два неиспользуемых
скрипта outpost_launch1 и outpost_deck_camera оставлены без изменений.
Отчёт об установленной версии
[D:\work\Freelancer-Decomp\out\base_interiors\doors\runtime\landing\installed_tests.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/runtime/landing/installed_tests.json).
В примере bretonia_rumble.wav использованы исходное аудио и измеренные
огибающие посадки и вылета. В нём нет игрового пространственного микширования,
окружения и эффектов помещения. В игре баланс громкости ещё не оценён.

### 22 декабря 2026. Установлены 13 моделей палуб

По просьбе автора установлены только модели интерьеров в
[D:\Games\FL_MOD\DATA\BASES](D:/Games/FL_MOD/DATA/BASES).
До записи у всех 13 CMP совпали исходные хеши. После записи комплект
сверен с манифестом и предыдущим отчётом по SHA256. Четыре линкора,
четыре аванпоста и пять станций получили анимации внутри своих Deck CMP.
Бретония использует одобренную диафрагму с солью 2e46f7da44af.
Дополнительные ANM не устанавливались. Геометрия и ключи при переносе
сохранены без изменений относительно проверенных рабочих моделей.

На установленных CMP автономно проигран Sc_no loop по 21 позе каждого
ангара. Все 74 канала движутся. Автономный тест нового контроллера на тех же
CMP прошёл 1927 сравнений матриц. Результаты и пути установленных моделей
сохранены в
[D:\work\Freelancer-Decomp\out\base_interiors\doors\runtime\installed_tests.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/runtime/installed_tests.json).
Клиент, корабли, INI и THN при этой установке не менялись. Временные копии
для отката хранились только в памяти до проверки записи. Игра не запускалась.
Следующий этап — установка клиента с управлением по событиям комнаты.

### 22 декабря 2026. Установлен клиент с управлением дверями

После обновления Common.dll клиент пересобран с актуальной библиотекой
импорта. Первая сборка без FreelancerDlss5 потеряла FlBaseNeuralRuntimeEnabled.
Для установки использована Release Win32 с FreelancerRp9=1 и FreelancerDlss5=1.
Сохранены 74 экспортируемых имени. Девять номеров экспорта изменились.
В проверенных 90 модулях не найдено обращений по этим номерам.

По запросу автора заменены только
[D:\Games\FL_MOD\bin\freelancer.exe](D:/Games/FL_MOD/bin/freelancer.exe) и
[D:\Games\FL_MOD\bin\freelancer.pdb](D:/Games/FL_MOD/bin/freelancer.pdb).
SHA256 клиента 9113bb1f23af39f0f3e46080e33f2a83ded0f2f67f3cb90926012e4b79d1adb1.
После записи проверены обе суммы, GUID f2cc256a-90b3-4c7b-9b00-e1b68a0561cd
с возрастом 3, 13 палуб и 13 THN. Временные бинарные файлы этой сборки
и промежуточные файлы компиляции удалены. Модели и рабочие исходники сохранены.
Отчёт об установке
[D:\work\Freelancer-Decomp\out\base_interiors\doors\client\rebuild\installation.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/client/rebuild/installation.json).
Игра не запускалась. Проверка вида дверей и громкости в игре остаётся за автором.

### 22 декабря 2026. Открытие со звуком и штатное кресло пилота

После просмотра предыдущей установки автор попросил озвучить открытие
створок, добавить на корабль штатную модель пилота и скрыть игрока на
палубе во время посадки и вылета. Для этих сцен автор подтвердил выбор
pilot_mesh. В имеющихся моделях generic_pilot уже содержит кресло с Трентом.
Новых моделей, правок кораблей, материалов, INI и THN на этом этапе нет.

Клиент выбирает короткий или длинный звук из действующего sounds.ini
по времени открытия. Звук следует событию FRoomDoors. Для кресла
использованы существующие HpPilot и HpConnect. CharacterPlacement остаётся
доступным для Thorn, пока игрок скрыт в проходах отрисовки комнаты.

Автономная проверка приняла 13 палуб, 43 привязки комнат, 74 канала,
1 927 сравнений поз и вызовы звука при старте, пропуске и смене направления.
Проверены файлы обеих записей. В EngBase на li_fighter и br_fighter проверены
по три положения кресла и его снятие. Первая проба ошибочно передавала
массив в SetInstanceTransform, далее использован SetInstanceMatrix.
В отдельном тесте прошли 13 THN с гулом двигателя. Контроль звука выполнялся
без аудиоустройства. Вид пилота, скрытие персонажа и баланс звука требуют
игровой проверки автором.

Собрана и проверена пара Release Win32 RP9 с FreelancerDlss5=1. Все 74
экспорта сохранили имена и номера. На этом этапе клиент подготовлен
отдельно, игра не запускалась. Отчёт о сборке
[D:\work\Freelancer-Decomp\out\base_interiors\doors\client\pilot\build.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/client/pilot/build.json).

### 22 декабря 2026. Установлен клиент с пилотом и звуком створок

По запросу автора обновлены только
[D:\Games\FL_MOD\bin\freelancer.exe](D:/Games/FL_MOD/bin/freelancer.exe) и
[D:\Games\FL_MOD\bin\freelancer.pdb](D:/Games/FL_MOD/bin/freelancer.pdb).
SHA256 клиента eba914aea61c66e5903a19a9c0f574317ce7735b9041372ca6cff13695239538.
Проверены обе суммы и совпадение GUID f9c35c20-e8c3-4d38-a342-88362d62f5f0
с возрастом 1. Сверены зависимости, 74 экспорта, 13 палуб, 13 THN и обе
записи звука. DATA не менялась. После проверки удалены 334 временных файла
этой сборки и повторно сверены установленные EXE и PDB. Игра не запускалась.
Вид кресла, скрытие персонажа и баланс звука в игре остаются для проверки автором.
Отчёт об установке
[D:\work\Freelancer-Decomp\out\base_interiors\doors\client\pilot\installation.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/client/pilot/installation.json).

### 22 декабря 2026. Оценка закрытия шлюза в последнем кадре

Автор предложил начинать закрытие после ухода корабля за камеру. Проведена
только автономная оценка. Проиграны 13 THN с шагом 10 мс, сверены смены
камер и монитор. Для экрана 1360×768 проверена проекция общей оболочки
базовых поз 37 корпусов относительно HpMount без оборудования и выхлопа.
Привязка времени общая для механизма. В игре ничего не менялось.

На четырёх аванпостах с одним outpost_launch.thn (28 комнат) точка опоры
уходит из кадра на 10,64 с, весь расчётный объём за краем кадра с 11,52 с,
сама точка за плоскостью камеры с 12,19 с. Штатное затемнение идёт с 11,625
до 12,625 с. Во временной копии длительность увеличена до 14,125 с.
Все прежние отсчёты до последнего неполного шага совпали. Камера в конце
не сдвинулась, корпус не вернулся в кадр. При старте Sc_exit_close на 11,6 с
до затемнения пройдёт 23% хода, к концу 38%. Это предложение для пробы.
Полный ход занимает 6,67 с. Время гашения двигателя можно сохранить.

На вылете из линкоров BR, KU и RH опора остаётся в кадре до конца. У LI
опора уходит на 18,33 с, но общий объём к концу ещё пересекает поле зрения.
У станций постоянный выход. Отдельная идея для посадки на линкор BR —
начинать закрытие после прохода шлюза около 7,1 с. При смене камеры на
8,45 с диафрагма будет в движении, к 10,43 с закроется. Сейчас линкоры
закрываются при завершении посадки. Реализация и приёмка не проводились.
Результаты измерений
[D:\work\Freelancer-Decomp\out\base_interiors\doors\measurements\camera\assessment.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/measurements/camera/assessment.json).

## 22 декабря 2026. Разделение вылетов и траектории внутри палуб

Автор уточнил происхождение части сцен из Freelancer beta и попросил исправить
вылет внутри ангара. В 43 комнатах на 12 палубах было пять сценариев. Оба
линкора BR и KU ссылались на br_battleship_launch. Корабль появлялся на
Y=2,970389 и шёл горизонтально на 5,69. Первая камера начинала внутри
конструкции demon на линкоре BR. Вторые камеры LI и RH начинали выше потолка.
На аванпостах исходная опора подходила к порогу ниже его верхнего края.

Подготовлены десять статических вылетов. У каждого линкора своя сцена.
Каждая из четырёх станций имеет свою стартовую позу. У LI сохранено имя
station_launch. На аванпостах совпали две пары стоянок и выходов. LI и KU
используют outpost_launch, BR и RH используют br_outpost_launch.
В Бретонии первая камера идёт от (−8, 13, 21) к (−17, 10, 15), вторая
сопровождает проход через диафрагму. У Кусари начальная высота −0,3 м,
после подъёма 3,6 м. Наклон меняется плавно от Z=−26 до −40, затем
dy/dz=0,31. Нос наклоняется с 11,45 до 13 с, итоговый тангаж −17,22°.
На первых пробах траектории пересекали торцы тоннелей до конца затемнения.
Укоротили путь и настроили ускорение. По широкому кадру повторно уточнили
вторую камеру станций. Продолжительность и момент склейки сохранились,
как и события двигателя, его громкость, частицы и привязки персонажа.

Скрипты установлены через DataFolder. Проверены хеши десяти THN и 21
изменённого шаблона комнат Pythonlancer. Все 43 сгенерированных INI оставлены
в прежнем состоянии. До пользовательской генерации 21 комната, в том числе
оба варианта линкора KU, ещё использует старое имя вылета. Контрольные
источники со звуком сохранены в
[D:\work\Freelancer-Decomp\out\base_interiors\doors\runtime\landing](D:/work/Freelancer-Decomp/out/base_interiors/doors/runtime/landing).
Модели, геометрия, развертки, материалы, LOD, SUR, повреждения, посадки,
клиент и сцены M06/M09 не менялись. Раннее закрытие остаётся в плане.

Автономно проверено 18 002 кадра при шаге 10 мс. Сравнены общие отсчёты
с шагом 33 мс, обе камеры и монитор, проекция 4:3, траектория опоры и
видимость центра на фоне палубы. Для движущихся створок взято 200 шагов
EngBase. На KU наибольшая ошибка тангажа по касательной после Z=−20
составила 0,199° с округлением вверх. Пробы поля зрения 16:9 по сетке
160×90 с полностью открытым выходом дали до 9 лучей без пересечения с
геометрией в отдельной пробе. Они не проверяют материалы и окружение.
Тест звука прошёл на 18 сценах, включая пропуск. Тест дверей дал 1 927
сравнений матриц по 74 каналам 13 моделей. Проверены запрос звука и пилот.
Полный габарит каждого корабля не проверялся по решению автора. Следующая
проверка после генерации комнат — визуальная оценка автором в игре.

Схема и отчёты
[D:\work\Freelancer-Decomp\out\base_interiors\doors\launch\paths.svg](D:/work/Freelancer-Decomp/out/base_interiors/doors/launch/paths.svg),
[D:\work\Freelancer-Decomp\out\base_interiors\doors\launch\installed_tests.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/launch/installed_tests.json),
[D:\work\Freelancer-Decomp\out\base_interiors\doors\launch\installation.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/launch/installation.json).

## 22 декабря 2026. Конец вылета, кресло пилота и объединённый клиент

По отзыву автора об ударе о стену у Кусари проверены торцы открытых
тоннелей и проекция общей оболочки 37 кораблей из combined.npz. В прежнем
вылете KU граница пересекалась около 13,08 с. Новый конец KU 12,95 с
вместо 14,687 с, LI 18,40 с и RH 18,15 с вместо 20 с. Остаток до торца
по общей оболочке соответственно 1,15, 1,31 и 1,03 м. BR сохранил прежнее
время. На Кусари финальный тангаж −17,17°. Проверка в Thorn сравнила
весь оставшийся участок с исходными отсчётами. Новые огибающие гула
заканчиваются до конца сцены. Раннего закрытия нет. Проверка торца не
оценивает авторскую подгонку складывания, оружие и подвески.

Изначально просмотр каталога ROOM ошибочно приняли за полный список
активных комнат. При чтении 229 привязок от записей баз нашли 131
обращение к устаревшим ссылкам в 21 общей статической комнате. Семь
индивидуальных палуб KU уже использовали свою сцену. В общей KU остались
варианты для sig42_98_base и 27 технических баз TrainCourier. Статический
путь подтверждён в universe/content/interior.py и managers/parking_rooms.py.
Через DataFolder записаны три THN и только строки launching_script в 21
статическом файле ROOM. Сверены сохранность остальных байтов и хеши
сгенерированных файлов. Все 229 привязок совпали. Проверены 17 483 кадра
на 12 палубах, 18 звуковых сцен и 1 927 сравнений матриц дверей.
[D:\work\Freelancer-Decomp\out\base_interiors\doors\launch\trim\installed_tests.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/launch/trim/installed_tests.json)

У rh_elite из AutoSave.fl указан generic_pilot, штатная 3DB содержит
само кресло и пилота. Для VMesh брать ссылку VMeshRef, первая запись
библиотеки ведёт к другой геометрии. В 74 из 131 замера Кусари от камеры
до центра головы перед ней было стекло Rh_glass_lod1 без преграды из
остального корпуса. У r_glass параметр Oc равен 0,8. Связь обычным
дочерним узлом заменена отдельным вызовом перед стеклом. На li_fighter,
br_fighter и rh_elite проверены три позы, совпадение обеих точек и осей,
вызов рендера без материала корпуса, завершение только нулевой очереди и
снятие пилота. Использован регистратор вызовов. Видимость в реальном
освещении требует проверки в игре.

Клиент ASF HQ, установленный в 20:06, не содержал DrawStartupScreen.
Финальная полная сборка включает effect_surface.cpp с distance_lod,
FRoomPilot и широкую картину при запуске и обновлениях загрузки. Проверены
72 сочетания разрешений и размеров плитки и 12 проверок логотипа. Исходник
2560×1440 заполняет Full HD, QHD и 4K. На 4:3 убираются по 320 пикселей
исходника с боков, на сверхшироком экране обрезается высота. Модели,
текстуры, материалы, UV, LOD кораблей, SUR и повреждения не менялись.
Объединённые EXE и PDB установлены и сверены. Проверено сохранение шейдеров
ASF HQ. Промежуточные файлы этой сборки и предыдущей сборки заставки
убраны после проверки. Игра для проверки не запускалась.
[D:\work\Freelancer-Decomp\out\base_interiors\doors\client\pilot_draw\installation.json](D:/work/Freelancer-Decomp/out/base_interiors/doors/client/pilot_draw/installation.json)
