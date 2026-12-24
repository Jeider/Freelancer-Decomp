#include "native_subtitles.h"
#include "subtitle_data.h"
#include "voice_profiles.h"
#include "nomad_config.h"
#include "common_misc.h"
#include "dacom.h"
#include "font_imp.h"
#include "language_fonts.h"
#include "story_language.h"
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
#include <cwchar>
#include <filesystem>
#include <memory>
#include <unordered_map>

namespace NativeSubtitles
{
namespace
{
    Database Entries;
    Database Translation;

    // Keep the lookup keys and clock while the preferences menu pauses a line.
    struct ActiveLine
    {
        std::pair<unsigned, unsigned> voice = {};
        std::wstring file;
        Playback play = {};
        bool translated = false;

        void SelectText()
        {
            auto original = Entries.voices.find(voice);
            auto localized = Translation.voices.find(voice);
            auto const* base = original == Entries.voices.end() ? Entries.FindFile(file) : &original->second;
            auto const* replacement = localized == Translation.voices.end() ? Translation.FindFile(file) : &localized->second;
            translated = replacement && (!base || (base->area != L"News" && base->area != L"Debug"));
            play.entry = translated ? replacement : base;
        }
    };
    std::unordered_map<void*, ActiveLine> Playing;
    unsigned long long Order = 0;
    bool Loaded = false;
    std::unique_ptr<ScaledFont> SizedFont;
    std::vector<std::unique_ptr<FFontString>> Lines;
    std::wstring LastText, LastLanguage;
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
    void LoadTranslation(int choice)
    {
        Database selected;
        if (choice != StoryLanguage::GameLanguage)
        {
            char const* code = StoryLanguage::Code(choice);
            std::string section = std::string("Language.") + code;
            std::string name = std::string("subtitles_") + code + ".xml";
            if (choice != StoryLanguage::Russian && choice != StoryLanguage::English)
                name = "..\\DATA_EXTRA\\SUBTITLES\\" + name;
            char configured[MAX_PATH] = {};
            NomadConfigString(section.c_str(), "subtitles_xml", name.c_str(), configured, sizeof(configured));
            auto path = std::filesystem::path(Wide(NomadExeDirectory())) / Wide(configured);
            std::wstring error;
            if (!ReadXml(path.c_str(), selected, error))
                FDUMP(0x100002, "Native subtitles: %ls: %ls", path.c_str(), error.c_str());
            else if (selected.language.empty())
                selected.language = Wide(code);
        }

        Translation = std::move(selected);
        for (auto& pair : Playing)
            pair.second.SelectText();
    }

