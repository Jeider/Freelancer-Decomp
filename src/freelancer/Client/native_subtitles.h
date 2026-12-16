#pragma once
#include <cstdio>
#include <memory>
#include <string>
struct FFontString;
class IFont;
class ScaledFont;
namespace Archetype { struct ISound; }
namespace NativeSubtitles
{
    enum SpaceMode { SpaceOff, BelowPortrait, AboveRadar };
    constexpr int DefaultSpaceMode = BelowPortrait;
    enum FontFace { Square, Smooth };
    enum TextColor { White, Blue, Yellow, Green, Pink };
    enum Setting
    {
        Cutscenes, CutsceneSize, CutsceneFont, CutsceneColor, CutsceneTransparency,
        SpacePosition, SpaceSize, SpaceFont, SpaceColor, SpaceTransparency, SettingCount
    };
    constexpr int MinSize = 50;
    constexpr int MaxSize = 200;
    constexpr int SizeStep = 5;

    struct Style
    {
        int size, face, color, transparency;
        int language = 0;
    };

    // The menu owns two independent lines. Neither borrows the playback cache.
    class Preview
    {
    public:
        Preview();
        ~Preview();
        wchar_t text[96] = {};
        void Draw(float left, float centerY, int width, int height, bool onHud, Style const& style);

    private:
        std::unique_ptr<ScaledFont> scaled;
        std::unique_ptr<FFontString> line;
        IFont* base = nullptr;
        int generation = 0, percent = 0, maxWidth = 0, maxHeight = 0;
        int language = 0;
    };

    int Default(Setting setting);
    int Get(Setting setting);
    void Set(Setting setting, int value);
    void RefreshLanguage();
    unsigned ColorTint(int color, int transparency = 0);
    bool CutsceneEnabled();
    int GetSpaceMode();
    void WritePreferences(FILE* file);
    bool AreaEnabled(std::wstring const& area);
    void Start(void* source, Archetype::ISound* arch);
    void Stop(void* source);
    // WAV time comes from the SoundManager clock. Streams use the client clock
    // because the retail IStreamer2 interface exposes no playback-position query.
    void Sync(void* source, double seconds, bool started, bool paused, float dt);
    // HUD elements draw first. Their screen coordinates apply to this frame only.
    void SetPortraitPosition(int left, int bottom);
    void SetRadarPosition(float center, float top);
    void ReserveCruiseCaption();
    void Draw();
    void Shutdown();
}
