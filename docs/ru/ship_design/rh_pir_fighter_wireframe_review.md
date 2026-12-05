# rh_pir_fighter — замечание к вайрфрейму

19 ноября 2026. **Открытое замечание: текущий игровой вайрфрейм пользователю не понравился.**

Указание пользователя:

> отметь в MD - мне не понравился вайрфрейм в у rh_pir_fighter [Image #1] [Image #2]

Замечание относится к отображению корабля в HUD на двух приложенных игровых
скриншотах. Текущий рисунок вайрфрейма не считать визуально утверждённым.
Конкретная причина неудовлетворённости и желаемый новый рисунок пока не описаны;
не подменять этот отзыв предположением о технической неисправности.

На этом этапе запрошена фиксация замечания в документации. Модель, вайрфрейм
и игровые файлы в рамках этой записи не изменялись. Ранее принятая форма
корабля остаётся принятой; замечание нужно учитывать при следующей работе
над его вайрфреймом и сверять результат с обоими приложенными ракурсами.

## Скриншоты пользователя

Сохранены без изменений из приложений; SHA-256 копий совпадает с оригиналами.

### Image #1

![Первый игровой ракурс и HUD](../../../out/ship_design/rh_fighter/references/wireframe_review/20261119_user_01.png)

[D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/references/wireframe_review/20261119_user_01.png](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/references/wireframe_review/20261119_user_01.png)

Источник: `C:/Users/Freel/AppData/Local/Temp/codex-clipboard-aXM9Wg.png`.
SHA-256: `dd9a3be1f5e0caa046486d616d52e24b417827a50dc5a09daf410198a9be49c7`.

### Image #2

![Второй игровой ракурс и HUD](../../../out/ship_design/rh_fighter/references/wireframe_review/20261119_user_02.png)

[D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/references/wireframe_review/20261119_user_02.png](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/references/wireframe_review/20261119_user_02.png)

Источник: `C:/Users/Freel/AppData/Local/Temp/codex-clipboard-Dva28k.png`.
SHA-256: `fbd7e7d5fb1964c0777a9927c60ec0f8b0da5af7197216ddb5281c0bd0d34ea8`.

## 3 декабря 2026 — новый контур барабана и переходы корпуса

Пользователь уточнил прежнее открытое замечание: задний круг выглядит странно,
а на корпусе отсутствуют переходы, необходимые для понимания объёма. Это работа
над HUD wireframe, а не изменение принятой геометрии корабля.

Источник — актуальный установленный
`D:/Games/FL_MOD/DATA/ships/rheinland/rh_pir_fighter/rh_pir_fighter.cmp`, SHA256
`b6e5765825c6f1626b29837cabbc45f24d821f981e42e9c5ca5a0f15799101f0`.
Сохранены его 55 HP, включая последний exhaust_alignment, и точные Cons/Animation.
Текущая установка использована только для чтения. Старые генераторы HP не запускались.

Причина рисунка: прежний wire строился по выпуклым прокси дальнего LOD.
Общий convex корпуса перекрывал переход между низкой передней площадкой и высокой
крышей; неравномерно сокращённые вершины барабана давали несовпадающие ломаные обода.
Порог извлечения рёбер также оставлял разрывы на плавной штатной кабине.

В новой версии Root wire нарисован отдельно от LOD:

- два соосных обода барабана по 32 сегмента и восемь продольных связей;
- линии верхних плеч, перепад крыши, нижние скосы и характерные поперечные стыки;
- один крупный угловой контур боковой ниши, без решёток и панельной триангуляции;
- непрерывные продольные рёбра кабины и её нижние пояса.

Промежуточный опыт: автоматическое извлечение рёбер точного convex кабины добавляло
слишком много линий; сокращённый convex давал случайные диагонали. Оба варианта
отклонены при офлайн-просмотре. Финальный контур кабины выбран явными цепочками
с привязкой к её настоящим вершинам. Мелкие линии кормовой фасции также убраны.
Визуальная приёмка пользователем ещё не получена.

Root содержит 221 отрезок; весь корабль — 299. У крыльев осталось по 17, у двигателей
по 22. Их прежние байтовые координаты и владельцы сохранены: линии принадлежат
неподвижным damage roots и исчезают вместе со своей деталью. У движущихся дочерних
крыльев, стекла и baydoor wire остаётся пустым. Положение wire в zero/flight совпадает.

Готовый офлайн CMP:
[D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/rh_pir_fighter.cmp](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/rh_pir_fighter.cmp).
SHA256 `dc5b56c01d46c216f55504a7c8b2badcaa3ef41625363ace9313010a097d3e50`.
Свежая соль и полное соответствие private resources записаны в manifest.json рядом.
Стабильные Object names, названия HP и внешние материалы сохранены.
Экспортёр `rh_fighter_final_build.py` теперь использует тот же авторский Root wire.
Его маршрут проверен в памяти: все декодированные линии точно совпали с выданным
CMP, без записи старых артефактов и без полной сборки/установки.

Проверки повторно прочитанного CMP: все вершины, нормали, UV, назначения материалов
и количество треугольников трёх LOD **16997 / 4005 / 373** совпадают точно;
все HP leaves/owners и Cons/Animation совпадают; wire индексы/CRC разрешаются,
границы массивов корректны. Обода лежат на исходных вершинах барабана с погрешностью
менее 0.00002. SUR, damage-файлы, общий MAT, Pythonlancer и установленный CMP
не менялись. Freelancer/FLServer не запускались; проверка и картинки офлайн.

Сравнение в четырёх видах, в том числе в размере HUD:
[D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/comparison.png](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/comparison.png).
Картинка строится из повторно декодированного VWireData, показывает все линии,
включая задние. Это не скриншот игрового HUD.

Редактируемая рабочая копия:
[D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/rh_pir_fighter_wire.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/rh_pir_fighter_wire.blend).
Добавлена отдельная сцена `HUD wire - revision 01`; все прежние 76 mesh datablocks
с геометрией/UV сохранены и проверены после повторного открытия. В рабочей копии
синхронизированы старые empties HpEngine01/02/Glow с актуальным CMP. Native controls,
исходный/результирующий хеш и линии встроены как Text `WIRE_*`. Сохранены прежние
сцены LOD, повреждений и анимации. Архивный финал, реестр и исходный Blend не менялись;
общий snapshot/packer не запускались.

Воспроизведение: `python tools/procedural_ships/rh_fighter_wire.py`, затем
`python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/rh_fighter_wire_blender.py`.
Следующая точка — пользовательское ревью нового HUD-контура. Установку выполнять
только по отдельному прямому запросу; текущая задача не развёртывает CMP.

## 3 декабря 2026 — принято и установлено

Пользователь: «устраивает. устанавливай». В 19:22 UTC через DataFolder заменён
только `D:/Games/FL_MOD/DATA/ships/rheinland/rh_pir_fighter/rh_pir_fighter.cmp`.
Установленный SHA256 — `dc5b56c01d46c216f55504a7c8b2badcaa3ef41625363ace9313010a097d3e50`.
Повторное чтение установленного файла подтвердило wire revision 01 и точное
сохранение трёх LOD, UV/нормалей, 55 HP, Cons/Animation. Хеши MAT, INI, SUR,
damage-файлов и обоих BW freighter CMP не изменились. Pythonlancer не собирался,
его исходники/ассеты не правились; отдельного fighter CMP-ассета в нём нет.

Запуск игры не выполнялся. Отчёт:
[D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/installation.json](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/wire_revision/installation.json).
Дополнительные staging-пакеты и бинарные rollback-файлы не создавались; прежние
байты существовали в памяти только во время транзакции. Исходный рабочий out и
редактируемый Blend сохранены, архивный финал и snapshot не обновлялись.
Следующая точка — игровой просмотр уже установленного вайрфрейма пользователем.

## 3 декабря 2026 — явный запрос на архивирование результата

По просьбе «сохрани результаты по этим кораблям в архиве» выбран именно принятый
wire revision 01. Источник — `wire_revision/rh_pir_fighter_wire.blend`, SHA256
`65b24f7c2b58948da8cfc00de02ca02733dfef0779c79cbde29ca422fda18a29`.
Актуальные 55 HP, Cmpnd и Animation считаны из установленного CMP `dc5b56c0…`
и встроены в `ARCHIVE_authoring_controls.json`; происхождение — в
`ARCHIVE_provenance.json`. Все 55 Blender-пустышек проверены относительно native
координат и владельцев. Сохранились восемь сцен: три LOD 16997/4005/373,
повреждённые сборки с LOD, оборудование и редактируемый HUD с 299 рёбрами.

После упаковки и повторного открытия совпали геометрия, рёбра, UV, нормали,
веса/rig, ключи анимации и пиксели девяти текстур. Пакер дополнен проверкой рёбер:
для edge-only wire одних вершин и полигонов недостаточно. Внешних зависимостей
текстур/Blender-библиотек нет. SHA256 архивной копии:
`9d8342d36e9d9fd2703287b8f2623f4abf9cf4cb83e8fd2c60b6065398cc4249`.
Файл — [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_fighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_fighter.blend).

Снимок ограничен этим кораблём, BW freighter и соответствующими журналами/реестрами.
Исходный out и игровые файлы не менялись. Старые утверждения о неархивированном
рабочем исходнике сохранены как история до этого запроса. Следующая точка —
пользовательский игровой просмотр; новые экспорты должны сохранить принятый wire
и сначала сверить позднейшие пользовательские native controls.
