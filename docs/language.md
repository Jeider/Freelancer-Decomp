# Language switch

**English** · [Русский](ru/language.md)

Nomad Legacy Engine reads the interface and voice languages from `nomad_legacy_engine.ini`.
The Nomad Legacy mod uses `freelancer.ini` for Russian and `freelan_en.ini` for English.
Both files live next to `freelancer.exe` in `bin`.

| Property (`src/Freelancer.Diagnostics.props`) | Define | Sheet default |
|---|---|---|
| `FreelancerLanguage` | `FREELANCER_LANGUAGE` (client, `Common.dll`, `Content.dll`) | 1 |

`/p:FreelancerLanguage=0` builds the retail behaviour.

## Settings

`nomad_legacy_engine.ini` next to `freelancer.exe` (`src/Common/nomad_config.cpp`, `src/include/nomad_config.h`):

```ini
[Language]
language = ru            ; -lang:en on the command line wins

[Language.ru]
freelancer_ini = freelancer.ini
resources = resources.dll

[Language.en]
freelancer_ini = freelan_en.ini
resources = ..\EXE\resour_en.dll
```

The voice-over language is chosen separately (see [Voice-over language](#voice-over-language)).

| Key | What it replaces | Engine |
|---|---|---|
| `freelancer_ini` | the `"Freelancer.ini"` literal (`FUN_005621a0`) | `startup_config.cpp`; everything the client ini lists follows it: resource DLLs, sounds and voices, effects |
| `resources` | `LoadLibraryA("resources.dll")` in `WinMain` | `main.cpp` |
| `skip_any_cutscene` | obsolete executable patch | Ignored: active story scenes now use Esc to show confirmation and Enter to skip, independently of language |

Plugin texts follow the language too: `engclass_resources` (the engclass string DLL) and
`territory_ini` ([adoxa.md](adoxa.md)). Without `[Language] language` every key falls back to
retail's name.

## Voice-over language

The interface language (`[Language] language`: resources, text, plugin strings) and the voice-over
language are independent, so Russian text with English voices works. Everything is in `nomad_legacy_engine.ini`:

```ini
[Language]
language = ru       ; interface language; -lang:xx wins
voice =             ; voice-over language, empty = same as language; -voice:xx wins
difficulty = normal ; easy / normal / hard, fills {difficulty} below; -difficulty:xx wins

[Voice]
codes = ru,en       ; file-name suffixes treated as language codes

[Voice.en]
data_overlay = ..\BUILDS\EN_{difficulty}\DATA
```

| Key | Effect |
|---|---|
| `[Language] voice` | Selects voice audio, RTC scripts and optional data overlays. |
| `[Voice] codes` | An ini under an `audio` folder named `<stem>_<code>.ini` (`sounds_mod_ru.ini`, `voices_static_en.ini`, `story_sounds_gen_ru.ini`) is read as `<stem>_<voice>.ini` when that file exists. The client ini may list either language: no separate `Freelan_en.ini` is needed for sound. |
| `[Voice.<code>] data_overlay` | Optional comma-separated folders with the same layout as `DATA`, relative to the executable. The engine expands `{difficulty}` to `EASY`, `NORMAL` or `HARD`. Shared `echo_*` profiles work without separate mission folders. If this key is missing the engine checks `[Language.<code>] data_overlay`. |

NomadLauncher passes `-enbuild` with English voice. This selects only `BUILDS\EN_NORMAL\DATA` for
`MISSIONS\mbases.ini`, `MISSIONS\faction_prop.ini` and INI files under `UNIVERSE\SYSTEMS_MOD`.
Each missing file falls back to DATA. The universe index stays in DATA. System files are
replaced in full, so use a matching world revision. Russian launch and direct starts
without either switch retain the configured overlay behavior.

Pass `-ignorebuild` to NomadLauncher or the game to bypass both the NORMAL selection and
configured data overlays for this process. It wins in either argument order and leaves
audio language selection intact.

Implemented in `nomad_config.cpp` and `INI_Reader::open` (`common_ini.cpp`). Not covered:
`BUILDS\<LANG>_<DIFFICULTY>\EXE` (`newplayer.fl`, `subtitles.xml`, `dacom.ini`), and text-side files such as
`fx\mod\titles\titles_<code>_ale.ini`, which follow `freelancer_ini`.

## Interface and subtitle fonts

Ship both TTF files and their licenses in `DATA_EXTRA\FONTS` alongside `DATA`.
The client registers them privately with GDI on first use. Rich text uses the
selected text language. The HUD keeps its original font when it covers the line.

| Text language | Square style | Smooth style |
| --- | --- | --- |
| Russian and English | Original | Original |
| Other Latin or Cyrillic locales | Sofia Sans Extra Condensed | Arial |
| Simplified Chinese and other scripts | Sarasa Mono SC | Sarasa Mono SC |

When the subtitles use a different language from the interface, set the language tag on
the root element, for example `<Subtitles language="zh-Hans">`. This selects the subtitle
typeface. Voice settings and DLL resources are independent. Omitting the tag keeps
the interface font. Check glyph coverage for each new script. SC uses the glyph forms
preferred for Simplified Chinese.

## Space subtitles

The interface language selects `subtitles_ru.xml` or `subtitles_en.xml` through
`[Language.<code>] subtitles_xml`. Add radio lines to the same `Subtitles` root.

```xml
<Subtitles>
  <Static Voice="echo_m09" Msg="dx_m09_0840_kim">Chrysanthemum, status.</Static>
</Subtitles>
```

Use the `[Voice]` nickname and the `[Sound]` message name from the voice INI.
Both languages share the same pair and select different WAV files. The engine
calls `CreateID` for both names when it loads the XML. Each pair must be unique
within that document. Use either the pair or `AudioFile` on each entry. A
matching pair takes precedence over a file match.

For `Voice` and `Msg`, you can omit `TextArea`. Existing pairs marked `Ingame`
or `Cinematic` follow the same rules. The engine checks each frame and uses
the cutscene setting on bases, in briefings, during launch and docking, and
while a script (`Act_CallThorn`) or static camera is active. When normal flight
resumes, even a line already playing switches to the selected HUD position.
File entries still require `TextArea`. File entries and special areas (`News`,
`Debug`, `Ingame_BG`, `Ingame_NN`) keep their XML assignments.

`Static` follows playback. For longer lines, use `Dynamic` with the same
attributes and timed children such as `<Part Start="0" End="2.5">Text</Part>`.
Times are relative to the start of that sound. The comm portrait displays the
full IDS caption supplied by the generator, independently of XML subtitles.

In the `[Subtitles]` section of `PerfOptions.ini`, `space` selects `0` (off),
`1` (below portrait) or `2` (above radar, default) for `Ingame`, `Ingame_BG`
and `Ingame_NN`. The independent `cutscenes` switch controls `Cinematic`.

### Story text language

On the main settings page, **Text language** defaults to **Game language**.
Choose Russian, English, German, French, Simplified Chinese, Bulgarian, Polish,
Czech or Spanish (Spain). Applying your choice updates the objectives, waypoints,
journal, briefings and subtitles across all 13 missions. It keeps the menu
language, voice language and playback time of any line already in progress.

For a different language, the client looks up the global IDS in
`DATA_EXTRA\LOCALIZATION\story_<code>.xml`. Each `<String id="…">` inside
`Strings` contains one entry. The game uses its standard resources for
missing entries and when the selected language matches the game language.

Russian and English subtitles use the standard XML files. The other languages
use `DATA_EXTRA\SUBTITLES\subtitles_<code>.xml`. An explicit
`[Language.<code>] subtitles_xml` takes precedence. Missing files and missing
entries fall back to the base subtitle text and font. Exact audio paths take priority.
For clips in `MOD` and `MOD_ENG` the reader then checks the corresponding path in
the other voice directory.

### Subtitle appearance

Open **Interface → Subtitles**. The first group covers cutscenes, bases and
launches. The second covers ordinary radio dialogue in flight. Navigation
settings have their own **Navigation** tab.

Each enabled group shows a sample of the selected size, style, color and
transparency. Long samples shrink to fit one line in the menu. Dialogue
retains the selected size.

Size ranges from 50% to 200% and transparency from 0% to 100%, both in
steps of 5%. At 0% the text is opaque. At 100% both the text and its outline
disappear. Cutscenes default to smooth white text with 0% transparency.
Radio dialogue defaults to square light blue text with 30% transparency.

Apply saves both groups in `[Subtitles]` in the player's `PerfOptions.ini`.
The shared `language` setting uses 0 for game language, 1 for `ru`, 2 for `en`,
3 for `de`, 4 for `fr`, 5 for `zh-Hans`, 6 for `bg`, 7 for `pl`, 8 for `cs`
and 9 for `es-ES`.
Cancel restores the previous choices. Keys start with `cutscene_` for
cinematics and `space_` for ordinary dialogue.

| Suffix | Values |
| --- | --- |
| `size_percent` | Percentage of the original font height, default 100 for cutscenes and 120 for radio dialogue |
| `font` | 0 for square (Normal), 1 for smooth (ConfirmPlayerText) |
| `color` | 0 white, 1 light blue, 2 yellow, 3 green, 4 pink |
| `transparency` | Text transparency in percent |

In `nomad_legacy_engine.ini`, the `[Subtitles]` `font` key selects the smooth
typeface. The `outline` key controls outlines outside the HUD. Changing
subtitle size leaves all other UI fonts unchanged.

## Mission cutscenes

Use the same `Act_AddRTC` and RTC file for both languages. In `[CharacterEncounter]`
give each stage a default script and, if needed, an English override.

```ini
[CharacterEncounter]
Location = ku_tgk_01_base, Bar
action = scripts\generated\m09_yokohama.thn
action_en = scripts\generated\m09_yokohama_en.thn
autoplay = true
```

`Content.dll` checks `NomadLegacyVoice()` when it reads the encounter. For English
it uses the explicit `_en` key only if the file exists. Otherwise the ordinary key
applies. Key order and file naming are independent. Each path is relative to `DATA`
and may point to a different directory. The same rule applies to `offer`, `decision`,
`accept`, `decline` (or `reject`), `greet` and `walkup`. For example, an encounter
can have `offer_en` and `decision_en` while sharing one `accept` script.
The THN supplies the timing. `NomadLegacyLanguage()` selects the interface language.

## Deviations

Disabling `FreelancerLanguage` restores the original client's language handling.
