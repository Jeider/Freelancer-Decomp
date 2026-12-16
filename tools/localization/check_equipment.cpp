// Standalone Win32 test. Use a temporary language directory and the game's Common.dll.
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <set>
#include "common_misc.h"
#include "nomad_config.h"
#include "dacom.h"
#include "hud_interface_ids.h"

static std::string binDir;
static const char* baseLanguage = "en";
#define NomadExeDirectory() binDir.c_str()
#define NomadLegacyLanguage() baseLanguage
#undef FDUMP
#define FDUMP(...) ((void)0)
#include "story_language.cpp"
#include "language_fonts.cpp"
#include "ids_strings.cpp"
#include "ids_rdl.cpp"

static void check(bool result, int line)
{
    if (!result)
    {
        fprintf(stderr, "Equipment check failed at line %d\n", line);
        exit(1);
    }
}
#define CHECK(expr) check((expr), __LINE__)

// Mad-lib formatting belongs to a different part of ids_strings.cpp.
void FormatGroupedNumber(wchar_t*, int, int) { CHECK(false); }

static std::wstring firstText(RenderDisplayList& list)
{
    for (auto* cell = list.NodeList->Next; cell != list.NodeList; cell = cell->Next)
        if (auto* text = cell->Node->operator TextNode*())
            return text->get_text();
    return {};
}

static int missingGlyphs;
static void checkFont(const char* face, const std::set<wchar_t>& characters)
{
    HDC dc = CreateCompatibleDC(nullptr);
    CHECK(dc != nullptr);
    HFONT font = CreateFontA(-18, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                             OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, DEFAULT_QUALITY,
                             DEFAULT_PITCH, face);
    CHECK(font != nullptr);
    auto old = SelectObject(dc, font);
    char actual[128] = {};
    CHECK(GetTextFaceA(dc, 128, actual) > 0 && !_stricmp(actual, face));
    for (wchar_t ch : characters)
    {
        if (ch < L' ') continue;
        WORD glyph = 0xffff;
        if (GetGlyphIndicesW(dc, &ch, 1, &glyph, GGI_MARK_NONEXISTING_GLYPHS) != 1 || glyph == 0xffff)
        {
            fprintf(stderr, "%s %s missing U+%04X\n", StoryLanguage::Code(StoryLanguage::Get()), face, unsigned(ch));
            ++missingGlyphs;
        }
    }
    SelectObject(dc, old);
    DeleteObject(font);
    DeleteDC(dc);
}

static constexpr unsigned languageNames[] = {
    PreferenceIds::SubtitleGameLanguage, PreferenceIds::SubtitleRussian,
    PreferenceIds::SubtitleEnglish, PreferenceIds::SubtitleGerman,
    PreferenceIds::SubtitleFrench, PreferenceIds::SubtitleChinese,
    PreferenceIds::SubtitleBulgarian, PreferenceIds::SubtitlePolish,
    PreferenceIds::SubtitleCzech, PreferenceIds::SubtitleSpanishSpain,
    PreferenceIds::SubtitleJapanese, PreferenceIds::SubtitleKorean,
    PreferenceIds::SubtitlePortugueseBrazil, PreferenceIds::SubtitlePersian,
    PreferenceIds::SubtitleArabic, PreferenceIds::SubtitleHungarian
};
static_assert(std::size(languageNames) == StoryLanguage::Count);

