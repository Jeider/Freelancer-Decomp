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

Implemented in `nomad_config.cpp` and `INI_Reader::open` (`common_ini.cpp`). Not covered:
`BUILDS\<LANG>_<DIFFICULTY>\EXE` (`newplayer.fl`, `subtitles.xml`, `dacom.ini`), and text-side files such as
`fx\mod\titles\titles_<code>_ale.ini`, which follow `freelancer_ini`.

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
`1` (below portrait, default) or `2` (above radar) for `Ingame`, `Ingame_BG`
and `Ingame_NN`. The independent `cutscenes` switch controls `Cinematic`.
Both HUD positions use the pilot label's `Normal` font and built-in shadow.

### Size and color

Find the `[Subtitles]` section in `nomad_legacy_engine.ini` beside the client.
These are the defaults for space and cutscenes.

```ini
[Subtitles]
space_size_percent = 100
space_color = blue
cutscene_size_percent = 100
cutscene_color = white
```

Use `space_*` for both HUD positions and `cutscene_*` for bases, launch and
cutscenes. Enter a whole number from 50 to 200 as a percentage of the
original font height. For 15% smaller text, use `85`. Choose `blue` to match
the pilot label or `white` for white text. Save the file. While subtitles
are visible the engine checks for changes about once a second and rewraps
the text when the size changes. Invalid values use the defaults. The
`font` and `outline` settings still apply outside the HUD.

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
