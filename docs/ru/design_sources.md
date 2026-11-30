# Хранение дизайнерских исходников

**29 ноября: BF28 UV/07 — дополнительные вырезы и нативная UV.** Основа forebody/06; 18 новых ниш, в том числе на боках верхнего горба. Ревью ещё не принято. [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_07\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_07/index.html).

**29 ноября: BF28 forebody/06 — непрерывная крыша от верха кокпита и два последовательных выступа носа.** Узкие скулы /05 сохранены. Ревью формы, UV предварительная. [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_forebody_06\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_forebody_06/index.html).

**29 ноября: BF28 forebody/05 — уже боковины у кабины, два уровня носа и выше остекление.** Форма ожидает ревью, новая UV предварительная. [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_forebody_05\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_forebody_05/index.html).

**29 ноября: BF28 forebody/04 — боковой спуск.** Ширина /03 сохранена, наружный бортик удалён; наклонная обшивка спускается к борту по видимой стороне арта. Форма ожидает ревью. [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_forebody_04\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_forebody_04/index.html).

**29 ноября: BF28 forebody/03 — широкая форма арта перед подгонкой окна.**
/02 отклонён. Только стекло и рёбра «Дромадера» используются как исходная деталь;
носовая обшивка, широкие боковые площадки и низкая палуба построены заново.
Остальная UV/06 сохранена. Форма ожидает ревью; новая UV предварительная.
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_forebody_03\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_forebody_03/index.html).

**29 ноября: BF28 forebody/02 — желоб рядом с кабиной.**
Forebody/01 отклонён: работа ошибочно ушла в ступени перед окном. В /02 построено
вогнутое продольное сечение по обоим бокам кабины; прежние ступени удалены.
Нативное окно и остальная UV/06 сохранены. Форма ожидает ревью, новая UV предварительная.
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_forebody_02\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_forebody_02/index.html).

**29 ноября: BF28 forebody/01 — нос и кабина по арту.**
Боковина UV/06 оставлена для продолжения; её частые тайлы отложены. Морда переработана:
низкий отдельный нос, скосы щек, узкая площадка за нативным окном. Остальная модель точная.
Офлайн-ревью формы; UV новых участков предварительная.
[D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_forebody_01\index.html](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_forebody_01/index.html).

**BF28 UV/06, 29 ноября:** новый редактируемый источник с нишами и UV: [D:\work\Freelancer-Decomp\out\ship_design\bw_family\freighter\prototypes\bf28_uv_06\bw_pir_freighter_bf28.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/freighter/prototypes/bf28_uv_06/bw_pir_freighter_bf28.blend). Офлайн-ревью; предыдущие этапы и весь опыт сохранены.

## Действующее правило: явный список, 28 ноября 2026

Пользователь заменил логику исключений на фокус: **сохранить ВЕСЬ опыт, а из
результатов только сгенерированные нами арты, Blender-файлы кораблей ship_design
и Хасслера**. Higa признан неудачным экспериментом. Апгрейды интерьеров и все
остальные категории результатов в этот архив не входят. Оригинальный `out`
и исходный код инструментов в проекте не удаляются и не перемещаются.

Отбор задаёт `source_whitelist` в
[D:\work\Freelancer-Decomp\assets\design\archive_config.json](D:/work/Freelancer-Decomp/assets/design/archive_config.json).
Новый каталог с артефактами не добавляется автоматически. Разрешены конкретные
Blender-файлы и оригинальные арты по SHA256; независимо от темы сохраняются MD,
исторические README/lessons и точные рецепты/промпты. Служебные манифесты архива
учитывают пути и хеши, но не являются ещё одной категорией дизайнерских результатов.

Текстуры кораблей упакованы в Blender. Ручные HP, Cmpnd и Animation перенесены
в Text-блок `ARCHIVE_authoring_controls.json`, сведения об источнике — в
`ARCHIVE_provenance.json`. Отдельные текстуры и JSON-дампы мешей больше не нужны.
Поздние ручные HP могут быть новее объектов сцены: перед игровым экспортом их
надо согласовать, а не автоматически брать старые координаты.

