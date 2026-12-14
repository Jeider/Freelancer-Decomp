# Nomad Legacy Engine

A reverse-engineered reimplementation of the **Freelancer** (2003) game client and its engine
DLLs, built from source with a modern Visual Studio. Every module the game loads is built from
`src/`; no retail binary of the game is loaded except the two third-party DLLs listed below.

You need your own copy of Freelancer: the game data (`DATA`) is not part of this repository.

Russian: [README.ru.md](README.ru.md). Documentation: [docs/README.md](docs/README.md),
architecture overview: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), contributing: [CONTRIBUTING.md](CONTRIBUTING.md).

## Building and running

1. **Clone** this repository.
2. **Add the game data:** copy the `DATA` folder of an installed Freelancer (or of a mod) into
   the repository root, next to `src`, so that `DATA\` and `DATA_EXTRA\` sit side by side.
3. **Add the DirectX 8.1 SDK:** download the
   [DirectX 8.1 SDK (Final)](https://archive.org/details/dx81sdk_full), install or extract it, and
   copy its `include` and `lib` folders into a `dx8` folder at the repository root (so that
   `dx8\include\d3d8.h` and `dx8\lib\d3d8.lib` exist). Only the headers and libraries are used;
   another location can be given with `/p:Dx8SdkDir=<path>`.
4. **Build the Release configuration** of `src\Freelancer.sln` (`Release|Win32`) in Visual Studio,
   or from a Developer Command Prompt:

   ```
   msbuild src\Freelancer.sln -t:Build -p:Configuration=Release -p:Platform=Win32
   ```

The output goes to `bin\`, which already holds the runtime configuration (`DACOM.INI`,
`freelancer.ini`, `FLConfigDatabase.txt`, `NewPlayer.fl`, `MPNewCharacter.fl`). Run
`bin\freelancer.exe` **from the `bin` directory** (the library and data paths are relative to it).

### Requirements

- Visual Studio 2022 (platform toolset v143) with the *Desktop development with C++* workload,
  the *C++ MFC for latest v143 build tools (x86 & x64)* component (used by `FLServer`) and a
  Windows 10/11 SDK. Everything builds as 32-bit (`Win32`).
- Debug builds (`bin_debug\`) also need Python 3 on `PATH`: a post-build step copies the runtime
  configuration from `bin\`.

### Optional features

Nomad Legacy Engine features are build switches in `src/Freelancer.Diagnostics.props` (also on the VS
property page *Freelancer diagnostics*), or `/p:<Name>=0|1` on the MSBuild command line:

| Property | Default | What it does |
|---|---|---|
| `FreelancerWidescreenSupport` | 1 | Widescreen (Hor+) display modes and HUD layout |
| `FreelancerWalkMode` | 1 | Walking through base rooms as Trent ([docs/walk_mode.md](docs/walk_mode.md)) |
| `FreelancerRp9` | 0 | `RP9.dll`, a Direct3D 9 renderer with volumetric nebulae ([docs/re/rp9.md](docs/re/rp9.md)); needs the [DirectX SDK (June 2010)](https://www.microsoft.com/en-us/download/details.aspx?id=6812) and `DirectX9` in `bin\DACOM.INI` |
| `FreelancerHudTargetView` / `FreelancerHudStatusView` / `FreelancerHudInventoryView` | 1 | Target view next to the contact list, own-ship view in the status panel, ship view mode in the inventory (from the HudTarget / HudStatus / HudInventory plugins; [docs/hud_plugins.md](docs/hud_plugins.md)) |
| `FreelancerJflp` | 1 | jflp.dll behaviour: equipment stats, "Sector C4", Alt+Enter windowed toggle, roll in mouse flight, 8-way strafe, server info of other versions ([docs/jflp.md](docs/jflp.md)) |
| `FreelancerFlplusplus` | 1 | flplusplus.dll behaviour: `flplusplus.ini` (LOD / render distance, save and screenshot folders, ship preview zoom), private fonts from `fonts.ini [FontFiles]`, PNG screenshots, FLSpew timestamps, mouse wheel in lists ([docs/flplusplus.md](docs/flplusplus.md)) |
| `FreelancerFlsharp` | 1 | FLSharp.dll fixes switched by `FLSharp.ini`: flight control toggles on spawn, weapon animations, flash on every barrel, waypoint and dealer fixes, crash fixes (saves, dealers, server filter, alchemy), post-game deadlock, ship re-buy kick, smoother multiplayer updates ([docs/flsharp.md](docs/flsharp.md)) |
| `FreelancerDbgOptions` | 1 | The beta's debug options window on Ctrl+Shift+O, with the `[OUTLINES]` drawing of collision hulls, physical spheres, shields and phantoms; the beta's console (`` ` ``, `TimeScale` slows the game) and chase camera with hardpoint display (Ctrl+Shift+C) ([docs/dbg_options.md](docs/dbg_options.md)) |
| `FreelancerAdoxa` | 1 | adoxa's plugins, each switched in `nomad_legacy_engine.ini [Plugins]`: burn, chklootvol, ShieldOffline, LaneSpeed, JumpOutPt, criticalhit, DamagePerFire, EquipDrag, dynastex, healing, moors, storyfactions, dock_key, AmmoLimit, MatchJob, MatchPlayer, callsign, TurretZoom, scroller, numeric, territory, NoNavMap, engclass ([docs/adoxa.md](docs/adoxa.md)) |
| `FreelancerModPlugins` | 1 | Other mod plugins: MultiCruise, Invisibility, Interceptor, PowerDamage, the wing animation system that replaces AnimKey, and a mod's server.dll patches (`nomad_legacy_engine.ini [ModServer]`) ([docs/mod_plugins.md](docs/mod_plugins.md)) |
| `FreelancerLanguage` | 1 | One build for every language: `nomad_legacy_engine.ini [Language]` (or `-lang:xx`) picks the client ini, resources.dll, plugin texts and per-language data overlays ([docs/language.md](docs/language.md)) |
| `FreelancerBetaLabel` | 0 | The "Beta" label in the corner of the screen |
| `FreelancerEnableTickProfile` | 0 | On-screen frame profiler |

## Repository layout

```
src\          Visual Studio solution (Freelancer.sln) — all source code
bin\          Release output + the runtime configuration files
DATA_EXTRA\   engine data (RP9 shaders, volumetric.ini), next to the game's DATA
EBUEula.dll   retail EULA dialog, loaded as ..\EBUEula.dll with ..\EULA.rtf (as the retail game)
EXE\          gundll.dll — the retail GUN client (multiplayer server list), loaded as ..\exe\gundll.dll
docs\         documentation (English; Russian translation in docs\ru)
```

`EBUEula.dll` and `gundll.dll` are the only retail binaries the engine uses unchanged: they are
third-party components of the original game and have not been reimplemented.

## License

The source code of Freelancer Decomp is released into the public domain under
[The Unlicense](LICENSE). This does not cover third-party code and files in the repository:
the vendored libraries under `src\` (`src\zlib\vendor`, `src\qhull\vendor`) keep their own
licenses, and the retail files (`EBUEula.dll`, `EULA.RTF`, `EXE\gundll.dll`) and the game data
remain the property of their respective owners.
