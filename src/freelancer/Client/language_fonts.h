#pragma once

namespace LanguageFonts
{
    // Load only the faces required by the interface or by a separate subtitle language.
    void Initialize(char const* dataPath, char const* language);
    char const* InterfaceFace(char const* configuredFace);
    char const* StoryFace(char const* configuredFace);
    char const* LanguageNameFace(int choice);
    // A null override keeps the player's configured interface font.
    char const* SubtitleFace(wchar_t const* language, bool smooth);
    bool RightToLeft(wchar_t const* text);
    void Shutdown();
}
