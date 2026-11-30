# Character rounding ? historical notes

Preserved before archive-only pruning on 2026-11-27. These are dated historical instructions, not authorization to run old installers. The original out and tools remain intact.


## out/character_rounding/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/README.txt)

SHA256: `01e6f1ec51d43d3c0ddcd1ce15d7ad2ab2408c7a9152afb25d7885296fe43e03`

Хасслер, новая штатная основа: hassler/native_upper/index.html — шаг 27, установлен в игру.
Blender: hassler/native_upper/step_27/hassler_native_upper.blend; игровой: hassler/native_upper/game/rh_hassler_body.blend.
Предыдущий Meshy-прототип отклонён и сохранён в hassler/ только как история.
Опыт Хасслера и порядок работы: D:\work\Freelancer-Decomp\docs\ru\hassler_character_workflow.md

Эполеты Райхмана и Дитриха: epaulettes/index.html — установлены, файлы проверены.
Источники и порядок пересборки: ../../tools/character_rounding/EPAULETTES.txt.

Character rounding / скругление персонажей

Динамическое качество установлено: dynamic_quality/installed.json.
«Детали персонажей»: выкл./низкие — стандартные LOD; средние/высокие — с super LOD.
На высоких динамические переходы позже. Тени и карты нормалей сохранены.
Инструкция: ../../tools/character_rounding/DYNAMIC_QUALITY.txt.

Текущая установка: lods/remaining/installed.json — дополнительно 16 перчаток
с улучшенным LOD0 и исходным LOD1, 9 тел со штатной переключаемой парой LOD.
Перчатки: gloves/index.html; Blender: gloves/<имя>/hand.blend.
Отдельные MAT-исходники: gloves/materials/{br,li,rh,yel}_gloves.mat.
Инструкция: ../../tools/character_rounding/GLOVES_AND_NATIVE_LODS.txt.
История плана дальнего качества: ../../tools/character_rounding/DISTANCE_QUALITY.txt.

Предыдущая установка: lods/installed.json — дополнительный LOD у 82 улучшенных тел
и 8 обычных кистей. Новый Mesh0 — улучшенный; Mesh1 — исходная геометрия;
старые упрощённые уровни идут дальше. Эти 90 моделей сохранены.
Кисти: hands/index.html; исходники со скелетом: hands/<имя>/hand.blend.
Инструкция: ../../tools/character_rounding/HANDS_AND_LODS.txt.
Переключатель «Детали персонажей» находится в дополнительных настройках графики
и применяется после перезапуска. Старые пакеты ниже отражают историю улучшений;
их установщики напрямую поверх новой схемы LOD не использовать.

Актуальный план: ../../tools/character_rounding/PLAN.txt
Ограничения: ../../tools/character_rounding/policy.json

Редакция 4: локальная работа с контурами; максимум 2 000 треугольников
на тело Mesh0 по всем материалам. Плоские и уже подходящие участки сохранять.
torture и alien_nomad_body исключены из обработки и массовой установки.

li/, elite_focus/, all_bodies/ — исторические сравнения предыдущих проходов,
не готовый пакет под новый лимит. Исходные отчёты/резервные копии сохранены.
exclusions/ — проверка и откат моделей, исключённых пользователем.

Базовый набор: contours_2k/index.html.
Дополнение для верхних краёв наручей: bracer_starts/index.html.
В дополнении разрешено не более +100 треугольников на тело относительно базы,
суммарно на обе руки; итог не выше 2100. Это не общий рост бюджета остальных деталей.
Исходники генератора и проверок: ../../tools/character_rounding/.
Состояние установки: contours_2k/installed.json и bracer_starts/installed.json.
Отдельное улучшение трёх важных персонажей: hero_bodies/index.html.
Хетчер — верхние кромки жилетки и воротник; Трент и pl_male2_journeyman —
прежде всего концы рукавов. Для этих трёх тел отдельно разрешено +2000
треугольников к принятой модели; итог 3992 / 3964 / 4000 соответственно.
Редактируемые файлы: hero_bodies/<имя>/hero_body.blend.
Состояние установки этого дополнения: hero_bodies/installed.json.
Геометрия и обратные правки сохранены сжатыми отдельно от текстур.
Ноги и ступни сохраняются по исходнику; отдельное исключение — ремешок Хетчер.
Временные файлы на C: удалены. Все новые артефакты находятся здесь, на D:.



## out/character_rounding/bracer_starts/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\bracer_starts\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/bracer_starts/README.txt)

SHA256: `30754ffac8d3b1474c79b87c3d0ee92f25a1474059036b85d008f3a1d2860c7a`

Начала наручей: index.html
Генератор: tools/character_rounding/bracer_starts.py
Основа before.json.gz — установленный contours_2k; after.json.gz — новая геометрия.
contours_2k.blend в каждой папке содержит редактируемую новую модель и скрытый предыдущий вариант.
Лимит прироста +100 треугольников на тело, суммарно на обе руки; максимум 2100.
Веса, UV и остальные LOD сохранены. Игра и игровые анимации не запускались.
При установке только Mesh0 переносится через Pythonlancer DataFolder; после проверки временные бинарные патчи удаляются.



## out/character_rounding/contours_2k/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\contours_2k\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/contours_2k/README.txt)

SHA256: `b973ec10b708b39e705de23dedd2df1d5680017172af5fb6e21f42550cf63ed8`

Точечное улучшение тел персонажей, Mesh0 <= 2 000 треугольников

Откройте index.html: общие виды, крупные детали и ссылки на Blender-файлы.
Слева показана исходная малополигональная модель, справа результат.

Для каждого тела:
- contours_2k.blend: редактируемая геометрия, UV и группы весов; исходник
  скрыт в отдельной коллекции. Анимационный риг в файл не добавлялся.
- before.json.gz / after.json.gz: сжатые данные сеток и ссылки на текстуры.
- mesh0.utf.gz: новая геометрия Mesh0 без дублирования встроенных текстур.
- previous_mesh0.utf.gz: проверенная обратная правка для отката установки.
- report.json: исходник, хеши, числа треугольников и зоны обработки.

Текстуры Blender связаны с существующей папкой ../all_bodies/.
Сохраняйте её при переносе пакета. Полный DFM собирается из текущего
игрового контейнера и mesh0.utf.gz; остальные LOD, скелет и материалы
сохраняются. Изменение Blender-файла само по себе не обновляет игру.

Генератор: ../../../tools/character_rounding/contours.py --name ИМЯ_ТЕЛА
Проверка: ../../../tools/character_rounding/check_contours.py
Установка: ../../../tools/character_rounding/install_contours.py --apply
Запускать Python с -B из корня репозитория. Установка требует закрытой игры.
DATA изменяется только через Pythonlancer tools.data_folder.DataFolder.

validation.json: проверка восстановленных DFM.
blend_validation.json: повторное открытие и проверка всех Blender-файлов.
installed.json и apply_*.json: фактические результаты установки.

Из нового прохода исключены torture и alien_nomad_body.
Ноги и ступни сохранены по исходникам. Отдельно исправлен ремешок Хетчер.
Лимит относится к Mesh0 тела, без головы и отдельных кистей.
RU-анимации в игре этим инструментом не запускались; офлайн-проверка
весов и геометрии не является проверкой катсцен в игре.

Все артефакты этой версии находятся на D:. Временный пакет на C: удалён.



## out/character_rounding/hassler/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/README.txt)

SHA256: `32b3a293782d97abfcd97a7fdcacc9eb2bab38b4970739d3fc7a2805efd437d6`

ХАССЛЕР — ОФЛАЙН-ПРОТОТИП СО СКЕЛЕТОМ

Открыть: hassler_rigged.blend. Изображения и отчёт: index.html.
Модель не установлена. Исходники пользователя и игровые файлы не изменены.
Для этой первой пробы пользователь отдельно разрешил плотную геометрию
в пределах игрового формата, без прежнего лимита 2 000 треугольников.
Это исключение относится только к новому прототипу, не к остальным телам.

Источник формы: D:/Work/Meshy/Hassler1, FBX и карты Meshy, арты hassler1/2.png.
Основа пропорций, суставов и весов: установленный rh_male_elite_body.dfm.
Родные детали костюма: rh_hassler_head, rh_male_glove_left/right.
Эполеты Райхмана изучены как существующий пример; в этом прототипе сохранена
заострённая форма эполет из Meshy, соответствующая приложенному арту.

Голова и кисти Meshy исключены. Нативная голова/перчатки — отдельные объекты,
их исходная геометрия и UV не редактировались. В этом файле они следуют костям
тела через штатные hardpoint-преобразования; отдельный лицевой/пальцевый rig
не переносился. Для игры остаются существующие отдельные детали и их анимации.
Кобура срослась с туловищем в Meshy. Вместо вырезанной области восстановлена
замкнутая по окружности полоса пояса/талии с соединением исходных границ.
Новый чёрный подворотник прикрывает внутренний стык с нативной головой.

КОЛЛЕКЦИИ
EDIT — Hassler clothing: редактируемое тело и подкладка воротника.
RIG — native skeleton: 28 родных костей тела, базовые матрицы сохранены.
REFERENCE — native head and gloves: штатные голова и перчатки.
ARCHIVE — native body (disabled): установленное исходное тело.
ARCHIVE — full Meshy (disabled): плотный оригинал Meshy, развёрнутый для сравнения.
Обе архивные коллекции выключены в viewport И render.

ПОЗЫ
Кадры 1/150 — исходная поза; 30 — локти; 60 — плечи; 90 — шаг; 120 — поворот.
Это синтетическая проверка посадки, не воспроизведение игровых анимаций.
Выбрать RIG — native Rheinland и перейти в Pose Mode для ручной проверки.
Не применять Armature-модификатор, если нужны дальнейшие правки весов.

UV И ТЕКСТУРЫ
Meshy source UV — сохранённый исходный слой, включая локальную реконструкцию пояса.
EDIT — clothing charts — активная новая развёртка, сгруппированная по одежде.
Названия и прямоугольники участков: uv_regions.json; наглядная схема: uv_guide.jpg.
Атрибут полигонов clothing_region содержит номер участка в алфавитном порядке
его имени (с нуля). Исходная развёртка Meshy не используется новым материалом.
Карты в textures/: hassler_color.png, hassler_normal.png,
hassler_roughness.png, hassler_metallic.png — новые атласы 4096x4096.
hassler_uv_wire.png — прозрачный слой с сеткой для рисования поверх цвета.
После внешнего редактирования PNG обновить изображения в Blender (Reload).
Новая UV облегчает редактирование; она не улучшает сам рисунок Meshy.

ПРОВЕРКИ И ОГРАНИЧЕНИЯ
validation.json: повторное открытие blend, матрицы/иерархия костей,
неизменность головы/перчаток/исходников, нормализация весов, тестовые позы,
диапазон индексов DFM с учётом разрывов UV/нормалей.
Игровой DFM не экспортирован; в игре эта версия не проверялась.
Дальние LOD и окончательная оптимизация отложены по просьбе пользователя.
Это новый образ Хасслера, а не массовая замена общего rh_male_elite_body.
При последующей интеграции лучше выделить отдельный body для его костюма.

ВОСПРОИЗВЕДЕНИЕ ИЗ КОРНЯ РЕПОЗИТОРИЯ
python -B tools/character_rounding/hassler_prepare.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_inspect.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_build.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_uv.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_finish.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_check.py
python -B tools/character_rounding/hassler_gallery.py

Эти команды пересоздают прототип. Ручные правки blend предварительно сохранить
под отдельным именем внутри этой же тематической папки.



## out/character_rounding/hassler/native_upper/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/README.txt)

SHA256: `47df3fd95376ee121fd6a2103d666a9169e4f3428d598bea0cd82baf8123856b`

Текущая версия: rh_hassler_body, шаг 27 — установлен в игру.
Blender: step_27/hassler_native_upper.blend; игровой: game/rh_hassler_body.blend.
Галерея: index.html; описание: game/README.txt.
Опыт, причины ошибок и пересборка: D:\work\Freelancer-Decomp\docs\ru\hassler_character_workflow.md

Текущая версия: rh_hassler_body, шаг 21 — проверен и подготовлен к установке.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_21/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body, шаг 21 — установлен в игру.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_21/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body, шаг 21 — проверен и подготовлен к установке.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_21/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body, шаг 21 — установлен в игру.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_21/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body, шаг 21 — проверен и подготовлен к установке.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_21/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body, шаг 18 — установлен в игру.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_18/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body, шаг 18 — проверен и подготовлен к установке.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_18/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body — установлен в игру.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_17/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: rh_hassler_body — проверен и подготовлен к установке.
Blender: game/rh_hassler_body.blend; редактируемая основа: step_17/hassler_native_upper.blend.
Описание: game/README.txt. Галерея: index.html.

Текущая версия: шаг 17 — возвращена плотная посадка ремня, поправлены только места выступания ткани.
Blender: step_17/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_17/README.txt. Общее расширение шага 16 отклонено.

Текущая версия: шаг 16 — ремень чуть шире, ткань брюк больше не пересекает его.
Blender: step_16/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_16/README.txt. Остальная модель шага 15 сохранена.

Текущая версия: шаг 15 — уменьшенный пояс с промежутком под мундиром; зелёные брюки и серые сапоги по br_male_elite.
Blender: step_15/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_15/README.txt. Принятый верх сохранён.

Текущая версия: шаг 14 — пояс под мундиром по li_scrote, золотая рамка и рейнландская фурнитура.
Blender: step_14/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_14/README.txt. Принятый верх шага 13 сохранён.

Текущая версия: шаг 13 — серая ткань воротника и чёрная рубашка Вильгельма на принятой форме шага 12.
Blender: step_13/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_13/README.txt. Принятая геометрия: accepted_shape.json; step_12 сохранён.

Текущая версия: шаг 12 — уменьшенные симметричные наплечники, зелёные рукава под опорами и серый свисающий воротник с красным кантом.
Blender: step_12/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_12/README.txt. Предыдущие шаги сохранены.

Текущая версия: шаг 11 — тонкие эполеты с подвёрнутым краем, открытые серые наплечники и золотая изнанка воротника.
Blender: step_11/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_11/README.txt. Предыдущие шаги сохранены.

Текущая версия: шаг 10 — эполет полностью огибает наплечник и доходит до основания воротника; воротник расправлен наружу поверх него.
Blender: step_10/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_10/README.txt. Предыдущие шаги сохранены.

Текущий вариант: шаг 09 — длинные эполеты по разметке, красная ткань ниже синей границы, свисающий серый воротник и округлые наплечники.
Blender: step_09/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_09/README.txt. Предыдущие шаги сохранены.

Текущий вариант: шаг 08 — подогнанные увеличенные эполеты, три петли аксельбанта, открытая штатная шея.
Blender: step_08/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_08/README.txt. Предыдущие шаги сохранены.

Текущий вариант: шаг 07 — золотая полочка опущена по рисунку пользователя, красная изнанка снаружи; воротник отдельный, шея чёрная.
Blender: step_07/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_07/README.txt. Предыдущие шаги сохранены.

Текущий вариант: шаг 06 — длинный левый воротник продолжается в раскрытый перед мундира; свободный угол освобождён у правого плеча.
Blender: step_06/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_06/README.txt. Предыдущие шаги сохранены.

Текущий вариант: шаг 05 — единый мундир с рукавами; раскрытая золотая полочка с красной изнанкой и отдельным концом серого воротника.
Blender: step_05/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_05/README.txt. Предыдущие шаги сохранены.