Состав и ссылки на Blender:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\archive_blender_index.md](D:/work/Freelancer-Decomp/docs/ru/ship_design/archive_blender_index.md).
Корабельные сцены включают ELITE2, отдельную сцену разрушений/LOD RH freighter
и текущий незавершённый BF28 UV/05. Хасслер хранится одной компактной сценой.
Все выбранные копии проверены повторным открытием: геометрия, UV, нормали, веса
и rig сохранены, внешних текстурных зависимостей нет.
Для корабельных сцен также сверены ключи анимации и пиксели
используемых текстур; проверка Хасслера отдельно охватывает геометрию, UV, веса и rig.
Первое расхождение проверки у freighter было неиспользуемой картинкой debris:
Blender отбрасывает такую картинку при сохранении, используемые текстуры не менялись.

Текущий BF28 UV/05 сохраняет суженные двигатели UV/04, но исправляет отклонённую
правку крыши. Все 11 частей крышки, внутреннего скоса и площадки восстановлены
точно из UV/03. Подрезана только наружная скула ниже площадки с переходом в
боковину; ступенчатый профиль сохранён. Сглаживание крыши в UV/04 было ошибкой.
Ранние BF28/01–/03 отклонены; их номера не относятся к поздним UV/01–UV/05.
Новый Blender заменяет прежний в отборе рабочей сцены; визуальное ревью продолжается.
Точный состав артов и сцен обновляется в `assets/design/whitelist_selection.json`.
BF28 зарегистрирован как незавершённый прототип; принятие арта не считается
принятием модели или установкой. Все его исходные controls и текстуры — внутри Blender.
Историческое сокращение до **465 артов / 8 сцен**, около **1,22 ГиБ** вместе с опытом,
историей и служебными манифестами, относится к первому сфокусированному архиву.
Сохранность 1 939 ранее найденных версий заметок и неизменность 9 799 рабочих файлов
проверены в `assets/design/whitelist_validation.json`. Исходный `out` не очищался.

Опыт интерьеров:
[D:\work\Freelancer-Decomp\docs\ru\base_interiors_experience.md](D:/work/Freelancer-Decomp/docs/ru/base_interiors_experience.md) и
[D:\work\Freelancer-Decomp\docs\ru\base_interiors_history.md](D:/work/Freelancer-Decomp/docs/ru/base_interiors_history.md).
Опыт персонажей, включая отклонённые варианты:
[D:\work\Freelancer-Decomp\docs\ru\character_rounding_experience.md](D:/work/Freelancer-Decomp/docs/ru/character_rounding_experience.md).

Перед заменой выбранной сцены и после этапа: согласовать её реестр с ручными
правками, сохранить Blender, упаковать копии, обновить список и сделать snapshot:

```powershell
python D:\work\Freelancer-Decomp\tools\blender_workspace.py --topic ship_design --script D:\work\Freelancer-Decomp\tools\pack_ship_archive_sources.py
python D:\work\Freelancer-Decomp\tools\focus_design_sources.py
python D:\work\Freelancer-Decomp\tools\design_experience_index.py
python D:\work\Freelancer-Decomp\tools\design_archive.py snapshot --fast --label "Focused source checkpoint"
python D:\work\Freelancer-Decomp\tools\design_archive.py verify --all
```

Упаковщик проверяет исходные хеши и не перезаписывает рабочие оригиналы. Если хеш
изменился, сначала изучить пользовательские правки и обновить источник осмысленно.
Отбор сам ничего не удаляет. Для сокращения архивной копии нужен отдельный проверенный
`compact --plan`, затем `compact --apply`; рабочие каталоги не затрагиваются.
Для восстановления кораблей использовать prefix `out/ship_design/source_preservation/blender`.
Это локальная копия в проекте; commit/push или копия на другом диске не выполнялись.

## История прежних правил и проверок

