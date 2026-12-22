// Read the actual RU scene through Thorn.dll, without starting the game.
#include "thorn_iface.h"
#include "common_exports.h"
#include "nomad_config.h"

COMMON_API IScriptEngine* __cdecl ThornScriptLoad(char const* path);
COMMON_API void __cdecl ThornScriptDestroy(IScriptEngine** engine);
COMMON_API char const* __cdecl ThornGetUserString(IScriptEngine* engine, int index, char const* key);

IScriptEngine* omega = nullptr;
int playerIndex = -1;
int cockpitIndex = -1;
int frontIndex = -1;

void loadOmega(char const* path)
{
    omega = ThornScriptLoad(path);
    assert(omega);
    for (int i = 0; i < int(omega->Slot6EntityCount()); ++i)
    {
        auto* entity = static_cast<FThornEntitySnap const*>(omega->Slot9Entity(i));
        if (entity->Type != kThornEntityCompound)
            continue;
        if (!_stricmp(entity->TemplateName, "PlayerShip")) playerIndex = i;
        if (!_stricmp(entity->Name, "rockford_cockpit")) cockpitIndex = i;
        if (!_stricmp(entity->Name, "rockford_front")) frontIndex = i;
    }
    printf("Omega-13: %lu entities, %lu events, indices %d %d %d\n",
           omega->Slot6EntityCount(), omega->Slot14EventCount(), playerIndex, cockpitIndex, frontIndex);
    assert(playerIndex >= 0 && cockpitIndex >= 0 && frontIndex >= 0);
}

// Keep the gameflow container small. Script descriptors, playback, transforms
// and the client methods in scene_motion.inc are the real ones.
struct FObjectProp : RoomObject
{
    int Type = 1;
    unsigned ShipId = 0;
    FAnimScriptSet Scripts;
};

struct FGfScriptSequence
{
    bool bShipDocking = false, bPropsToRoom = false, bLetterbox = true;
    bool bTraffic = false;
};
struct FThornComponent { virtual ~FThornComponent() = default; };
struct FGfScript
{
    IScriptEngine* Engine;
    FGfScriptSequence* Sequence;
    FThornComponent** Spawned;
    int SpawnedCount;
    char const* ScriptFile = "SCRIPTS\\MOD\\m07_omega13.thn";
};
FObjectShip* activeShip;
FObjectShip* GfObjectShip() { return activeShip; }
void* InstancePointer(long instance) { return reinterpret_cast<void*>(instance); }
void* const kCompoundNoAnimScript = G_InvalidEngineHandle;
unsigned long const kCompoundNoPlayback = ~0ul;

struct FThornCompound : FThornComponent
{
    RoomObject* Object = nullptr;
    long Instance = -1;
    void* AnimScript = kCompoundNoAnimScript;
    int Category = 6;
    bool bUseScene = true;
    bool bRestoreRoomWings = false;
    static constexpr int kMotionSlots = 16;
    unsigned long Playback[kMotionSlots];
    int EventId[kMotionSlots];
    unsigned char bPlaying[kMotionSlots];
    struct { void destroy() {} } Hardpoints;
    void* GetEngineInstance() { return InstancePointer(Instance); }
    GENRESULT DACOM_API StartMotion(void* desc);
    GENRESULT DACOM_API StopMotion(void* desc);
    void Stop();
    void ResetMotionSlots();
    FThornCompound() { ResetMotionSlots(); }
};

#include "scene_motion.inc"

FThornMotionEventDesc* launchEvent(int index, int time)
{
    for (int i = 0; i < int(omega->Slot14EventCount()); ++i)
    {
        auto* event = static_cast<FThornEventDesc*>(omega->Slot15EventByIndex(i));
        if (event->Type != kThornTypeStartMotion || event->PrimaryIndex != index)
            continue;
        auto* motion = reinterpret_cast<FThornMotionEventDesc*>(event);
        assert(!strcmp(motion->Animation, "Sc_launch extend") && event->StartMs == time);
        return motion;
    }
    assert(false);
    return nullptr;
}