Текущий вариант: шаг 04 — раскрытый мундир, свисающий красный отворот и воротник.
Blender: step_04/hassler_native_upper.blend. Галерея: index.html.
Подробности: step_04/README.txt. Предыдущие шаги сохранены.

ТЕКУЩИЙ ВАРИАНТ: шаг 03 — step_03/hassler_native_upper.blend. Общая сетка кителя-жилета, воротника и плеч; ровный красный кант. Подробности: step_03/README.txt.

ХАССЛЕР — НОВАЯ РАБОТА НА ОСНОВЕ ШТАТНЫХ МОДЕЛЕЙ

Первый шаг: step_01/hassler_native_upper.blend.
Просмотр: index.html; проверки: step_01/validation.json.

Предыдущий прототип с перенесённой геометрией Meshy пользователь отклонил.
Он сохранён в родительской папке как история и не является основой этой версии.
Новая версия строится на установленном rh_male_elite_body. Отдельного файла
rh_male_body в текущем наборе тел нет; используется явно названный пользователем
rh_male_elite_body. Meshy здесь служит только прежней объёмной подсказкой:
его меш и атлас не импортировались в новый Blender-файл.

ИСТОЧНИКИ
- rh_male_elite_body: реальное тело, пропорции, суставы, UV и веса.
- rh_reichman_body: скопированная геометрия эполет с родными UV и нормалями.
  Посадка: наружу на 12 мм и вверх на 15 мм для более широких плеч elite.
- rh_wilham_body и wilham.JPG: ориентир конструкции воротника и одежды.
- hassler1.png / hassler2.png: основная композиция нового костюма.
Пути и SHA256 источников: source_audit.json.

ЧТО СДЕЛАНО В ШАГЕ 01
Сохранён родной торс, рукава, пояс, нижняя часть тела, голова и перчатки.
Старые длинные плечевые пластины elite удалены целиком по связным компонентам;
они занимали два материала. На их месте — эполеты Райхмана.
Верхняя часть содержит вручную построенный серый воротник, чёрную внутреннюю
вставку, красный лацкан, золотую нагрудную панель, левую плечевую полосу,
Y-образную отделку спины и один шнур аксельбанта.
Контуры панелей заданы вручную по арту и вырезаны по настоящим треугольникам
штатного торса. Положение, нормали и веса берутся с этой поверхности.
Серая часть воротника построена по двум явным направляющим; её толщина и
край остаются редактируемыми модификаторами. Стык внутренней вставки с телом
закреплён на родных вершинах, чтобы не раскрывать плечевые швы.

ЭТО ЭТАП ФОРМЫ
Новые детали выделены отдельными объектами в EDIT — native costume upper study.
Воротник и лацкан имеют пробные цвета материалов. Золотой орнамент временно
взят из родной текстуры Райхмана. Это не утверждённый рисунок ткани Хасслера.
Оцениваем посадку воротника, ширину/положение эполет, форму лацкана и золотых
панелей. Полировку фактуры, новый общий атлас и тонкую отделку делать после
согласования формы. Нижнюю часть, пояс и кисти этим шагом не переделываем.

В BLENDER
EDIT — редактируемые части. RIG — родной скелет тела (28 костей).
CONTEXT — штатные голова и кисти. ARCHIVE — три исходных тела для сравнения.
REFERENCE ART — фронтальный/задний арт Хасслера и арт Wilham.
Архивные модели и арт выключены одновременно в viewport и render.
Таймлайн содержит синтетические позы: 1 — исходная, 30 — локти, 60 — плечи,
90 — шаг, 120 — поворот, 150 — исходная. Это не проверка игровых анимаций.

Граница родного тела и новой отделки сохранена намеренно: можно менять воротник
или панель отдельно, не пересобирать ноги и не терять исходные веса тела.
Игровые файлы не менялись. Экспорт DFM, установка и окончательные LOD не входят
в этот первый визуальный шаг.

ПЕРЕСБОРКА ИЗ КОРНЯ РЕПОЗИТОРИЯ
python -B tools/character_rounding/hassler_native_prepare.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_upper.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_check.py

Пересборка заменяет автоматический step_01; ручную правку сохранять отдельным
blend в этой же папке. Исходные игровые файлы и предыдущий прототип сохраняются.



## out/character_rounding/hassler/native_upper/game/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\game\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/game/README.txt)

SHA256: `d2ed883f1784ee87a78e2440e3952ec3f1369ca38d54e04a7d10eb1d0545a4eb`

RH_HASSLER_BODY — Установлен в игру
Текущая авторская версия: step_27. Более полный верх рукава, плавный переход к локтю и привязка к ключице.
Игра: D:\Games\FL_MOD\DATA\CHARACTERS\BODIES\rh_hassler_body.dfm
Исходник: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_27\hassler_native_upper.blend
Игровой Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\game\rh_hassler_body.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
SHA256 DFM: 210bf3b5670b136ccdce3dda9a35a93ec70d1df3d49c397929e8e4365235f9ee
SHA256 исходника: 11634e5b8ccb1faf54b121a6c80b3d40e4a85be38464022c9ff48bc2464b9e74
Шаг 27: расширена верхняя/наружная часть рукава, максимум движения 35 мм. Обе руки.
Швы с корпусом и предплечьем неизменны; подмышечное расширение затухает, кости не двигались.
Проверены 22 позы; площади верхних сечений больше прежних минимум на 35.7%.
Верх серого наплечника сужен на 28% в плане, 1286 нижних вершин сохранены.
Внешний золотой край опущен дугой максимум на 26.4 мм, центральная высота сохранена.
Золотые возвраты заправлены под серый воротник; закрытые сетки эполетов и опор сохранены.
Рукава: плавные веса вдоль сшитых сечений; локальная правка подмышек в нескольких позах.
Ткань RH elite: непрерывная развёртка рукавов, 85% текстуры, roughness 0.9, specular 0.1.
Стыки рукавов проверены после повторного открытия Blender, исходная топология сохранена.
Кости RH elite, Cons, inverse bind, hp_head/hp_neck, голова и пояс не перемещались.
Правый торец: 6 новых треугольников соединяют отворот с внутренней стенкой;
толщина 2.4 мм. Граничные вершины и веса общие. Сохранён на всех пяти LOD.
LOD: 48680, 18858, 12866, 10290, 9254 треугольников.
Проверки: collar_end_validation.json — боковая щель; collar_opacity_validation.json —
внутренняя стенка; collar_validation.json — шейный шов в 27 позах;
neck_regression.json — раздельные hp_head/hp_neck. Отчёты привязаны к хешу DFM.
17 материалов DcDt, DDS/DXT1 с mip-цепочками, максимум 4 веса, индексы <65536.
Свежий salt: 4852460796ed; resource mapping в native_build.json.
Костюм и Pythonlancer уже подключены. DATA пишется через tools.data_folder.DataFolder.
После проверки установки удаляются staging DFM/DDS, промежуточные mesh JSON и
временные rollback-копии. Исходники Blender, инструменты, изображения и отчёты сохраняются.
Игра не запускалась; проверки офлайн, без IK и лицевой анимации сцены.



## out/character_rounding/hassler/native_upper/step_02/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_02\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_02/README.txt)

SHA256: `dbd80be937b8fff88801ee76988f5fd05d20fd357669980e79c3c67eddad86dc`

ХАССЛЕР — ШАГ 02

Файл: hassler_native_upper.blend. Обзор: ../index.html.
Родитель: ../step_01/hassler_native_upper.blend — сохранён без изменений.

ИЗМЕНЕНИЯ
Голова опущена на 0.025 м без изменения её формы, UV или весов.
Body_Head и Head_End опущены на ту же величину; иерархия сохранена.
Остальные 26 костей и геометрия штатного тела, кистей и эполет неизменны.
Скорректированные inverse bind и hp_head записаны в report.json для будущего
экспорта. Это пока Blender-посадка; перенос в DFM и совместимость с настоящими
игровыми анимациями требуют отдельной проверки.

Воротник построен из 52 реально выбранных треугольников rh_wilham_body.
Выбор сделан по UV острову воротника и пространственным координатам; скопированы
наружная и внутренняя стороны перегиба. Посадка снижена, передние концы сделаны
асимметричными. Сохранены UV ткани Wilham; красная окантовка переведена в серую
узлом материала, исходная текстура не изменена. Subdivision остаётся модификатором.

Эполеты: геометрия из rh_reichman_body, текстура из rh_deidrich_body,
материал rh_dedrich_body_1. Старая UV хранится первым слоем для сравнения,
активная развёртка Dietrich shoulder artwork получена переносом по соответствующей
поверхности левого/правого плеча. Происхождение каждой вершины: epaulette_uv_transfer.json.
Нагрудная панель, плечевая полоса и Y на спине используют отдельную ткань
rh_dedrich_body_3. UV непрерывны по общим координатам тела, без сбросов по треугольникам.
Это материал для прототипа; отдельный финальный атлас костюма пока не выпекался.

Чёрная вставка укорочена под новую посадку головы. Все 14 общих позиций её
присоединения к телу закреплены. Чёрный нагрудник отведён за красный лацкан:
в предыдущей версии они лежали на одинаковой глубине и пересекались.

РЕДАКТИРОВАНИЕ
Новые детали — отдельные объекты в EDIT — native costume upper study.
01 Collar — Wilham folded construction: редактируемая основа и модификатор сглаживания.
02 Epaulettes — Reichman source geometry: два UV слоя, активен материал Дитриха.
RIG — native Rheinland: положение головы уже подогнано; исходные inverse bind
изменённых костей сохранены как original_native_inverse_bind.
ARCHIVE и REFERENCE ART скрыты и в viewport, и при рендере.
Таймлайн содержит только синтетические позы для визуальной подгонки.
Ручные изменения сохранять отдельным .blend в этой же папке: пересборка заменяет
автоматический hassler_native_upper.blend, но не родительский step_01.

ПРОВЕРКИ
validation.json связан с SHA256 сохранённого Blender-файла.
Проверены форма головы и её смещение, кости, неизменность тела/кистей/эполет,
шейный шов, нормализация весов и отсутствие треугольников с нулевой площадью UV
в авторских мешах. Показаны текстурные виды, профиль, синтетический поворот и
геометрия с отсечением обратных граней. Это не проверка запуска в игре.
Исходные DFM, пользовательские файлы и игровые настройки не менялись.

ПЕРЕСБОРКА ИЗ КОРНЯ РЕПОЗИТОРИЯ
python -B tools/character_rounding/hassler_dietrich_prepare.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step02.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step02_check.py
python -B tools/character_rounding/hassler_step02_review.py



## out/character_rounding/hassler/native_upper/step_03/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_03\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_03/README.txt)

SHA256: `0ac1d24e9d31384fe5cb5eefdf2cefc4b9c8dc60b36c0cd807cd53fc2273d3d5`

ХАССЛЕР — ШАГ 03: КИТЕЛЬ-ЖИЛЕТ

Открывать hassler_native_upper.blend. Галерея: ../index.html.
Родитель step_02/hassler_native_upper.blend сохранён без изменений.

КРОЙ И ИСТОЧНИКИ
Небольшие исходные hassler1.png/hassler2.png — основные визуальные ориентиры.
Плечевая золотая часть интерпретирована как продолжение кителя к воротнику,
с переходом в Y-образную отделку спины. Эти контуры заданы вручную и хранятся
в pattern.json. Автоматического распознавания изображения здесь нет.
li_scrote_body изучен по настоящему DFM, текстурным видам и профилю: он задаёт
принцип свободного объёма жилета над ремнём. Его костюм не скопирован целиком.
Wilham использован как конструктивный пример внутренней стойки и перегиба.
Геометрия нового воротника авторская, со свободным длинным левым концом.
Золотые ткани — rh_deidrich_body: отдельные исходные рисунки плеч и кителя.

УСТРОЙСТВО BLENDER
10 Tunic-vest — continuous shell and collar: общая связная контрольная сетка.
Цветные поля являются её гранями; это не набор наложенных друг на друга пластин.
Воротник пришит общими вершинами. Отдельный модификатор задаёт толщину 2.4 мм.
11 Red binding — continuous 3 mm seams: кант из границ кроя и открытых краёв.
Его радиус везде 1.5 мм; скрытые швы под отворотом и стыки двух золотых рисунков
исключены. Это намеренно отдельная редактируемая деталь, как настоящая тесьма.
12 Inner shirt — torso and fitted black neck: подкладка и нижняя рубашка,
закрывающая проймы и горловину. Она подогнана внутрь оболочки жилета.
13 Aiguillette — fitted to tunic volume: шнур на новом объёме.
00 Native sleeves and lower body: штатные рукава и низ; скрытые торсовые грани
старой формы убраны в этом производном варианте. Пояс сохранён полностью.
Голова, кисти, их геометрия и посадка, а также все 28 костей — как в шаге 02.
Вес жилета, канта и нижней рубашки привязан к корпусу и ключицам. Ближайшие
веса верхних частей рук у пройм перенесены на кости корпуса: жилет не должен
вытягиваться вслед за рукой. Штатные веса рукавов сохранены.

ARCHIVE — step 02 separate panels содержит прежний набор деталей.
Архивные коллекции отключены и в viewport, и при рендере. Исходники игрового
тела дополнительно доступны в прежней коллекции ARCHIVE — original references.
Для ручных правок сохранять отдельный .blend в этой же папке: генератор заменяет
автоматический hassler_native_upper.blend внутри step_03.

ПРОВЕРКА И ГРАНИЦЫ ЭТАПА
validation.json связан с SHA256 сохранённого файла. Повторно проверены связность,
общий шов воротника, нормали, открытые контуры, веса и UV; сохранность пояса,
нижних граней, головы, кистей и костей; неизменность исходных DFM и предыдущего
Blender. Границы контроля одежды — низ, горловина и две проймы; толщина закрывает
их торцы. Показаны реальные отсечения обратных граней и синтетические позы.
Числа треугольников в отчёте включают Solidify и объёмную тесьму. Это подробный
редактируемый прототип; финальная игровая сетка и LOD ещё не подготовлены.
Игровых анимаций, запуска игры, DFM-экспорта и установки не было.

ПЕРЕСБОРКА ИЗ КОРНЯ РЕПОЗИТОРИЯ
python -B tools/character_rounding/hassler_scrote_prepare.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step03.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step03_check.py
python -B tools/character_rounding/hassler_step03_review.py



## out/character_rounding/hassler/native_upper/step_04/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_04\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_04/README.txt)

SHA256: `9bb98217261f0a34529ca444b47f53f7ffc8133447bb8f6f1755c42e7c8df47f`

ХАССЛЕР — ШАГ 04: РАСКРЫТЫЙ МУНДИР

Открывать hassler_native_upper.blend. Галерея: ../index.html.
Родитель step_03 сохранён без изменений; его галерея — ../index_step03.html.

УТОЧНЕНИЕ КОНСТРУКЦИИ ОТ ПОЛЬЗОВАТЕЛЯ
Красный цвет — часть самого кителя, не нижняя красная рубашка.
Правый борт расстёгнут, отогнут наружу и свисает; видна его красная сторона.
Серый воротник — продолжение этой конструкции, его свободный конец также свисает.
Фотография офицерского мундира объясняет крой. Основная форма/палитра остаются по
hassler1.png/hassler2.png. Задние красные линии сверены со швами rh_male_elite_body.
Выступающие эполеты возвращены; отделка кителя доходит под них и к воротнику.
Аксельбант на этом этапе не перерабатывался.