Нижеследующие записи сохраняют опыт предыдущих сокращений. Их состав и команды
отбора заменены действующим списком выше; они не разрешают возвращать исключённые
категории результатов в архив.

Уточнение пользователя, 27 ноября 2026: **концепты сохранять полностью; из прототипов
хранить последний рабочий вариант, экспортированный в игру; весь опыт сохранять в MD.**
Это заменяет первоначальное требование сохранять каждую промежуточную модель.

Предыдущее уточнение: **в архив нужны blend-файлы, арты и исходные данные, из которых
собирается результат. Успешные CMP/DFM и остальные игровые модели пользователь
хранит в FL_MOD. Резервные копии готовых интерьеров в этот архив не входят.**

Последнее уточнение: **ценна уникальная геометрия именно в Blender, а кеш не нужен**.
Из корабельной архивной копии исключаются рендеры, скриншоты оригинальных моделей,
обводки, большие generated JSON с мешами/UV и копии уже упакованных текстур.
Оригинальные концепты сохраняются по одному экземпляру на SHA256; это исходный арт,
который нельзя пересоздать из модели. От `character_rounding` остаётся один компактный
`hassler_body.blend` с текстурами внутри и опыт в MD. Остальные его архивные файлы
и копии инструментов исключены; рабочий каталог инструментов остаётся в проекте.

Дизайн и кораблестроение остаются частью проекта. Постоянные копии находятся в
[D:\work\Freelancer-Decomp\assets\design](D:/work/Freelancer-Decomp/assets/design).
**Исходный `D:\work\Freelancer-Decomp\out` сохраняется целиком**, со всеми старыми
прототипами и резервными файлами. Чистится только копия, попадающая в
`D:\work\Freelancer-Decomp\assets\design`. Отбор не удаляет и не перемещает рабочие файлы.

## Состав

- Все оригинальные концепты, включая невыбранные варианты, точные промпты,
  исправления, параметры и связь результата с исходниками. Дубли изображений
  заменены индексом SHA256; скриншоты/обводки моделей считаются кешем.
- Все Markdown-журналы этапов и история их исправлений. Неудачные подходы и причины
  отклонения сохраняются даже после удаления бинарного прототипа из архива.
- По одной актуальной редактируемой сцене каждого готового корабля, связанной с
  последним подтверждённым игровым экспортом. Вместе с ней — исходная геометрия/UV,
  анимации, HP, исходники LOD/разрушений, рецепты экспорта и зависимости. Геометрия
  хранится в Blender. У freighter отдельная дополнительная сцена содержит
  разрушения и LOD, отсутствующие в последней сцене целого корпуса hold_repair.
- Текущая работа отдельно от установленной версии. BW ELITE2 B04/06 теперь выпущен
  в исходники Pythonlancer как bw_pir_vheavy_fighter, с LOD и разрушениями внутри Blender;
  после отдельного прямого запроса пользователя шесть файлов установлены в DATA и сверены.
- Текстуры, реально нужные сценам, редактируемые материалы, скрипты и рецепты.
  HP и структура анимаций сохраняются отдельно от бинарного игрового экспорта.

Выбор не определяется датой файла или максимальным номером. Реестр с доказательствами:
[D:\work\Freelancer-Decomp\assets\design\retained_models.json](D:/work/Freelancer-Decomp/assets/design/retained_models.json).
Пять установленных CMP ранее сверены чтением файлов игры. Игра и её конфигурация
не менялись. В реестре остаются внешние пути и SHA256 результатов в FL_MOD;
копии CMP/DFM/SUR/3DB, включая `source_preservation/released`, исключены из архива.
Их рабочие оригиналы в `out` остаются на месте.

