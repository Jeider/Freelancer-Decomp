// Compiled by check_actions.py with the production action bodies. Substitute
// only mission labels, ship lookup and the two server delivery paths.
#include "server_exports.h"
#undef SERVER_API
#define SERVER_API
#include "MissionAct.h"
#include "server_cobject.h"
#include "common_cequip.h"
#include "common_id.h"
#include "equipment_slots.h"
#include "launch_equipment.h"
#include <cassert>

struct FMissionScript
{
    unsigned PlayerId = 1, ControllerId = 7;
    std::multimap<unsigned, unsigned> FormationMembers;
    std::list<TString<0x30>> DecloakedNames;
    unsigned GetLabelShipId(TString<0x30> const* name)
    {
        if (!_stricmp(name->Data, "player")) return 101;
        if (*name == "escort") return 102;
        return 0;
    }
    TString<0x30> GetMissionObjectName(unsigned const*) { return {}; }
    void ClearEquipmentRestrictions();
    void Save(FILE* File)
    {
        fprintf(File, "[MissionState]\n");
        // SAVE_LOCK
    }
    void Load(INI_Reader* Reader)
    {
        // RESET_LOCK
        assert(Reader->read_header() && Reader->is_header("MissionState"));
        while (Reader->read_value())
        {
            // LOAD_LOCK
        }
    }
};

// CLEAR_RESTRICTIONS

static EquipDescList* inventory;
static unsigned voices, warnings, lastVoice, lastWarning;
constexpr unsigned G_NavBarVoiceNoEngine = 108, G_NavBarVoiceNoPower = 109, G_NavBarVoiceNoScanner = 110;
constexpr unsigned G_NavBarVoiceNoCloak = 111, IDS_LAUNCH_REQUIRES_CLOAK = 239489;
constexpr unsigned G_NavBarVoiceNoTractor = 112, IDS_LAUNCH_REQUIRES_TRACTOR = 239490;
unsigned GetPlayerConnectionId() { return 1; }
EquipDescList& GetPlayerEquipDescListRetail() { return *inventory; }
void NnVoiceEnqueue(unsigned id, unsigned flags)
{
    assert(flags == 0);
    lastVoice = id;
    ++voices;
}
void NnRolloverShowIdsGlobal(unsigned id, float duration)
{
    assert(duration == 8);
    lastWarning = id;
    ++warnings;
}
// LAUNCH_CHECK
float NnFloatBits(unsigned bits)
{
    float value;
    memcpy(&value, &bits, sizeof(value));
    return value;
}
// NAV_CHECK

struct ExitDoorButton
{
    unsigned Mode, State = 0, Location = 0;
    float Elapsed = 0;
    void Activate();
};
static unsigned fades;
float GetFadeDuration() { return 1; }
void SetFadeTarget(float, float) { ++fades; }
void SetClientMouseCursorDrawFlag(int) {}
void ApplyClientLocationAudio(unsigned) {}
// HOTSPOT_CHECK

struct LaunchSlot
{
    EquipDescList& equipment;
    unsigned exited_base_id, current_base;
    bool accepted = false;
};
void ServerLaunch(LaunchSlot* p, unsigned session_id)
{
    // SERVER_LAUNCH
    p->accepted = true;
}

template<unsigned N> void ClearTString(TString<N>& value) { value = ""; }
EQUIPMENT_RTYPE pub::SpaceObj::ActivateEquipment(unsigned const&, EQInfo*) { abort(); }
// ACT_BASE
// ACT_CLOAK

struct EqObj
{
    CShip* object;
    EqObj* OwnerSystem = this;
    DamageList PendingDamage;
    bool inCallback = false;
    unsigned notifications = 0, destroyed = 0;
    virtual ~EqObj() = default;
    unsigned get_id() { return object->Id; }
    bool is_destroyed() { return false; }
    CObject* cobj() { return object; }
    CShip* ceqobj() { return object; }
    int slot_4c(unsigned short const* id, bool active, int sender);
    bool is_in_damage_callback() { return inCallback; }
    void notify_activate_equip(unsigned id, unsigned short item, bool active, int sender)
    {
        assert(id == object->Id && sender == 0);
        assert(object->EquipManager.FindByID(item)->IsActive() == active);
        ++notifications;
    }
    void destroy_equip(CEquip* equip, DamageEntry::SubObjFate fate, DamageList& damage)
    {
        assert(fate == DamageEntry::SubObjFate::Destroyed);
        assert(equip->GetType() == EquipTypeCloak && !equip->IsActive());
        damage.add_damage_entry(equip->Id, 0, fate);
    }
    void apply_damage_list(DamageList& damage)
    {
        assert(!inCallback && damage.Count == 1 && !damage.bDestroyed);
        object->destroy_sub_objs(damage, true);
        // A late activation may arrive after Destroy and before CleanUp.
        unsigned short id = damage.Entries.front().SubObjId;
        assert(slot_4c(&id, true, 1) == -2);
        assert(object->EquipManager.CleanUp() == 1);
        ++destroyed;
    }
};
struct Ship : EqObj {};
Ship* live;
EqObj* Server_LookupLiveObject(unsigned id) { return id == live->object->Id ? live : nullptr; }
// SERVER_CLOAK