РЕДАКТИРОВАНИЕ
10 Open tunic — turned red facing and hanging collar: одна связная сетка кителя.
Красный отворот и серый воротник выделяются по материалам; редактируемые контуры
перегиба и свободного края хранятся также в report.json / fold / *_rail.
Красное находится только на отвёрнутой ткани, прежняя красная накладка удалена
из нового видимого кителя. Архив шага 03 остаётся скрытым.
Толщина ткани 2.4 мм задаётся Solidify после Armature.
11 Red binding: отдельная окантовка диаметром 3 мм, полученная из границ кроя.
12 Inner shirt: прежний чёрный ворот нижнего слоя и зелёная внутренняя оболочка.
14 Projecting epaulettes: форма штатных плечевых деталей Рейхмана, UV/текстура
Дитриха из шага 02; посадка подогнана к общему плечу, серая подкладка 8 мм.
13 Aiguillette: посадка предыдущего шага, без новой детализации.
00 Native sleeves and lower body: неизменённые рукава и низ из шага 03.
Голова, кисти и скелет также сохранены точно; повторного опускания головы нет.
Все ARCHIVE-коллекции отключены одновременно в viewport и render.

Для ручной правки сохранять отдельный .blend рядом: генератор пересобирает
автоматический hassler_native_upper.blend внутри step_04.

ВОСПРОИЗВЕДЕНИЕ И ПРОВЕРКИ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step04.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step04_check.py
python tools/character_rounding/hassler_step04_review.py
Генератор начинает с сохранённого step_03; исходники/игра доступны только для чтения.
validation.json связан с SHA256 готового Blender и проверяет сохранность родителя,
головы/кистей/рукавов/пояса/низа/скелета, общую сетку, границы, UV и веса.
Геометрический зазор перед грудью измеряется отдельно от цвета материала.
Показаны пробные позы и рендеры с отсечением обратных граней.
Это не полноценная проверка всех игровых анимаций и не готовый игровой экспорт.
Оптимизация тела и LOD отложены до принятия формы. В игру не установлено.



## out/character_rounding/hassler/native_upper/step_05/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_05\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_05/README.txt)

SHA256: `78cac9d4fff876c4326bba4adea28a52b508504ffd56a4094bc60b86e8e17df0`

ХАССЛЕР — ШАГ 05: ЕДИНЫЙ МУНДИР И РАСКРЫТАЯ ЗОЛОТАЯ ПОЛОЧКА

Blender: hassler_native_upper.blend. Галерея: ../index.html.
Предыдущий step_04 сохранён неизменённым, галерея ../index_step04.html.

КОНСТРУКЦИЯ ПО ПОСЛЕДНЕМУ УТОЧНЕНИЮ ПОЛЬЗОВАТЕЛЯ
Золотой мундир раскрывается как оболочка: золотой снаружи, красный изнутри.
Красная ткань видна также ЗА отогнутой золотой полочкой.
Серый воротник относится к другой части кроя; справа он имеет собственный
короткий свободный край выше полочки. Это не красный конец серого воротника.

ЧТО ИЗМЕНИЛОСЬ
10 Sewn uniform — sleeves and opened gold front: корпус, новые плечевые
переходы, рукава и сохранённые штатные наручи соединены общей сеткой.
Открытых пройм жилета больше нет. Стыки с исходными предплечьями также сварены
общими вершинами, без T-стыков; веса плавно переходят от корпуса к рукам.
Зелёная ткань согласована между корпусом и рукавами. Нормали рукавов перенесены
с фактической штатной модели с плавным переходом по весам костей: это сглаживает
тень у стыка плотной авторской сетки и исходного предплечья. Геометрия и UV штатных
наручей сохранены. Плечевой переход авторский; рукав не является цилиндром,
его конечные контуры взяты с фактических пройм и сечения штатного предплечья.

Полочка имеет золотой материал на наружной поверхности. У Solidify отдельная
таблица внутренних материалов: обратная сторона золотого кителя — красная.
На отогнутой полочке к наблюдателю обращена именно эта изнанка.
Серый воротник пришит к другой части горловины, его конец не соединён с полочкой.
Группы индексов граней/краёв доступны в report.json / flap и collar.
15 Red coat underlap: красная внутренняя ткань за раскрытием. Чёрная шея остаётся.
11 Red binding: красный кант; технический стык рукава на уровне предплечья
не подчёркивается кантом. 14 Epaulettes и 13 Aiguillette — предыдущая посадка.
00 Native lower body and belt: неизменённые исходные вершины, пояс и низ.
Все прежние верхние детали доступны в скрытом ARCHIVE шага 04.

ПРОВЕРКА
validation.json привязан к SHA256 сохранённого и повторно открытого Blender.
Проверены связность, швы плеч/предплечий, нормали отогнутой ткани, отдельное
окончание воротника, золотой наружный/красный внутренний материалы, UV и веса.
Проверена сохранность головы, кистей, скелета, пояса, низа и геометрии/UV наручей.
Показаны пробные позы плеч, локтей и поворота, а также отсечение обратных граней.
Это не полная игровая проверка всех анимаций и не готовый экспорт/LOD.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step05.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step05_check.py
python tools/character_rounding/hassler_step05_review.py
Генератор начинает с step_04. Для ручных правок сохранять отдельный .blend рядом:
автоматический hassler_native_upper.blend пересобирается генератором.
Игра и исходные DFM не изменяются; модель не установлена в игру.



## out/character_rounding/hassler/native_upper/step_06/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_06\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_06/README.txt)

SHA256: `da4659601adce333980883bec516aa7944fd6360f1a11f02eeed8a18409fc0e8`

ХАССЛЕР — ШАГ 06: ПРОДОЛЖЕНИЕ ЛЕВОГО ВОРОТНИКА В РАСКРЫТЫЙ ПЕРЕД

Blender: hassler_native_upper.blend. Галерея: ../index.html.
Предыдущий step_05 сохранён неизменённым; галерея ../index_step05.html.

ПОСЛЕДНЕЕ УТОЧНЕНИЕ ПОЛЬЗОВАТЕЛЯ
Ориентир — длинный конец воротника со стороны ЛЕВОЙ руки персонажа.
Раскрытый мундир продолжает именно этот конец. У правого плеча находилась
застёжка: после расстёгивания свободный угол открывается и свисает.
Это заменяет трактовку шага 05 с отдельным правым клапаном.
На фронтальном изображении левая рука персонажа находится справа.

УСТРОЙСТВО
10 Sewn uniform — left collar into released front: у длинного левого конца
воротника теперь общий поперечный шов с отворотом полочки — 6 вершин и 5 рёбер.
Серый участок и золотая полочка с красной изнанкой образуют непрерывный край.
Короткий правый конец воротника сохраняется на фиксированной стороне горловины.
Верхняя правая часть золотого переда немного раскрыта вниз, в пределах груди;
сшитые рукава, их геометрия/UV/веса и перенесённые штатные нормали сохранены.
Материалы изнанки явно назначены через Solidify: золотая полочка красная изнутри.

15 Red coat underlap — exact sewn backing: красный слой за раскрытием,
вырезанный по фактическим треугольникам внутренней ткани, с отступом 2.5 мм.
Старая приблизительная сетка подкладки оставляла просветы при новом раскрытии;
она сохранена только в отключённом архиве шага 05.

REFERENCE — fastening construction: скрытая коллекция с двумя ориентирами:
Right shoulder fastening — closed-position reference и Released corner.
Первая точка — авторский ориентир застёжки, не обнаруженный игровой hardpoint.
Она нужна для понимания направления раскрытия; новая пуговица не моделировалась.
Контуры и общий шов доступны в report.json / seam. Архивы и ориентиры отключены
одновременно в viewport и render. Остальные части персонажа сохранены из step_05.

ПРОВЕРКИ И ВОСПРОИЗВЕДЕНИЕ
validation.json привязан к SHA256 повторно открытого Blender. Проверены общий
шов воротника/полочки, замкнутые плечи/предплечья, сохранность исходных деталей,
UV, веса, материалы изнанки и зазор красной подкладки относительно чёрной ткани.
Приведены пробные позы и изображение с отсечением обратных граней.
Это не полная проверка игровых анимаций. Экспорт/LOD и установка не выполнялись.

python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step06.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step06_check.py
python tools/character_rounding/hassler_step06_review.py

Для ручной правки сохранять отдельный .blend рядом: автоматический файл
hassler_native_upper.blend пересобирается генератором из step_05.



## out/character_rounding/hassler/native_upper/step_07/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_07\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_07/README.txt)

SHA256: `2e3f7b337af6b044c813a46415ecd4eb1e8e57d206ef7e7c5a12d66abab0f7d8`

ХАССЛЕР — ШАГ 07: ОПУЩЕННАЯ ЗОЛОТАЯ ПОЛОЧКА С КРАСНОЙ ИЗНАНКОЙ

Blender: hassler_native_upper.blend. Галерея: ../index.html.
Основной ориентир: ../source/open_uniform_study/user_front_opening_step07.png.
Исходный рисунок сохранён без изменений. Трактовка шага 06 заменена новым рисунком.

КОНСТРУКЦИЯ
Слева на фронтальном изображении (правая сторона персонажа) удалены верхние
золотые грани до эполета. Вместо них видна красная внутренняя ткань.
Ниже диагонального сгиба золотая полочка отогнута вперёд и свисает вниз.
Её видимая сторона — красная изнанка; обратная сторона — золотая ткань мундира.
Сгиб пришит к нижнему золотому переду, а не к серому воротнику.
Серый воротник заканчивается отдельно. Центральная область шеи/груди чёрная.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study содержит рабочую модель.
10 Sewn uniform — lowered gold front with red reverse:
  общая оболочка мундира, сшитые рукава, отдельное окончание воротника и
  отогнутая полочка. Последние грани — новая полочка; точные индексы есть
  в report.json / flap. Контур сгиба: flap.hinge_vertices; свободный край:
  flap.free_edge_vertices. Точечные boolean-атрибуты EDIT — hanging gold front,
  EDIT — front fold hinge и EDIT — free hanging edge помечают эти участки.
  Это атрибуты выделения, а не дополнительные группы весов скелета.
  Внешние грани полочки имеют золотой материал. Solidify назначает их обратной
  стороне красную ткань. Не менять золотой материал на красный на основной сетке:
  при текущем выворачивании это поменяет стороны местами.
15 Exposed red tunic lining — upper right chest:
  верхняя красная ткань, расположенная на 6 мм глубже удалённого золотого слоя.
  Её можно редактировать отдельно; прежнего золотого перекрытия под ней нет.
12 Inner shirt — torso and fitted black neck.002:
  неизменённая чёрная ткань шеи/груди. Широкая красная вставка шага 06 скрыта.
11 Red binding — continuous 3 mm seams.004:
  кант, построенный по актуальным границам и материалам.

Все ARCHIVE и REFERENCE отключены и во viewport, и в render. Предыдущий вариант
сохранён в step_06 и в архиве сцены. Голова, кисти, нижняя часть и пояс, эполеты,
аксельбант, скелет и ранее сшитые рукава сохранены. Геометрия независимого
воротника/рукавов берётся из step_05; step_06 — неизменённый родитель обзора.

ПРОВЕРКИ
SHA256 Blender: 51c2edb88c5b9e2c25477b7f530226b51f4577aa71c22e08f57288a8e6bac6e2
Повторное открытие: успешно. 33 общих рёбер сгиба с золотым передом;
0 общих вершин новой полочки с серым воротником. UV без вырожденных треугольников,
максимум 4 кости на вершину. Полная оболочка остаётся одной связной сеткой.
Тело с модификаторами: 34112 треугольников, без головы/кистей.
Контуры вручную заданы по рисунку; это не автоматическая реконструкция изображения.
Показаны пробные Blender-позы. Игровые анимации, LOD и DFM ещё не финализировались.
Физика ткани не добавлялась; в игру ничего не устанавливалось.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step07.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step07_check.py
python tools/character_rounding/hassler_step07_review.py

Ручные изменения сохранять отдельным .blend рядом: hassler_native_upper.blend
пересобирается генератором. Предыдущие шаги генератор не перезаписывает.



## out/character_rounding/hassler/native_upper/step_08/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_08\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_08/README.txt)

SHA256: `7756b70d461efaee202cb6855eebab4c5dee446f650a6fcb3969e53d5375f382`

ХАССЛЕР — ШАГ 08: ПОСАДКА ВЕРХА, ТРИ ПЕТЛИ, ОТКРЫТАЯ ШЕЯ

Blender: hassler_native_upper.blend. Галерея: ../index.html.
Предыдущая версия step_07 сохранена; галерея ../index_step07.html.
Источник формы — исходный арт Хасслера и одобренное раскрытие из step_07.

ЧТО ИЗМЕНЕНО
Красная ткань у правого плеча убрана внутрь и вниз, под эполет. Форма и
геометрия нижней раскрытой золотой полочки с красной изнанкой сохранены.
Эполеты увеличены по ширине от внутренней опоры на 12%, в глубину на 38%,
сдвинуты вперёд на 14 мм и выше на 20 мм относительно step_07. Их прежние
пропорции/изгиб использованы как основа; текстура и UV Дитриха сохранены.
Серая объёмная подложка построена между фактической нижней стороной золотого
верха и поверхностью плеча. Её верх следует весам эполета, низ — весам плеча.
Золотая оболочка имеет толщину 1.5 мм. Подложка закрывает пустоту под ней.

Аксельбант теперь состоит из трёх отдельных петель разной длины. Основной
шнур диаметром 6.6 мм, два остальных — 5.6 мм. Они выходят из зоны под левым
эполетом и закрепляются на левой полочке. Шнуры перекрывают в воздухе резкое
углубление плеча/груди; прямое следование глубине этого углубления давало
пересечения. Первые четыре сечения принадлежат зоне крепления под эполетом.

Чёрная высокая стойка полностью снята (48 граней). Голова и её штатная шея
не менялись, новая кожа/шейная геометрия не добавлялась. Верхний край внутренней
одежды совпадает с фактическим нижним контуром штатной шеи и привязан к той же
кости Body_Head. Ниже края сохраняются плавно распределённые веса торса.
Одежда не поднимается по шее и не закрывает её новой высокой оболочкой.
Для наклона головы вперёд верх задней части серого воротника отведён назад
до 14 мм и немного опущен (до 4 мм), с плавным переходом к прежнему основанию.
Передние концы воротника и раскрытая полочка при этом не менялись.

ОБЪЕКТЫ ДЛЯ РЕДАКТИРОВАНИЯ
EDIT — native costume upper study:
10 Sewn uniform — finished shoulder fit: основная оболочка с рукавами,
  воротником и одобренной свисающей полочкой. UV, грани и веса step_07 сохранены.
15 Red lining — tucked below shoulder board: верхняя красная ткань.
14 Epaulettes — enlarged seated gold boards: увеличенные золотые эполеты.
  Исправлены веса: они не привязаны к предплечьям/кистям. Вклад верхней части
  руки ограничен 30%; остальная привязка следует плечу/торсу.
16 Grey shoulder supports — seated under gold roofs: объёмная серая подложка.
13.1 / 13.2 / 13.3 Aiguillette — graduated gold loop: отдельные петли.
  Их траектории, радиусы и координаты сечений есть в report.json / cords;
  на каждом объекте сохранён editable_centerline.
12 Inner shirt — native open neckline: низкий открытый край внутренней одежды.
11 Red binding — continuous 3 mm seams.005: кант подогнан к плечу.

Все ARCHIVE / REFERENCE скрыты одновременно во viewport и render. Исходная
голова, кисти, низ и пояс, скелет и предыдущий step_07 сохранены без изменений.

