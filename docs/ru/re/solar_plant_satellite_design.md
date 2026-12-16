# Активатор солнечного генератора Штутгарта

**Берём в работу · 14 декабря 2026 года · передача моделлеру**

Разработчик принял направление симметричного спутника с поворотной рукояткой. Его формулировка — «берём в работу. сохрани отчёт об этом». Номер в сообщении не указан. **Начать с SA03** — рекомендация дизайнера по итогам сравнения. Барашек с двумя рифлёными площадками напоминает переключатель в кабине и помещается в исходный выступ 2 м. SA02 и SA04 остаются альтернативами. Общий корпус можно делать независимо от выбора накладки.

## Что открыть в первую очередь

1. **Арт SA03** задаёт силуэт и характер отделки. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\SA03.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/SA03.png)
2. **Проекции и рукоятки**. Открыть вкладку SA03. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\selectors.html#SA03](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/selectors.html#SA03) · Печать, лист 2 из 3 — [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\SA02-04.pdf](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/SA02-04.pdf)
3. **Заготовка v03**. В списке сцен выбрать `SA03`, даже если первой открылась SA02. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\selector_study.blend](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/selector_study.blend)
4. **Интерактивная карта деталей и UV**. Выбрать узел, затем деталь. Одна метка показывает участок на модели платформы, вторая — тот же участок в атласе. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\index.html](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/index.html)
5. **Механика и точки**. Текст — [D:\work\Freelancer-Decomp\docs\ru\re\solar_plant_satellite.md](D:/work/Freelancer-Decomp/docs/ru/re/solar_plant_satellite.md). Интерактивная проверка движения — [D:\work\Freelancer-Decomp\docs\ru\re\solar_plant_satellite.html](D:/work/Freelancer-Decomp/docs/ru/re/solar_plant_satellite.html). Стрелки на чертеже объясняют ход. На физической рукоятке и блоках их не делать.

Если изображения расходятся, для геометрии использовать размеры ТЗ с уточнениями SA03 ниже и ортографические виды v03. Арт задаёт образ, исходная Manufacturing Platform — фактуру. Первый арт SA01B нужен для разного заполнения гнёзд. У него устарела рукоятка.

## Конструкция

- **Центр.** Короткий тяжёлый двенадцатигранный барабан. Оставить обе ступени скоса, утопленную плиту и 12 светлых вставок в тёмных рамках. Сохранить чистый контур круга и открытое пространство между цилиндрами. Лицевая и обратная стороны доступны для работы.
- **Три гнезда.** Сделать один неподвижный цилиндр с открытым устьем и окнами спереди и сзади. Повторить вращением вокруг Z на ±120°. Поставить на каждую четвёртую грань. На стороне A верхнее гнездо 01, правое нижнее 02, левое нижнее 03. Внешняя треугольная рама не нужна.
- **Переходы.** При Ø24 по вершинам ширина одной грани около 6,21 м. Гнездо Ø8 выступает на 0,89 м за каждую сторону в проекции. Седло расширить короткими скошенными щеками. Между седлами оставить два выступающих ребра и утопленный отсек. Подводы питания идут по неподвижной части. Снаружи использовать короткие линии со ступенькой и шестигранными вводами, мелкие проводники внутри дать текстурой.
- **Ключ.** Для SA03 сделать две широкие рифлёные площадки, узкую талию, круглую ось и одинаковые торцы. Поворот должен читаться по объёму выступа и тени под ним. Две рукоятки на общем валу, сзади та же форма. Горизонталь закрыта, вертикаль открыта. Убрать стрелку, заострённую оконечность и одностороннюю цветную метку старых листов. Пробные упоры обода проверить отдельно.
- **Генератор.** Тёмная бирюза выделяет съёмный блок в глубине направляющих. У внутреннего торца контакты, наружу выходит светлая магнитная пята с охристым ободком. Пята видна при полной посадке. Пустое гнездо имеет собственные стенки, направляющие и задний упор. Содержимое паза и состояние замка определяет игра.

## Размеры и сверка проекций

Все размеры в метрах. Ступица Ø24 × 14, лицевые плиты Z = ±7. Выступы и накладки местами выходят за базовую оболочку. На каждой плите свободный круг Ø16. Для SA03 длина рукоятки 13,86, ширина на концах 6,5, выступ 2. Радиус хода по вершинам 7,374, расчётный запас до границы 0,626. Размер 14 × 3 на первом чертеже соответствует SA02.