Остальные дизайнерские темы пока сохраняют авторские входы консервативно:
выбор всех их финалов не приписывается корабельной проверке. Для character_rounding
действует явное исключение пользователя: только компактный Hassler, без других
персонажей, старых сцен, изображений и промежуточных выгрузок в архивной копии.
Сцена Hassler занимает 22 987 199 байт (21,92 МиБ), внешние изображения не нужны.
После сохранения и открытия проверены геометрия, UV, веса, скелет и исходный step_27.
Сводка опыта и 29 исторических версий заметок сохранены в
[D:\work\Freelancer-Decomp\docs\ru\character_rounding_experience.md](D:/work/Freelancer-Decomp/docs/ru/character_rounding_experience.md) и
[D:\work\Freelancer-Decomp\docs\ru\character_rounding_history.md](D:/work/Freelancer-Decomp/docs/ru/character_rounding_history.md).
В копии интерьерной темы также исключены рендеры, material sheets, неиспользуемые
извлечённые текстуры и source_scene/scene_mesh дампы. Blender-сцены, 268 реально
доступных внешних текстур и авторские параметры/контуры сохраняются. Собранные
TXM интерфейса из stage/originals/backups не дублируются; исходные UI assets остаются.

Дополнительный аудит старых сцен выявил уже отсутствовавшие до очистки ссылки:
48 текстур Bismarck в prototype_v1 (их используют две сцены) и 7 старых внешних
путей alien.blend. Их рабочие файлы и геометрия не изменялись. Сохранение Blender
не выдаётся за исправление этих прежних зависимостей. Это не относится к семи
выбранным корабельным сценам и компактному Hassler — их зависимости проверены.
Подробности: `D:\work\Freelancer-Decomp\assets\design\other_blend_audit.json`.
Исторический генератор может ссылаться на рабочий `out` или FL_MOD: этот архив
сохраняет редактируемые исходники, но не обещает автономный запуск всех старых
экспортных команд без переназначения их внешних путей.

Ручные HP шести кораблей и их структура/анимации сохранены в JSON:
[D:\work\Freelancer-Decomp\out\ship_design\source_preservation\authoring_controls](D:/work/Freelancer-Decomp/out/ship_design/source_preservation/authoring_controls).
362 hardpoint, точные исходные байты свойств, читаемые координаты, семантические
владельцы и хеш исходного CMP. Перенос проверен через UTF-сериализацию в памяти;
геометрия и игровые бинарные копии в эти JSON не упакованы.

Исторический результат предыдущего сокращения (до исключения кеша и character_rounding):
из архивной копии исключён 361 файл,
1 662 001 751 байт (1,55 ГиБ). Осталось 14 031 исходный файл, 6,71 ГиБ данных;
с учётом манифестов и истории каталог занимает около 6,85 ГиБ. Все 184 Blender-файла
сохранены с прежними SHA256, как и арты/MD; 356 соответствующих рабочих оригиналов
на месте и не изменены. Проверены 14 045 сохранённых версий файлов; 18 тестов
архиватора прошли. Это проверка хранения, не новая сборка моделей и не установка.
Эти числа не являются текущим размером после следующего сокращения; новый отбор
записан в `assets/design/unique_content_selection.json`, план — `unique_geometry_plan.json`.

Во время проверки обнаружены 22 отсутствовавшие архивные копии `space_arch_chunks`.
Они восстановлены из рабочих оригиналов с точно совпавшими SHA256; причина их
отсутствия не установлена. Удаление лишних копий продолжено только после успешной
полной проверки. Рабочие оригиналы не перезаписывались.
Отчёт:
[D:\work\Freelancer-Decomp\assets\design\source_only_validation.json](D:/work/Freelancer-Decomp/assets/design/source_only_validation.json).

## Обязательные записи опыта

После каждого этапа, в том числе неудачного, агент записывает в MD:

1. Задачу пользователя, исходную версию и точный источник ручных HP.
2. Что изменено; что принято и что отклонено, с причинами.
3. Уроки по форме, UV, материалам, анимации, LOD, SUR и разрушениям.
4. Проверки и их реальные ограничения; оставшиеся проблемы.
5. Откуда продолжать работу: абсолютные пути, зависимости и статус установки.

Старую запись не заменять новым выводом без следа: отметить, какое решение её
отменяет. Не выдавать прохождение технических проверок за художественное одобрение.
JSON-манифесты дополняют журнал, но не заменяют его.

