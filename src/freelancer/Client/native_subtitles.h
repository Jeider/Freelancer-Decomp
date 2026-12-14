#pragma once
#include <cstdio>
#include <string>
namespace Archetype { struct ISound; }
namespace NativeSubtitles
{
    enum SpaceMode { SpaceOff, BelowPortrait, AboveRadar };
    constexpr int DefaultSpaceMode = BelowPortrait;
    bool CutsceneEnabled();
    void SetCutsceneEnabled(bool enabled);
    int GetSpaceMode();
    void SetSpaceMode(int mode);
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
