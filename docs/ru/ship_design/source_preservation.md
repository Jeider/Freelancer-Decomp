# Актуальные корабельные исходники

28 ноября: постоянный архив теперь хранит упакованные Blender-копии по явному
списку. Актуальные ссылки, встроенные ручные HP и роль каждой сцены:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\archive_blender_index.md](D:/work/Freelancer-Decomp/docs/ru/ship_design/archive_blender_index.md).
Отдельные текстуры и HP JSON в архивной копии заменены содержимым этих Blender-файлов.
Таблица ниже указывает рабочие оригиналы в неизменяемом при очистке `out`;
это происхождение сцен, а не дополнительный набор файлов для архива.

27 ноября 2026. Концепты и опыт в MD сохраняются полностью. Для готового корабля
оставляем последнюю редактируемую версию, соответствующую игровому экспорту, и её
зависимости. Новую незавершённую работу храним отдельно. Все старые прототипы больше
не копируются в постоянный архив; их MD остаются. Рабочие файлы этим не удаляются.

Последнее уточнение: геометрию сохраняем именно в **Blender**, не в CMP и не в
JSON-дампах мешей. Рендеры, скриншоты оригиналов и контуров — воспроизводимый кеш.
В архиве остаются оригинальные концепты, авторские сцены, нужные им текстуры,
ручные HP/анимации и опыт в MD. `out` целиком остаётся на месте.

Правило и команды:
[D:\work\Freelancer-Decomp\docs\ru\design_sources.md](D:/work/Freelancer-Decomp/docs/ru/design_sources.md).
Опыт этапов:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\model_work_experience.md](D:/work/Freelancer-Decomp/docs/ru/ship_design/model_work_experience.md).

## Где продолжать

| Модель | Редактируемая сцена |
|---|---|
| RH fighter | [D:\work\Freelancer-Decomp\out\ship_design\rh_fighter\rh_pir_fighter\rh_pir_fighter.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_fighter/rh_pir_fighter/rh_pir_fighter.blend) |
| RH freighter, последняя установленная геометрия hold_repair | [D:\work\Freelancer-Decomp\out\ship_design\rh_freighter\rh_pir_freighter\hold_repair\rh_pir_freighter_review.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_freighter/rh_pir_freighter/hold_repair/rh_pir_freighter_review.blend) |
| RH freighter, отдельный исходник разрушений и LOD; его целый корпус заменён hold_repair | [D:\work\Freelancer-Decomp\out\ship_design\rh_freighter\rh_pir_freighter\rh_pir_freighter.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_freighter/rh_pir_freighter/rh_pir_freighter.blend) |
| RH elite, release после damage_05 | [D:\work\Freelancer-Decomp\out\ship_design\rh_elite\rh_pir_elite\tail_rim\release\rh_pir_elite_release.blend](D:/work/Freelancer-Decomp/out/ship_design/rh_elite/rh_pir_elite/tail_rim/release/rh_pir_elite_release.blend) |
| BW elite, выпуск UV/16 с LOD | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\elite\bw_pir_elite\bw_pir_elite.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/bw_pir_elite/bw_pir_elite.blend) |
| BW fighter | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\fighter\bw_pir_fighter\bw_pir_fighter.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/fighter/bw_pir_fighter/bw_pir_fighter.blend) |
| BW ELITE2, установленный bw_pir_vheavy_fighter, три LOD и разрушения | [D:\work\Freelancer-Decomp\out\ship_design\bw_family\vheavy_fighter\bw_pir_vheavy_fighter\bw_pir_vheavy_fighter.blend](D:/work/Freelancer-Decomp/out/ship_design/bw_family/vheavy_fighter/bw_pir_vheavy_fighter/bw_pir_vheavy_fighter.blend) |

Пять установленных CMP сверены по SHA256 с записями установки. Пути, хеши сцен,
источников HP и доказательств:
[D:\work\Freelancer-Decomp\assets\design\retained_models.json](D:/work/Freelancer-Decomp/assets/design/retained_models.json).

