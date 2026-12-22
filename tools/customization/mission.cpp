#include "server_exports.h"
#undef SERVER_API
#define SERVER_API
#include "MissionAct.h"
#include "common_id.h"
#include "common_misc.h"
#include "player_customization.h"
#include <algorithm>
#include <cassert>
#include <windows.h>

// Keep the real mission actions, INI reader, costume catalogue and preferences.
// Capture the hint and transmission at the server API boundary.
static Costume HintCostume, SentCostume;
static unsigned const GNagIdMask = 0x3fffffff;
struct FSystemInfo
{
    void SendComm(unsigned, unsigned, unsigned, unsigned, unsigned, Costume const* cost, float)
    {
        SentCostume = *cost;
    }
};
struct FMissionScript
{
    unsigned PlayerId = 1;
    FMissionScript* PlayerState = this;
    FSystemInfo System;
    std::vector<Costume> DialogCostumes;
    FSystemInfo* GetSystemRecord() { return &System; }
    unsigned GetShipId() { return 7; }
    unsigned GetLabelShipId(TString<0x30>*) { return GetShipId(); }
    unsigned GetLabelObjectId(TString<0x30>*) { return GetShipId(); }
    Costume* GetMissionCostume(TString<0x30>*) { return nullptr; }
    void OnSpaceEnter(void const*);
};

FContentPlayerState* FindContentPlayerState(unsigned id) { return reinterpret_cast<FContentPlayerState*>(id); }
unsigned pub::GetNicknameId(char const* name) { return CreateID(name); }
int pub::GetVoiceID(unsigned& id, char const* name) { id = CreateID(name); return 0; }
int pub::GF::GetBodyPart(char const* name, int type) { return GetCostumeDescriptions()->find_part_id(type, name); }
int pub::GF::GetAccessory(char const* name) { return GetCostumeDescriptions()->find_accessory_id(name); }
int pub::Player::LoadHint(unsigned, BaseHint* hint)
{
    HintCostume = static_cast<CostumeHint*>(hint)->Cost;
    return 0;
}
int pub::SpaceObj::SendComm(unsigned, unsigned, unsigned, Costume const* cost, unsigned, unsigned*, int, unsigned, float, bool)
{
    SentCostume = *cost;
    return 0;
}

#include "mission_functions.inc"

static void CheckPortrait(Act& action, Costume const& expected)
{
    HintCostume = SentCostume = {};
    unsigned const enter[] = {0, 1};
    action.Mission->OnSpaceEnter(enter);
    assert(Costume_is_equal(HintCostume, expected));
    assert(action.Execute());
    assert(Costume_is_equal(SentCostume, expected));
}

void CheckMissionCostumes(char const* path)
{
    using namespace PlayerCustomization;
    SetMultiPlayer(false);
    assert(WritePrivateProfileStringA("Costume", nullptr, nullptr, path));
    FMissionScript mission;
    ActEtherComm line(&mission);
    std::string ini = "[Trigger]\nAct_EtherComm = echo_m01_player, 150006, Player, dx_m01_0060_trent, -1,"
                      " pi_pirate5_head, player_body, player_commhelmet\n";
    INI_Reader reader;
    assert(reader.open_memory(ini.data(), unsigned(ini.size())) && reader.read_header() && reader.read_value());
    line.Parse(reader);
    Costume const authored = line.SpeakerCostume;
    assert(authored.PartIds[1] == CreateID("player_body") && authored.AccessoryCount == 1);
    assert(authored.AccessoryIds[0] == CreateID("player_commhelmet"));
    CheckPortrait(line, authored);
    assert(WritePrivateProfileStringA("Costume", "player_commhelmet", "rh_elite", path));
    Costume expected = authored;
    expected.AccessoryIds[0] = CreateID("comm_rh_elite");
    CheckPortrait(line, expected);
    assert(WritePrivateProfileStringA("Costume", "player_commhelmet", "unknown", path));
    assert(WritePrivateProfileStringA("Costume", "player_body", "li_elite", path));
    expected = authored;
    expected.PartIds[1] = CreateID("li_male_elite_body");
    expected.PartIds[2] = CreateID("li_male_glove_left");
    expected.PartIds[3] = CreateID("li_male_glove_right");
    CheckPortrait(line, expected);

    // Reuse a parsed action after changing the selection, including a base hat.
    assert(WritePrivateProfileStringA("Costume", nullptr, nullptr, path));
    for (int i = 0; i < _countof(Helmets); ++i)
    {
        Selection choice{ i % int(_countof(Bodies)), 2, i };
        assert(Save(choice));
        Costume base = {};
        GetCostumeDescriptions()->get_costume("trent", base);
        expected = base;
        expected.AccessoryCount = 0;
        Apply(base, expected, choice);
        CheckPortrait(line, expected);
        assert(Costume_is_equal(line.SpeakerCostume, authored));
    }
    SetMultiPlayer(true);
    CheckPortrait(line, authored);
    SetMultiPlayer(false);

    FMissionScript other;
    ActSendComm send(&other);
    std::string explicitLine = "[Trigger]\nAct_SendComm = ship, Player, test, -1, voice, 10,"
                               " pi_pirate5_head, pl_trent_body, prop_shades_03, player_commhelmet\n";
    INI_Reader explicitReader;
    assert(explicitReader.open_memory(explicitLine.data(), unsigned(explicitLine.size())));
    assert(explicitReader.read_header() && explicitReader.read_value());
    send.Parse(explicitReader);
    Costume mixed = send.SpeakerCostume;
    assert(mixed.AccessoryCount == 2 && mixed.AccessoryIds[0] == CreateID("prop_shades_03"));
    mixed.AccessoryIds[1] = expected.AccessoryIds[0];
    CheckPortrait(send, mixed);

    int player = 0, fixed = 0, sameHead = 0;
    for (char const* name : {"m01a","m01b","m02","m03","m04","m05","m06","m07","m08","m09","m10","m11","m12","m13"})
    {
        std::string file = std::string("D:/Games/FL_MOD/DATA/MISSIONS/") + name + "/" + name + ".ini";
        INI_Reader input;
        assert(input.open(file.c_str(), false));
        while (input.read_header())
        {
            if (!input.is_header("Trigger")) continue;
            while (input.read_value())
            {
                if (!input.is_value("Act_EtherComm")) continue;
                FMissionScript script;
                ActEtherComm action(&script);
                action.Parse(input);
                if (Costume_is_equal(action.SpeakerCostume, authored))
                {
                    CheckPortrait(action, expected);
                    ++player;
                }
                else
                {
                    Costume const original = action.SpeakerCostume;
                    CheckPortrait(action, original);
                    ++fixed;
                    if (original.PartIds[0] == authored.PartIds[0]) ++sameHead;
                }
            }
        }
    }
    assert(player && sameHead);
    printf("PASS: %d player lines, %d unchanged (%d with the same head), preload, repeated sends, MP and partial choices\n",
           player, fixed, sameHead);
}
