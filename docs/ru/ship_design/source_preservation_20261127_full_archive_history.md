> История: правило полного архива всех промежуточных моделей отменено позднейшим
> уточнением пользователя. Актуальный порядок — в `source_preservation.md`.

# Как сохраняем исходники кораблей

Уточнение пользователя от 27 ноября 2026: исходники кораблей не должны теряться.

**Дополнение того же дня:** пользователь потребовал сохранять всю дизайнерскую работу
как исходники проекта, включая промежуточные варианты. Постоянный архив с реальными
копиями и историей — [D:\work\Freelancer-Decomp\assets\design](D:/work/Freelancer-Decomp/assets/design).
Порядок резервирования и восстановления:
[D:\work\Freelancer-Decomp\docs\ru\design_sources.md](D:/work/Freelancer-Decomp/docs/ru/design_sources.md).

Рабочее дерево — [D:\work\Freelancer-Decomp\out\ship_design](D:/work/Freelancer-Decomp/out/ship_design).
Его пути сохраняются для совместимости существующих сцен/скриптов; это постоянные
авторские материалы. Архив находится вне игнорируемого `out`, подготовлен для Git LFS.
Локальная копия с историей не означает, что уже выполнены commit/push или резервирование на другой диск.

## Что является исходником

- Редактируемые `.blend`: геометрия, UV, материалы для просмотра, иерархия, анимация.
- Авторские `geometry.json` и аналогичные данные, рецепты/скрипты построения и экспорта.
- Последний пользовательский `review_open.cmp`: источник ручных HP. Если пользователь менял также геометрию/UV, эти изменения тоже исходные.
- Закреплённые исходные CMP/SUR, исходники повреждений, выбранные концепты, точные промпты и референсы.
- Изображения и атласы, от которых зависят текущие модели; ссылки и хеши общих пользовательских MAT.
- Манифесты, в которых отмечены принятая версия, источник HP, направление анимации и зависимости.

Готовый CMP/SUR для игры не заменяет редактируемую модель. Установленная DATA также не является
единственным хранилищем исходников. Pythonlancer хранит свою часть исходной интеграции, а авторские
Blender-сцены и этапы модели остаются в теме ship_design.

## Порядок работы

1. Перед изменением найти принятую версию и последний файл, который правил пользователь. Сверить SHA256.
2. Зафиксировать источник по абсолютному пути и хешу. Если файл изменился, сначала сохранить эти изменения;
   несовпадение хеша не является поводом вернуть старый экспорт или автоматически обновить контрольную сумму.
3. Следующую правку вести отдельной версией. Принятый этап остаётся доступным для сравнения и возврата.
4. При ручных правках Blender включить их в следующий авторский вход до запуска генератора. При правках HP
   читать их из пользовательского CMP, не восстанавливать прежние координаты из скрипта.
5. После изменения сохранить редактируемую сцену и входные данные, проверить повторное открытие, экспорт
   и ссылки на текстуры. Обновить README темы и реестр актуальных исходников с объяснением смены версии.
6. Выпуск для игры — отдельный результат. Удаление установленных пакетов/компиляторного мусора не затрагивает
   авторские сцены, ручные CMP, принятые контрольные версии и их зависимости.
7. До перезаписи и после работы выполнить `python tools/design_archive.py snapshot --topic ship_design --label <причина>`.
   На завершённом этапе выполнить `python tools/design_archive.py verify --all`. Обёртка Blender делает
   быстрые промежуточные снимки автоматически. Все варианты сохраняются; отсутствие текущей зависимости
   не является разрешением удалить старую дизайнерскую работу.

Существующие пути сохраняются. Перемещение исходников требует обновления и проверки всех потребителей.
Нельзя удалять прошлые прототипы только потому, что их номер меньше текущего: например, текущий BW ELITE2
использует текстуры из [D:\work\Freelancer-Decomp\out\ship_design\bw_family\elite\prototypes\b04_uv_04](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_04)
и [D:\work\Freelancer-Decomp\out\ship_design\bw_family\elite\references\native_uv](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/references/native_uv).

## Где продолжать редактирование

| Корабль | Основной редактируемый файл / этап |
|---|---|
| BW ELITE2, текущая анимация B04/06 | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\vheavy_fighter\prototypes\b04_06\bw_pir_elite2_b04.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/vheavy_fighter/prototypes/b04_06/bw_pir_elite2_b04.blend) |
| BW ELITE2, принятая форма B04/05 | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\vheavy_fighter\prototypes\b04_05\bw_pir_elite2_b04.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/vheavy_fighter/prototypes/b04_05/bw_pir_elite2_b04.blend) |
| BW elite, принятый UV/16 | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\elite\prototypes\b04_uv_16\bw_pir_elite_b04_animated.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_16/bw_pir_elite_b04_animated.blend) |
| BW elite, сборка с игровым ригом/LOD | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\elite\bw_pir_elite\bw_pir_elite.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/bw_pir_elite/bw_pir_elite.blend) |
| BW fighter, текущая сборка | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\fighter\bw_pir_fighter\bw_pir_fighter.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/fighter/bw_pir_fighter/bw_pir_fighter.blend) |
| RH fighter | [D:\work\Freelancer-Decomp\out\ship_design\rh_fighter\rh_pir_fighter\rh_pir_fighter.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/rh_pir_fighter.blend) |
| RH freighter | [D:\work\Freelancer-Decomp\out\ship_design\rh_freighter\rh_pir_freighter\rh_pir_freighter.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_freighter/rh_pir_freighter/rh_pir_freighter.blend) |
| RH elite, принятый хвост и выпуск | [D:\work\Freelancer-Decomp\out\ship_design\rh_elite\rh_pir_elite\tail_rim\release\rh_pir_elite_release.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_elite/rh_pir_elite/tail_rim/release/rh_pir_elite_release.blend) |

Это навигация по основным редактируемым файлам. Для производственной правки сначала читать README и манифест
конкретного корабля: позднейшие ручные HP и отдельные исправления сопла могут иметь собственный источник.
Материалы других семейств и архивы концептов также сохраняются по общему правилу; таблица не перечисляет все корабли.

Для BW ELITE2 форма B04/05 принята сообщением «мне нравится». B04/06 меняет только момент движения балок;
анимация ещё ожидает визуального ревью. Её HP взяты из B04/05 review_open и сохранены без изменений.
Текущий редактируемый CMP: [D:\work\Freelancer-Decomp\out\ship_design\bw_family\vheavy_fighter\prototypes\b04_06\bw_pir_elite2_b04_review_open.cmp](D:/work/Freelancer-Decomp/out/ship_design/bw_family/vheavy_fighter/prototypes/b04_06/bw_pir_elite2_b04_review_open.cmp).

## Проверка перед очисткой и регенерацией

Реестр основных исходников с размерами и SHA256:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\source_registry.json](D:/work/Freelancer-Decomp/docs/ru/ship_design/source_registry.json).
Он проверяет перечисленные опорные файлы, а не весь граф зависимостей и не содержимое всех старых прототипов.
Перед удалением любой папки отдельно проверить, не используется ли она текущими скриптами, сценами и манифестами.

Проверка только читает файлы:

```powershell
python D:\work\Freelancer-Decomp\tools\procedural_ships\verify_ship_sources.py --verify
```

`MISSING` требует найти/восстановить источник. `CHANGED` требует сохранить и изучить правки пользователя.
Проверка ничего не откатывает, не удаляет и не перезаписывает. Этот небольшой реестр остаётся
навигацией по основным сценам; полная история и манифесты копий находятся в `assets/design`.
Для защиты от потери диска нужна отдельно проверенная копия на другом носителе.