ПРОВЕРКИ СОХРАНЁННОГО ФАЙЛА
SHA256: 735c035875073846e3657fcdbdbf7500f2a9851b47cb20fc520c7729d9661ad8
Повторное открытие; неизменность головы/шеи, кистей, низа и 28 костей;
неизменность раскрытой полочки; связность основной оболочки; UV и веса.
Девять поз: покой, локти, плечи, поворот корпуса/головы, два поворота головы,
наклон вперёд, взгляд вверх, наклон вбок. Зазор шва шеи не более 0.000000551 м.
Во всех этих позах проверены пересечения треугольников: эполет/мундир — 0;
голова/мундир — 0; шнуры/мундир — 0; шнуры между собой — 0. Контакт первого
шнура с эполетом остаётся только в зоне крепления (сечения 1–3, вне свободной
части петель). Это соединение деталей, не заявление об отсутствии любых
соприкосновений в многослойном костюме.
У серой подложки отдельно учтён внутренний контакт с серой изнанкой эполета;
его внешняя золотая поверхность не пробивается (0 пересечений в девяти позах).
Тело с модификаторами: 36808 треугольников, без головы/кистей.

Это пробные Blender-позы, а не полная проверка игровых анимаций. Верх подготовлен
для визуального согласования; финальный DFM, LOD и установка пока не делались.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step08.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step08_check.py
python tools/character_rounding/hassler_step08_review.py

Ручные правки сохранять отдельным .blend рядом: hassler_native_upper.blend
автоматически пересобирается генератором из step_07.



## out/character_rounding/hassler/native_upper/step_09/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_09\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_09/README.txt)

SHA256: `9a01c8b0812a55fec7b63b5eea33966409f30faeab44f0ed46a0b79fce3e88e9`

ХАССЛЕР — ШАГ 09: ЭПОЛЕТЫ И НАПЛЕЧНИКИ ПО РАЗМЕТКЕ

Blender: hassler_native_upper.blend. Галерея: ../index.html.
Предыдущий step_08 сохранён. Его галерея: ../index_step08.html.

ИЗМЕНЕНИЯ
Обе золотые детали перестроены как протяжённые изогнутые поверхности: от
наружного края плеча до воротника и обозначенной синей линии на груди.
Наружная полуширина 0.280 м, чуть меньше step_08; увеличение направлено внутрь.
Красная ткань физически обрезана по верхней границе z = .5476 - .200*x
в координатах тела. Удалённая часть не оставлена скрытым красным слоем.
На оставшейся ткани сохранены прежние сглаженные нормали; на линии среза
они интерполированы вместе с UV и весами, чтобы не появлялись новые заломы света.
Открытая красная сторона сохраняет асимметрию костюма: другая полочка золотая.

Короткий серый конец воротника опущен, его свисающий угол развёрнут к груди.
Серая ткань в правом переднем повороте выведена из старого пересечения со своим
корнем. Оболочка мундира, её грани, UV и веса сохранены; изменены только
15 вершин воротника. Свисающая нижняя золотая полочка с красной изнанкой
не менялась. Высокая чёрная стойка не возвращалась: штатная шея остаётся видна.

Серые наплечники — отдельные замкнутые округлые оболочки над рукавами.
Верхние сечения посажены под фактическую золотую поверхность, нижние входят
в верх рукава. Историческая угловатая подложка перенесена в скрытый архив.
Текстура эполетов — Дитрих; новая UV развёрнута вдоль длины поверхности,
чтобы орнамент не вытягивался поперёк плеча. Это новая UV, не прежняя проекция.
Толщина золотого верха 2 мм, обратная сторона серая.

ИСХОДНЫЕ РИСУНКИ
../source/shoulder_fit_study/user_front_step09.png
../source/shoulder_fit_study/user_grey_shoulder_step09.png
Копии точные, без изменений. Контуры формы заданы вручную по этой разметке.
Пути и параметры в report.json. Наложение рисунка на фронтальный рендер
доступно в галерее. Старый арт: ../source/art/.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study:
10 Sewn uniform — hanging grey collar: основной мундир и серый воротник.
14 Epaulettes — continuous long gold shoulders: две золотые поверхности;
  каждая сетка 19 поперечных на 25 продольных точек. Форма board_point()
  и grid_vertices в report.json. Максимальный наружный размах не увеличен.
15 Red lining — below drawn blue boundary: настоящая верхняя красная ткань.
16 Grey shoulder caps — rounded over sleeves: отдельные серые наплечники;
  восемь управляющих сечений, плавно интерполированных в 22 кольца по 48
  вершин; параметры grey/rings_z_rx_ry. Нижний край поднят до 0.489 м,
  чтобы наплечник не превращался в длинную накладку на рукав.
13.1 / 13.2 / 13.3 Aiguillette — graduated gold loop: прежние три петли.
12 Inner shirt — native open neckline: прежний низкий край внутренней одежды.
ARCHIVE / REFERENCE выключены и во viewport, и в render.
Для ручной работы сохраняй отдельный .blend рядом: этот файл пересобирается
генератором из step_08. Объекты и материалы можно редактировать независимо.

ПРОВЕРКИ
SHA256 .blend: 715165a672e692d76358be4771f746c59397ca7cb649332fdcd36668a255c640
Повторное открытие сохранённого файла, привязка всех показанных рендеров к hash.
Голова/шея, кисти, низ/пояс, внутренний чёрный верх, три шнура и 28 костей
проверены на неизменность. Одобренная нижняя раскрытая полочка не изменилась.
Основной мундир остаётся одной связной поверхностью. UV без нулевой площади;
максимум четыре нормированных костных влияния на вершину. Суммарные вершины
тела укладываются в 16-битный диапазон; окончательного игрового экспорта нет.
Тело с модификаторами: 41632 треугольника, без головы и кистей.

Девять пробных поз: покой, локти, плечи, поворот корпуса/головы; два поворота
головы, наклон вперёд, взгляд вверх и наклон вбок. Эполет/мундир — 0;
серый наплечник/наружное золото — 0; голова/мундир — 0; шнуры/мундир — 0;
шнуры друг с другом — 0. Несоседние участки серого воротника не пересекаются;
соседство учитывает и соответствующие вершины толщины Solidify.
Максимальное расхождение нижнего шва штатной шеи: 0.000000551 м.
Подробные числа и состояния по позам: validation.json.
Это проверка пробных Blender-поз, не игровых анимаций; игрового DFM/LOD
и установки нет. Окончательное принятие формы остаётся за визуальным просмотром.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step09.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step09_check.py -- --render --strict
python tools/character_rounding/hassler_step09_review.py



## out/character_rounding/hassler/native_upper/step_10/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_10\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_10/README.txt)

SHA256: `bb2d9129a517e359e49b0a854eeb6d338f4b377bf3279f43cbb7edf0bd61e54b`

ХАССЛЕР — ШАГ 10: ЗАМКНУТЫЙ ЭПОЛЕТ И ВОРОТНИК СНАРУЖИ

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_10\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Предыдущая версия: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_09\hassler_native_upper.blend
Предыдущая галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index_step09.html

ПОСАДКА
Эполет — замкнутая оболочка по объёму наплечника. Он огибает наружную,
переднюю и заднюю стороны, заканчивается нижним возвратом и внутренним торцом
под воротником. Прежней отдельной нависающей крыши нет. Поддерживающий серый
объём находится внутри, примерно на 2 мм глубже поверхности оболочки.
Внутренний конец продлён до основания воротника и ограничен со стороны шеи.
Внутренняя подкладка и нижнее замыкание тёмные; наружная поверхность золотая.
Текстура золота — Дитрих. Новая непрерывная окружная UV, отдельные замкнутые
верх и низ. Нижнее замыкание явно разбито на треугольники.

Серый воротник расправлен наружу. Перегиб у шеи выше, свободная кромка
спускается поверх золотого плеча. Передняя часть проходит снаружи золотой
поверхности. Линия вшивания воротника в мундир сохранена, шея остаётся открытой.
Указание пользователя о полном закрытии наплечника имеет приоритет над
частично открытой серой деталью на исходном арте.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study:
14 Epaulettes — closed gold wrap to collar root: два отдельных замкнутых
  компонента в одном объекте. Для выбора одного — L в режиме редактирования.
16 Shoulder padding — fully enclosed by gold: скрытая внутри серая опора;
  можно временно скрыть объект 14, чтобы увидеть её форму. Та же топология
  и веса, поэтому слои согласованно двигаются.
10 Sewn uniform — outward collar over gold: основной мундир и воротник.
  Его UV, грани и веса сохранены; изменены 281 вершин воротника.
15 Red lining — below drawn blue boundary: красная полочка из шага 09.
13.1 / 13.2 / 13.3: прежние петли аксельбанта.
Голова, кисти, низ, пояс, рукава, внутренняя одежда и свисающая нижняя полочка
сохранены. ARCHIVE / REFERENCE отключены во viewport и render.
Для ручных правок сохранять отдельный .blend рядом; генератор пересобирает
hassler_native_upper.blend из шага 09.

ПРОВЕРКИ
SHA256: 0b1ef3bf3c87064361c680390d5fd36b6653b24f924659a67e4f11a49cc9eae1
Повторное открытие файла, проверка исходных деталей и 28 костей. UV без
вырожденных треугольников; до четырёх нормированных весов на вершину.
Две замкнутые оболочки, без граничных и неманифолдных рёбер, положительный
ориентированный объём. Наплечники целиком внутри оболочек.
Проверены девять пробных поз: покой, локти, плечи, поворот корпуса/головы,
два поворота головы, наклон вперёд, взгляд вверх, наклон вбок.
Во всех позах: оболочка/наплечник — 0; оболочка/серый воротник — 0;
голова/воротник — 0; несоседние самопересечения воротника и оболочки — 0.
Сохранён шов штатной шеи. Свободные шнуры не пересекают мундир и друг друга;
их контакт с оболочкой ограничен первыми семью сечениями в зоне крепления.

Посадочные поверхности замкнутого плеча входят внутрь старого мундира и
красной подкладки: эти соединения отдельно учтены как seating_contacts.
Отчёт не утверждает отсутствие всех контактов в многослойной одежде.
Тело с модификаторами: 40780 треугольников, без головы и кистей.
DFM, игровые анимации, LOD и установка не выполнялись.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step10.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step10_check.py -- --render --strict
python tools/character_rounding/hassler_step10_review.py



## out/character_rounding/hassler/native_upper/step_11/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_11\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_11/README.txt)

SHA256: `ddbad408e53f22fda368f6b17e4e61b7b658085042d38341426098877cbdb5ff`

ХАССЛЕР — ШАГ 11: ТОНКИЙ ЭПОЛЕТ, СЕРЫЙ НАПЛЕЧНИК И ЗОЛОТАЯ ИЗНАНКА

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_11\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Родитель: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_10\hassler_native_upper.blend
Разметка: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\source\shoulder_fit_study\user_front_step11.png

ФОРМА
Тонкая золотая верхняя часть вместо сплошной объёмной оболочки шага 10.
Профиль соединяет идею шага 09 с подвернутой кромкой штатных эполет Дитриха
и Райхмана. Контур вручную задан по последнему рисунку пользователя.
Толщина замкнутого золотого края — 5 мм. Снизу видна серая округлая опора.
Внутренняя часть доходит под воротник; золотая тканевая вставка закрывает
просвет между ними. Воротник снаружи серый, внутри имеет отдельную UV-карту
для золотого орнамента Дитриха. Старые геометрия и основная UV воротника
сохранены; выбор стороны материала учитывает направление перегиба ткани.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study:
14 Epaulettes — thin gold with inward rolled hem: два замкнутых компонента,
  наружная поверхность, скруглённый возврат и полная изнанка. Выбор одного — L.
16 Grey shoulder pads — exposed below gold hem: отдельные серые опоры.
17 Gold cloth — closes collar to shoulder: соединительная ткань под воротником.
10 Sewn uniform — grey collar with brocade lining: сам мундир и воротник.
  Основная UV сохранена. Новая карта: Collar inside brocade UV.
  Серые стороны: слоты 4/33. Золотая изнанка: 15/22.
15 Red lining — below drawn blue boundary: прежняя красная полочка.
13.1 / 13.2 / 13.3: прежние петли аксельбанта.
Новые части сохраняют нормированные веса штатного скелета, до четырёх на вершину.
ARCHIVE / REFERENCE выключены во viewport и render. Предыдущие шаги сохранены.
Ручную правку сохранять отдельным .blend рядом: генератор заменяет только
автоматический step_11/hassler_native_upper.blend.

ПРОВЕРКИ
SHA256: 366a5dbccb21b406c0e6fd6f223608d721665887c7c732154337efb09eb2115e
Файл сохранён и открыт заново. Проверены исходные голова, кисти, низ, скелет,
рукава, основная геометрия мундира и её UV, красная полочка и шнуры.
В новых замкнутых плечевых деталях нет граничных или неманифолдных рёбер.
UV без вырожденных треугольников. До четырёх нормированных весов на вершину.
Девять синтетических поз: покой, локти, плечи, поворот корпуса/головы,
два поворота головы, наклон вперёд, вверх и вбок. Голова не задевает воротник,
эполет не пересекает серую опору или воротник. В закрытых плечевых деталях
не обнаружены несоседние самопересечения.
Соединение нового золота с исходным мундиром остаётся посадочным швом.
Верхняя кромка соединительной ткани пришита под внутренним перегибом воротника;
контакты шва отличаются от столкновений свободной части ткани в отчёте.
Тело с модификаторами: 45764 треугольников, без головы и кистей.
DFM, игровые анимации, LOD и установка этим шагом не выполнялись.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_shoulder_reference.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step11.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step11_check.py -- --render --strict
python tools/character_rounding/hassler_step11_review.py



## out/character_rounding/hassler/native_upper/step_12/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_12\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_12/README.txt)

SHA256: `2f5cd0e23d3acceffb037efc1d8af97413076acd6b354539f9939977c0910d36`

ХАССЛЕР — ШАГ 12: ПОСАДКА НАПЛЕЧНИКОВ И СЕРОГО ВОРОТНИКА

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_12\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Родитель: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_11\hassler_native_upper.blend
Разметка: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\source\shoulder_fit_study\user_front_step12.png

ФОРМА
Стороны относительно самого Хасслера: правое плечо — красная полочка,
левое плечо — золотая передняя часть и аксельбант.
Золотые эполеты сохранены из шага 11. Серые опоры зеркально уменьшены:
убран наружный выступ, оставлена округлая видимая часть под золотом.
Зелёные верхние части рукавов продлены к опорам; внутренний шов проймы,
крепления аксельбантов и рукава ниже плеч сохранены.
Короткий правый воротник опущен и расправлен поверх эполета.
Воротник серый с обеих сторон, красный кант диаметром 2.8 мм — отдельный меш.
Золотая соединительная ткань толщиной 0.6 мм находится под воротником.
Форма задана вручную по рисунку; автоматического распознавания разметки нет.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study:
10 Sewn uniform — grey draped collar and fitted sleeves: мундир и воротник.
  Основная UV и веса исходного меша сохранены. Слоты 4, 15, 22, 33 серые.
  Старая дополнительная Collar inside brocade UV сохранена, но не используется.
14 Epaulettes — thin gold with inward rolled hem: неизменённые золотые эполеты.
16 Grey shoulder pads — tailored inside gold contour: уменьшенные серые опоры.
17 Gold cloth — fitted under draped grey collar: золотая ткань под воротником.
18 Collar — continuous red edge: отдельный красный кант воротника.
11 Red binding — continuous 3 mm seams.008: остальной кант мундира.
15 Red lining — below drawn blue boundary: неизменённая красная полочка.
13.1 / 13.2 / 13.3: неизменённые петли аксельбанта.
ARCHIVE / REFERENCE отключены и в viewport, и в render.
Ручные правки сохранять отдельным blend рядом: генератор перезаписывает
только автоматический step_12/hassler_native_upper.blend.