| Проекция SA03 | Файл | Размер PNG и центр ступицы в пикселях от левого верхнего угла |
|---|---|---|
| A, от +Z | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\SA03_front.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/SA03_front.png) | 1800 × 1620, центр (900, 990) |
| Справа, от +X | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\SA03_side.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/SA03_side.png) | 780 × 1620, центр (390, 990) |
| Сверху, от +Y | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\SA03_top.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/SA03_top.png) | 1800 × 780, центр (900, 390) |
| Вал отдельно | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\SA03_key.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/SA03_key.png) | 1536 × 1216, увеличенная аксонометрия |

Для первых трёх PNG использовать **30 пикселей на метр**. Полный кадр в Blender соответственно 60 × 54, 26 × 54 и 60 × 26 м. При совмещении вести ось по центру ступицы. Прозрачные поля уже учтены. На виде вала отдельно 64 пикселя на метр в плоскости камеры. В модели Freelancer +Y вверх, плоскость обода XY, наблюдатель A смотрит с +Z. В Blender применён переход (X, −Z, Y).

В сцене `SA03` редактировать один экземпляр каждой связанной геометрии. Проверить, какие объекты используют общий меш, прежде чем менять другие варианты. У `SA03 Key` обе рукоятки и вал — один объект. Стартовая поза открыта. Для закрытия из неё повернуть вокруг **локальной Z** на −90°. Игровой ноль горизонтален. Контрольные значения — [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\v03\views.json](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/v03/views.json). Инструмент построения — [D:\work\Freelancer-Decomp\tools\solar_satellite_views.py](D:/work/Freelancer-Decomp/tools/solar_satellite_views.py). Он создаёт новую версию из размеров, ручные правки Blend в него не переходят.

## Карта источников Manufacturing Platform

Исходник для внешнего вида — [D:\Games\FL_MOD\DATA\SOLAR\DOCKABLE\manufacturing_platform_lod.cmp](D:/Games/FL_MOD/DATA/SOLAR/DOCKABLE/manufacturing_platform_lod.cmp). В [D:\Games\FL_MOD\DATA\SOLAR\solararch.ini](D:/Games/FL_MOD/DATA/SOLAR/solararch.ini) сверены `mplatform` и `mplatform_satellite`. LOD0 содержит 4741 треугольник на Root и 1428 на quarters_lod1. У поперечного барабана исходная ось X. При переходе к спутнику перенести профиль торца на ось Z. Длина исходника 190,72, диаметр между плоскостями 62,02, по вершинам 64,21, размах по рёбрам 68,59. При равномерном пересчёте до Ø24 длина получилась бы 71,3. Взять торцевые скосы, заново собрать короткую середину и примерить рёбра. Не сплющивать продольную UV вместе с барабаном.

| Что смотреть | Где смотреть | Что перенести |
|---|---|---|
| Вся станция | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_whole.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_whole.png) | Плотность рисунка и масштаб панелей. Верхние постройки и солнечные панели остаются у станции |
| Неподвижная часть | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_body.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_body.png) | Как опирается центральная обойма, где заканчивается корпус |
| Барабан отдельно | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_drum.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_drum.png) | Профиль, рёбра и скосы. Зазор между частями заполнен обоймой в сборе |
| Торец −X | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_axis.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_axis.png) | 12 сегментов, оконные рамки, поперечина как исходная идея переключателя |
| Торец +X | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_axis_b.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_axis_b.png) | Проверка второй стороны. Не переносить вращение всего барабана станции |
| Торец в три четверти | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_flange.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_flange.png) | Ширину фасок и глубину кольцевой ниши |
| Рёбра | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_sleeves.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_sleeves.png) | Светлые продольные планки, группы крепежа и скосы на концах |
| Неподвижная обойма | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_collar.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_collar.png) | Светлые основания, рамки и тёмные служебные вставки |
| Боковина | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_tubes.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_tubes.png) | Привязку линий к швам корпуса и границам ниш |
| Проводка | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_conduits.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_conduits.png) | Чёткие повороты и короткие вводы, без перемычек через окно, паз или вал |
| Верхние трубы | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\mplatform_stack.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/mplatform_stack.png) | Гранёное устье, толщина кромки, решётки, шейка. Глухое дно исходной трубы нельзя ставить на пути блока |