Общий указатель на сохранённые журналы:
[D:\work\Freelancer-Decomp\docs\ru\design_work_log_index.md](D:/work/Freelancer-Decomp/docs/ru/design_work_log_index.md).
Корабельные выводы:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\model_work_experience.md](D:/work/Freelancer-Decomp/docs/ru/ship_design/model_work_experience.md).

## Сохранение и сокращение

Выбор задаёт
[D:\work\Freelancer-Decomp\assets\design\archive_config.json](D:/work/Freelancer-Decomp/assets/design/archive_config.json).
Перед новым этапом зарегистрировать его текущий каталог. Автопоиск всех Blender-файлов
выключен: иначе старые варианты снова заполнят архив. Обёртка Blender сохраняет
зарегистрированные файлы до и после запуска; ручные изменения и прочие генераторы
требуют явного снимка. Несохранённые правки открытого Blender в копию не попадают.
Отбор кораблей задают точные пути сцен/текстур в `retention_scopes`. Новый Blend
сначала включить в `retained_models.json`, проверить его зависимости; затем обновить
отбор. Новые оригинальные концепты обнаруживаются в каталогах concepts и учитываются
в индексе при запуске куратора. Он не удаляет ни рабочие, ни архивные файлы.

```powershell
python D:\work\Freelancer-Decomp\tools\design_experience_index.py
python D:\work\Freelancer-Decomp\tools\curate_unique_design_sources.py
python D:\work\Freelancer-Decomp\tools\design_archive.py snapshot --topic ship_design --label "Current model and review lessons"
python D:\work\Freelancer-Decomp\tools\design_archive.py verify --all
```

Обычный снимок не удаляет предыдущие файлы. После изменения отбора сначала проверить
актуальные исходники, затем создать и изучить план сокращения:

```powershell
python D:\work\Freelancer-Decomp\tools\design_archive.py compact --plan D:\work\Freelancer-Decomp\assets\design\next_retention_plan.json
python D:\work\Freelancer-Decomp\tools\design_archive.py compact --apply D:\work\Freelancer-Decomp\assets\design\next_retention_plan.json
```

Применение сверяет конфигурацию, манифесты, рабочие источники и байты архива. Оно
не удаляет ничего из рабочих каталогов или игры. История уникальных концептов и
MD остаётся восстановимой. Для удалённых дубликатов арта использовать индекс:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\art_archive_index.json](D:/work/Freelancer-Decomp/docs/ru/ship_design/art_archive_index.json).
Скриншоты/обводки оригинальных моделей исключены как кеш; они остаются в рабочем out.
Старые полные манифесты сохраняются как учётная история;
`retired_snapshots.json` указывает их сокращённые замены. Старые бинарные версии,
не входящие в новый отбор, после этого не обещаются как восстановимые.

`files/` содержит читаемые текущие копии, `history/` — исторические байты,
`snapshots/` — манифесты с SHA256. `LATEST.json` указывает актуальный снимок.
Копирование проверяет хеш до публикации; блокировка исключает конкурирующую запись.
Ссылки/junction не обходятся. Минимальный свободный запас — 8 ГиБ плюс объём операции.

## Восстановление

```powershell
python D:\work\Freelancer-Decomp\tools\design_archive.py restore --destination D:\work\Freelancer-Decomp\out\ship_design\tool_cache\restored_sources --prefix out/ship_design/source_preservation/blender/bw_pir_elite2.blend
```

Восстановление пишет в отдельную папку и отказывается перезаписывать существующее.
Для старого снимка передать `--snapshot snapshots/<имя>.json`; для сокращённых
снимков доступны их оставшиеся концепты и журналы. Абсолютные зависимости сцен
на другом компьютере нужно переназначить. Текстуры упаковать в Blender или
сохранить в проекте отдельно; сам архив не извлекает их из произвольных форматов.

Архив доступен для Git/LFS, но текущая локальная копия не означает commit/push
или резервирование на другом диске. Инструмент не выполняет сетевых операций
и не устанавливает модели в игру.