static void checkLanguageMenu(std::filesystem::path const& path, int base)
{
    using namespace StoryLanguage;
    HMODULE module = LoadLibraryExW(path.c_str(), nullptr, LOAD_LIBRARY_AS_DATAFILE);
    CHECK(module != nullptr);
    for (unsigned i = 0; i < (PreferenceIds::TextLanguage >> 16); ++i)
        RegisterIdsResourceModule(nullptr);
    CHECK(RegisterIdsResourceModule(module) == (PreferenceIds::TextLanguage & 0xffff0000u));
    baseLanguage = Code(base);
    Select(GameLanguage);
    auto const labels = Content;
    wchar_t prefix[128] = {};
    CHECK(GetIdsResourceStringW(PreferenceIds::TextLanguage, prefix, 128) > 0);
    CHECK(labels.at(PreferenceIds::TextLanguage) == prefix);
    for (int selected = GameLanguage; selected < Count; ++selected)
    {
        Select(selected);
        auto current = Find(PreferenceIds::TextLanguage);
        CHECK(current && !current->empty());
        CHECK((*current == prefix) == (selected == GameLanguage || selected == base));
        auto captionFace = LanguageFonts::LanguageNameFace(selected);
        CHECK(captionFace != nullptr);
        std::set<wchar_t> characters(prefix, prefix + wcslen(prefix));
        characters.insert(current->begin(), current->end());
        checkFont(captionFace, characters);
        for (int choice = GameLanguage; choice < Count; ++choice)
        {
            unsigned id = languageNames[choice];
            wchar_t label[128] = {};
            CHECK(GetIdsResourceStringW(id, label, 128) > 0);
            CHECK(labels.at(id) == label && wcsstr(label, L" / "));
            CHECK(!LanguageFonts::RightToLeft(label));
            auto face = LanguageFonts::LanguageNameFace(choice);
            CHECK(face != nullptr);
            checkFont(face, std::set<wchar_t>(label, label + wcslen(label)));
        }
    }
    GIdsModules.clear();
    FreeLibrary(module);
    printf("PASS %s language menu across %d choices\n", baseLanguage, Count);
}