Точка отсчёта для окружения — [D:\Games\FL_MOD\DATA\SOLAR\MISC\solar_plant_anim.cmp](D:/Games/FL_MOD/DATA/SOLAR/MISC/solar_plant_anim.cmp). Узел крупно — [D:\work\Freelancer-Decomp\out\stations\solar_satellite\solar_plant_reference_hub.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/solar_plant_reference_hub.png), общий вид — [D:\work\Freelancer-Decomp\out\stations\solar_satellite\solar_plant_reference_A.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/solar_plant_reference_A.png), оборот — [D:\work\Freelancer-Decomp\out\stations\solar_satellite\solar_plant_reference_B.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/solar_plant_reference_B.png). Проверить рядом контраст и плотность отделки. Объекты rh_stut_61…65 в [D:\Games\FL_MOD\DATA\UNIVERSE\SYSTEMS_MOD\RH_STUTTGART\rh_stut.ini](D:/Games/FL_MOD/DATA/UNIVERSE/SYSTEMS_MOD/RH_STUTTGART/rh_stut.ini) относятся к самим станциям. Сценарий спутников уточняется отдельно. Работа над веером Solar Plant ведётся отдельно от активатора.

## Материалы и UV

Библиотеки источника — [D:\Games\FL_MOD\DATA\SOLAR\Solar_mat_misc01.mat](D:/Games/FL_MOD/DATA/SOLAR/Solar_mat_misc01.mat) и [D:\Games\FL_MOD\DATA\FX\envmapbasic.mat](D:/Games/FL_MOD/DATA/FX/envmapbasic.mat). Ниже даны RGB-превью исходных диффузных текстур. Применение материалов подтверждено на платформе в конкретных точках. Подгонку к новой сетке выполнить отдельно. Материалы Blender в заготовке служат для различения деталей.

| Материалы исходника | Как искать участок | Атлас для просмотра |
|---|---|---|
| `STADTL3_256Br`, `STADTL3_256LY` | Основание торца, торцевая перемычка, накладки на скосе | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\stadtl3_256.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/stadtl3_256.png) |
| `STAWIN2_128` | Светлая часть окна. Рамка имеет другой материал | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\stawin2_128.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/stawin2_128.png) |
| `FACTORY1_256LDr`, `FACTORY1_256Dr` | Выступающие рёбра и угловой подвод используют LDr, внутри горловины и на стенке выбранной ниши — Dr | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\factory1_256.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/factory1_256.png) |
| `STADTL2_256Dr` | Внутренность ниши под светлыми планками | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\stadtl2_256.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/stadtl2_256.png) |
| `STADTLS2_128Dr` | Скос внутренней стенки торца. В исходном имени `stadtls2_128 .tga` есть пробел перед точкой | [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\stadtls2_128.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/stadtls2_128.png) |

В [D:\work\Freelancer-Decomp\out\stations\solar_satellite\references\reference_map.json](D:/work/Freelancer-Decomp/out/stations/solar_satellite/references/reference_map.json) сохранены хеши исходников и артов, параметры 11 камер платформы, состав LOD0, имена материалов, тип, разрешение текстур и 38 контрольных точек. Для каждой точки указаны пиксель на рендере, часть CMP, XYZ в сборке, исходные UV, три UV-вершины треугольника, атлас и пиксель в нём. Начало координат пикселей сверху слева, нумерация с нуля. Повторяющиеся UV сохранены до взятия дробной части. При ручном переносе в Blender использовать V = 1 − V источника. Проверять границы всей панели и соседние грани. Точка внутри треугольника не определяет границы UV-острова. Сохранять плотность панелей и непрерывность полос. Не использовать семейство metal на внешних деталях.

## Передача игровой механики