ПРОВЕРКИ И ГРАНИЦЫ
SHA256: 36cbac84cdc3097fcdbfa7cb2ef5c34ab35e305e18e2bbc81b843500a5094c90
Галерея получена из сохранённого и заново открытого файла с этим хешем.
Обе пары плечевых деталей замкнуты, имеют положительный объём и зеркальную форму.
UV без вырожденных треугольников; до четырёх нормированных весов на вершину.
Исходные голова, кисти, шея, скелет, низ, рубашка, красная полочка,
золотые эполеты и аксельбанты проверены на сохранность.
Девять синтетических поз: покой, локти, плечи, поворот корпуса/головы,
повороты головы в обе стороны, наклоны вперёд, вверх и вбок.
В этих позах нет пересечений между золотом, серыми опорами и воротником,
нет контактов головы с воротником, свободных петель шнуров с тканью или друг с другом.
Соединительная ткань пришита в пределах 3 мм от кромки; контакты там учтены
отдельно от пересечений её свободной поверхности. Посадка эполетов в основную
ткань мундира также учитывается отдельно и не считается глобальным отсутствием контактов.
Изменённые области рукавов проверены относительно шага 11: новых
самопересечений нет. Это локальная проверка, не обещание исправления всей старой сетки.
Тело с модификаторами: 46712 треугольников.
DFM, LOD, игровые анимации и установка этим шагом не выполнялись.

ВОСПРОИЗВЕДЕНИЕ (из корня репозитория)
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step12.py -- --no-render
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step12_check.py -- --strict --render
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step12_contacts.py
python tools/character_rounding/hassler_step12_review.py



## out/character_rounding/hassler/native_upper/step_13/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_13\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_13/README.txt)

SHA256: `221f0abd6bd297fabb02cb21f514e29b1d58cf34bd3525290575849187331097`

ХАССЛЕР — ШАГ 13: СЕРАЯ ТКАНЬ И ТЁМНАЯ ВСТАВКА

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_13\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Принятая форма: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_12\hassler_native_upper.blend
Фиксация принятой формы: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\accepted_shape.json

Пользователь принял геометрию шага 12. Этот шаг меняет только материалы
воротника и внутренней рубашки, добавляет UV. Старые UV, геометрия, нормали,
веса, скелет, открытая шея, эполеты, наплечники, кант и полочки сохранены.

ДОНОР
D:\Games\FL_MOD\DATA\CHARACTERS\BODIES\rh_wilham_body.dfm
SHA256 DFM: f0326b824d160ff2a2ed86af180da54cb271980067b4395996897885d29479e1
Используется закреплённая копия модели и извлечённые раньше нативные атласы.
Для серого воротника выбран участок серой ткани верхней спины Вильгельма
на атласе fb450611a1d11f2c.png: U 0.06–0.62, V 0.57–0.7122.
Его собственная узкая полоска воротника проверена и отвергнута при примерке:
при переносе на широкий отворот Хасслера слишком укрупнялась фактура.
Для тёмной вставки взято поле чёрной рубашки вверху справа на том же атласе.
Складки уже нарисованы в исходнике, новая геометрия для них не добавлена.
Схема участков: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_13\donor_uv.svg
Изображение донора не отретушировано и не перезаписано; оно упаковано в blend.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study.
10 Sewn uniform — Wilham cloth collar: единый мундир, форма шага 12.
  Материал Hassler 13 — Wilham grey collar cloth, слоты 4/15/22/33.
  Обе стороны воротника серые. Отдельная UV: Collar grey cloth — Wilham UV.
  Развёртка идёт непрерывно вдоль длины перегиба; поперёк — по длине ткани.
12 Inner shirt — Wilham dark woven cloth: прежняя открытая горловина.
  Материал Hassler 13 — Wilham charcoal shirt folds.
  Отдельная UV: Inner shirt — Wilham UV, шов сзади.
Цвет серой ткани настраивается в Color Ramp материала. У чёрной вставки
яркость фактуры регулируется Power 0.72 и её Color Ramp.
Это узлы цвета Blender; перед игровым экспортом понадобится перенос или
запекание этих цветовых настроек в отдельные текстуры Хасслера.
Процедурных displacement/bump и новых деталей геометрии нет.
Остальные материалы и старые UV не менялись. Красный кант — прежний меш 18.
Исходные два объекта сохранены в ARCHIVE — accepted step12 before cloth texturing;
архив выключен в viewport и render. Сам step12 blend также не перезаписан.
Ручную правку сохранять отдельным blend рядом: генератор обновляет автоматический файл.

ПРОВЕРКИ
SHA256 blend: 2ca0e6b716700a237785d9fa69aa9a411f1c3be4526c14abdd3ef5d2750c7c84
Сохранённый файл открыт заново. Совпадают координаты, грани, нормали, веса,
трансформации, скелет и все прежние UV всех рабочих мешей с шагом 12.
Проверены вершины после модификаторов в кадрах 1, 60 и 120: разница 0.
Новые используемые UV-треугольники имеют ненулевую площадь; координаты в атласе.
Материалы используют именно свои новые UV; изображения упакованы.
Донорские DFM и атласы сохранены. Рендеры привязаны к хешу этого blend.
Число треугольников тела с модификаторами: 46712.
Игровые DFM/MAT, LOD, анимации и установка в этом шаге не выполнялись.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step13.py -- --no-render
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step13_check.py -- --render
python tools/character_rounding/hassler_step13_review.py



## out/character_rounding/hassler/native_upper/step_14/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_14\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_14/README.txt)

SHA256: `d31229e30b979d78f7901b50234f60c5c0d535515d80135316f733c5b6f0e207`

ХАССЛЕР — ШАГ 14: ПОЯС ПОД МУНДИРОМ

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_14\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Родитель: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_13\hassler_native_upper.blend
SHA256 родителя: 2ca0e6b716700a237785d9fa69aa9a411f1c3be4526c14abdd3ef5d2750c7c84
SHA256 результата: 2cfe66596babbbcb5dfc8bb99a49abff69c9924ba855bdea4c96cad3104dbde5

АРТ И ДОНОР
Просмотрены оба исходных рисунка hassler1.png / hassler2.png.
Основные признаки: тёмный горизонтальный ремень под нижним краем мундира,
золотая прямоугольная пряжка, небольшие серые держатели сзади.
Прежняя просьба убрать кобуру сохранена; боковой рисунок кобуры не моделировался.
У li_scrote_body изучены настоящие 24 треугольника ремня (233–256 группы 0),
его 12 пар верхних/нижних точек, UV и соответствующий участок атласа.
Источник: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\source\scrote\source\scrote.json.gz
SHA256 DFM: 98ef6be99518c0862b05b1fec346e32b1c3c9003d1b53f5f56945a109b7b7371
Контур донора подогнан к рейнландской талии; построена замкнутая лента толщиной
6 мм с небольшими закруглёнными возвратами. Это новая сетка на измеренном
контуре, а не точная копия всего тела Scrote.
Его орёл Либерти не перенесён: у пряжки новая золотая рамка, центральная
застёжка и держатели используют настоящую текстуру фурнитуры rh_male_elite.
Это адаптация под рейнландский костюм; новый национальный герб не придумывался.
Исходные атласы не изменены. Нативная нейтральная часть золотой пряжки Scrote
используется отдельно от его эмблемы; цвета ремня/серой фурнитуры настроены узлами.
Перед игровым экспортом эти настройки цвета понадобится перенести или запечь.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study.
19 Hassler waist belt — fitted Scrote construction: сам замкнутый ремень.
20 Rheinland clasp — gold frame and native latch: золотая рамка и застёжка.
21 Belt keepers — Rheinland fittings: два передних и три задних держателя.
22 Trouser waist — sewn continuation under belt: продолжение 12 родных краёв
  брюк внутрь ремня; нижние вершины и веса совпадают с родным краем.
00 Native lower body — original pouch belt removed: прежний низ без 72 граней
  старого пояса. Остальные координаты, веса, грани и UV сохранены.
Верх, голова, руки, воротник, красная полочка, аксельбант, шея и материалы
совпадают с принятым шагом 13. Скелет сохранён.
Старый пояс сохранён вместе с прежним низом в ARCHIVE — step13 original pouch belt;
коллекция выключена в viewport и render. Сам файл step13 не перезаписан.
Ручные правки сохранять отдельным blend рядом с автоматическим файлом.

ПРОВЕРКИ
Ремень и фурнитура замкнуты, имеют положительный объём; новые UV без вырождений.
Веса нормированы, не более четырёх на вершину. Проверены сохранённый файл
и четыре синтетические позы: кадры 1, 30, 60, 120. Ремень не самопересекается,
стык продолжения брюк с исходным краем не расходится.
Контакты ремня с мундиром разрешены только у посадочного нижнего края;
это не утверждение об отсутствии всех контактов в сборке. Фурнитура крепится
к ремню с небольшим посадочным нахлёстом.
Нормали оставшихся брюк перенесены: максимальное расхождение кодирования
Blender 0.00004856; верх совпадает точно.
Тело с модификаторами: 48124 треугольников, без головы/кистей.
Рендеры привязаны к хешу этого blend. Игровые DFM/MAT, LOD и установка
не выполнялись; игровые анимации не проверялись.

ВОСПРОИЗВЕДЕНИЕ
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_belt_study.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step14.py -- --no-render
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step14_check.py -- --render
python tools/character_rounding/hassler_step14_review.py



## out/character_rounding/hassler/native_upper/step_15/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_15\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_15/README.txt)

SHA256: `630ca345f83f775ede38d250b11a7bbf7864e974595add95977e4175c90cc742`

ХАССЛЕР — ШАГ 15: ПОЯС НИЖЕ МУНДИРА, БРЮКИ И САПОГИ

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_15\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Родитель: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_14\hassler_native_upper.blend
SHA256 родителя: 2cfe66596babbbcb5dfc8bb99a49abff69c9924ba855bdea4c96cad3104dbde5
SHA256 результата: 83ae011339146466998a5e14043869d0dc57f329e743948c92c826484c1d0628

ИЗМЕНЕНИЯ
Пояс опущен и уменьшен: высота 54,18 мм вместо 86 мм (на 37% ниже).
Верх ремня Z=.18509; нижний край мундира примерно Z=.215.
Между ними около 29,91 мм, заполненных зелёной тканью. Подол шире ремня.
Контур ремня получен сечением реального пояса br_male_elite при Z=.185.
Родная застёжка донора не переносится; скрытый ею разрыв ленты замкнут.
Прежние материалы тёмного ремня и рейнландской фурнитуры сохранены.
Пряжка уменьшена до 47,52 × 48,96 мм; держатели уменьшены по высоте.

Низ заменён на br_male_elite_body: родные брюки и высокие сапоги.
Положение, UV и веса сохранённых исходных граней перенесены; обрезан только
скрытый верх талии на Z=.145. Родной край брюк продолжен до Z=.237 внутрь
мундира. Нижние точки продолжения и их веса совпадают с реальным краем брюк.
Брюки зелёные, кожа сапог серая, подошвы тёмные. Исходный рисунок материалов
сохранён; цвета настроены узлами Blender, без правки нативных атласов.
Все 28 исходных матриц и имён костей br_male_elite совпадают с rh_male_elite.
Принятый верх, голова, кисти, воротник, аксельбанты и их материалы не менялись.
Кобура не добавлена, согласно прежней просьбе пользователя.

ДОНОР
D:\Games\FL_MOD\DATA\CHARACTERS\BODIES\br_male_elite_body.dfm
DFM SHA256: 07487fd294635dd39a356865a0ecbd33bbb36b41c2e8bde57ff89b58d2981146
Изолированный снимок: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\source\bretonia\source\bretonia.json.gz
JSON SHA256: 135ea188ab095808ef661d5723a2d02b5e31a4d5c70f30c881225789b88f8619
Арт: source/art/hassler1.png и hassler2.png.

РЕДАКТИРОВАНИЕ
Коллекция EDIT — native costume upper study.
00 Hassler lower — Bretonia trousers and high boots: исходная форма низа.
19 Hassler belt — lower narrow Bretonia fit: замкнутый ремень.
20 Rheinland clasp — compact waist fit: пряжка.
21 Belt keepers — compact waist fit: держатели.
23 Waist cloth — recessed below overhanging tunic: ткань под подолом.
Старый пояс и низ сохранены в скрытой в viewport И render коллекции
ARCHIVE — step14 wide belt and former trousers. Предыдущие blend не изменены.
Ручные правки сохранять отдельным файлом рядом с автоматическим исходником.

ПРОВЕРКИ И ГРАНИЦЫ
Сохранённый файл заново открыт, проверены геометрия/UV/веса/нормали принятого
верха и матрицы скелета. Все совпадают с родителем. Все грани родных ног ниже
паха сохранены; отверстия в нативной сетке низа остались только на талии,
где добавлено продолжение ткани. Три вырожденных UV-треугольника унаследованы
от br_male_elite; новых вырождений нет. Новые ремень и фурнитура замкнуты.
Кадры 1, 30, 60, 90, 120: стык брюк не расходится, ремень не пересекает мундир
и не самопересекается. Это синтетические позы, не игровые анимации.
Тело с модификаторами: 48106 треугольников.
Исходные DFM/MAT и игра не изменены. Экспорт/LOD/установка не выполнялись.
Цветовые узлы Blender перед экспортом потребуется перенести или запечь.

ВОСПРОИЗВЕДЕНИЕ
python tools/character_rounding/hassler_bretonia_prepare.py
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step15.py -- --no-render
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_step15_check.py -- --render
python tools/character_rounding/hassler_step15_review.py



## out/character_rounding/hassler/native_upper/step_16/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_16\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_16/README.txt)

SHA256: `eab0af3a95a64471705b2997bb5e6388f5419e12fc21095138d9f8aeefd2edb2`

ХАССЛЕР — ШАГ 16: РЕМЕНЬ ЧУТЬ ШИРЕ

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_16\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Родитель: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_15\hassler_native_upper.blend
SHA256 родителя: 83ae011339146466998a5e14043869d0dc57f329e743948c92c826484c1d0628
SHA256 результата: eb4b44ad0e0ef4c3dc6d51127e082557a81d45b986183b4843ba98eb5340308e

Ремень сдвинут наружу по радиусу на 12 мм. Изменены только координаты X/Y
трёх объектов: ремня, пряжки и держателей. Пряжка и каждый из пяти держателей
перенесены целиком, без масштабирования. Высота, Z, топология, UV, материалы,
веса и скелет сохранены. Остальные объекты модели совпадают с шагом 15.

До правки минимальный радиальный зазор был -9.37 мм:
ткань пересекала ремень. После правки минимум 2.62 мм.
Проверено 12240 лучей: 720 направлений и 17 высот ремня.
Шаг расширения выбран по максимальному выступу ткани с небольшим запасом.
Сохранённый файл заново открыт. В пяти синтетических позах (1, 30, 60, 90,
120) ремень не пересекает брюки, ткань талии и мундир. Все три изменённых
объекта остаются замкнутыми с положительным объёмом. Архивные коллекции
отключены в viewport и render. Рендеры привязаны к SHA256 сохранённого blend.

