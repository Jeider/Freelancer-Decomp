#include "language_fonts.h"
#include "story_language.h"
#include "dacom.h"
#include <windows.h>
#include <cstring>
#include <cwchar>
#include <string>

namespace LanguageFonts
{
namespace
{
    enum class Profile { Original, Sofia, Sarasa, Arabic };
    Profile Interface = Profile::Original;
    std::string FontDirectory;

    struct PrivateFont
    {
        char const* file;
        char const* face;
        bool tried = false;
        bool loaded = false;

        char const* Load()
        {
            if (!tried)
            {
                tried = true;
                std::string path = FontDirectory + file;
                loaded = AddFontResourceExA(path.c_str(), FR_PRIVATE, nullptr) > 0;
                if (!loaded)
                    FDUMP(0x100002, "Unable to load private language font %s", path.c_str());
            }
            return loaded ? face : nullptr;
        }

        void Release()
        {
            if (loaded)
                RemoveFontResourceExA((FontDirectory + file).c_str(), FR_PRIVATE, nullptr);
            tried = loaded = false;
        }
    };

    PrivateFont Sofia = {"SofiaSansExtraCondensed.ttf", "Sofia Sans Extra Condensed"};
    PrivateFont Sarasa = {"SarasaMonoSC-Regular.ttf", "Sarasa Mono SC"};

    Profile ForLanguage(wchar_t const* language)
    {
        if (!language || !*language)
            return Profile::Original;
        size_t const length = std::wcscspn(language, L"-_");
        if (length == 2 && (!_wcsnicmp(language, L"ru", 2) || !_wcsnicmp(language, L"en", 2)))
            return Profile::Original;
        if (length == 2 && (!_wcsnicmp(language, L"ar", 2) || !_wcsnicmp(language, L"fa", 2)))
            return Profile::Arabic;
        if (length == 2 && (!_wcsnicmp(language, L"ja", 2) || !_wcsnicmp(language, L"ko", 2)))
            return Profile::Sarasa;

        wchar_t scripts[128] = {};
        if (GetLocaleInfoEx(language, LOCALE_SSCRIPTS, scripts, 128) &&
            (std::wcsstr(scripts, L"Latn;") || std::wcsstr(scripts, L"Cyrl;")))
            return Profile::Sofia;
        return Profile::Sarasa;
    }

    char const* Face(Profile profile, bool smooth)
    {
        if (profile == Profile::Sarasa)
            return Sarasa.Load();
        if (smooth)
            return "Arial";
        if (profile == Profile::Arabic)
            return "Tahoma";
        if (profile == Profile::Sofia)
            return Sofia.Load();
        return "Agency FB Cyrillic";
    }
}

void Initialize(char const* dataPath, char const* language)
{
    FontDirectory = std::string(dataPath) + "\\..\\DATA_EXTRA\\FONTS\\";
    wchar_t locale[LOCALE_NAME_MAX_LENGTH] = {};
    MultiByteToWideChar(CP_UTF8, 0, language, -1, locale, LOCALE_NAME_MAX_LENGTH);
    Interface = ForLanguage(locale);
}

namespace
{
    char const* Resolve(Profile profile, char const* configuredFace)
    {
        if (profile == Profile::Original) return configuredFace;
        bool const smooth = !_stricmp(configuredFace, "Arial");
        if (!smooth && _stricmp(configuredFace, "Agency FB") && _stricmp(configuredFace, "Agency FB Cyrillic"))
            return configuredFace;
        auto const* face = Face(profile, smooth);
        return face ? face : configuredFace;
    }
}

char const* InterfaceFace(char const* configuredFace)
{
    return Resolve(Interface, configuredFace);
}

char const* StoryFace(char const* configuredFace)
{
    int choice = StoryLanguage::Get();
    if (choice == StoryLanguage::GameLanguage) return InterfaceFace(configuredFace);
    wchar_t locale[LOCALE_NAME_MAX_LENGTH] = {};
    MultiByteToWideChar(CP_UTF8, 0, StoryLanguage::Code(choice), -1, locale, LOCALE_NAME_MAX_LENGTH);
    return Resolve(ForLanguage(locale), configuredFace);
}

char const* LanguageNameFace(int choice)
{
    // Each line contains a Russian or English prefix and the language's own name.
    wchar_t locale[LOCALE_NAME_MAX_LENGTH] = {};
    MultiByteToWideChar(CP_UTF8, 0, StoryLanguage::Code(choice), -1, locale, LOCALE_NAME_MAX_LENGTH);
    auto const profile = ForLanguage(locale);
    return Face(profile == Profile::Original ? Profile::Sofia : profile, false);
}

char const* SubtitleFace(wchar_t const* language, bool smooth)
{
    if (!language || !*language)
        return nullptr;
    auto const profile = ForLanguage(language);
    return profile == Interface ? nullptr : Face(profile, smooth);
}

bool RightToLeft(wchar_t const* text)
{
    // HUD labels and translated lines can share a font. Inspect the line itself.
    // An explicit left-to-right mark keeps the prefix before an Arabic or Persian name.
    if (!text || *text == L'\u200e') return false;
    for (; *text; ++text)
    {
        if ((*text >= 0x0620 && *text <= 0x064a) || (*text >= 0x0671 && *text <= 0x06d3))
            return true;
    }
    return false;
}

void Shutdown()
{
    Sofia.Release();
    Sarasa.Release();
    Interface = Profile::Original;
}
}
