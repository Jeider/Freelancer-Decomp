#include "mission_preload.h"
#include "menu_sound_arch.h"
#include "voice_profiles.h"
#include "common_archetype.h"
#include "common_goods.h"
#include "common_ini.h"
#include "common_misc.h"
#include "runtime_hitch_log.h"
#include <algorithm>
#include <atomic>
#include <map>
#include <mutex>
#include <set>
#include <string>

namespace
{
    // One active SP story controller. An outgoing controller may outlive its successor.
    SRWLOCK StoryLock = SRWLOCK_INIT;
    void const* StoryOwner = nullptr;
    char StoryPath[MAX_PATH] = {};
    std::atomic<bool> Changed{false};
    std::atomic<unsigned> Destination{0};

    struct Ship
    {
        unsigned Npc = 0;
        unsigned Loadout = 0;
    };

    struct Model
    {
        unsigned Arch = 0;
        unsigned Loadout = 0;
    };

    struct Trigger
    {
        unsigned Name = 0;
        unsigned System = 0;
        std::vector<unsigned> Activate;
        std::vector<unsigned> Ships;
        std::vector<unsigned> Solars;
    };

    struct Plan
    {
        std::map<unsigned, Ship> Ships;
        std::map<unsigned, unsigned> Npcs;
        std::map<unsigned, Model> Templates;
        std::map<unsigned, Model> Solars;
        std::vector<Trigger> Triggers;
        std::map<unsigned, std::vector<Archetype::Root*>> Models;
    };
    Plan Current;
    std::mutex EncounterLock;
    std::map<unsigned, std::vector<Model>> Encounters;
    std::set<unsigned> Updated;

    unsigned Id(INI_Reader& Reader, int Index = 0)
    {
        if (Reader.is_value_empty(Index))
            return 0;
        return CreateID(Reader.get_value_string(Index));
    }

    void ReadTemplates(char const* File)
    {
        char Path[2 * MAX_PATH];
        GetFileSysPath(Path, File, nullptr);
        INI_Reader Reader;
        if (!Reader.open(Path, false))
            return;
        while (Reader.read_header())
        {
            if (!Reader.is_header("NPCShipArch"))
                continue;
            unsigned Name = 0;
            Model Item;
            while (Reader.read_value())
            {
                if (Reader.is_value("nickname")) Name = Id(Reader);
                else if (Reader.is_value("ship_archetype")) Item.Arch = Id(Reader);
                else if (Reader.is_value("loadout")) Item.Loadout = Id(Reader);
            }
            if (Name && Item.Arch)
                Current.Templates[Name] = Item;
        }
    }

    void QueueLine(unsigned VoiceId, unsigned MessageId)
    {
        auto Voice = LookupClientVoice(VoiceId);
        if (!Voice)
            return;
        auto Message = Voice->FindMessage(MessageId);
        // An archive node such as 0x... is local to its UTF, never a DOS path.
        if (Message && Message->Owner && Message->Owner->UtfPath.empty())
            PrepareMissionVoice(Message->GetFileName());
    }

    void ReadStory(char const* File)
    {
        char Path[2 * MAX_PATH];
        GetFileSysPath(Path, File, nullptr);
        RuntimeHitchScope Timer("preload", File, 0);
        INI_Reader Reader;
        if (!Reader.open(Path, false))
            return;
        while (Reader.read_header())
        {
            if (Reader.is_header("Mission"))
            {
                while (Reader.read_value())
                    if (Reader.is_value("npc_ship_file") && !Reader.is_value_empty(0))
                        ReadTemplates(Reader.get_value_string());
            }
            else if (Reader.is_header("Trigger"))
            {
                Trigger T;
                while (Reader.read_value())
                {
                    if (Reader.is_value("nickname")) T.Name = Id(Reader);
                    else if (Reader.is_value("Cnd_SystemEnter")) T.System = Id(Reader);
                    else if (Reader.is_value("Act_ActTrig")) T.Activate.push_back(Id(Reader));
                    else if (Reader.is_value("Act_SpawnShip")) T.Ships.push_back(Id(Reader));
                    else if (Reader.is_value("Act_SpawnSolar")) T.Solars.push_back(Id(Reader));
                    else if (Reader.is_value("Act_PlaySoundEffect")) PrepareMissionSound(Id(Reader));
                    else if (Reader.is_value("Act_EtherComm")) QueueLine(Id(Reader), Id(Reader, 3));
                    else if (Reader.is_value("Act_SendComm") && !Reader.is_value_empty(4))
                        QueueLine(Id(Reader, 4), Id(Reader, 2));
                }
                if (T.Name)
                    Current.Triggers.push_back(std::move(T));
            }
            else if (Reader.is_header("MsnShip") || Reader.is_header("MsnSolar") || Reader.is_header("NPC"))
            {
                bool IsShip = Reader.is_header("MsnShip");
                bool IsSolar = Reader.is_header("MsnSolar");
                unsigned Name = 0;
                unsigned Npc = 0;
                Model Item;
                while (Reader.read_value())
                {
                    if (Reader.is_value("nickname")) Name = Id(Reader);
                    else if (Reader.is_value("npc")) Npc = Id(Reader);
                    else if (Reader.is_value("archetype") || Reader.is_value("npc_ship_arch"))
                        Item.Arch = Id(Reader);
                    else if (Reader.is_value("loadout")) Item.Loadout = Id(Reader);
                }
                if (!Name)
                    continue;
                if (IsShip) Current.Ships[Name] = {Npc, Item.Loadout};
                else if (IsSolar) Current.Solars[Name] = Item;
                else Current.Npcs[Name] = Item.Arch;
            }
        }
    }

