#include "CombatReputation.h"
#include "ContentInternal.h"
#include "ContentPlayerState.h"
#include "FactionProps.h"
#include "NpcBase.h"
#include "SystemInfo.h"
#include "RandomMissionGen.h"
#include "common_archetype.h"
#include "common_ini.h"
#include "common_server.h"
#include "server_gameobject.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <new>
#include <string>

static unsigned victimType = 0, victimGroup = 10;
static std::map<unsigned, float> reputation;
unsigned GSpaceSupportControllerId = 0, GContentNextUniqueId = 0;
unsigned char GSpacePopAttackClamp = 0;
[[noreturn]] static void unused() { std::abort(); }
static void need(bool ok, char const* what)
{
    if (!ok) { std::fprintf(stderr, "FAIL: %s\n", what); std::exit(1); }
}
static void expectFloat(float actual, float expected, char const* what)
{
    need(std::fabs(actual - expected) < .00001f, what);
}

FContentPlayerState* FindContentPlayerStateByShip(unsigned const* id)
{ return *id == 100 ? reinterpret_cast<FContentPlayerState*>(1) : nullptr; }
FContentPlayerState* GetFirstContentPlayerState() { return nullptr; }
unsigned FContentPlayerState::GetLiveMission() const { return 0; }
FSystemInfo* FindSystemInfo(unsigned const*) { return nullptr; }
FContentSpaceObj* FSystemInfo::FindShipOrSolar(unsigned) { return nullptr; }
FContentSpaceObj* FSystemInfo::FindSpaceObj(unsigned) { return nullptr; }
bool FContentSpaceObj::FindOrAllocAttacker(unsigned, FSpaceObjAttacker**) { return false; }
bool OpenContentDataIni(char const* path, INI_Reader* reader) { return reader->open(path, false); }
// These other functions share the production translation units. None belongs
// to the tested damage path; fail loudly if that path unexpectedly enters one.
int FContentPlayerStateBase::GetReputation() const { unused(); }
std::vector<FContentPlayerState*>* FSystemInfo::GetPlayers() { unused(); }
std::vector<unsigned>* FSystemInfo::GetMissionObjects() { unused(); }
bool FContentShipBase::HasField120() const { unused(); }
void FContentSpaceObj::GetPosition(Vector*) const { unused(); }
double FastLength(double) { unused(); }
std::map<unsigned,FSystemInfo>* GetSystemInfos() { unused(); }
bool ParseSpaceCostume(Costume*,INI_Reader*) { unused(); }
bool FVoiceProperties::SupportsRoles(unsigned) const { unused(); }
FVoiceProperties* FindVoiceProperties(unsigned const*) { unused(); }
namespace pub {
int GetRwTime(double& time) { time=0; return 0; }
bool SinglePlayer() { return true; }
int GetGoodID(unsigned&,char const*) { unused(); }
int GetVoiceID(unsigned&,char const*) { unused(); }
int GetCostumeID(int&,char const*) { unused(); }
int SetTimer(unsigned const&,Controller::TimerExpired const&,float) { unused(); }
namespace GF {
int GetCostumeSkeletonGender(Costume const&,int&) { unused(); }
}
namespace System {
int ScanObjects(unsigned const&,unsigned* const,unsigned,Vector const&,float,unsigned,unsigned&) { unused(); }
}
namespace Controller {
int _SendMessage(unsigned const&, EMessage, void const*) { return 0; }
}
namespace SpaceObj {
int GetSolarParent(unsigned const&, unsigned&) { return -1; }
int GetType(unsigned, unsigned& type) { type=victimType; return 0; }
int GetRep(unsigned id, int& rep) { rep=int(id); return 0; }
int GetSolarRep(unsigned,int&) { unused(); }
int GetLocation(unsigned,Vector&,Matrix&) { unused(); }
int GetArchetypeID(unsigned const&,unsigned&) { unused(); }
}
namespace Reputation {
int GetAffiliation(int const& rep, unsigned& group) { group=rep==100 ? ~0u : victimGroup; return 0; }
int GetAttitude(int const&, int const&, float& attitude) { attitude=-1; return 0; }
int SetAttitude(int const&, int const&, float) { return 0; }
int GetReputation(int const&, unsigned const& group, float& value) { value=reputation[group]; return 0; }
int SetReputation(int const&, unsigned const& group, float value) { reputation[group]=value; return 0; }
int EnumerateGroups(Enumerator&) { return 0; }
int GetShortGroupName(unsigned const&,unsigned&) { unused(); }
int GetReputationGroup(unsigned& group, char const* name)
{
    group=!_stricmp(name,"owner") ? 10 : !_stricmp(name,"ally") ? 11 : 12;
    return 0;
}
}
}

