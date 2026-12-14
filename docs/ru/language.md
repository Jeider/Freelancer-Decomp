# Переключение языка

[English](../language.md) · **Русский**

Nomad Legacy Engine читает язык интерфейса и озвучки из `nomad_legacy_engine.ini`.
Для русского интерфейса The Nomad Legacy использует `freelancer.ini`, для английского —
`freelan_en.ini`. Оба файла лежат в `bin` рядом с `freelancer.exe`.

| Свойство (`src/Freelancer.Diagnostics.props`) | Define | По умолчанию в листе |
|---|---|---|
| `FreelancerLanguage` | `FREELANCER_LANGUAGE` (клиент, `Common.dll`, `Content.dll`) | 1 |

`/p:FreelancerLanguage=0` собирает поведение ретейла.

## Настройки

`nomad_legacy_engine.ini` рядом с `freelancer.exe` (`src/Common/nomad_config.cpp`, `src/include/nomad_config.h`):

```ini
[Language]
language = ru            ; ключ командной строки -lang:en важнее

[Language.ru]
freelancer_ini = freelancer.ini
resources = resources.dll

[Language.en]
freelancer_ini = freelan_en.ini
resources = ..\EXE\resour_en.dll
```

Язык озвучки выбирается отдельно (см. [Язык озвучки](#язык-озвучки)).

| Ключ | Что заменяет | Движок |
|---|---|---|
| `freelancer_ini` | литерал `"Freelancer.ini"` (`FUN_005621a0`) | `startup_config.cpp`; за ним следует всё, что перечислено в ini клиента: ресурсные DLL, звуки и озвучка, эффекты |
| `resources` | `LoadLibraryA("resources.dll")` в `WinMain` | `main.cpp` |
| `skip_any_cutscene` | устаревшая правка exe | Больше не используется: Esc показывает подтверждение, Enter пропускает сюжетную сцену независимо от языка |

За языком следуют и тексты плагинов: `engclass_resources` (DLL строк engclass) и
`territory_ini` ([adoxa.md](adoxa.md)). Без `[Language] language` каждый ключ берёт имя ретейла.

## Язык озвучки

Язык интерфейса (`[Language] language`: ресурсы, тексты, строки плагинов) и язык озвучки независимы:
можно играть с русским текстом и английскими голосами. Всё настраивается в `nomad_legacy_engine.ini`:

```ini
[Language]
language = ru       ; язык интерфейса; -lang:xx важнее
voice =             ; язык озвучки, пусто = как language; -voice:xx важнее
difficulty = normal ; easy / normal / hard, подставляется в {difficulty}; -difficulty:xx важнее

[Voice]
codes = ru,en       ; суффиксы имён файлов, считающиеся кодами языка

[Voice.en]
data_overlay = ..\BUILDS\EN_{difficulty}\DATA
```

| Ключ | Действие |
|---|---|
| `[Language] voice` | Выбирает озвучку, сценарии RTC и дополнительные папки данных. |
| `[Voice] codes` | ini в папке `audio` вида `<stem>_<code>.ini` (`sounds_mod_ru.ini`, `voices_static_en.ini`, `story_sounds_gen_ru.ini`) читается как `<stem>_<voice>.ini`, если такой файл есть. В ini клиента может стоять любой язык: отдельный `Freelan_en.ini` ради звука не нужен. |
| `[Voice.<code>] data_overlay` | Дополнительные папки со структурой `DATA` через запятую относительно exe. Вместо `{difficulty}` подставляется `EASY`, `NORMAL` или `HARD`. Для общих профилей `echo_*` отдельные папки миссий не нужны. При отсутствии ключа движок проверяет `[Language.<code>] data_overlay`. |

Реализовано в `nomad_config.cpp` и `INI_Reader::open` (`common_ini.cpp`). Не охвачено:
`BUILDS\<ЯЗЫК>_<СЛОЖНОСТЬ>\EXE` (`newplayer.fl`, `subtitles.xml`, `dacom.ini`) и текстовые файлы вроде
`fx\mod\titles\titles_<code>_ale.ini`, которые следуют за `freelancer_ini`.

## Субтитры в космосе

Язык интерфейса выбирает `subtitles_ru.xml` или `subtitles_en.xml` через
`[Language.<code>] subtitles_xml`. Добавляй реплики в тот же элемент `Subtitles`.

```xml
<Subtitles>
  <Static Voice="echo_m09" Msg="dx_m09_0840_kim">Хризантема, статус.</Static>
</Subtitles>
```

В `Voice` укажи `nickname` из секции `[Voice]`, в `Msg` укажи `msg` из
её секции `[Sound]`. Пара одинакова для разных языков озвучки. Меняется только
`file`. Движок вычисляет оба идентификатора через `CreateID` при чтении XML.
Пара должна быть уникальна внутри файла. Для каждой записи укажи либо пару,
либо `AudioFile`. При совпадении обоих способов поиска приоритет имеет пара.

Для `Voice` и `Msg` атрибут `TextArea` можно опустить. Уже собранные записи
с `Ingame` или `Cinematic` работают так же. Движок проверяет режим каждый кадр.
На базе, на брифинге, при взлёте, при стыковке и во время работы сценарной
(`Act_CallThorn`) или статичной камеры действуют настройки катсцен.
При возврате к обычному полёту даже начатая реплика переходит в выбранную
область HUD. У записей `AudioFile` атрибут `TextArea` остаётся обязательным.
Для них и для специальных областей (`News`, `Debug`, `Ingame_BG`, `Ingame_NN`)
движок сохраняет область из XML.

`Static` показывается во время воспроизведения звука. Для длинной реплики
можно использовать `Dynamic` с теми же атрибутами и вложенными элементами
`<Part Start="0" End="2.5">Текст</Part>`. Время отсчитывается от начала
конкретного звука. Штатная подпись под портретом выводится целиком из IDS.
Генератор определяет её содержимое. Настройки XML-субтитров на неё не влияют.

В `PerfOptions.ini` в секции `[Subtitles]` параметр `space` принимает значения
`0` (выкл), `1` (под портретом, по умолчанию) и `2` (над радаром).
Настройка действует на `Ingame`, `Ingame_BG` и `Ingame_NN`. Параметр
`cutscenes` независимо управляет `Cinematic`.
В обеих позициях HUD реплики используют шрифт `Normal` и штатную тень.

### Размер и цвет

В файле `nomad_legacy_engine.ini` рядом с клиентом найди секцию `[Subtitles]`.
Исходные значения для космоса и катсцен выглядят так.

```ini
[Subtitles]
space_size_percent = 100
space_color = blue
cutscene_size_percent = 100
cutscene_color = white
```

Для обеих позиций в космосе меняй параметры `space_*`. Для баз, взлёта и
катсцен меняй `cutscene_*`. Размер задаётся целым числом от 50 до 200 в
процентах от исходной высоты шрифта. Чтобы уменьшить текст на 15 %, впиши
`85`. Цвет `blue` совпадает с голубым цветом имени пилота, `white` даёт
белый текст. Сохрани файл. Во время показа реплики движок проверяет
изменения примерно раз в секунду и заново переносит строки при смене размера.
При неверном значении используется исходное. Шрифт и обводку вне HUD
по-прежнему задают `font` и `outline`.

## Сюжетные катсцены

Для обоих языков достаточно одного `Act_AddRTC` и одного файла RTC. В секции
`[CharacterEncounter]` у каждого этапа есть обычный путь и при необходимости английский.

```ini
[CharacterEncounter]
Location = ku_tgk_01_base, Bar
action = scripts\generated\m09_yokohama.thn
action_en = scripts\generated\m09_yokohama_en.thn
autoplay = true
```

При чтении RTC движок вызывает `NomadLegacyVoice()`. Для английской озвучки он берёт
путь из ключа с `_en`, если файл существует. Иначе действует обычный ключ. Порядок
строк произвольный. Оба пути задаются относительно `DATA` и могут вести в разные папки.
Это правило действует отдельно для `action`, `offer`, `decision`, `accept`,
`decline` (или `reject`), `greet` и `walkup`. Например, можно задать `offer_en` и
`decision_en`, сохранив общий `accept`. Тайминги берутся из THN. Язык интерфейса
выбирается отдельно через `NomadLegacyLanguage()`.

## Отклонения

Отключение `FreelancerLanguage` возвращает исходный механизм выбора языка.
