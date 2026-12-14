#include "native_subtitles.h"
#include "subtitle_data.h"
#include "voice_profiles.h"
#include "nomad_config.h"
#include "common_misc.h"
#include "dacom.h"
#include "font_imp.h"
#include "font_string.h"
#include "globals.h"
#include "nn_ui_pulse.h"
#include "space_camera.h"
#include "space_state.h"
#include "win3d_immediate.h"
#include "win3d_renderables.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <memory>
#include <unordered_map>

namespace NativeSubtitles
{
namespace
{
    Database Entries;
    std::unordered_map<void*, Playback> Playing;
    unsigned long long Order = 0;
    bool Loaded = false;
    std::unique_ptr<ScaledFont> SizedFont;
    std::vector<std::unique_ptr<FFontString>> Lines;
    std::wstring LastText;
    int LastWidth = 0, LastHeight = 0;
    IFont* LastBaseFont = nullptr;
    int LastSizePercent = 0, LastGeneration = 0;

    std::wstring Wide(char const* s)
    {
        if (!s) return {};
        int n = MultiByteToWideChar(CP_ACP, 0, s, -1, nullptr, 0);
        if (n <= 0) return {};
        std::wstring result(n, 0);
        MultiByteToWideChar(CP_ACP, 0, s, -1, &result[0], n);
        result.pop_back();
        return result;
    }
    void Load()
    {
        if (Loaded) return;
        Loaded = true;
        if (!NomadConfigInt("Subtitles", "enabled", 1)) return;
        char path[MAX_PATH] = {};
        NomadLegacyLanguageString("subtitles_xml", "", path, sizeof(path));
        char configured[MAX_PATH] = {};
        NomadConfigString("Subtitles", "xml", path, configured, sizeof(configured));
        std::filesystem::path exe(Wide(NomadExeDirectory()));
        std::vector<std::filesystem::path> candidates;
        if (*configured) candidates.push_back(exe / Wide(configured));
        else
        {
            auto lang = Wide(NomadLegacyLanguage());
            auto difficulty = Wide(NomadDifficulty());
            if (lang.empty()) lang = L"en";
            if (difficulty.empty()) difficulty = L"normal";
            candidates.push_back(exe / (L"subtitles_" + lang + L".xml"));
            candidates.push_back(exe / L"subtitles.xml");
            candidates.push_back(exe / L".." / L"BUILDS" / (lang + L"_" + difficulty) / L"EXE" / (L"subtitles_" + lang + L".xml"));
            candidates.push_back(exe / L".." / L"BUILDS" / (lang + L"_" + difficulty) / L"EXE/subtitles.xml");
            candidates.push_back(exe / L"../EXE" / (L"subtitles_" + lang + L".xml"));
            candidates.push_back(exe / L"../EXE/subtitles.xml");
        }
        for (auto const& candidate : candidates)
        {
            std::error_code ec;
            if (!std::filesystem::is_regular_file(candidate, ec)) continue;
            std::wstring error;
            if (!ReadXml(candidate.c_str(), Entries, error))
                FDUMP(0x100002, "Native subtitles: %ls: %ls", candidate.c_str(), error.c_str());
            else FDUMP(0x100003, "Native subtitles: loaded %u files and %u voice messages from %ls",
                       unsigned(Entries.files.size()), unsigned(Entries.voices.size()), candidate.c_str());
            return;
        }
        FDUMP(0x100002, "Native subtitles: no XML found; set [Subtitles] xml in nomad_legacy_engine.ini");
    }
    int Priority(std::wstring const& area)
    {
        if (area == L"Cinematic") return 5;
        if (area == L"News") return 4;
        if (area == L"Ingame") return 3;
        if (area == L"Ingame_NN") return 2;
        if (area == L"Ingame_BG") return 1;
        return 0;
    }
}

namespace
{
    struct Preferences
    {
        bool cutscenes = true;
        int space = DefaultSpaceMode;
    };

    Preferences& Settings()
    {
        // Load both values before SavePerfOptions opens the file for writing.
        static Preferences prefs = [] {
            Preferences result;
            char directory[MAX_PATH] = {}, path[MAX_PATH] = {};
            if (!GetUserDataPath(directory)) return result;
            _snprintf_s(path, sizeof(path), _TRUNCATE, "%s\\PerfOptions.ini", directory);
            result.cutscenes = GetPrivateProfileIntA("Subtitles", "cutscenes", 1, path) != 0;
            unsigned mode = GetPrivateProfileIntA("Subtitles", "space", DefaultSpaceMode, path);
            if (mode <= AboveRadar) result.space = int(mode);
            return result;
        }();
        return prefs;
    }

    bool SpaceArea(std::wstring const& area)
    {
        return area == L"Ingame" || area == L"Ingame_BG" || area == L"Ingame_NN";
    }