Редактирование: коллекция EDIT — native costume upper study, объекты 19/20/21.
Исходный step_15 не изменён. Остальные исходники, материалы и ограничения
игрового экспорта описаны в step_15/README.txt. Цветовые узлы пока Blender.
Игра не изменена; игровые анимации не проверялись.

Воспроизведение:
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step16.py
python tools/character_rounding/hassler_step16_review.py



## out/character_rounding/hassler/native_upper/step_17/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_17\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hassler/native_upper/step_17/README.txt)

SHA256: `b5974c2a34bbaa88d6d6d7df600ef0b7ef580d26669ddb7fea6e3beebe77dcba`

ХАССЛЕР — ШАГ 17: ПЛОТНАЯ ПОСАДКА РЕМНЯ

Blender: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_17\hassler_native_upper.blend
Галерея: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\index.html
Родитель: D:\work\Freelancer-Decomp\out\character_rounding\hassler\native_upper\step_15\hassler_native_upper.blend
SHA256 родителя: 83ae011339146466998a5e14043869d0dc57f329e743948c92c826484c1d0628
SHA256 результата: 80a3e6fd4136493dbdc8ee22c30146387f241befb8045f617f7600082d1e7023

Общее расширение на 12 мм шага 16 отклонено пользователем. Работа снова
от шага 15: небольшие локальные поправки внешнего контура, без расширения
всего кольца по максимальному зазору. Сдвиги 72 сечений записаны в report.json.
Максимальный локальный сдвиг: 5.565 мм.
Средний сдвиг: 0.538 мм.
Изменение полной ширины по X относительно шага 15: 0.014 мм.
Итоговый силуэт по ширине практически исходный. Исправлены локальные участки
переднебокового обхвата. Пряжка/держатели перемещены по местному контуру.
Высота, Z, топология, UV, материалы и веса ремня сохранены. Вся остальная
геометрия, включая брюки, ткань талии, мундир, голову и кисти, совпадает
с шагом 15. Скелет сохранён. Старые Blender-файлы не изменены.

ИСПРАВЛЕНИЕ КРИТЕРИЯ ПОСАДКИ
В шаге 16 требовался зазор между тканью и всей 6-мм толщиной ремня, включая
скрытую внутреннюю поверхность. Это привело к ненужному общему увеличению.
Здесь проверяется видимая наружная сторона с обоими узкими скосами.
Скрытый контакт ткани внутри толщины ремня допустим; он не должен выходить
на наружную поверхность. Нижние возвраты входят в ткань под ремнём.
Минимальный наружный радиальный зазор: 0.646 мм
(720 направлений × 17 высот). В пяти синтетических позах (1,30,60,90,120)
ткань не пересекает наружную сторону; мундир не пересекает ремень целиком.
Сохранённый файл заново открыт, проверены неизменённые данные и замкнутость.
Рендеры привязаны к SHA256 blend. Игровые анимации не проверялись.

Коллекция EDIT — native costume upper study, объекты 19/20/21.
Игра не изменена. Остальные материалы и ограничения: step_15/README.txt.

Воспроизведение:
python tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/hassler_native_step17.py
python tools/character_rounding/hassler_step17_review.py



## out/character_rounding/hero_bodies/README.txt

Source: [D:\work\Freelancer-Decomp\out\character_rounding\hero_bodies\README.txt](D:/work/Freelancer-Decomp/out/character_rounding/hero_bodies/README.txt)

SHA256: `ec230f8dd7886c9e8d0312a861d822cf8eb62d1fe0a7bdb38c00200a0435c9b8`

Хетчер, Трент и Journeyman: index.html
Генератор: tools/character_rounding/hero_bodies.py
before.json.gz — принятая установленная геометрия; after.json.gz — новая.
hero_body.blend содержит редактируемый результат с UV, нормалями и весами, а также скрытый предыдущий вариант.
Установка через install_contours.py --package hero_bodies --apply и Pythonlancer DataFolder.
Игра не запускалась; синтетическая проверка весов не заменяет просмотр игровых анимаций.



## tools/character_rounding/DISTANCE_QUALITY.txt

Source: [D:\work\Freelancer-Decomp\tools\character_rounding\DISTANCE_QUALITY.txt](D:/work/Freelancer-Decomp/tools/character_rounding/DISTANCE_QUALITY.txt)

SHA256: `cea4443b4da9f6d6d7bdc6c8898ae6ee85f55a89c18b5b976b4981792c613697`

КАЧЕСТВО ПЕРСОНАЖЕЙ НА ДАЛЬНОСТИ — проект реализации, 17.11.2026
Статус: реализовано и установлено. Актуальная спецификация — DYNAMIC_QUALITY.txt.
Ниже сохранён первоначальный план; итоговые пороги, четырёхуровневая настройка
и выбранные точки подключения уточнены в DYNAMIC_QUALITY.txt.

Задача
Сохранять тени, но убирать дополнительные эффекты материалов на небольших
персонажах в кадре. На очень дальнем виде, включая верхнюю камеру, использовать
более простую геометрию. Ближние катсцены должны сохранять принятый вид.

Найденные точки подключения
src/freelancer/Client/gf_character_object.cpp: FCharacterObject::PickLods уже
учитывает расстояние, FOV и эквивалентную ширину экрана. Выбор вычисляется по
каждой части. Там можно задать минимально допустимый физический уровень.
src/RP9/RP9RoomMaterials.inl: ExRoomMaterialBegin заменяет штатный проход
материалов тела/одежды/волос/алиена. Здесь нужен ранний отказ от дополнительного
прохода ДО ExRoomMaterialPrepare, загрузки профиля и сбора источников света.
Лица с Skin > .5 уже используют обычное освещение — их повторно менять не нужно.
IRPRoomShadows и ApplyRoomContactShadows работают отдельно: их не отключать.
Флаг bShadowDrawing уже исключает материалы из прохода построения теней.

Критерий
Опираться на экранный размер всей фигуры, а не только на метры или название
камеры. Узкий FOV может показывать далёкую фигуру крупно. Верхняя камера должна
естественно снижать качество, когда персонаж действительно занимает мало места.
Проецировать ограничивающий объём тела (не голову/кисть отдельно) в текущую
камеру; использовать максимальный размер проекции, нормированный к высоте
кадра 1080. Для объёмов у near plane или ненадёжных координат оставлять качество.
Один результат на экземпляр персонажа и камеру, общий для тела, головы и рук.
Не брать произвольную матрицу кости: она меняется между частями и draw calls.

Стартовые пороги для проверки, не измеренные оптимальные значения
  >= 240 условных пикселей: текущий ближний LOD, полные эффекты.
  240..120: штатная геометрия LOD1 для моделей с добавленным уровнем.
  180..120: плавное ослабление дополнительных normal/specular/процедурных
            эффектов, ниже 120 — штатный материал без дополнительного шейдера.
  120..60: обычная цепочка дальних LOD, эффекты уже выключены.
  60..30: как минимум исходный Mesh1 (физический Mesh2 у улучшенной модели).
  < 30: как минимум исходный Mesh2, если он существует.
Для 9 неизменённых тел физические индексы равны исходным. Для исходного single
LOD (например алиена) не придумывать отсутствующие уровни. Последний существующий
уровень — предел: не скрывать голову/кисти автоматически новым правилом.
Новая политика задаёт минимум упрощения; штатная дистанционная цепочка может
выбрать ещё более простой уровень. При character_geometry=0 улучшенный Mesh0
не возвращается. Нужно сохранять отображение physical->loaded, а не считать,
что нулевой загруженный всегда является физическим Mesh0.

Стабильность и стоимость
Гистерезис около 15% на границах, хранить на экземпляре и отдельно для камеры.
При смене камеры сразу пересчитать. Для плавного возврата эффектов нужна дешёвая
смешиваемая сила; простой ранний return на границе даст заметное переключение.
Качество передавать явным контекстом рисуемого персонажа через новый отдельный
необязательный интерфейс RP9; существующие vtable не расширять.
Контекст сбрасывать после draw, включая ранние выходы. UI предпросмотры и
катсцены тоже проходят через этот контекст; при его отсутствии оставить прежний
результат. По одному FVF нельзя надёжно отличить все персонажи от окружения.
Не менять общие кеши материалов на основании расстояния: одинаковый материал
может одновременно использоваться ближним и дальним персонажем. Прогрев комнаты
сохраняется. Никаких сканирований файлов, новых карт или компиляций на переходе.

Тени
Сохранить отбрасываемые и контактные тени на всех уровнях. На дальней камере
можно использовать уже выбранную упрощённую геометрию силуэта, сохранив сам
теневой проход. Снижение разрешения/частоты обновления теней — отдельная задача;
в этот этап не включать. Проверить, что обход эффектов не обходит запись depth.

Проверки до внедрения
1. Табличный тест: обычная/верхняя/zoom-камера, смена размера окна, пороги,
   гистерезис, отсутствующие LOD, legacy low_character_lod и character_geometry.
2. Offline GPU: ближний/дальний персонаж с одним материалом в одном кадре;
   после персонажа окружение и UI; состояние материалов не протекает.
3. Отдельно проверить одежду, волосы с альфой, обычную кожу, алиена, CPU/GPU skin.
4. Проверить тени и depth при штатном и дополнительном проходах.
5. Измерить draw calls, shader binds, загрузки текстур и время GPU на одной
   фиксированной сцене. Отключение эффектов уменьшает стоимость пикселей, но
   само по себе не сокращает число draw calls или стоимость анимации.
6. После офлайн-проверок пользователь проверяет верхнюю камеру и катсцены в игре.
Freelancer и FLServer агент не запускает.



## tools/character_rounding/DYNAMIC_QUALITY.txt

Source: [D:\work\Freelancer-Decomp\tools\character_rounding\DYNAMIC_QUALITY.txt](D:/work/Freelancer-Decomp/tools/character_rounding/DYNAMIC_QUALITY.txt)

SHA256: `c90394dff9a1bc08cc980a8cd89ae75820d4e6fdc0879d81213d5b74f8d279aa`

ДИНАМИЧЕСКОЕ КАЧЕСТВО ПЕРСОНАЖЕЙ — установлено 17.11.2026

Настройка
Расширена существующая «ДЕТАЛИ ПЕРСОНАЖЕЙ» в дополнительных параметрах графики.
Нового переключателя не добавлено. Изменение применяется после перезапуска.
  Выкл. (0): стандартная геометрия, дополнительные материалы персонажей выключены.
  Низкие (1): стандартная геометрия, эффекты доступны вблизи и уходят на дальности.
  Средние (2): доступен улучшенный Mesh0; обычные динамические пороги.
  Высокие (3): доступен улучшенный Mesh0; более поздние динамические переходы.
Качество теней не зависит от этой настройки: их разрешение, фильтры и проходы
не изменены. Другие ручные настройки интерьеров/волос продолжают действовать.
Нормальные карты не уменьшены, их фильтрация и качество не изменены. На дальней
границе плавно ослабляется сила normal/specular, волос и покрытия алиена;
при нулевой силе дополнительный shader вообще не запускается.

Совместимость настроек
Индекс CharacterGeometry сохранён, Maximum теперь 3, Default 3, это не Toggle.
Общие пресеты записывают 0/1/2/3. Интегрированная графика по умолчанию получает 0.
Ключ сохранения: [Graphics] character_detail_quality=0..3.
Старый character_geometry=1 мигрирует в 3, =0 в 0, если нового ключа ещё нет.
Новый явно заданный уровень имеет приоритет. Отдельный ключ нужен, чтобы вчерашнее
«вкл.=1» не превратилось неожиданно в «низкие=1». Внутренний запрос
PortGraphicsRenderValue("character_geometry") остаётся bool: true только при >=2.
На off/low улучшенный LOD не загружается. У 9 тел с Geometry quality остаётся
полная стандартная цепочка с исходного Mesh0; старое правило пропуска их Mesh0
при выключении отменено согласно уточнению пользователя.

Размер и пороги
Deformable2 вычисляет проекцию общей ограничивающей сферы персонажа, охватывающей
тело, голову и руки. Используются реальная глубина камеры, масштаб проекции и
высота viewport. Размер нормирован к высоте 1080: 4K само по себе не повышает
детализацию. Zoom/FOV учитываются; верхняя камера не требует отдельного режима.
Это консервативная оценка по сфере, не точный прямоугольник видимых пикселей:
она может дольше сохранять детали, зато не зависит от позы отдельной кисти.
У near plane, за камерой и при недостоверных координатах сохраняется качество.

Первоначальный выбор (условные пиксели; затем гистерезис +/-15%):
  Выкл./низкие/средние: 240 / 60 / 30.
  Высокие:             120 / 40 / 20.
Ниже первого порога — не лучше исходного Mesh0 (пропуск добавленного super LOD).
Ниже второго — не лучше исходного Mesh1. Ниже третьего — не лучше исходного Mesh2.
Штатный выбор расстояния вправе выбрать ещё более простой уровень.
Отсутствующие уровни ограничиваются последним существующим; новая политика
не скрывает голову/руки. У single-LOD геометрия остаётся прежней.
Сила эффектов плавно уходит в 180..120 пикселей на низких/средних,
в 75..45 пикселей на высоких. При off она равна нулю.

Реализация
src/include/character_quality.h — чистая политика размеров, гистерезиса и LOD.
src/Deformable2/CharacterQuality.inl — единый draw scope; исходники DFM не меняются.
При загрузке фиксируется соответствие загруженных индексов исходным уровням.
Физический новый Mesh0 обозначается -1, исходный Mesh0 — 0. Поэтому выключенный
super LOD, low_character_lod, пропущенные файлы и отсутствующие уровни не вызывают
двойного смещения. Для каждого экземпляра создаётся sidecar при загрузке,
удаляется при освобождении. Старые размеры структур Deformable2 не изменены.
Два слота камеры на экземпляр сохраняют гистерезис. При новой камере выбор
вычисляется сразу. Теневой проход использует последнее решение цветовой камеры,
не меняя её гистерезис. SetLod учитывает это решение, чтобы не пересобирать
буферы между цветовым и теневым проходами каждого кадра.
UI/портреты вне room scope сохраняют исходный выбор. Материалы восстанавливаются
после каждого персонажа, в том числе при раннем выходе и вложенном scope.

IRPCharacterQuality — отдельный необязательный интерфейс RP9, прежние vtable
не расширялись. При отсутствии интерфейса остаётся прежний draw.
Сила хранится в состоянии draw, не в общем профиле материала. Ранний отказ при
нуле выполняется до подстановки шейдера, загрузок карт и сбора освещения; также
запрещён fallback в космический surface shader для этого дальнего персонажа.
При полной силе используется прежний shader response. Плавный переход меняет
его параметры, не рисует второй проход. Полный двойной расчёт освещения оказался
избыточным для 32 временных регистров ps_3_0 и в конечный вариант не вошёл.
Предельное освещение остаётся per-pixel до возврата на штатный per-vertex draw;
точное совпадение на любой криволинейной поверхности не обещается. Переход
происходит на малом экранном размере; плоский GPU fixture проверяет близость.

EngineCharacter заранее загружает до 8 имеющихся LOD через локальную таблицу,
сохраняя layout своего описателя. Это позволяет UI/катсценам менять геометрию
без чтения DFM во время draw. Нижние уровни добавляют расход памяти, текстуры
переиспользуются. Комнатный прогрев материалов сохранён.
Диагностическое отключение динамики: [Render] character_dynamic_quality=0
в bin/port.ini, затем перезапуск. Четырёхуровневый выбор загружаемой геометрии
остаётся действующим. По умолчанию динамика включена.