**Поздние ручные HP важнее старой сцены.** Для RH fighter и freighter брать их из
`exhaust_alignment/*_review_open.cmp`, указанного в реестре. Для BW elite — из
корневого `bw_pir_elite_review_open.cmp`, уже обновлённого после поправки сопла.
В постоянном архиве точные свойства HP и структура анимаций теперь хранятся в JSON:
[D:\work\Freelancer-Decomp\out\ship_design\source_preservation\authoring_controls](D:/work/Freelancer-Decomp/out/ship_design/source_preservation/authoring_controls).
`hardpoint_source` реестра указывает на JSON; `hardpoint_provenance` сохраняет путь
и хеш исходного CMP. Игровые CMP/SUR/3DB исключены из архива по уточнению пользователя;
готовые результаты остаются в FL_MOD. **Исходный `out` не чистится вообще**:
review CMP, старые версии и `source_preservation/released` остаются на прежних местах.

Для ELITE2 сохранена принятая форма и время движения балки B04/06. 28 ноября финальные
LOD/SUR/разрушения выпущены в Pythonlancer как bw_pir_vheavy_fighter. Зарегистрированная
сцена содержит целый анимированный корабль, три LOD и все шесть повреждённых сборок.
Точные 57 HP, Cons и Animation сохранены из финального анимированного CMP в Text-блок
архивной Blender-копии. Исходные B04/05 и B04/06 остаются в рабочем `out`.
После отдельного запроса пользователя шесть файлов установлены в DATA и сверены по SHA256;
актуальный INI пользователь собрал до копирования. При восстановлении процедурных скриптов их промежуточные
дампы надо получить заново из Blender.

## Порядок следующей правки

1. Прочитать журнал и сравнить хеш источника. Изменение пользователем — повод
   сохранить и изучить файл, а не автоматически вернуть старый экспорт.
2. Перед процедурной регенерацией учесть ручные Blender/UV/animation правки и HP из CMP.
3. Зарегистрировать новую сцену и зависимости в retained_models/retention_scopes.
   После добавления концептов обновить отбор `tools/curate_unique_design_sources.py`.
   Старый игровой
   финал сохранять отдельно до подтверждения нового выпуска.
4. После этапа обновить MD: результат, неудачи, уроки, проверки, оставшиеся вопросы.
5. Сохранить сцену и зависимости, создать snapshot, проверить SHA256 и открытие Blender.
6. При смене игрового финала обновить retained_models по доказательствам экспорта,
   затем подготовить и проверить план сокращения устаревших архивных копий.

Исторический `source_registry.json` проверяет исходные опорные файлы в рабочем `out`.
Он не является списком нового отбора; старые опорные сцены могут отсутствовать в
сокращённом архиве. Их хеши не обновлять автоматически, чтобы скрыть несовпадение.
Новая сцена freighter hold_repair исправляет прежнюю неточную навигацию на корневой blend.

При восстановлении сначала создать отдельный каталог; не перезаписывать пользовательские
правки. Проверять наличие текстур и связанных ресурсов. Открытие семи выбранных
сцен проверено Blender: шесть имеют упакованные текстуры, hold_repair использует
девять файлов из `out/ship_design/rh_freighter/rh_pir_freighter/textures/`.
Пути к картинкам внутри упакованной сцены сами по себе не требуют внешних копий.
Протокол: `D:\work\Freelancer-Decomp\assets\design\unique_blend_audit.json`.

Оригинальные арты хранятся по одному на SHA256. Связь со всеми прежними именами:
[D:\work\Freelancer-Decomp\docs\ru\ship_design\art_archive_index.json](D:/work/Freelancer-Decomp/docs/ru/ship_design/art_archive_index.json).
Скриншоты игровых моделей и их обводки в этот список не входят; исходный рабочий
prompt_archive и его история промптов не изменяются этой очисткой архивной копии.