    IFont* SubtitleFont(bool onHud)
    {
        char name[64] = "Normal";
        if (!onHud) NomadConfigString("Subtitles", "font", "Normal", name, sizeof(name));
        auto* base = FindMenuFontImp(name);
        if (!base) return nullptr;

        int percent = NomadConfigInt("Subtitles", onHud ? "space_size_percent" : "cutscene_size_percent", 100);
        if (percent < 50 || percent > 200) percent = 100;
        if (base != LastBaseFont || percent != LastSizePercent || LastGeneration != G_FontLayoutGeneration)
        {
            Lines.clear();
            SizedFont.reset();
            if (percent != 100) SizedFont = std::make_unique<ScaledFont>(*base, percent);
            LastBaseFont = base;
            LastSizePercent = percent;
            LastGeneration = G_FontLayoutGeneration;
        }
        return SizedFont && SizedFont->IsValid() ? SizedFont.get() : base;
    }

    unsigned SubtitleColor(bool onHud)
    {
        char name[32];
        NomadConfigString("Subtitles", onHud ? "space_color" : "cutscene_color", "", name, sizeof(name));
        bool blue = onHud;
        if (_stricmp(name, "white") == 0) blue = false;
        if (_stricmp(name, "blue") == 0) blue = true;
        unsigned color = 0xffffffffu;
        if (blue) std::memcpy(&color, G_HudChromeColorRgba, sizeof(color));
        return color;
    }
}
bool CutsceneEnabled() { return Settings().cutscenes; }
void SetCutsceneEnabled(bool enabled) { Settings().cutscenes = enabled; }
int GetSpaceMode() { return Settings().space; }
void SetSpaceMode(int mode)
{
    if (mode >= SpaceOff && mode <= AboveRadar) Settings().space = mode;
}
void WritePreferences(FILE* file)
{
    if (file) std::fprintf(file, "\n[Subtitles]\ncutscenes = %d\nspace = %d\n",
                           CutsceneEnabled() ? 1 : 0, GetSpaceMode());
}
bool AreaEnabled(std::wstring const& area)
{
    if (SpaceArea(area)) return GetSpaceMode() != SpaceOff;
    return area != L"Cinematic" || CutsceneEnabled();
}

void Start(void* source, Archetype::ISound* arch)
{
    Load();
    Playing.erase(source);
    if (!arch) return;
    auto* voice = dynamic_cast<FVoiceMsg*>(arch);
    if (voice && voice->Owner)
    {
        auto found = Entries.voices.find({voice->Owner->GetId(), voice->Id.Id});
        if (found != Entries.voices.end())
        {
            Playing.emplace(source, Playback{&found->second, 0, false, ++Order});
            return;
        }
    }
    if (Entries.files.empty()) return;
    std::wstring key;
    if (voice && voice->Owner && !voice->Owner->UtfPath.empty())
    {
        wchar_t id[16];
        swprintf_s(id, L"|0x%08x", voice->Id.Id);
        key = Wide(voice->Owner->UtfPath.c_str()) + id;
    }
    else key = Wide(arch->GetFileName());
    auto found = Entries.files.find(AudioKey(key));
    if (found != Entries.files.end()) Playing.emplace(source, Playback{&found->second, 0, false, ++Order});
}

void Stop(void* source) { Playing.erase(source); }

void Sync(void* source, double seconds, bool started, bool paused, float dt)
{
    auto found = Playing.find(source);
    if (found == Playing.end()) return;
    found->second.Sync(seconds, started, paused, dt);
}

namespace
{
    struct SpaceHud
    {
        int portraitLeft = 0, portraitBottom = 0;
        float radarCenter = 0, radarTop = 0;
        bool cruise = false;
    };
    SpaceHud Hud;
}

void SetPortraitPosition(int left, int bottom)
{
    Hud.portraitLeft = left;
    Hud.portraitBottom = bottom;
}

void SetRadarPosition(float center, float top)
{
    Hud.radarCenter = center;
    Hud.radarTop = top;
}

void ReserveCruiseCaption() { Hud.cruise = true; }

void Draw()
{
    SpaceHud const hud = Hud;
    Hud = {};
    // F1 and its settings/load/save dialogs share the modal pause counter.
    // Keep playback tracked so resuming restores the current subtitle.
    if (IsClientServerTickPaused() || Playing.empty()) return;

    // Bases and briefings always use the cinematic layout. A radio line can
    // continue through CallThorn, RevertCam or the end of a launch.
    static std::wstring const cinematic = L"Cinematic";
    static std::wstring const ingame = L"Ingame";
    bool const inScene = g_client.current_state != GetSpaceState() || IsSpaceCinematic();
    auto const& voiceArea = inScene ? cinematic : ingame;
    Playback const* chosen = nullptr;
    int chosenPriority = -1;
    int mode = SpaceOff;
    std::wstring text;
    // Main dialogue wins over radio chatter; ties select the most recent source.
    // Sources remain tracked independently, so stopping one cannot erase another.
    for (auto const& pair : Playing)
    {
        auto const& play = pair.second;
        if (!play.started) continue;
        auto const& area = play.entry->followCamera ? voiceArea : play.entry->area;
        if (!AreaEnabled(area)) continue;
        auto current = play.entry->At(play.time);
        if (current.empty()) continue;
        int const priority = Priority(area);
        if (!chosen || priority > chosenPriority || (priority == chosenPriority && play.order > chosen->order))
        {
            chosen = &play;
            chosenPriority = priority;
            mode = SpaceArea(area) ? GetSpaceMode() : SpaceOff;
            text = std::move(current);
        }
    }
    if (text.empty() || G_RenderSurfaceWidth < 64 || G_RenderSurfaceHeight < 64) return;
    bool const onHud = mode == BelowPortrait || mode == AboveRadar;
    auto* font = SubtitleFont(onHud);
    if (!font) return;
    float const screenWidth = float(G_RenderSurfaceWidth);
    float const screenHeight = float(G_RenderSurfaceHeight);
    int const height = (std::max)(1, font->GetLineHeight());
    int width = int(screenWidth * .78f);
    float left = (screenWidth - width) * .5f;
    float bottom = screenHeight * .75f;
    float top = 0;
    unsigned const color = SubtitleColor(onHud);
    if (mode == BelowPortrait)
    {
        // Leave the pilot name under the portrait. Outgoing lines may have no portrait.
        width = int((std::min)(screenHeight * .30f, screenWidth * .38f));
        left = hud.portraitBottom > 0 ? float(hud.portraitLeft) : screenHeight * .032f;
        left = std::clamp(left, 4.f, screenWidth - width - 4.f);
        float const frameBottom = hud.portraitBottom > 0 ? float(hud.portraitBottom) : screenHeight * .204f;
        top = frameBottom + (std::max)(screenHeight * .05f, height * 1.5f);
    }
    else if (mode == AboveRadar)
    {
        // Keep clear of the two lower side panels even on a 4:3 viewport.
        float const panelGap = (std::max)(screenWidth * .4f, screenWidth - .74f * screenHeight);
        width = int((std::min)(screenHeight, panelGap));
        float const center = hud.radarTop > 0 ? hud.radarCenter : screenWidth * .5f;
        left = std::clamp(center - width * .5f, 4.f, screenWidth - width - 4.f);
        if (hud.radarTop > 0) bottom = (std::min)(bottom, hud.radarTop);
        bottom -= screenHeight * (hud.cruise ? .07f : .012f);
    }
    else
    {
        bottom = screenHeight * std::clamp(NomadConfigFloat("Subtitles", "bottom", .84f), .5f, .95f);
    }
    if (Lines.empty() || text != LastText || width != LastWidth || height != LastHeight)
    {
        Lines.clear();
        size_t pos = 0;
        while (pos < text.size())
        {
            auto end = text.find(L'\n', pos);
            if (end == text.npos) end = text.size();
            int fit = font->ProbeString(width, text.c_str() + pos, int(end - pos));
            size_t count = (std::max)(size_t(1), size_t((std::max)(0, fit)));
            count = (std::min)(count, end - pos);
            if (pos + count < end)
            {
                auto space = text.find_last_of(L" \t", pos + count);
                if (space != text.npos && space > pos) count = space - pos;
            }
            auto line = std::make_unique<FFontString>();
            FontStringSetFont(line.get(), font);
            FontStringSetText(line.get(), text.substr(pos, count).c_str());
            Lines.push_back(std::move(line));
            pos += count;
            while (pos < text.size() && (text[pos] == L' ' || text[pos] == L'\t' || text[pos] == L'\n' || text[pos] == L'\r')) ++pos;
        }
        LastText = text; LastWidth = width; LastHeight = height;
    }
    int viewport[4] = {};
    Win3DGetViewport(0xba2, viewport);
    UiOverlayPrepPipeline();
    Win3DSetViewportRect(0, 0, int(G_RenderSurfaceWidth), int(G_RenderSurfaceHeight), __FILE__, __LINE__);
    unsigned const oldColor = FontAtlasDrawColor();
    float y = mode == BelowPortrait ? top : bottom - float(Lines.size() * height);
    y = (std::max)(8.f, y);
    int const outline = onHud ? 0 : std::clamp(NomadConfigInt("Subtitles", "outline", 1), 0, 3);
    for (auto const& line : Lines)
    {
        auto draw = [&](int dx, int dy, unsigned tint) {
            FFontStringDrawOrigin origin = {};
            origin.X = left + dx;
            origin.Y = y + dy; origin.Scale = float(width); origin.Height = float(height);
            origin.Field10 = mode == BelowPortrait ? 0 : 1;
            FontAtlasSetDrawColor(tint);
            FontStringDrawChildren(&origin, line.get(), nullptr, nullptr);
        };
        if (outline) for (int dy = -1; dy <= 1; ++dy) for (int dx = -1; dx <= 1; ++dx)
            if (dx || dy) draw(dx * outline, dy * outline, 0xff000000u);
        draw(0, 0, color);
        y += height;
    }
    FontAtlasSetDrawColor(oldColor);
    UiOverlayPrepPipeline();
    Win3DSetViewportRect(viewport[0], viewport[1], viewport[2], viewport[3], __FILE__, __LINE__);
}

void Shutdown()
{
    Hud = {};
    Lines.clear(); LastText.clear(); LastBaseFont = nullptr;
    SizedFont.reset();
    Playing.clear(); Entries.files.clear(); Entries.voices.clear(); Loaded = false;
}
}
