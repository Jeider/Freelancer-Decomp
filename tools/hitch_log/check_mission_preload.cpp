// Real INI reader, CreateID, action, callback and plan. Minimal substitutes
// for the game world, audio catalogue and graphics objects.
#include <windows.h>
#include <cassert>
#include <algorithm>
#include <atomic>
#include <map>
#include <mutex>
#include <set>
#include <string>
#include <vector>
#include "common_ini.h"
#include "common_id.h"
#include "mission_preload.h"

static const char* Data;
static std::set<unsigned> Systems, Lines;
static bool Local = true;
static int Warnings = 0;
#define FDUMP(...) (++Warnings)
struct RuntimeHitchScope { RuntimeHitchScope(const char*, const char*, int) {} };
void GetFileSysPath(char* Path, char const* File, void*)
{
    sprintf_s(Path, MAX_PATH*2, "%s\\%s", Data, File);
    printf("input %s\n", Path);
    assert(GetFileAttributesA(Path) != INVALID_FILE_ATTRIBUTES);
}
struct VoiceStub
{
    VoiceStub* Owner = this;
    std::string UtfPath;
    unsigned Line = 0;
    char const* GetFileName() { Lines.insert(Line); return "example.wav"; }
    VoiceStub* FindMessage(unsigned Id) { assert(Id); Line = Id; return this; }
};
VoiceStub* LookupClientVoice(unsigned Id) { static VoiceStub Voice; assert(Id); return &Voice; }
void PrepareMissionVoice(char const*) {}
void PrepareMissionSound(unsigned) {}
void ResetMissionSounds() { Lines.clear(); }
namespace Archetype
{
    struct Root { struct { char const* Value = "test.cmp"; } DaArchetype; };
    static std::map<unsigned, Root> Models;
    Root* GetShip(unsigned Id) { return &Models[Id]; }
    Root* GetEquipment(unsigned Id) { return &Models[Id]; }
    Root* GetShipByName(ID_String Name) { return GetShip(Name.Id); }
    Root* GetSolarByName(ID_String Name) { return &Models[Name.Id]; }
}
struct Loadout
{
    struct Part { bool bEquipped; unsigned ArchId; };
    std::vector<Part> Items;
    static Loadout* Get(unsigned Id)
    {
        static Loadout Parts;
        Parts.Items = {{true, Id}, {false, 777}};
        return &Parts;
    }
};
namespace pub
{
    bool SinglePlayer() { return Local; }
    int GetSystemID(unsigned& Id, char const* Nick)
    {
        unsigned Key = CreateID(Nick);
        if (!Systems.count(Key)) return -2;
        Id = Key;
        return 0;
    }
}
struct ActPreloadSystem
{
    void const* Mission;
    unsigned SystemId = 0;
    bool Valid = false;
    void Parse(INI_Reader&);
    bool Execute();
};

#include "plan.inl"
#include "action.inl"

void Request(void const* Owner, char const* Nick)
{
    std::string Source = std::string("[Trigger]\r\nAct_PreloadSystem = ") + Nick + "\r\n";
    INI_Reader Reader;
    assert(Reader.open_memory(Source.data(), unsigned(Source.size())));
    assert(Reader.read_header() && Reader.read_value());
    ActPreloadSystem Action{Owner};
    Action.Parse(Reader);
    assert(Action.Execute());
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    Data = argv[1];
    setvbuf(stdout, nullptr, _IONBF, 0);
    INI_Reader Reader;
    assert(Reader.open((std::string(Data) + "/UNIVERSE/universe.ini").c_str(), false));
    while (Reader.read_header())
        if (Reader.is_header("System"))
            while (Reader.read_value())
                if (Reader.is_value("nickname")) Systems.insert(CreateID(Reader.get_value_string(0)));
    printf("%u systems\n", unsigned(Systems.size()));
    int Old, New;
    char const* Path = "MISSIONS\\M12\\m12.ini";
    FreelancerStoryPreload(&Old, Path);
    assert(Changed && StoryOwner == &Old && !strcmp(StoryPath, Path));
    UpdateMissionPreload();
    printf("templates %u, ships %u, NPCs %u\n", unsigned(Current.Templates.size()), unsigned(Current.Ships.size()), unsigned(Current.Npcs.size()));
    printf("M12: %u voice messages, %u triggers\n", unsigned(Lines.size()), unsigned(Current.Triggers.size()));
    assert(Lines.size() == 61);
    unsigned Hq = CreateID("asf_hq"), Prom = CreateID("asf_prom");
    auto const& A = MissionSystemModels(Hq);
    auto const& B = MissionSystemModels(Prom);
    auto Has = [](auto const& List, char const* Name) {
        return std::find(List.begin(), List.end(), Archetype::GetShip(CreateID(Name))) != List.end();
    };
    printf("HQ %u, Prom %u model and loadout identifiers\n", unsigned(A.size()), unsigned(B.size()));
    assert(Has(A, "ku_battleship") && !Has(B, "ku_battleship"));
    assert(Has(B, "or_osiris") && Has(B, "li_dreadnought") && Has(B, "li_dreadnought_03"));
    assert(!Archetype::Models.count(777));
    unsigned Pairs[] = {101, 201, 101, 201};
    auto Before = B.size();
    FreelancerEncounterPreload(Prom, Pairs, 2);
    assert(MissionSystemModels(Prom).size() == Before + 2);
    FreelancerEncounterPreload(Prom, nullptr, 0);
    assert(MissionSystemModels(Prom).size() == Before);

    for (auto Target : {"m8_lair_enter","m8_lair_core","m8_lair_escape","m8_tau44","sphere2_inside","sphere2"})
    {
        Request(&Old, Target);
        assert(MissionPreloadDestination() == CreateID(Target));
        FinishMissionApproach(CreateID(Target));
        assert(MissionPreloadDestination() == 0);
    }
    Request(&Old, "asf_prom");
    FinishMissionApproach(Hq);
    assert(MissionPreloadDestination() == Prom);
    Request(&Old, "bad_system");
    Request(&Old, "asf_hq, asf_prom");
    assert(Warnings == 2 && MissionPreloadDestination() == Prom);
    Request(&Old, "asf_hq");
    assert(MissionPreloadDestination() == Hq);
    Request(&Old, "none");
    assert(!MissionPreloadDestination());
    Local = false;
    Request(&Old, "asf_hq");
    assert(!MissionPreloadDestination());
    Local = true;
    Request(&Old, "asf_prom");
    FreelancerStoryPreload(&New, "MISSIONS\\M13\\m13.ini");
    assert(!MissionPreloadDestination());
    Request(&New, "sphere2");
    Request(&Old, "asf_hq");
    FreelancerStoryPreload(&Old, nullptr);
    assert(MissionPreloadDestination() == CreateID("sphere2"));
    UpdateMissionPreload();
    printf("M13: %u voice messages\n", unsigned(Lines.size()));
    assert(Lines.size() == 190);
    FreelancerStoryPreload(&New, nullptr);
    UpdateMissionPreload();
    assert(!MissionPreloadDestination() && Lines.empty() && MissionSystemModels(Hq).empty());
    puts("PASS six airlocks, action, cancel, invalid, redirect, SP only, encounter refresh, mission switch and late owner");
}
