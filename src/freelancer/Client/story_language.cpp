#include "story_language.h"
#include "common_misc.h"
#include "dacom.h"
#include "nomad_config.h"
#include <windows.h>
#include <xmllite.h>
#include <shlwapi.h>
#include <wrl/client.h>
#include <cstdio>
#include <filesystem>
#include <unordered_map>

#pragma comment(lib, "xmllite.lib")
#pragma comment(lib, "shlwapi.lib")

namespace StoryLanguage
{
namespace
{
    using Strings = std::unordered_map<unsigned, std::wstring>;
    Strings Text;
    Strings EquipmentNames;
    Strings Content;
    Strings Infocards;
    int Selected = GameLanguage;
    constexpr char const* Codes[] = {
        "", "ru", "en", "de", "fr", "zh-Hans", "bg", "pl", "cs", "es-ES",
        "ja", "ko", "pt-BR", "fa", "ar", "hu"
    };
    static_assert(sizeof(Codes) / sizeof(Codes[0]) == Count);

    bool ReadStrings(wchar_t const* path, Strings& strings, Strings* cards = nullptr,
                     wchar_t const* language = nullptr, wchar_t const* rootName = L"Strings")
    {
        Microsoft::WRL::ComPtr<IStream> stream;
        if (FAILED(SHCreateStreamOnFileEx(path, STGM_READ | STGM_SHARE_DENY_WRITE,
            FILE_ATTRIBUTE_NORMAL, FALSE, nullptr, &stream))) return false;
        STATSTG stat = {};
        if (FAILED(stream->Stat(&stat, STATFLAG_NONAME)) || stat.cbSize.QuadPart > 32 * 1024 * 1024)
            return false;

        Microsoft::WRL::ComPtr<IXmlReader> reader;
        if (FAILED(CreateXmlReader(__uuidof(IXmlReader), reinterpret_cast<void**>(reader.GetAddressOf()), nullptr)))
            return false;
        reader->SetProperty(XmlReaderProperty_DtdProcessing, DtdProcessing_Prohibit);
        reader->SetProperty(XmlReaderProperty_MaxElementDepth, 2);
        if (FAILED(reader->SetInput(stream.Get()))) return false;

        // Some bases and ships have an intentionally empty second description.
        bool const allowBlank = wcscmp(rootName, L"Content") == 0;
        bool root = false;
        bool card = false;
        unsigned id = 0;
        std::wstring value;
        XmlNodeType type;
        HRESULT hr;
        while ((hr = reader->Read(&type)) == S_OK)
        {
            wchar_t const* node = nullptr;
            if (type == XmlNodeType_Element)
            {
                if (FAILED(reader->GetLocalName(&node, nullptr))) return false;
                if (!root)
                {
                    if (wcscmp(node, rootName) != 0) return false;
                    if (language)
                    {
                        if (reader->MoveToAttributeByName(L"language", nullptr) != S_OK ||
                            FAILED(reader->GetValue(&node, nullptr)) || wcscmp(node, language) != 0)
                            return false;
                        reader->MoveToElement();
                    }
                    root = true;
                    continue;
                }
                card = cards && wcscmp(node, L"Infocard") == 0;
                if (id || (!card && wcscmp(node, L"String") != 0))
                    return false;
                if (reader->MoveToAttributeByName(L"id", nullptr) != S_OK ||
                    FAILED(reader->GetValue(&node, nullptr))) return false;
                for (; *node; ++node)
                {
                    if (*node < L'0' || *node > L'9') return false;
                    unsigned digit = *node - L'0';
                    if (id > (UINT_MAX - digit) / 10) return false;
                    id = id * 10 + digit;
                }
                if (!id || strings.count(id) || (cards && cards->count(id))) return false;
                reader->MoveToElement();
                value.clear();
                if (reader->IsEmptyElement())
                {
                    if (!allowBlank || card) return false;
                    strings.emplace(id, L"");
                    id = 0;
                }
            }
            else if (type == XmlNodeType_Text || type == XmlNodeType_CDATA || type == XmlNodeType_Whitespace)
            {
                if (!id && type == XmlNodeType_Whitespace) continue;
                if (!id || FAILED(reader->GetValue(&node, nullptr))) return false;
                value += node;
            }
            else if (type == XmlNodeType_EndElement && id)
            {
                if ((!allowBlank || card) && value.find_first_not_of(L" \t\r\n") == value.npos)
                    return false;
                if (card)
                    cards->emplace(id, std::move(value));
                else
                    strings.emplace(id, std::move(value));
                id = 0;
            }
        }
        return hr == S_FALSE && root && !id;
    }
}

char const* Code(int choice)
{
    return choice >= 0 && choice < Count ? Codes[choice] : "";
}

int Get() { return Selected; }

void Initialize()
{
    char directory[MAX_PATH] = {}, path[MAX_PATH] = {};
    if (!GetUserDataPath(directory)) return;
    _snprintf_s(path, sizeof(path), _TRUNCATE, "%s\\PerfOptions.ini", directory);
    // Keep the original key so existing players retain their selection.
    Select(int(GetPrivateProfileIntA("Subtitles", "language", GameLanguage, path)));
}

void Select(int choice)
{
    if (choice < 0 || choice >= Count) choice = GameLanguage;
    Selected = choice;
    Text.clear();
    EquipmentNames.clear();
    Content.clear();
    Infocards.clear();

    auto directory = std::filesystem::path(NomadExeDirectory()) / ".." / "DATA_EXTRA" / "LOCALIZATION";
    auto const* base = NomadLegacyLanguage();
    if (choice != GameLanguage && _stricmp(Code(choice), base))
    {
        auto path = directory / (std::string("story_") + Code(choice) + ".xml");
        Strings translated;
        if (ReadStrings(path.c_str(), translated))
            Text.swap(translated);
        else
            FDUMP(0x100002, "Story text: cannot load %ls, using game resources", path.c_str());
    }

    // The equipment XML comes from the same build as the item IDs, including RU and EN.
    if (choice == GameLanguage)
    {
        for (choice = 1; choice < Count; ++choice)
            if (!_stricmp(Code(choice), base)) break;
        if (choice == Count) return;
    }
    auto language = std::filesystem::path(Code(choice)).wstring();
    auto path = directory / (L"equipment_" + language + L".xml");
    Strings names, cards;
    if (ReadStrings(path.c_str(), names, &cards, language.c_str(), L"Equipment"))
    {
        EquipmentNames.swap(names);
        Infocards.swap(cards);
    }
    else
        FDUMP(0x100002, "Equipment text: cannot load %ls, using game resources", path.c_str());

    path = directory / (L"content_" + language + L".xml");
    Strings content, descriptions;
    if (ReadStrings(path.c_str(), content, &descriptions, language.c_str(), L"Content"))
    {
        Content.swap(content);
        Infocards.merge(descriptions);
    }
    else
        FDUMP(0x100002, "Content text: cannot load %ls, using game resources", path.c_str());
}

std::wstring const* Find(unsigned ids)
{
    auto const entry = Text.find(ids);
    if (entry != Text.end()) return &entry->second;
    auto const name = EquipmentNames.find(ids);
    if (name != EquipmentNames.end()) return &name->second;
    auto const item = Content.find(ids);
    return item == Content.end() ? nullptr : &item->second;
}

std::wstring const* FindInfocard(unsigned ids)
{
    auto const card = Infocards.find(ids);
    return card == Infocards.end() ? nullptr : &card->second;
}
}