void checkScene(FObjectShip& player, IFileSystem* fs, void* arch, Pose const& folded, Pose const& opened)
{
    activeShip = &player;
    void* other = DALib::Engine->CreateInstance(arch, nullptr);
    FObjectProp ship;
    ship.ShipId = player.Ship->Id;
    ship.Scripts.Init();
    fs->OpenNode("\\");
    ship.Scripts.Load(reinterpret_cast<unsigned long>(DALib::Anim->OpenScript(fs)));
    FThornCompound npc, pilot;
    npc.Object = &ship;
    npc.Instance = reinterpret_cast<long>(other);
    npc.AnimScript = reinterpret_cast<void*>(ship.Scripts.Script);
    pilot.Object = &player;
    pilot.Instance = reinterpret_cast<long>(player.Instance);
    pilot.Category = 1;
    pilot.bUseScene = false;
    std::vector<FThornComponent*> objects(omega->Slot6EntityCount());
    FGfScriptSequence sequence;
    FGfScript script{omega, &sequence, objects.data(), int(objects.size())};
    auto tick = [](void* instance, float seconds) {
        DALib::Anim->MixerWalk(reinterpret_cast<unsigned long>(instance), seconds);
        return pose(instance);
    };

    objects[playerIndex] = &pilot;
    objects[frontIndex] = &npc;
    BindSceneWings(script, nullptr);
    if (ship.ShipId == CreateID("rh_elite"))
    {
        assert(pilot.AnimScript == kCompoundNoAnimScript && tick(player.Instance, 1) == folded);
        assert(tick(other, 1) == folded);
    }
    else
    {
        assert(pilot.AnimScript != kCompoundNoAnimScript && !player.CanToggleWings());
        same(tick(player.Instance, 0), opened);
        same(tick(other, 9.9f), folded);
        auto* front = launchEvent(frontIndex, 10000);
        auto* cockpit = launchEvent(cockpitIndex, 0);
        assert(!InitialWingsExtended(omega, cockpitIndex, ship.Scripts, true));
        npc.StartMotion(front);
        assert(npc.bPlaying[0]);
        assert(tick(other, 10) != folded);
        npc.StopMotion(front);
        npc.StopMotion(front);
        assert(!npc.bPlaying[0]);
        same(tick(player.Instance, 1), opened);
        pilot.Stop();
        same(tick(player.Instance, 0), folded);
        assert(player.CanToggleWings());
        // A THN event can now animate PlayerShip. Exiting early must still
        // restore the pose the equipment room owned before the cutscene.
        defaultExtended = true;
        player.ApplyBaseWings(false);
        BindSceneWings(script, "folded");
        same(tick(player.Instance, 0), folded);
        pilot.StartMotion(cockpit);
        assert(pilot.bPlaying[0] && tick(player.Instance, 1) != folded);
        pilot.Stop();
        same(tick(player.Instance, 0), opened);
        assert(!player.WingsMoving());
        player.ToggleWings();
        same(tick(player.Instance, 10), folded);
        defaultExtended = false;
        puts("SCENE Omega-13 PlayerShip, two authored Rockford motions and restore");
    }
    npc.Stop();
    objects[frontIndex] = nullptr;
    // Reuse an entity without a wing event for traffic. The room setting is off.
    objects[playerIndex] = &npc;
    sequence.bLetterbox = false;
    ship.Scripts.SetWingPose(other, false);
    BindSceneWings(script, nullptr);
    same(tick(other, 0), folded);
    sequence.bTraffic = true;
    npc.bUseScene = false;
    BindSceneWings(script, nullptr);
    same(tick(other, 1), opened);
    npc.Stop();
    same(tick(other, 1), folded);
    npc.bUseScene = true;
    unsigned const original = ship.ShipId;
    ship.ShipId = CreateID("rtcprop_r_elite");
    BindSceneWings(script, nullptr);
    same(tick(other, 0), folded);
    ship.ShipId = original;
    BindSceneWings(script, "folded");
    same(tick(other, 0), folded);
    sequence.bLetterbox = true;
    sequence.bTraffic = false;
    sequence.bShipDocking = true;
    BindSceneWings(script, nullptr);
    same(tick(other, 0), folded);
    sequence.bShipDocking = false;
    script.ScriptFile = "scripts/mod/m06_lab_land.thn";
    BindSceneWings(script, nullptr);
    same(tick(other, 0), folded);
    assert(!SceneWingsExtended("scripts\\mod\\M01_sig13_land.thn", nullptr, false));
    assert(!SceneWingsExtended("m06_lab_launch.thn", nullptr, false));
    BindSceneWings(script, "extended");
    same(tick(other, 0), opened);
    assert(omega->Slot34SetUserProp(playerIndex, "wings", "folded") == 0);
    BindSceneWings(script, "extended");
    same(tick(other, 0), folded);
    assert(omega->Slot34SetUserProp(playerIndex, "wings", "extended") == 0);
    BindSceneWings(script, nullptr);
    same(tick(other, 0), opened);
    assert(omega->Slot34SetUserProp(playerIndex, "wings", "") == 0);
    npc.Stop();
    ship.Scripts.Destroy();
    DALib::Engine->DestroyInstance(other);
    activeShip = nullptr;
}
