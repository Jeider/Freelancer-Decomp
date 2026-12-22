// Stand-in room with the actual FObjectShip wing methods and native model instances.
#include "anim_script_set.h"
#include "common_id.h"
#include "engine_helpers.inc"
#include <vector>

struct Room {};
bool defaultExtended = false;
bool GetBaseShipExtended() { return defaultExtended; }
void RequestGameflowMissionBriefing() { assert(false); }

struct RoomObject
{
    virtual ~RoomObject() = default;
    int LightGroup, Layer, RenderMode, Flag14;
};
struct Arch
{
    unsigned Id;
    unsigned get_id()
    {
        return Id;
    }
};
struct FObjectShip : RoomObject
{
    Room *Owner;
    Arch *Ship;
    void *Instance;
    int ScriptState = 0;
    FAnimScriptSet WingScripts;
    unsigned long WingPlayback = ~0ul;
    bool bWingsExtended = false;
    bool ShouldLoadWingScripts() const;
    bool CanToggleWings() const;
    bool WingsMoving() const;
    void ApplyBaseWings(bool);
    FAnimScriptSet* BeginSceneWings();
    void EndSceneWings();
    static void __cdecl OnScriptStopped(void*, void*, unsigned char);
    bool WingsExtended() const
    {
        return bWingsExtended;
    }
    void ToggleWings();
    bool bFoldForward = false;
    float WingResumeTime = -1.f;
    void PlayWings(bool, float);
    void BindWings(float);
    void ReleaseWings();
    void Launch();
};

#include "wing_motion.inc"

static void same(Pose const &a, Pose const &b)
{
    assert(a.size() == b.size());
    for (auto const &[part, m] : a)
        for (int k = 0; k < 12; k++)
            assert(fabsf(m[k] - b.at(part)[k]) < .0002f);
}
#include "test_scene_wings.h"

void check(char const *name, char const *path, bool allowed)
{
    auto *a = DALib::Anim;
    auto *e = DALib::Engine;
    fprintf(stderr, "TEST %s\n", name);
    IFileSystem *fs = nullptr;
    assert(e->CreateFileSystem(path, reinterpret_cast<void **>(&fs), nullptr) >= 0 && fs);
    FEngineName key = {path, DACOM_CRC::GetCRC32(path)};
    void *arch = e->CreateArchetypeHandle(&key, fs);
    assert(arch && arch != G_InvalidEngineHandle);
    void *other = e->CreateInstance(arch, nullptr);
    auto initial = pose(other);
    Arch ship{CreateID(name)};
    Room room;
    FObjectShip player;
    player.Owner = &room;
    player.Ship = &ship;
    player.Instance = e->CreateInstance(arch, nullptr);
    assert(player.ShouldLoadWingScripts() == (ship.Id != CreateID("rh_elite")));
    player.WingScripts.Init();
    auto bind = [&](float t) {
        if (player.ShouldLoadWingScripts())
        {
            fs->OpenNode("\\");
            player.WingScripts.Load(reinterpret_cast<unsigned long>(a->OpenScript(fs)));
            player.BindWings(t);
        }
    };
    bind(-1);
    defaultExtended = false;
    player.ApplyBaseWings(false);
    assert(pose(player.Instance) == initial);
    assert(player.CanToggleWings() == allowed);
    assert(!player.WingsMoving());
    auto step = [&](float t) {
        a->MixerWalk(reinterpret_cast<unsigned long>(player.Instance), t);
        return pose(player.Instance);
    };
    if (allowed)
    {
        float seconds = a->GetScriptDuration(AsOpaqueDword(player.WingPlayback));
        assert(seconds > 0);
        player.ScriptState = 2;
        player.ToggleWings();
        assert(!player.WingsExtended() && !player.CanToggleWings());
        player.ScriptState = 0;
        player.ToggleWings();
        assert(player.WingsExtended() && player.WingsMoving());
        // Check continuous movement, immediate response and both end stops.
        auto quarter = step(seconds * .25f);
        auto middle = step(seconds * .25f);
        assert(player.WingsMoving());
        auto opened = step(seconds * .6f);
        assert(!player.WingsMoving());
        assert(opened != initial && middle != opened && middle != initial && quarter != middle);
        assert(step(1) == opened);
        player.ToggleWings();
        assert(!player.WingsExtended() && player.WingsMoving());
        auto closing = step(seconds * .5f);
        assert(closing != opened && closing != initial);
        player.ToggleWings();
        auto reversed = step(0);
        same(reversed, closing);
        auto* scripts = player.BeginSceneWings();
        assert(scripts && !player.CanToggleWings() && !player.BeginSceneWings());
        scripts->SetWingPose(player.Instance, true);
        same(step(seconds), opened);
        scripts->SetWingPose(player.Instance, false);
        same(step(seconds), initial);
        player.EndSceneWings();
        assert(player.CanToggleWings() && player.WingsMoving());
        same(step(0), reversed);
        // Rebuild the model as the inventory does after changing equipment.
        float time = a->GetStoredDuration(player.WingPlayback);
        bool target = player.WingsExtended();
        player.ReleaseWings();
        e->DestroyInstance(player.Instance);
        player.Instance = e->CreateInstance(arch, nullptr);
        player.bWingsExtended = target;
        bind(time);
        same(step(0), reversed);
        same(step(seconds), opened);
        player.ToggleWings();
        same(step(seconds * 1.1f), initial);
        assert(!player.WingsMoving());
        if (!strcmp(name, "ge_fighter6"))
            checkScene(player, fs, arch, initial, opened);
        defaultExtended = true;
        // The pad waits for the same stop callback on completion or skip.
        for (int skipped = 0; skipped < 2; ++skipped)
        {
            player.ScriptState = 2;
            player.ApplyBaseWings(false);
            assert(!player.BeginSceneWings());
            same(step(seconds * 2), initial);
            player.OnScriptStopped(&player, nullptr, static_cast<unsigned char>(skipped));
            assert(player.WingsMoving() && player.WingsExtended());
            same(step(seconds * 1.1f), opened);
            assert(!player.WingsMoving());
            player.ToggleWings();
            same(step(seconds * 1.1f), initial);
        }
        player.ApplyBaseWings(false);
        assert(player.WingsExtended() && !player.WingsMoving());
        same(step(0), opened);
        player.Launch();
        same(step(0), initial);
        assert(!player.CanToggleWings());
        printf("PASS %s %.3fs\n", name, seconds);
    }
    else
    {
        defaultExtended = true;
        player.ApplyBaseWings(false);
        assert(!player.BeginSceneWings() && !player.WingsMoving());
        player.ToggleWings();
        assert(!player.WingsExtended() && step(2) == initial);
        if (!strcmp(name, "rh_elite"))
            checkScene(player, fs, arch, initial, initial);
        printf("PASS %s hidden\n", name);
    }
    assert(pose(other) == initial);
    player.ReleaseWings();
    fs->Release();
    e->DestroyInstance(player.Instance);
    e->DestroyInstance(other);
    e->ReleaseHandle(arch);
}

int main(int argc, char **argv)
{
    assert(argc >= 6 && argc % 3 == 0);
#include "engine_setup.inc"
    loadOmega(argv[2]);
    for (int i = 3; i < argc; i += 3)
        check(argv[i], argv[i + 1], std::strcmp(argv[i + 2], "yes") == 0);
    ThornScriptDestroy(&omega);
}