| Владелец | Что оставить раздельным | Что проверить |
|---|---|---|
| Root | Ступица, сёдла, неподвижные гнёзда и проводка | Открытый проход для каждого блока и свободный круг для ключа на обеих плитах |
| Key | Общий вал и две рукоятки, один Rev вокруг +Z | 0°, 45°, 90° с обеих сторон. HpKeyAxis в начале на Root. Для HpKeyA/B проверить контакт магнита именно с рифлёными площадками |
| Generator | Один самостоятельный блок для трёх гнёзд | HpConnect в центре, локальная +Z к пяте, пробная HpGrip (0, 0, 6). Блок должен полностью сниматься |

Цилиндр Ø8, сквозной просвет от Ø6, радиусы от 11 до 29. Блок Ø5 максимум с поясами, длина 12. Рабочие центры по оси каждого гнезда — R24, R30, R36. Ход 0, 6, 12. Установленный блок занимает R18…30 и выступает на 1. В конце внутренний торец на R30 отделён от устья на 1. Габарит ухода свободен до R42. Радиальный зазор от 0,5. Ориентации и координаты HpGen01…03 и точек выхода взять из раздела 4 технического задания. Это пробные точки. Не импортировать хардпоинты исходной платформы.

Один поворот открывает все гнёзда. Не закрывать механизм при частичном ходе. Для контрольного кадра 01 посажен, 02 выдвинут на половину, 03 вынут. Проверить доступ с A и B, вид вдоль пустого канала и все три одинаковых посадки. Для будущего SUR оставить реально открытые пазы, не заполнять их единой выпуклой оболочкой. На дальних LOD сохранить силуэт рукояток, окон и устьев.

## Остальные референсы и история

- [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\SA01.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/SA01.png) — первый проход, верхняя пята потеряна. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\SA01B.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/SA01B.png) — исправленная пята, показан ход. Стрелка отвергнута.
- [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\SA02.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/SA02.png) — узкое ребро 14 × 3 м. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\SA04.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/SA04.png) — скоба с просветом около 1,15 м и выступом 3,86 м. Для скобы пересчитать точки захвата.
- [D:\work\Freelancer-Decomp\out\stations\solar_satellite\art\README.md](D:/work/Freelancer-Decomp/out/stations/solar_satellite/art/README.md) — все запросы ImageGen, порядок входов, параметры, исправления, хеши и прямые ссылки на 12 видов.
- [D:\work\Freelancer-Decomp\out\stations\solar_satellite\design_tasks.html](D:/work/Freelancer-Decomp/out/stations/solar_satellite/design_tasks.html) — ранний разбор деталей, развёртка обода и сравнение проводки. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\assembly.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/assembly.png) · [D:\work\Freelancer-Decomp\out\stations\solar_satellite\rear.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/rear.png) · [D:\work\Freelancer-Decomp\out\stations\solar_satellite\dimensions.png](D:/work/Freelancer-Decomp/out/stations/solar_satellite/dimensions.png) — схема, сторона B и размеры. [D:\work\Freelancer-Decomp\out\stations\solar_satellite\solar_plant_satellite.pdf](D:/work/Freelancer-Decomp/out/stations/solar_satellite/solar_plant_satellite.pdf) и [D:\work\Freelancer-Decomp\out\stations\solar_satellite\drawing.pdf](D:/work/Freelancer-Decomp/out/stations/solar_satellite/drawing.pdf) — раннее ТЗ и чертёж. Уточнения сверху имеют приоритет для рукоятки.
- [D:\work\Freelancer-Decomp\out\cargo_loading\route\manufacturing_platform\source\manufacturing_platform_lod.cmp](D:/work/Freelancer-Decomp/out/cargo_loading/route/manufacturing_platform/source/manufacturing_platform_lod.cmp) — исторический CMP для сравнения. Координаты треугольников LOD0 совпали с действующим образцом при разном SHA256. Не использовать его для восстановления игровой станции.
- [D:\work\Freelancer-Decomp\out\stations\solar_satellite\README.md](D:/work/Freelancer-Decomp/out/stations/solar_satellite/README.md) — журнал, история исправлений и ограничения предыдущих проверок.

**Готовность.** Принято направление дизайна. Есть проверенная рабочая заготовка для сравнения формы. Фактические HP, зацеп магнитом, игровой риг, UV новой модели, LOD, SUR, повреждения и экспорт ещё предстоит проверить. Ближайший этап — сверить реальную посадку и ход блока, два подхода к рукоятке и её профиль на рабочей геометрии до детализации.