    void AddLoadout(std::vector<Archetype::Root*>& Result, unsigned LoadoutId)
    {
        if (auto Parts = Loadout::Get(LoadoutId))
            for (auto const& Part : Parts->Items)
                if (Part.bEquipped && Part.ArchId)
                    Result.push_back(Archetype::GetEquipment(Part.ArchId));
    }

    void AddModel(std::vector<Archetype::Root*>& Result, Model Item, bool Solar)
    {
        if (!Item.Arch)
            return;
        ID_String Nick;
        Nick.Id = Item.Arch;
        if (Solar)
            Result.push_back(Archetype::GetSolarByName(Nick));
        else
            Result.push_back(Archetype::GetShipByName(Nick));
        AddLoadout(Result, Item.Loadout);
    }
}

#pragma comment(linker,"/EXPORT:FreelancerEncounterPreload=_FreelancerEncounterPreload")
extern "C" void __cdecl FreelancerEncounterPreload(unsigned System, unsigned const* Pairs, unsigned Count)
{
    std::lock_guard<std::mutex> Guard(EncounterLock);
    auto& Items = Encounters[System];
    Items.clear();
    for (unsigned I = 0; I < Count; ++I)
        Items.push_back({Pairs[2 * I], Pairs[2 * I + 1]});
    Updated.insert(System);
}

#pragma comment(linker,"/EXPORT:FreelancerStoryPreload=_FreelancerStoryPreload")
extern "C" void __cdecl FreelancerStoryPreload(void const* Owner, char const* Path)
{
    AcquireSRWLockExclusive(&StoryLock);
    if (Path || Owner == StoryOwner)
    {
        StoryOwner = Path ? Owner : nullptr;
        Destination = 0;
        strcpy_s(StoryPath, Path && strlen(Path) < MAX_PATH ? Path : "");
        Changed.store(true);
    }
    ReleaseSRWLockExclusive(&StoryLock);
}

#pragma comment(linker,"/EXPORT:FreelancerPreloadSystem=_FreelancerPreloadSystem")
extern "C" void __cdecl FreelancerPreloadSystem(void const* Owner, unsigned System)
{
    AcquireSRWLockExclusive(&StoryLock);
    if (Owner == StoryOwner)
        Destination = System;
    ReleaseSRWLockExclusive(&StoryLock);
}

unsigned MissionPreloadDestination()
{
    return Destination.load();
}

void FinishMissionApproach(unsigned System)
{
    Destination.compare_exchange_strong(System, 0);
}

void UpdateMissionPreload()
{
    if (!Changed.load())
        return;
    char Path[MAX_PATH];
    AcquireSRWLockExclusive(&StoryLock);
    strcpy_s(Path, StoryPath);
    Changed.store(false);
    ReleaseSRWLockExclusive(&StoryLock);

    Current = {};
    ResetMissionSounds();
    if (*Path)
        ReadStory(Path);
}

std::vector<Archetype::Root*> const& MissionSystemModels(unsigned System)
{
    std::vector<Model> Population;
    {
        std::lock_guard<std::mutex> Guard(EncounterLock);
        if (Updated.erase(System))
            Current.Models.erase(System);
        if (auto It = Encounters.find(System); It != Encounters.end())
            Population = It->second;
    }
    auto Entry = Current.Models.try_emplace(System);
    auto& Result = Entry.first->second;
    if (!Entry.second || !System)
        return Result;

    // Follow every possible activation, stopping at a different system. This
    // never activates a trigger or chooses a formation, loadout or spawn point.
    std::multimap<unsigned, Trigger const*> Index;
    std::vector<unsigned> Todo;
    for (auto const& T : Current.Triggers)
    {
        if (T.System && T.System != System)
            continue;
        Index.emplace(T.Name, &T);
        if (T.System == System)
            Todo.push_back(T.Name);
    }
    std::set<unsigned> Visited;
    std::set<unsigned> Ships, Solars;
    while (!Todo.empty())
    {
        unsigned Name = Todo.back();
        Todo.pop_back();
        if (!Visited.insert(Name).second)
            continue;
        auto Range = Index.equal_range(Name);
        for (auto It = Range.first; It != Range.second; ++It)
        {
            auto& T = *It->second;
            Todo.insert(Todo.end(), T.Activate.begin(), T.Activate.end());
            Ships.insert(T.Ships.begin(), T.Ships.end());
            Solars.insert(T.Solars.begin(), T.Solars.end());
        }
    }
    for (unsigned Name : Ships)
    {
        auto S = Current.Ships.find(Name);
        if (S == Current.Ships.end())
            continue;
        auto Npc = Current.Npcs.find(S->second.Npc);
        if (Npc == Current.Npcs.end())
            continue;
        auto Template = Current.Templates.find(Npc->second);
        if (Template == Current.Templates.end())
            continue;
        Model Item = Template->second;
        if (S->second.Loadout)
            Item.Loadout = S->second.Loadout;
        AddModel(Result, Item, false);
    }
    for (unsigned Name : Solars)
    {
        auto S = Current.Solars.find(Name);
        if (S != Current.Solars.end())
            AddModel(Result, S->second, true);
    }
    for (auto const& Item : Population)
    {
        // Content has already resolved these to numeric archetype IDs.
        Result.push_back(Archetype::GetShip(Item.Arch));
        AddLoadout(Result, Item.Loadout);
    }
    std::set<Archetype::Root*> Seen;
    Result.erase(std::remove_if(Result.begin(), Result.end(), [&](Archetype::Root* Arch) {
        return !Arch || !Arch->DaArchetype.Value || !*Arch->DaArchetype.Value || !Seen.insert(Arch).second;
    }), Result.end());
    return Result;
}