Проверено
check_dynamic_quality.py: реальный production draw scope с тестовыми камерой
и pipeline; zoom/разрешение/near-plane, гистерезис, переключение камеры,
соответствие physical->loaded, single/missing LOD, UI и shadow, вложенный scope.
50 повторений shadow/color не вызывают переключения на самый подробный LOD
и обратной пересборки буферов.
check_lod_loader.py: реальный цикл загрузки native/extra/native pair,
bar/cutscene, флаги, skin limits, cache keys и лимит 8.
tools/graphics_settings/check.py: миграция старого on/off, новый low поверх
старого on, 4 уровня UI/пресеты, сохранение и независимость теней/normal strength.
tools/room_materials/check.py: реальный D3D9 GPU; warmup/cache, одежда, волосы,
алиен, CPU/GPU skin, near/fade/far, native fallback, alpha/depth, общие материалы,
восстановление исходного вида и одинаковая площадь силуэтной тени при effects=0.
Диагностика GPU fixture перенаправлена в файл вместо окон DACOM/CRT; тест
запускается без консольных окон. Ошибки продолжают приводить к failed result.
Это офлайн-проверки, не замер FPS настоящей комнаты. Freelancer/FLServer не запускались.

Установка и артефакты
out/character_rounding/dynamic_quality/installed.json — проверенные хеши.
Установлены Common.dll, Deformable2.dll, RP9.dll, freelancer.exe и соответствующие
PDB в D:/Games/FL_MOD/bin, shader в DATA_EXTRA/SHADERS/room_material.hlsl.
Сохранены все прежние экспортируемые функции; импорты проверены против фактически
установленных зависимостей. RPGWorld=1, DLSS5=1. 232 DFM остались неизменны.
Транзакционный резерв и временная сборка удалены после проверки.
Исходники, журналы и тестовые данные сохранены на D.

Пересборка:
python -B tools/base_neural/build.py --projects Common Deformable2 RP9 freelancer --output out/character_rounding/dynamic_quality/runtime --enabled 1
python -B tools/character_rounding/check_dynamic_quality.py
python -B tools/character_rounding/check_lod_loader.py
python -B tools/graphics_settings/check.py
python tools/room_materials/check.py --startup-build --objects out/character_rounding/dynamic_quality/runtime/obj/RP9
python -B tools/character_rounding/install_dynamic_quality.py
python -B tools/character_rounding/install_dynamic_quality.py --apply



## tools/character_rounding/EPAULETTES.txt

Source: [D:\work\Freelancer-Decomp\tools\character_rounding\EPAULETTES.txt](D:/work/Freelancer-Decomp/tools/character_rounding/EPAULETTES.txt)

SHA256: `4559b2b8debcfc746d390079719d59bfb4931fb37a9d08b62b6414bb50b0d812`

Эполеты Райхмана и Дитриха — локальный проход 18.11.2026

Состояние: установлены по запросу пользователя; out/character_rounding/epaulettes/installed.json.
Установлены только два DFM; рантайм и настройки качества не менялись.
После проверки хешей удалены установочные DFM, временные резервные DFM и
скомпилированные mesh0.utf.gz. JSON, Blender, генераторы и превью сохранены.
Каталог: out/character_rounding/epaulettes/; сравнения: index.html.
Тела: rh_reichman_body и rh_deidrich_body; привязки подтверждены в story/actors.py,
DATA/CHARACTERS/bodyparts.ini и costumes.ini. Исходники — текущие установленные DFM.

Область: золотые плечевые накладки, их наружные кромки и совпадающие вершины
крепления к ткани. Без новых орнаментов и материалов. Ноги, рукава и наручи
сохранены. Райхман: 2100 → 2100; Дитрих: 1644 → 2100 треугольников всего тела.
Потолок — прежние 2000 и уже добавленные 100 для начала наручей.

Исходный Mesh1 даёт контрольную форму и поле нормалей для кривых поверхностей.
У Райхмана используются существующие локальные сегменты, у Дитриха добавляются
только рёбра с заметным отклонением кривой от прямой. Согласованная геометрия
на UV/материальных швах. Существующее поле нормалей сохранено; для новых вершин
оно интерполируется. Аналитические нормали отдельных патчей давали видимые швы
в диагностическом рендере и исключены из результата.

Mesh1 и следующие уровни, Fractions, Enhanced geometry, скелет, материалы,
текстуры и семантические имена костей сохраняются. При экспорте обновляются
только приватные имена .3db и соответствующие ссылки Cmpnd/File name.
Соль и соответствия записываются в native_validation.json.

Исторический порядок подготовки из корня репозитория (требует исходников,
совпадающих с source.json; установленные DFM уже содержат результат этого прохода):
  python -B tools/character_rounding/epaulettes.py --audit
  python -B tools/character_rounding/epaulettes.py
  python -B tools/character_rounding/epaulettes_export.py
  python -B tools/character_rounding/check_epaulettes.py
  python -B tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/epaulettes_preview.py
  python -B tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/epaulettes_preview.py -- --culling-only
  python -B tools/character_rounding/epaulettes_gallery.py

Редактируемые файлы: <имя>/epaulettes.blend; before.json.gz / after.json.gz.
Blender содержит группы весов костей и UV0, без анимационного рига. Материалы
ссылаются на существующие общие экспорты текстур; дополнительные полные копии
текстур не создаются. ARCHIVE скрыт в viewport и render, сохранение проверяется
повторным открытием. Рабочие DFM: D:/Games/FL_MOD/DATA/CHARACTERS/BODIES/.
stage/DATA/CHARACTERS/BODIES/ очищен после установки. Отчёты подготовки сохраняют
исторические пути staging; installed.json содержит актуальные пути и хеши.

Проверки: round-trip DFM, сохранение остальных LOD и негеометрических данных,
индексы, нормали, веса, исходные UV, отсутствие новых вырожденных/перевёрнутых
граней, правильных пересечений поверхностей и расхождений швов при синтетических
преобразованиях костей. Это не проверка катсцен или игрового освещения.
Старые установщики contours_2k/bracer_starts поверх схемы extra LOD не запускать.



## tools/character_rounding/GLOVES_AND_NATIVE_LODS.txt

Source: [D:\work\Freelancer-Decomp\tools\character_rounding\GLOVES_AND_NATIVE_LODS.txt](D:/work/Freelancer-Decomp/tools/character_rounding/GLOVES_AND_NATIVE_LODS.txt)

SHA256: `10fcd08151219a6fc925425e1d1857bc45737725ea9a4f8a9fe6973a764cdee5`

ПЕРЧАТКИ И ОСТАВШИЕСЯ ТЕЛА — установлено 17.11.2026

Результат
82 улучшенных тела и 8 обычных кистей из предыдущего этапа сохранены.
9 оставшихся тел получили Geometry quality=uint32(1) в MultiLevel:
benchmarkfemalebody, benchmarkmalebody, pl_male3_peasant_body_hurt,
robot_body_a/b/c/d/e, worm.
Их геометрия не изменена: при character_geometry=1 доступны штатные Mesh0+,
при 0 загрузка начинается со штатного Mesh1. Это реальный упрощённый уровень,
приблизительно на 20% меньше треугольников. Дубли одинаковой геометрии не добавлены.
Fractions, Lod Bits и дистанции сохранены. Катсцена с одним запрошенным LOD
получает выбранный уровень. Старый low_character_lod не пропускает его дважды.
Enhanced geometry имеет приоритет, если случайно присутствуют оба маркера.
Неизвестные версии маркера и single-LOD остаются на прежнем пути загрузки.
torture и alien_nomad_body по-прежнему исключены.
В bodyparts.ini есть существующая ссылка ku_tenji_body на отсутствующий DFM;
она не исправлялась и в число обработанных файлов не входит.

Перчатки
16 вариантов br/li/rh/yel, male/female, left/right:
Mesh0 — принятая геометрия обычной кисти; Mesh1 — исходная перчатка;
дальнейшие уровни сдвинуты на один, их содержимое не менялось.
Обычно 992 треугольника; br_female_left 1072, br_female_right 1068.
br_female использует женскую геометрию. Остальные female-перчатки в исходнике
скопированы из мужских: перенос выполнен именно из совпавшего исходника.
Проверено полное совпадение координат, нормалей, топологии, UV, весов и скелета,
а не только наличие похожих имён. Перенесены уже проверенные форма и UV кистей.
Обычные кисти, голографические и роботизированные руки не менялись.
В li_female_glove_left исправлено неверное имя текстуры: её содержимое совпадает
с остальными Liberty, но узел ошибочно назывался RHE вместо LIE.
Пиксели текстур не перерисовывались. Общие имена материалов перчаток сохранены.
Внутренние .3db получают свежую соль; File name в Cmpnd согласованы.
Object names, порядок костей, bind-матрицы и hardpoints сохранены.

Материалы и редактирование
out/character_rounding/gloves/materials содержит отдельные br_gloves.mat,
li_gloves.mat, rh_gloves.mat, yel_gloves.mat. Это библиотеки исходников,
отдельные от обычных кистей. Все варианты одной расцветки используют одну MAT.
В игровых DFM те же Material/Texture libraries встроены: bodypart в Common
читает mesh, но не material_library. Добавлять такую строку в bodyparts.ini
бесполезно. Редактирование отдельной MAT требует повторного встраивания в DFM;
одна лишь замена MAT в папке не меняет установленную игру.
gloves.py/rebuild — единая точка упаковки MAT в DFM. Хеши рецепта намеренно
фиксируют проверенную версию; после правок нужно обновить рецепт, перепроверить
экспорт и подготовить новую транзакцию, а не применять старый installed.json.

В gloves/<name>/hand.blend находятся EDIT и скрытая SOURCE, родной скелет,
UV, веса, контрольные позы rest/fist/grip/point на кадрах 1/31/61/91.
geometry_family в source/edited.json.gz фиксирует проверенную исходную кисть.
original.dfm.gz — исходный актив перчатки для дальнейшего редактирования,
lods.utf.gz — компактное дерево LOD, lods.utf.json — MAT/соль/ссылки ресурсов.
index.html показывает до/после и ссылается на Blender и четыре MAT.

Проверки
check_hands.py --gloves: 16 моделей, границы запястья, нормали, веса, UV,
сериализация DFM, отсутствие вырожденных и перевёрнутых треугольников.
review_hands.py --gloves: исходные ANM, конечные координаты/границы,
сравнение Blender skinning с родными матрицами для четырёх контрольных поз.
check_hand_blends.py --gloves: 16 повторно открытых файлов, скрытый исходник,
ссылки текстур, native bind и отсутствие самопересечений в исходной позе.
check_lod_loader.py: извлечённый из production-кода цикл загрузки,
native/extra/pair, on/off, bar/cutscene, flags, fractions, cache keys, skin limits.
Контакты со всеми предметами во всех катсценах здесь не проверены.

Установка
python -B tools/character_rounding/gloves.py --prepare
python -B tools/character_rounding/remaining_lods.py
Подготовка предназначена для исходного состояния; повторный запуск поверх
установленного Enhanced geometry запрещён. Для редактирования есть original.dfm.gz.
python -B tools/character_rounding/check_lod_loader.py
python -B tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/review_hands.py -- --gloves --render
python -B tools/character_rounding/check_hands.py --gloves
python -B tools/blender_workspace.py --topic character_rounding --script tools/character_rounding/check_hand_blends.py -- --gloves
python -B tools/base_neural/build.py --projects Deformable2 --output out/character_rounding/lods/remaining/runtime --enabled 1
python -B tools/character_rounding/install_extra_lods.py --remaining
python -B tools/character_rounding/install_extra_lods.py --remaining --apply

Установлены 25 DFM, Deformable2.dll и его PDB в D:/Games/FL_MOD/bin.
207 остальных DFM проверены по SHA-256, включая прежние 90 улучшенных моделей.
Все DATA/rollback записи через Pythonlancer DataFolder. Common, клиент и RP9
не заменялись. При успешной проверке staging/rollback удалены.
Чек установки: out/character_rounding/lods/remaining/installed.json.
Для действия переключателя «Детали персонажей» требуется перезапуск.
Freelancer/FLServer не запускались.

Следующий этап: DISTANCE_QUALITY.txt. Это план снижения эффектов и геометрии
по размеру персонажа в кадре, с сохранением теней. Он ещё не включён в игру.



## tools/character_rounding/HANDS_AND_LODS.txt

Source: [D:\work\Freelancer-Decomp\tools\character_rounding\HANDS_AND_LODS.txt](D:/work/Freelancer-Decomp/tools/character_rounding/HANDS_AND_LODS.txt)

SHA256: `f36c513b9ae0855e1c80201ed9112848c7f50898e9a742baef963da676ba02db`

ОБЫЧНЫЕ КИСТИ И ДОПОЛНИТЕЛЬНЫЙ LOD — 17.11.2026

Дополнение: этап перчаток завершён. Актуальная сводка дополнительных 16
перчаток и 9 штатных пар тел — GLOVES_AND_NATIVE_LODS.txt. Ниже описание
первоначального этапа обычных кистей; исключение перчаток относится к нему.

Область
8 обычных кистей: benchmark male/female left/right и варианты *_black.
Перчатки, голограмма и роботы не изменяются. Перенос на перчатки — следующий этап.
82 ранее улучшенных тела получают дополнительный LOD. Геометрия их текущего
Mesh0 не пересоздаётся. Девять тел без отличий от оригинала пропускаются.
Исключения torture и alien_nomad_body сохраняются.

Форма кистей
Скелет, положения суставов и крепления остаются родными. Геометрия получает
объём ладони, подушки у большого пальца и мизинца, более круглые сечения
фаланг и отдельную связную сетку округлых кончиков. Запястье и его веса
зафиксированы. Кончики построены от реального поперечного сечения пальца,
с длиной по исходной поверхности; проекция всей старой сетки на эллипсоид
не используется. UV новых кончиков переносятся с исходной поверхности.
Бюджет: мужские кисти 992 треугольника; женские левая 1072, правая 1068.
Исходные кисти 204/214 треугольников сохранены как LOD1.

Схема DFM
MultiLevel/Mesh0 — улучшенная геометрия.
Mesh1 — оригинальный Mesh0 до улучшений.
Mesh2 и далее — прежние Mesh1 и далее без изменений содержимого.
Fractions получает ведущий 1.0. Маркер Enhanced geometry содержит uint32=1.
Lod Bits костей сдвигаются влево, первый бит повторяется для нового LOD0.
Материалы, текстуры, скелет, hardpoints не заменяются.
Предельное число уровней в Deformable2 — восемь.

Рантайм
Настройки -> графика -> дополнительные параметры -> ДЕТАЛИ ПЕРСОНАЖЕЙ.
PerfOptions.ini: [Graphics] character_geometry = 0/1.
Настройка использует обычный снимок параметров при запуске: нужен перезапуск.
При 0 новый Mesh0 вообще не загружается. При 1 он доступен на ближней дистанции.
На интегрированной графике новый параметр по умолчанию выключен; сохранённый
ручной выбор имеет приоритет. Низкий/нулевой пресет выключает, средний/высокий
включает. Отдельный параметр волос не меняется.
У объектов бара порог нового LOD0 равен половине прежнего ближнего порога,
старые дистанции последующих уровней сохраняются с учётом FOV.
Катсцены сохраняют запрос одной модели: улучшенной или исходной по настройке.
Старый low_character_lod продолжает пропускать исходный максимальный уровень.
Непомеченные модели и неизвестные версии маркера сохраняют старую политику.
Подгрузок при отрисовке или новых сканирований на кадре нет.