void Run(Act& action, const char* args)
{
    std::string ini = std::string("[Trigger]\nact = ") + args + "\n";
    INI_Reader reader;
    assert(reader.open_memory(ini.data(), unsigned(ini.size())));
    assert(reader.read_header() && reader.read_value());
    action.Parse(reader);
    assert(action.Execute());
}

void __cdecl QuietDump(int, const char*, ...) {}

struct BeamFixture : Archetype::Munition { static void Set() { BEAM_ARCH_INDEX = 0; } };

int main(int argc, char** argv)
{
    FDUMP = QuietDump;
    assert(LoadLibraryA("x86math.dll") && EquipmentSlots::Enabled());
    FMissionScript mission;
    ActPlayerCanCloak access(&mission);
    ActRequireCloakForLaunch launch(&mission);
    ActAutoMarkMissiles marks(&mission);
    ActCloak toggle(&mission);
    ActDestroyCloak destroy(&mission);
    BeamFixture::Set();
    assert(argc == 2 && Archetype::LoadEquipment(argv[1], false, nullptr) == 6);
    using LaunchEquipment::Device;
    EquipDescList equipment;
    inventory = &equipment;

    // Normal launch check, before any mission has run. Retail warnings keep their order.
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoEngine);
    auto mount = [&](char const* name) {
        equipment.Items.emplace_back();
        auto& item = equipment.Items.back();
        item.set_arch_id(CreateID(name));
        item.set_equipped(1);
    };
    mount("launch_engine");
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoPower);
    mount("launch_power");
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoScanner);
    mount("launch_scanner");
    assert(!CheckLaunchEquipment() && voices == 4 && warnings == 4);
    assert(lastVoice == G_NavBarVoiceNoTractor && lastWarning == IDS_LAUNCH_REQUIRES_TRACTOR);
    assert(LaunchEquipment::Missing(2, equipment) == Device::Tractor);
    LaunchSlot departure{equipment, 123, 0}, docked{equipment, 0, 123}, spaceSave{equipment, 0, 0};
    ServerLaunch(&departure, 1);
    ServerLaunch(&docked, 1);
    ServerLaunch(&spaceSave, 1);
    assert(!departure.accepted && !docked.accepted && spaceSave.accepted);

    equipment.Items.emplace_back();
    auto& tractor = equipment.Items.back();
    tractor.set_arch_id(CreateID("launch_tractor"));
    assert(!CheckLaunchEquipment()); // cargo
    tractor.set_equipped(1);
    assert(CheckLaunchEquipment()); // basic tractor without magnet_force
    ServerLaunch(&departure, 1);
    assert(departure.accepted);
    tractor.set_status(0);
    assert(!CheckLaunchEquipment());
    tractor.set_status(1);
    tractor.set_count(0);
    assert(!CheckLaunchEquipment());
    tractor.set_count(1);
    tractor.set_arch_id(CreateID("launch_magnet"));
    assert(CheckLaunchEquipment());
    tractor.set_equipped(0);
    ExitDoorButton launchButton{1}, roomDoor{0};
    launchButton.Activate();
    assert(!launchButton.State && !fades);
    assert(lastVoice == G_NavBarVoiceNoTractor && lastWarning == IDS_LAUNCH_REQUIRES_TRACTOR);
    roomDoor.Activate();
    assert(roomDoor.State == 1 && fades == 1);
    tractor.set_equipped(1);
    launchButton.Activate();
    assert(launchButton.State == 1 && fades == 2);
    tractor.set_equipped(0);
    puts("PASS mandatory tractor without missions, HUD order, hotspot, cargo, damage, server departure and in-space restore");

    Run(launch, "true");
    Run(launch, "bad");
    Run(launch, "false, extra");
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoTractor);
    tractor.set_equipped(1);
    assert(!CheckLaunchEquipment());
    assert(lastVoice == G_NavBarVoiceNoCloak && lastWarning == IDS_LAUNCH_REQUIRES_CLOAK);
    assert(LaunchEquipment::Missing(2, equipment) == Device::None);
    equipment.Items.emplace_back();
    auto& device = equipment.Items.back();
    device.set_arch_id(CreateID("launch_cloak"));
    assert(!CheckLaunchEquipment()); // cargo
    device.set_equipped(1);
    for (char const* hp : {"HpModule01", "HpModule02", "HpModule03", "HpCM01"})
    {
        device.set_hardpoint(CacheString{hp});
        assert(CheckLaunchEquipment());
    }
    device.set_status(0);
    assert(!CheckLaunchEquipment());
    device.set_status(1);
    device.set_count(0);
    assert(!CheckLaunchEquipment());
    device.set_count(1);
    assert(CheckLaunchEquipment());
    device.set_equipped(0);
    assert(!CheckLaunchEquipment());
    LaunchEquipment::SetCloakRequired(1, 99, true);
    Run(launch, "false");
    assert(!CheckLaunchEquipment());
    LaunchEquipment::SetCloakRequired(1, 99, false);
    assert(CheckLaunchEquipment());
    tractor.set_equipped(0);
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoTractor);

    Archetype::Munition ammo, plain;
    assert(!plain.bAutoMark && !plain.bShieldOverflow);
    const char* ini = "[Munition]\nseeker=LOCK\nauto_mark=true\nshield_overflow=true\n";
    INI_Reader ammoReader;
    assert(ammoReader.open_memory(ini, unsigned(strlen(ini))) && ammoReader.read_header());
    while (ammoReader.read_value()) assert(ammo.read(ammoReader));
    assert(ammo.is_guided() && ammo.bAutoMark && ammo.bShieldOverflow);
    assert(!Archetype::Munition::AutoMarkDisabled(1));
    Run(marks, "invalid");
    assert(!Archetype::Munition::AutoMarkDisabled(1));
    Run(marks, "false");
    assert(Archetype::Munition::AutoMarkDisabled(1, 7));
    assert(!Archetype::Munition::AutoMarkDisabled(2));
    Archetype::Munition::SetAutoMarkEnabled(1, 8, false);
    Run(marks, "true");
    assert(Archetype::Munition::AutoMarkDisabled(1));
    assert(!Archetype::Munition::AutoMarkDisabled(1, 7));
    Archetype::Munition::SetAutoMarkEnabled(1, 8, true);
    assert(!Archetype::Munition::AutoMarkDisabled(1));
    Run(marks, "0");
    Run(launch, "1");
    Run(access, "false");
    FILE* save = fopen("test_cloak_save.ini", "wb");
    assert(save);
    mission.Save(save);
    fclose(save);
    mission.ClearEquipmentRestrictions();
    assert(!Archetype::Munition::AutoMarkDisabled(1));
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoTractor);
    tractor.set_equipped(1);
    assert(CheckLaunchEquipment());
    mission.ControllerId = 12; // restored mission has a new controller id
    INI_Reader saved;
    assert(saved.open("test_cloak_save.ini", false));
    mission.Load(&saved);
    assert(CECloakingDevice::PlayerControlLocked(1, 12));
    assert(LaunchEquipment::IsCloakRequired(1, 12));
    assert(Archetype::Munition::AutoMarkDisabled(1, 12));
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoCloak);
    device.set_equipped(1);
    assert(CheckLaunchEquipment()); // manual controls are still locked
    tractor.set_equipped(0);
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoTractor);
    device.set_equipped(0);
    INI_Reader older;
    const char* oldSave = "[MissionState]\nmission_accepted=1\n";
    assert(older.open_memory(oldSave, unsigned(strlen(oldSave))));
    mission.Load(&older);
    assert(!Archetype::Munition::AutoMarkDisabled(1));
    puts("PASS guided munition flags, mission marker switch, isolation, restore and reset");
    assert(!CECloakingDevice::PlayerControlLocked(1, 12));
    assert(!CheckLaunchEquipment() && lastVoice == G_NavBarVoiceNoTractor);
    tractor.set_equipped(1);
    assert(CheckLaunchEquipment() && voices == warnings);
    puts("PASS mission cloak controls, controllers, mounted slots, old saves and permanent tractor requirement");

    Archetype::CloakingDevice arch, legacy;
    Archetype::RepairDroid droid;
    const char* data = "[CloakingDevice]\nhit_pts=100\nhp_type=hp_hardware_special_1\n"
                       "default_state=false\ncloak_duration=3\ncooldown_time=4\n"
                       "toggle_cooldown=0.3\ncloakin_time=2\ncloakout_time=1\n";
    INI_Reader reader;
    assert(reader.open_memory(data, unsigned(strlen(data))) && reader.read_header());
    while (reader.read_value()) assert(arch.read(reader));
    INI_Reader oldReader;
    const char* oldData = "[CloakingDevice]\nhit_pts=100\nhp_type=hp_hardware_special_1\n";
    assert(oldReader.open_memory(oldData, unsigned(strlen(oldData))) && oldReader.read_header());
    while (oldReader.read_value()) assert(legacy.read(oldReader));
    assert(!legacy.GetSettings().enabled);

    unsigned short id = 40;
    for (const char* slot : {"HpModule01", "HpModule02", "HpModule03", "HpCM01"})
    {
        Run(access, "false"); // lock before launch
        Ship owner;
        live = &owner;
        CShip* ship = owner.object = static_cast<CShip*>(CObject::Alloc(CObject::ClassShip));
        ship->OwnerPlayer = 1;
        ship->Id = 101;
        auto* cargo = new CECargo(ship, 35, &arch, false);
        cargo->SetCount(1);
        ship->EquipManager.AddNewEquipment(cargo);
        auto* neighbor = new CERepairDroid(ship, 36, &droid, false);
        neighbor->SetHitPoints(75.f);
        EquipmentSlots::Bind(neighbor, !strcmp(slot, "HpModule01") ? "HpModule02" : "HpModule01");
        ship->EquipManager.AddNewEquipment(neighbor);
        auto* cloak = new CECloakingDevice(ship, ++id, &arch, true);
        ship->EquipManager.AddNewEquipment(cloak);
        EquipmentSlots::Bind(cloak, slot);
        EquipDesc desc;
        assert(EquipmentSlots::RestoreBinding(cloak, desc) && !strcmp(desc.Hardpoint, slot));
        assert(!cloak->CanToggle() && !cloak->Activate(true));
        SetMultiPlayer(true);
        assert(owner.slot_4c(&id, true, 1) == -5 && !cloak->IsActive());
        SetMultiPlayer(false);
        Run(access, "bad");
        Run(access, "true, extra");
        assert(!cloak->CanToggle());
        Run(toggle, "Player, true");
        cloak->Update(1, 0);
        assert(cloak->IsActive() && !cloak->CanToggle() && cloak->Activate(false));
        cloak->Update(3, 0);
        assert(!cloak->IsActive()); // natural expiry even with input locked
        cloak->Update(6, 0);
        assert(!cloak->CanToggle());
        CECloakingDevice::SetPlayerControl(1, 8, false);
        Run(access, "1");
        assert(!cloak->CanToggle() && !CECloakingDevice::PlayerControlLocked(1, mission.ControllerId));
        CECloakingDevice::SetPlayerControl(1, 8, true);
        assert(cloak->CanToggle() && cloak->Activate(true));
        cloak->Update(.1f, 0);
        Run(access, "0");
        Run(toggle, "pLaYeR, false");
        assert(!cloak->IsActive() && cloak->cloak_percent() < .11);
        Run(destroy, "Player, HpCM01");
        Run(destroy, "missing");
        assert(!owner.destroyed);
        if (id != 42) Run(toggle, "Player, 1");
        owner.inCallback = id == 43;
        Run(destroy, "Player");
        if (owner.inCallback)
        {
            assert(!owner.destroyed);
            owner.inCallback = false;
            owner.apply_damage_list(owner.PendingDamage);
        }
        Run(destroy, "Player");
        assert(owner.destroyed == 1 && owner.notifications == (id == 42 ? 3u : 5u));
        assert(ship->CloakPercent == 0 && !ship->EquipManager.FindByID(id));
        assert(ship->EquipManager.FindByID(35) == cargo && cargo->GetCount() == 1);
        assert(ship->EquipManager.FindByID(36) == neighbor && neighbor->GetHitPoints() == 75.f);
        auto* old = new CECloakingDevice(ship, 50, &legacy, false);
        ship->EquipManager.AddNewEquipment(old);
        assert(old->IsActive() && !old->CanToggle() && old->Activate(false));
        SetMultiPlayer(true);
        assert(owner.slot_4c(&old->Id, false, 1) == -5 && old->IsActive());
        SetMultiPlayer(false);
        Run(toggle, "Player, false");
        assert(!old->IsActive() && !old->Activate(true));
        ship->OwnerPlayer = 0;
        ship->Id = 102;
        assert(old->CanToggle() && old->Activate(true));
        Run(destroy, "escort");
        assert(owner.destroyed == 2 && !ship->EquipManager.FindByID(50));
        Run(access, "true");
        ship->Release();
        printf("PASS manual lock, mission override, timeout, destruction and cargo isolation on %s\n", slot);
    }
}