    void Load()
    {
        if (Loaded) return;
        Loaded = true;
        if (!NomadConfigInt("Subtitles", "enabled", 1)) return;
        LoadTranslation(StoryLanguage::Get());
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
    struct Preference
    {
        char const* key;
        int initial, minimum, maximum;
    };
    constexpr Preference Options[] = {
        {"cutscenes", 1, 0, 1},
        {"cutscene_size_percent", 100, MinSize, MaxSize},
        {"cutscene_font", Smooth, Square, Smooth},
        {"cutscene_color", White, White, Pink},
        {"cutscene_transparency", 0, 0, 100},
        {"space", DefaultSpaceMode, SpaceOff, AboveRadar},
        {"space_size_percent", 120, MinSize, MaxSize},
        {"space_font", Square, Square, Smooth},
        {"space_color", Blue, White, Pink},
        {"space_transparency", 30, 0, 100}
    };
    static_assert(sizeof(Options) / sizeof(Options[0]) == SettingCount);

    struct Preferences
    {
        int values[SettingCount];

        Preferences()
        {
            char directory[MAX_PATH] = {}, path[MAX_PATH] = {};
            if (GetUserDataPath(directory))
                _snprintf_s(path, sizeof(path), _TRUNCATE, "%s\\PerfOptions.ini", directory);
            for (int i = 0; i < SettingCount; ++i)
            {
                auto const& option = Options[i];
                int value = option.initial;
                if (*path) value = int(GetPrivateProfileIntA("Subtitles", option.key, value, path));
                values[i] = value >= option.minimum && value <= option.maximum ? value : option.initial;
            }
        }
    };

    Preferences& Settings()
    {
        // Load the entire section before SavePerfOptions opens the file for writing.
        static Preferences prefs;
        return prefs;
    }

    bool SpaceArea(std::wstring const& area)
    {
        return area == L"Ingame" || area == L"Ingame_BG" || area == L"Ingame_NN";
    }

    IFont* BaseFont(int face)
    {
        char name[64] = "Normal";
        if (face == Smooth)
            NomadConfigString("Subtitles", "font", "ConfirmPlayerText", name, sizeof(name));
        return FindMenuFontImp(name);
    }

    IFont* SubtitleFont(bool onHud, std::wstring const& language)
    {
        int const face = Get(onHud ? SpaceFont : CutsceneFont);
        auto* base = BaseFont(face);
        if (!base) return nullptr;
        int const percent = Get(onHud ? SpaceSize : CutsceneSize);
        if (base != LastBaseFont || percent != LastSizePercent || LastGeneration != G_FontLayoutGeneration ||
            language != LastLanguage)
        {
            Lines.clear();
            SizedFont.reset();
            LastLanguage = language;
            auto const* overrideFace = LanguageFonts::SubtitleFace(language.c_str(), face == Smooth);
            if (percent != 100 || overrideFace)
                SizedFont = std::make_unique<ScaledFont>(*base, percent, overrideFace);
            LastBaseFont = base;
            LastSizePercent = percent;
            LastGeneration = G_FontLayoutGeneration;
        }
        return SizedFont && SizedFont->IsValid() ? SizedFont.get() : base;
    }
}
int Default(Setting setting) { return Options[setting].initial; }
int Get(Setting setting) { return Settings().values[setting]; }
void Set(Setting setting, int value)
{
    auto const& option = Options[setting];
    if (value < option.minimum || value > option.maximum || value == Get(setting)) return;
    Settings().values[setting] = value;
}
void RefreshLanguage()
{
    if (Loaded && NomadConfigInt("Subtitles", "enabled", 1))
        LoadTranslation(StoryLanguage::Get());
}
unsigned ColorTint(int color, int transparency)
{
    // Match the HUD's RGB, but let the player choose alpha for every color.
    unsigned tint = 0xffffffffu;
    switch (color)
    {
    case Blue: std::memcpy(&tint, G_HudChromeColorRgba, sizeof(tint)); break;
    case Yellow: tint = 0xff80eaffu; break;
    case Green: tint = 0xffa6ff95u; break;
    case Pink: tint = 0xffe6a8ffu; break;
    }
    unsigned const alpha = 255 - 255 * std::clamp(transparency, 0, 100) / 100;
    return (tint & 0xffffffu) | (alpha << 24);
}
bool CutsceneEnabled() { return Get(Cutscenes) != 0; }
int GetSpaceMode() { return Get(SpacePosition); }
void WritePreferences(FILE* file)
{
    if (!file) return;
    std::fprintf(file, "\n[Subtitles]\n");
    std::fprintf(file, "language = %d\n", StoryLanguage::Get());
    for (int i = 0; i < SettingCount; ++i)
        std::fprintf(file, "%s = %d\n", Options[i].key, Settings().values[i]);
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
    if (Entries.voices.empty() && Entries.files.empty() && Translation.voices.empty() && Translation.files.empty())
        return;

    ActiveLine line;
    auto* voice = dynamic_cast<FVoiceMsg*>(arch);
    if (voice && voice->Owner)
        line.voice = {voice->Owner->GetId(), voice->Id.Id};
    if (voice && voice->Owner && !voice->Owner->UtfPath.empty())
    {
        wchar_t id[16];
        swprintf_s(id, L"|0x%08x", voice->Id.Id);
        line.file = AudioKey(Wide(voice->Owner->UtfPath.c_str()) + id);
    }
    else line.file = AudioKey(Wide(arch->GetFileName()));
    line.SelectText();
    if (!line.play.entry) return;
    line.play.order = ++Order;
    Playing.emplace(source, std::move(line));
}

void Stop(void* source) { Playing.erase(source); }

void Sync(void* source, double seconds, bool started, bool paused, float dt)
{
    auto found = Playing.find(source);
    if (found == Playing.end()) return;
    found->second.play.Sync(seconds, started, paused, dt);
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

namespace
{
    int Outline(bool onHud)
    {
        return onHud ? 0 : std::clamp(NomadConfigInt("Subtitles", "outline", 1), 0, 3);
    }

    void DrawLine(FFontString* line, float left, float y, int width, int height,
                  unsigned alignment, unsigned color, int outline)
    {
        auto draw = [&](int dx, int dy, unsigned tint) {
            FFontStringDrawOrigin origin = {};
            origin.X = left + dx;
            origin.Y = y + dy;
            origin.Scale = float(width);
            origin.Height = float(height);
            origin.Field10 = alignment;
            FontAtlasSetDrawColor(tint);
            FontStringDrawChildren(&origin, line, nullptr, nullptr);
        };
        if (outline) for (int dy = -1; dy <= 1; ++dy) for (int dx = -1; dx <= 1; ++dx)
            if (dx || dy) draw(dx * outline, dy * outline, color & 0xff000000u);
        draw(0, 0, color);
    }
}

Preview::Preview() = default;
Preview::~Preview() = default;

void Preview::Draw(float left, float centerY, int width, int height, bool onHud, Style const& style)
{
    if (!text[0] || style.transparency >= 100) return;
    auto* font = BaseFont(style.face);
    if (!font) return;
    int const outline = Outline(onHud);
    int const padding = 2 * (outline + 1);
    if (width <= padding || height <= padding) return;
    if (!line || base != font || percent != style.size || language != style.language ||
        generation != G_FontLayoutGeneration ||
        maxWidth != width - padding || maxHeight != height - padding)
    {
        line.reset();
        base = font;
        percent = style.size;
        language = style.language;
        auto const* overrideFace = LanguageFonts::SubtitleFace(Wide(StoryLanguage::Code(language)).c_str(), style.face == Smooth);
        generation = G_FontLayoutGeneration;
        maxWidth = width - padding;
        maxHeight = height - padding;

        // Only the sample must fit a single row. Never resize a shared game font.
        int const length = int(std::wcslen(text));
        for (int size = percent; size > 0; size -= SizeStep)
        {
            scaled.reset();
            if (size != 100 || overrideFace)
                scaled = std::make_unique<ScaledFont>(*base, size, overrideFace);
            font = scaled && scaled->IsValid() ? scaled.get() : base;
            if (font->GetLineHeight() > maxHeight || font->ProbeString(maxWidth, text, length) < length)
                continue;
            line = std::make_unique<FFontString>();
            FontStringSetFont(line.get(), font);
            FontStringSetText(line.get(), text);
            break;
        }
    }
    if (!line) return;
    font = scaled && scaled->IsValid() ? scaled.get() : base;
    int const lineHeight = font->GetLineHeight();
    unsigned const oldColor = FontAtlasDrawColor();
    DrawLine(line.get(), left, centerY - lineHeight * .5f, width, lineHeight, 1,
             ColorTint(style.color, style.transparency), outline);
    FontAtlasSetDrawColor(oldColor);
}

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
    ActiveLine const* chosen = nullptr;
    int chosenPriority = -1;
    int mode = SpaceOff;
    std::wstring text;
    // Main dialogue wins over radio chatter; ties select the most recent source.
    // Sources remain tracked independently, so stopping one cannot erase another.
    for (auto const& pair : Playing)
    {
        auto const& play = pair.second.play;
        if (!play.started || !play.entry) continue;
        auto const& area = play.entry->followCamera ? voiceArea : play.entry->area;
        if (!AreaEnabled(area)) continue;
        auto current = play.entry->At(play.time);
        if (current.empty()) continue;
        int const priority = Priority(area);
        if (!chosen || priority > chosenPriority || (priority == chosenPriority && play.order > chosen->play.order))
        {
            chosen = &pair.second;
            chosenPriority = priority;
            mode = SpaceArea(area) ? GetSpaceMode() : SpaceOff;
            text = std::move(current);
        }
    }
    if (text.empty() || G_RenderSurfaceWidth < 64 || G_RenderSurfaceHeight < 64) return;
    bool const onHud = mode == BelowPortrait || mode == AboveRadar;
    auto* font = SubtitleFont(onHud, chosen->translated ? Translation.language : Entries.language);
    if (!font) return;
    float const screenWidth = float(G_RenderSurfaceWidth);
    float const screenHeight = float(G_RenderSurfaceHeight);
    int const height = (std::max)(1, font->GetLineHeight());
    int width = int(screenWidth * .78f);
    float left = (screenWidth - width) * .5f;
    float bottom = screenHeight * .75f;
    float top = 0;
    unsigned const color = ColorTint(Get(onHud ? SpaceColor : CutsceneColor),
                                     Get(onHud ? SpaceTransparency : CutsceneTransparency));
    if (!(color >> 24)) return;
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
    int const outline = Outline(onHud);
    unsigned const alignment = mode == BelowPortrait ? (LanguageFonts::RightToLeft(text.c_str()) ? 2 : 0) : 1;
    for (auto const& line : Lines)
    {
        DrawLine(line.get(), left, y, width, height, alignment, color, outline);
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
    Playing.clear(); Entries = {}; Translation = {}; LastLanguage.clear(); Loaded = false;
}
}
