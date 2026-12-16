#pragma once
#include <map>
#include <string>
#include <unordered_map>
#include <vector>

namespace NativeSubtitles
{
    struct Part { double start = 0, end = 0; std::wstring text; };
    struct Entry
    {
        std::wstring area;
        bool followCamera = false;
        std::wstring text;
        std::vector<Part> parts;
        std::wstring At(double seconds) const;
    };
    struct Database
    {
        std::wstring language; // Optional BCP 47 tag for subtitle fonts.
        std::unordered_map<std::wstring, Entry> files;
        // Same IDs as FVoiceProfile and FVoiceMsg, independent of the selected WAV.
        std::map<std::pair<unsigned, unsigned>, Entry> voices;
        Entry const* FindFile(std::wstring const& key) const;
    };
    struct Playback
    {
        Entry const* entry;
        double time = 0;
        bool started = false;
        unsigned long long order = 0;
        void Sync(double seconds, bool active, bool paused, float dt);
    };
    std::wstring AudioKey(std::wstring path);
    bool ReadXml(wchar_t const* path, Database& result, std::wstring& error);
}