int wmain(int argc, wchar_t** argv)
{
    SetErrorMode(SEM_NOGPFAULTERRORBOX | SEM_FAILCRITICALERRORS);
    CHECK(argc == 7);
    CHECK(SUCCEEDED(CoInitialize(nullptr)));
    binDir = std::filesystem::path(argv[1]).string();
    auto data = std::filesystem::path(argv[3]).parent_path().parent_path() / "DATA";
    LanguageFonts::Initialize(data.string().c_str(), baseLanguage);
    const unsigned pairs = std::stoul(argv[2]);
    const unsigned strings = std::stoul(argv[4]);
    const unsigned cards = std::stoul(argv[5]);
    using namespace StoryLanguage;
    std::wstring english, german;
    for (int i = Russian; i < Count; ++i)
    {
        Select(i);
        std::set<wchar_t> characters;
        CHECK(Get() == i);
        CHECK(EquipmentNames.size() == pairs && Infocards.size() == pairs + cards);
        CHECK(Content.size() == strings);
        CHECK(!Find(138001) && !FindInfocard(138001));
        if (strings)
        {
            CHECK(Find(68203) && Find(68204) && Find(68205));
            CHECK(Find(110002) && FindInfocard(110003) && FindInfocard(110004));
            CHECK(Find(300002) && FindInfocard(300003) && Find(315002) && FindInfocard(315003));
            CHECK(Find(210301) && Find(160334) && FindInfocard(239301));
            if (i != English) CHECK(Text.size() == 2500);
        }
        for (auto const& [id, value] : Content)
        {
            CHECK(Find(id) && *Find(id) == value && !FindInfocard(id));
            CHECK(GetIdsStringW(id, nullptr, 0) == value.size());
            RenderDisplayList lines;
            CHECK(LoadIdsIntoRdl(id, lines));
            // Language names and previews use their own typefaces in settings.
            if (id == PreferenceIds::TextLanguage ||
                std::find(std::begin(languageNames), std::end(languageNames), id) != std::end(languageNames))
                continue;
            if ((id >= 238322 && id <= 238333) || (id >= 238337 && id <= 238342) ||
                (id >= 238353 && id <= 238362) || id == 238364 || id == 238365) continue;
            characters.insert(value.begin(), value.end());
        }
        for (auto const& [id, name] : EquipmentNames)
        {
            wchar_t value[512] = {};
            CHECK(!FindInfocard(id));
            CHECK(GetIdsStringWWithRawFallback(id, value, 512) == name.size() && value == name);
            characters.insert(name.begin(), name.end());
        }
        for (auto const& [id, card] : Infocards)
        {
            CHECK(!Find(id));
            RenderDisplayList list;
            CHECK(LoadIdsIntoRdl(id, list));
            CHECK(list.Count > 3 && !firstText(list).empty());
            for (auto* cell = list.NodeList->Next; cell != list.NodeList; cell = cell->Next)
                if (auto* text = cell->Node->operator TextNode*())
                    characters.insert(text->get_text().begin(), text->get_text().end());
            CHECK(RdlRemoveLastParagraph(list));
        }
        checkFont(LanguageFonts::StoryFace("Arial"), characters);
        if (i >= German) checkFont(LanguageFonts::StoryFace("Agency FB"), characters);
        if (i == English) english = *Find(290002);
        if (i == German)
        {
            german = *Find(290002);
            CHECK(Find(33501) && !FindInfocard(33501));
        }
        printf("%s %zu names, %zu other strings, %zu RDL cards\n",
               Code(i), EquipmentNames.size(), Content.size(), Infocards.size());
    }
    CHECK(!german.empty() && german != english);
    Select(German);
    RenderDisplayList list;
    CHECK(LoadIdsIntoRdl(290002, list));
    CHECK(LoadIdsIntoRdl(290003, list));
    Select(GameLanguage);
    CHECK(Get() == GameLanguage && *Find(290002) == english && !Find(33501));
    CHECK(firstText(list) == german);
    Select(Count);
    CHECK(Get() == GameLanguage && *Find(290002) == english);

    if (strings)
    {
        auto resources = std::filesystem::path(argv[6]);
        checkLanguageMenu(resources / "EXE/NameResources.dll", Russian);
        checkLanguageMenu(resources / "RESOURCES_ENG/NameResources.dll", English);
    }

    // The following tests only use the scratch directory created by the test runner.
    binDir = (std::filesystem::current_path() / "scratch" / "bin").string();
    std::filesystem::create_directories(binDir);
    const auto folder = std::filesystem::current_path() / "scratch/DATA_EXTRA/LOCALIZATION";
    std::filesystem::create_directories(folder);
    std::ofstream(folder / "story_de.xml") << "<Strings><String id='10'>Story</String></Strings>";
    auto file = folder / "equipment_de.xml";
    for (auto const* invalid : {
        "", "<Equipment language='de'><String id='12'>Partial</String>",
        "<Equipment language='fr'><String id='12'>Other language</String></Equipment>",
        "<Equipment language='de'><String id='12'>A</String><Infocard id='12'>B</Infocard></Equipment>",
        "<Equipment language='de'><String id='4294967296'>Overflow</String></Equipment>"})
    {
        if (*invalid) std::ofstream(file) << invalid;
        Select(German);
        CHECK(Find(10) && EquipmentNames.empty() && Infocards.empty());
    }
    std::ofstream(file) << "<Equipment language='de'><String id='12'>A &amp; B</String>"
                          "<Infocard id='13'>&lt;RDL&gt;&lt;TEXT&gt;bad&lt;/TEXT&gt;</Infocard></Equipment>";
    Select(German);
    CHECK(Find(12) && *Find(12) == L"A & B");
    int before = list.Count;
    CHECK(!LoadIdsIntoRdl(13, list) && before == list.Count);
    HMODULE module = LoadLibraryExW(argv[3], nullptr, LOAD_LIBRARY_AS_DATAFILE);
    CHECK(module != nullptr);
    for (unsigned i = 0; i < (290002u >> 16); ++i)
        RegisterIdsResourceModule(nullptr);
    CHECK(RegisterIdsResourceModule(module) == (290002u & 0xffff0000u));
    wchar_t original[256] = {};
    CHECK(GetIdsStringW(290002, original, 256) > 0);
    RenderDisplayList fallback;
    CHECK(LoadIdsIntoRdl(290003, fallback));
    CHECK(fallback.Count > 3 && !firstText(fallback).empty());
    FreeLibrary(module);
    LanguageFonts::Shutdown();
    CHECK(missingGlyphs == 0);
    CoUninitialize();
    puts("PASS switching, fallback, malformed XML and incomplete RDL");
}