static void configure(Archetype::CargoPod& pod, bool enabled)
{
    std::string ini = std::string("[CargoPod]\nreputation_on_destroy = ") + (enabled ? "true\n" : "false\n");
    INI_Reader reader;
    need(reader.open_memory(ini.data(), unsigned(ini.size())) && reader.find_header("CargoPod"), "native pod INI");
    while (reader.read_value()) need(pod.read(reader), "native CargoPod parameter reader");
}

int main(int argc, char** argv)
{
    need(argc==2,"empathy fixture path");
    Archetype::CargoPod service, cargo;
    need(!service.reputation_on_destroy(),"service CargoPod defaults off");
    configure(cargo,true);
    need(cargo.is_reputation_destruction(5000,0,false),"live opted-in pod destruction");
    need(!service.is_reputation_destruction(5000,0,false),"service destruction has no cargo penalty");
    need(!cargo.is_reputation_destruction(5000,5000,false),"undamaged removal/transfer has no penalty");
    need(!cargo.is_reputation_destruction(5000,1,false),"nonlethal hit has no penalty");
    need(!cargo.is_reputation_destruction(0,0,false),"duplicate zero-health entry has no penalty");
    need(!cargo.is_reputation_destruction(5000,0,true),"whole-owner death has no per-pod penalties");
    Archetype::CargoPod copy(cargo);
    need(copy.reputation_on_destroy(),"copy constructor keeps explicit policy");
    copy=service;
    need(!copy.reputation_on_destroy(),"assignment clears old policy");
    copy.redefine(cargo);
    need(copy.reputation_on_destroy(),"redefinition keeps explicit policy");
    configure(copy,false);
    need(!copy.reputation_on_destroy(),"explicit false overrides inherited policy");
    alignas(Archetype::CargoPod) unsigned char storage[sizeof(Archetype::CargoPod)];
    auto* reused = new(storage) Archetype::CargoPod;
    configure(*reused,true);
    reused->~CargoPod();
    reused = new(storage) Archetype::CargoPod;
    need(!reused->reputation_on_destroy(),"no stale flag after address reuse");
    reused->~CargoPod();

    LoadFactionEmpathy(argv[1]);
    expectFloat(GetFactionEventRate(10,FactionEventCargoPodDestruction),-.1f,"native empathy event reader");
    for (unsigned type : {0u, 0x10u, 0x2000u, 0x100000u})
    {
        victimType=type;
        reputation.clear();
        FSubObjDamageEvent event{};
        event.ObjId=200; event.InflictorId=100; event.EquipType=0x800;
        event.Cause=static_cast<DamageCause>(2); event.RelativeDamage=1;
        HandleDamageReputation(&event);
        need(reputation.empty(),"no default penalty even on old DEPOT type");
        event.bReputationCargoDestroyed=true;
        HandleDamageReputation(&event);
        expectFloat(reputation[10],-.1f,"owner penalty independent of solar/ship type");
        expectFloat(reputation[11],-.05f,"allied empathy penalty");
        expectFloat(reputation[12],.025f,"hostile empathy reaction");
        reputation.clear(); event.InflictorId=300;
        HandleDamageReputation(&event);
        need(reputation.empty(),"NPC kill is not charged to player");
        event.InflictorId=200;
        HandleDamageReputation(&event);
        need(reputation.empty(),"self destruction is ignored");
        event.InflictorId=100; event.Cause=static_cast<DamageCause>(22);
        HandleDamageReputation(&event);
        need(reputation.empty(),"administrative removal is ignored");
    }
    GFactionEmpathy[10].EventRates[FactionEventCargoPodDestruction]=-.23f;
    expectFloat(GetFactionEventRate(10,FactionEventCargoPodDestruction),-.23f,"per-faction configurable rate");
    reputation.clear();
    FSubObjDamageEvent configured{};
    configured.ObjId=200; configured.InflictorId=100;
    configured.Cause=static_cast<DamageCause>(2);
    configured.bReputationCargoDestroyed=true;
    HandleDamageReputation(&configured);
    expectFloat(reputation[10],-.23f,"damage handler uses the configured rate, not retail -0.1");
    expectFloat(reputation[11],-.115f,"configured rate also feeds empathy");
    expectFloat(GetFactionEventRate(99,FactionEventCargoPodDestruction),0,"missing faction event is neutral");
    reputation.clear(); victimGroup=99;
    HandleDamageReputation(&configured);
    need(reputation.empty(),"unconfigured owner does not receive a fallback penalty");
    UnloadFactionEmpathy();
    std::puts("PASS: service opt-in, lifecycle, damage policy, native damage handler and faction empathy");
}
