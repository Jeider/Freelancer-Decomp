#pragma once

#include <string>

namespace StoryLanguage
{
    // The order is part of the player's saved language preference.
    enum Choice
    {
        GameLanguage, Russian, English, German, French, SimplifiedChinese, Bulgarian,
        Polish, Czech, SpanishSpain, Japanese, Korean, PortugueseBrazil, Persian, Arabic,
        Hungarian, Count
    };
    char const* Code(int choice);
    int Get();
    void Initialize();
    void Select(int choice);

    // Keys are global IDS values, before the resource DLL index is removed.
    std::wstring const* Find(unsigned ids);
    std::wstring const* FindInfocard(unsigned ids);
}