Редактирование
out/character_rounding/hands/<name>/hand.blend содержит:
  EDIT - anatomical LOD0: новая сетка, UV, веса и настоящий скелет.
  SOURCE - original LOD1: оригинал, скрыт и в редакторе, и в рендере.
  Кадры 1/31/61/91: исходная поза, кулак, хват, указание из игровых анимаций.
  Интерполяция между контрольными позами служит просмотру, это не полный ANM.
source.json.gz и edited.json.gz хранят данные до/после; текстуры общие в textures/.
index.html — сравнения исходника слева и результата справа.
Копировать на перчатки нужно геометрию, UV и веса с проверкой индексов костей;
имена материалов и существующие текстуры конкретных перчаток сохраняются.
Не выбирать семейство геометрии только по female/male в имени перчатки:
несколько female-перчаток сейчас используют мужскую исходную геометрию.

Инструменты
hands.py — первоначальный экспорт исходных моделей (до установки).
hand_anatomy.py + hand_caps.py — авторская форма и топология.
hand_animations.py — чтение реальных handmale/handfemale ANM, офлайн-скининг.
review_hands.py — сравнения, скелеты и редактируемые Blender-файлы.
check_hands.py — DFM, запястья, веса, нормали и отсутствие перевёрнутых граней.
check_hand_blends.py — повторное открытие, скелет, исходник, текстуры,
  совпадение геометрии, отсутствие самопересечений в исходной позе.
extra_lods.py — компактные патчи MultiLevel всех выбранных моделей.
check_lod_loader.py — настоящий цикл загрузки Deformable2 на тестовой файловой
  системе: флаги бара/катсцен, исходные модели, отключение, skinning и лимит LOD.
install_extra_lods.py — проверка импортов/экспортов и установка с откатом.
Все записи DATA и откат проходят через Pythonlancer DataFolder.

Blender запускать только через tools/blender_workspace.py --topic character_rounding.
Рантайм собирается из Common, Deformable2 и freelancer с RPG=1, DLSS5=1.
Устанавливается в D:/Games/FL_MOD/bin. RP9 и прогрев материалов не заменяются.
После проверки установки временная сборка и резерв транзакции удаляются.
Компактные патчи LOD, исходная геометрия и Blender-файлы сохраняются.

Границы проверки
Все исходные клипы кистей проверяются офлайн на конечные координаты и разумные
границы. Отдельно сверяется скиннинг Blender с вычислением по родным матрицам
для контрольных поз. Контакты со всеми предметами в каждой катсцене не проверены.
Freelancer/FLServer не запускаются. Проверку непосредственно в игре делает пользователь.



## tools/character_rounding/PLAN.txt

Source: [D:\work\Freelancer-Decomp\tools\character_rounding\PLAN.txt](D:/work/Freelancer-Decomp/tools/character_rounding/PLAN.txt)

SHA256: `be07ddf571dd3b2e2010fca12b1837b3e96ef7abcb654ac82ea7a15a2a503859`

СКРУГЛЕНИЕ ПЕРСОНАЖЕЙ: КОНТУРЫ В ПРЕДЕЛАХ 2 000 ТРЕУГОЛЬНИКОВ
Редакция 9, 17.11.2026. Заменяет подход с общим дроблением Mesh0.

ДИНАМИЧЕСКОЕ КАЧЕСТВО
Установлено; см. DYNAMIC_QUALITY.txt. Существующая настройка расширена до четырёх
уровней. Super LOD доступен на средних/высоких, высокие имеют более поздние
переходы. Тени и качество карт нормалей сохранены. Геометрия DFM не переписывалась.

ПЕРЧАТКИ И ОСТАВШИЕСЯ ТЕЛА
Установлены 16 перчаток с улучшенным LOD0 и исходным LOD1. Для 9 оставшихся
неизменённых тел переключатель использует имеющуюся пару Mesh0/Mesh1.
См. GLOVES_AND_NATIVE_LODS.txt: отдельные MAT-исходники, соответствия геометрии,
проверки и установленный пакет. Общий результат: 91 тело и 24 варианта кистей
подключены к настройке качества; torture, alien_nomad_body, holo/robot hands
сохранены. Снижение эффектов на дальности реализовано; см. DYNAMIC_QUALITY.txt.

НОВОЕ: ОБЫЧНЫЕ КИСТИ И ДОПОЛНИТЕЛЬНЫЙ LOD
См. HANDS_AND_LODS.txt. Установлены 8 обычных кистей со своей анатомической сеткой
и новая схема у 82 улучшенных тел. Перчатки завершены отдельным этапом выше. Текущий Mesh0 тела
сохраняется, исходный Mesh0 возвращается как Mesh1, прежние нижние уровни сдвигаются.
Бюджеты улучшенной геометрии тел ниже сохраняются. Для отдельной кисти — до 1200
треугольников. Геометрия рук и исходники Blender находятся в hands/, установка — lods/.

ОТДЕЛЬНОЕ РАЗРЕШЕНИЕ: ХЕТЧЕР, ТРЕНТ И PL_MALE2_JOURNEYMAN
По запросу пользователя этим трём телам разрешено до +2000 треугольников
относительно уже принятой установленной модели. Это отдельный пакет hero_bodies.
li_hatcher_body: 1992 → максимум 3992; главный приоритет — верхние кромки
жилетки, включая обе стороны плечевой окантовки, и верхняя кромка воротника.
pl_trent_body: 1964 → максимум 3964; pl_male2_journeyman_body: 2000 → 4000.
У обоих мужских тел приоритет — реальные круглые отверстия рукавов,
затем воротники и края курток. Ноги, ступни, готовые наручи и ремень Хетчер
сохраняются. Общий лимит остальных моделей и исключения не меняются.
Верхние кромки проверять крупно сверху, спереди и сзади; рукава — с торца.
Сохранить редактируемые hero_body.blend с весами, UV и скрытой предыдущей моделью.
Перед установкой проверить DFM, швы под синтетическим изгибом и повторно открыть
каждый blend. Это не проверка воспроизведения игровой анимации.

ДОПОЛНЕНИЕ: НАЧАЛА НАРУЧЕЙ
По последующему запросу пользователя округлить также верхний край наруча,
у перехода к рукаву. Проверять обе руки и асимметричные модели отдельно.
Для этой локальной правки разрешено не более 100 дополнительных треугольников
на всё тело относительно принятого contours_2k, суммарно на оба наруча.
Итоговый абсолютный потолок — 2100. Тело с 1500 получает не более 1600.
Это исключение не увеличивает бюджет жилеток, плеч, ног и остальных деталей.
Начала наручей: out/character_rounding/bracer_starts/. Основа: contours_2k/.
Тонкие кольцевые торцы проверять на пересечения и вывернутые грани;
при необходимости перестроить соединение двух контуров внутри того же бюджета.
Проверки геометрии дополнять сравнением с текстурами и повторным открытием blend.
После установки сверить хеши и удалить скомпилированные и обратные Mesh0-патчи.
Сохранить редактируемые JSON, blend, изображения и исходники инструментов на D:.

ЦЕЛЬ
Улучшить видимые контуры тела, сохранив исходный характер модели,
пропорции и крой одежды. Добавлять геометрию только там, где она делает
заметный угловатый контур плавнее. Участки, не требующие изменения,
сохранять. Более плотная сетка сама по себе не считается улучшением.

ЖЁСТКИЙ БЮДЖЕТ
- Не более 2 000 треугольников на Mesh0 одного body DFM, суммарно по всем
  группам материалов, после окончательной триангуляции и экспорта.
  Это треугольники игрового файла, а не четырёхугольники Blender.
- Голова и отдельные кисти не входят в бюджет тела и этим проходом
  не обрабатываются. Бюджет целого персонажа нужно считать отдельно.
- 2 000 — потолок, а не целевое число, которое нужно обязательно заполнить.
  Если результат достигнут на 1 200–1 600, оставляем такую сетку.
- У Луца исходное тело содержит 904 треугольника: максимум 1 096
  дополнительных. Нынешние 14 464 не являются основой нового прохода.
- Найдены исходники Хетчер (1 072) и Райхмана (768) до прежних плотных
  проходов. Для Mesh0 брать их геометрию, сохраняя текущий контейнер DFM.
  Плотные версии 17 152 / 3 072 не считать исходной топологией.
- Результат свыше 2 000 не принимается и не устанавливается, кроме отдельно
  разрешённой выше локальной правки начал наручей (+100 на тело максимум).

ИСКЛЮЧЕНИЯ
- Все имена с torture: не скруглять, не упрощать, не включать в новый пакет.
  br_darcy_body_torture вернуть к проверенной версии до массового скругления:
  3 596 треугольников вместо 57 536. Она исключена из лимита и всего прохода.
- alien_nomad_body: полностью исключить из прохода и его установки.
  Сохранить сегодняшнюю исправленную модель (19 859 треугольников),
  её привязку к скелету, ориентацию, регистрацию и материалы/шейдер.
  Массовое скругление этот DFM не меняло; откатывать создание алиена нельзя.
- Машинные ограничения находятся в policy.json. Исключённые модели
  запрещены и для последующей повторной установки старого пакета.

ИСХОДНИКИ
1. Использовать проверенные копии ДО общего дробления из
   out/character_rounding/all_bodies/backups/20261116_210044_254202/.
   Сверять SHA-256 с исходными report.json и манифестом установки.
   Для Хетчер: out/hatcher_body_smooth/original/.
   Для Райхмана: out/reichman_body_test/original/.
2. Для не изменённых тем проходом моделей использовать подтверждённую
   исходную версию. Не брать текущий файл за оригинал без проверки хеша.
3. Существующие авторские улучшения, текстуры, скелет и материалы сохранять.
   Если после старого прохода файл менялся независимо, сначала сравнить
   изменения и перенести их осознанно; не заменять весь файл старой копией.
4. Старые тяжёлые варианты использовать только как визуальную справку
   принятых правок. Не делать им глобальный Decimate до заданного числа.

ГДЕ ТРАТИТЬ ТРЕУГОЛЬНИКИ
- Главный приоритет: срезы рукавов и наручей. Сначала их контуры, затем
  края особо выступающих элементов. У Райхмана — эполеты, у Хетчер —
  наручи, края жилетки и ремешок. Отдельный бюджет для этих деталей.
- Ноги и ступни не улучшать и не дробить. Нижнюю часть возвращать к
  исходной сетке без новых изменений. Единственное отдельное исключение
  для пояса — ремешок Хетчер: ровные края, плоскость поперёк ширины.
- Плечи править только при подтверждённой угловатости округлой детали.
  Сохранить уже восстановленный исходный силуэт, выступающие пластины
  и плоские плечи формы. Не возвращать надутые наплечники.
- Добавлять отдельные сегменты контура и минимальные переходные грани
  к прежней сетке. Делать согласованную триангуляцию без T-стыков и дыр.
- На круглых сечениях сохранять посадку, локальный диаметр и исходный
  объём; скругление среза строить внутрь исходного контура.
  Одного общего bounding box для проверки недостаточно.
- Плоские панели, грудь/спина без нуждающихся в правке контуров, ремни,
  лацканы, пряжки, канты и уже качественные поверхности не дробить.
  Не добавлять геометрию для деталей, существующих только на текстуре.
- Сохранить вырезы одежды, стык кожи и ткани, шов шеи, ширину ремней,
  UV-швы и резкие границы нормалей. Исходное поле нормалей сохранять;
  новые значения интерполировать. Закрытые плоские/конические торцы
  рукавов отделять нормалями от наружной стенки без новых материалов.
- Деформационные петли суставов сохранять; экономить прежде всего
  на плоских и избыточно подробных участках, а не на сгибах.

ПОРЯДОК НОВОЙ РАБОТЫ
1. Откатить только исключённую torture; проверить неизменность алиена.
2. Составить ведомость исходных треугольников, вершин, весов и материалов.
   Для каждого тела отметить конкретные угловатые контуры на одинаковых
   видах спереди, сбоку, сзади и в три четверти. Отметить защищённые зоны.
3. Начать с Луца: исходные 904, локальная правка рукавов и подтверждённых
   проблемных контуров, итог <= 2 000. Затем пример брони li_male_elite_body
   и пример женского костюма с вырезом. Не распространять один профиль
   сглаживания на всю одежду автоматически.
4. Перед каждой локальной операцией считать остаток бюджета. Если выбранные
   сегменты не помещаются, уменьшить их число или освободить избыточную
   геометрию на плоских участках. Не дробить остальную модель.
5. Подготовить сравнения исходник / новый вариант с одинаковыми светом,
   камерой и текстурами: общий вид, контур крупно, сетка и серый рендер.
   Проверить весь силуэт, а не только один удачный рукав.
6. После проверки формы переносить подход на остальные тела по ведомости,
   сохраняя индивидуальную разметку контуров и защищённых участков.
7. Собрать отдельный новый пакет с геометрией DFM, отчётами и .blend.
   В Blender разделить исходник и результат, явно отметить зоны правки;
   исходник скрыть в рендере. Старую галерею не выдавать за результат 2k.
   Из-за места на диске хранить Mesh0 и обратную правку сжатыми, текстуры
   брать из существующих экспортов. Полный DFM восстанавливать в памяти
   из установленного контейнера при применении. Полные копии текстур
   в каждом промежуточном DFM и Blender-файле не создавать.

ПРОВЕРКИ ПЕРЕД УСТАНОВКОЙ
- Считать реальные треугольники повторно из экспортированного DFM:
  Mesh0 <= 2 000 по всем группам; исключённые имена отсутствуют в пакете.
- Помимо треугольников записывать число вершин (включая дубли на швах),
  суммарное число влияний костей и число групп материалов. Не увеличивать
  число материалов/вызовов отрисовки ради скруглений.
- За пределами обозначенных зон и их минимальных переходов геометрия,
  UV и веса должны соответствовать исходным. При смене индексов сравнивать
  соответствующие поверхности/атрибуты, а не только байты массива.
- Остальные LOD, скелет, материалы, текстуры и регистрация — без изменений.
  Настройка переходов LOD — отдельная задача после готовности нового Mesh0.
- Проверить индексы, конечность чисел, нормали, отсутствие новых вырожденных
  граней, разрывов, перевёрнутых поверхностей и самопересечений.
- Не более четырёх нормализованных влияний костей на вершину; проверить
  плечи, локти, колени и запястья в движении, срезы рукавов и посадку кистей.
- Сцену, реплики и синхронизацию проверять по RU. Игру запускает пользователь;
  офлайн-позы и рендеры не выдавать за проверку катсцен в игре.
- Установка и резервирование DATA только через tools.data_folder.DataFolder,
  с проверкой исходных хешей и возможностью отката каждого файла.

СВЯЗЬ С ПРОИЗВОДИТЕЛЬНОСТЬЮ
Уменьшение геометрии должно снизить работу скиннинга, но не заменяет
исправления повторных загрузок материалов. Замерять их раздельно.
Сравнение производительности проводить на одинаковой сцене/камере,
по времени кадра и скиннинга, а не обещать FPS только по числу треугольников.

СТАТУС ЭТОЙ РЕДАКЦИИ
Реализация: contours.py. Независимая проверка DFM: check_contours.py.
Рендеры и сцены: render_contours.py; повторное открытие Blender-файлов:
check_contour_blends.py. Установка: install_contours.py, сначала проверка
без --apply. Актуальный пакет: out/character_rounding/contours_2k/.
Фактическое состояние установки записывается в installed.json этого пакета.
Старые all_bodies.py и галереи — архив прежнего подхода; массовое
дробление отключено. Игра автоматически не запускается.

