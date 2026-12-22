// Exercise the client's room controller on EngBase instances without a game session.
#include "anim_script_set.h"
#include "room_doors.h"
#include "DALib.h"
#include "common_goods.h"
#include "common_id.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "menu_sound_arch.h"
#include <cassert>
#include <cmath>
#include <cstring>
#include "pilot_pass.h"

void capture(void* part, int frame);

// The pilot follows the cockpit, but must not be redrawn by hull recursion.
void TestPilot(void* root, void* pilot)
{
    auto* engine = DALib::Engine;
    assert(engine->QueryInterface(Iids::Hardpoint, (void**)&DALib::Hardpoint) >= 0);
    HardpointSummary summary;
    summary.analyze_instance(reinterpret_cast<long>(root));
    long const parent = summary.find_name_instance("HpPilot");
    assert(parent != -1);
    FHardpointKey seat = {"HpPilot", DACOM_CRC::GetCRC32("HpPilot")};
    FHardpointKey mount = {"HpConnect", DACOM_CRC::GetCRC32("HpConnect")};
    PilotPass pass;
    pass.Model = pilot;
    DALib::Renderer = &pass;
    DALib::MaterialBatcher = &pass;
    auto* camera = reinterpret_cast<ICamera*>(&pass);
    FRoomPilot mounted;
    mounted.Draw(camera);
    assert(pass.Draws == 0 && mounted.Bind(summary, pilot));
    assert(!mounted.Bind(summary, pilot));
    float poses[][12] = {
        {1,0,0, 0,1,0, 0,0,1, 0,0,0},
        {0,0,1, 0,1,0, -1,0,0, 70,12,-30},
        {1,0,0, 0,0,-1, 0,1,0, -10,22,150},
    };
    for (auto& pose : poses)
    {
        engine->SetInstanceMatrix(root, pose);
        engine->UpdateInstance(root, 0, nullptr);
        mounted.Draw(camera);
        for (int i = 0; i < 12; ++i)
            assert(std::abs(engine->GetInstanceTransform(root)[i] - pose[i]) < 0.0001f);
        HardpointInfo a = *summary.get_info_by_name(seat.Name);
        HardpointInfo b;
        long child;
        assert(!FindHardpoint(reinterpret_cast<long>(root), mount.Name, child));
        assert(FindHardpoint_OS(reinterpret_cast<long>(pilot), mount.Name, child, b));
        assert(child == reinterpret_cast<long>(pilot));
        HardpointToWorld(parent, a);
        HardpointToWorld(child, b);
        assert(std::abs(a.Position.x - b.Position.x) < 0.0001f);
        assert(std::abs(a.Position.y - b.Position.y) < 0.0001f);
        assert(std::abs(a.Position.z - b.Position.z) < 0.0001f);
        for (int i = 0; i < 3; ++i)
            for (int j = 0; j < 3; ++j)
                assert(std::abs(a.Orient.E[i][j] - b.Orient.E[i][j]) < 0.0001f);
    }
    mounted.Release();
    mounted.Draw(camera);
    assert(!mounted.IsBound() && pass.Draws == 3 && pass.Flushes == 3);
    DALib::MaterialBatcher = nullptr;
    DALib::Renderer = nullptr;
    engine->UpdateInstance(root, 0, nullptr);
    long found;
    assert(!FindHardpoint(reinterpret_cast<long>(root), mount.Name, found));
    assert(FindHardpoint(reinterpret_cast<long>(root), seat.Name, found) && found == parent);
    engine->DestroyInstance(root);
    puts("pilot OK");
}

// Record the actual requests made by the client without opening a device.
static ID_String Requested;
static unsigned StartOffset;
static int Sounds;

void* LookupClientSoundArch(ID_String const* id)
{
    Requested = *id;
    return &Requested;
}

unsigned char PlayClientSoundArch(void* arch, unsigned* key, void** handle, unsigned char alternate)
{
    assert(arch == &Requested && !alternate && key[1] == 0);
    StartOffset = key[0];
    ++Sounds;
    *handle = nullptr;
    return 0;
}

static void Tick(void* root, float seconds)
{
    while (seconds > 0.0f)
    {
        float const dt = seconds > 0.05f ? 0.05f : seconds;
        DALib::Anim->MixerWalk(reinterpret_cast<unsigned long>(root), dt);
        DALib::Engine->UpdateInstance(root, 2, AsOpaqueDword(dt));
        seconds -= dt;
    }
}

void TestRoomDoors(void* root, void* script, char const* kind, float land, float launch)
{
    FAnimScriptSet set;
    set.Init();
    assert(set.Load(reinterpret_cast<unsigned long>(script)) > 0);
    FRoomDoors doors;
    if (!strcmp(kind, "legacy"))
    {
        assert(!doors.Bind(set, root));
        doors.StartLanding();
        doors.FinishLanding();
        doors.StartLaunch();
        Tick(root, 0.5f);
        capture(root, 0);
        doors.Release();
        assert(Sounds == 0);
        set.Destroy();
        return;
    }

    int const loop = set.Find("Sc_loop");
    unsigned long ambient = ~0ul;
    if (loop >= 0)
    {
        ambient = set.Play(root, loop);
        assert(ambient != ~0ul);
        DALib::Anim->EvalPlayback(ambient, 2, -2.0f, 1.0f, nullptr,
                                  AsOpaqueDword(1.0f), AsOpaqueDword(1.0f), nullptr);
    }
    assert(doors.Bind(set, root));
    bool const shared = !strcmp(kind, "shared");
    float const opening = set.Durations[set.Find(shared ? "Sc_gate_open" : "Sc_entry_open")];
    float const closing = set.Durations[set.Find(shared ? "Sc_gate_close" : "Sc_entry_close")];
    float const landing = shared ? opening : set.Durations[set.Find("Sc_entry_land")];
    capture(root, 0);
    Tick(root, 0.77f);
    capture(root, 1);
    assert(Sounds == 0);

    // Normal arrival, parking and departure.
    doors.StartLanding();
    assert(Sounds == 1 && StartOffset == 0);
    assert(Requested.Id == CreateID(opening < 4.5f ? "cargo_doors_open" : "hanger_doors_opening"));
    Tick(root, opening * 0.5f);
    capture(root, 2);
    Tick(root, opening * 0.5f + 0.1f);
    capture(root, 3);
    Tick(root, (land > 0 ? land : landing + 0.1f) - opening - 0.1f);
    capture(root, 4);
    doors.FinishLanding();
    capture(root, 5);
    Tick(root, closing + 0.5f);
    capture(root, 6);
    assert(Sounds == 1);
    doors.StartLaunch();
    int const departure = !strcmp(kind, "entry") ? 0 : 1;
    assert(Sounds == 1 + departure && StartOffset == 0);
    doors.StartLaunch();
    assert(Sounds == 1 + departure);
    capture(root, 7);
    Tick(root, opening * 0.5f);
    capture(root, 8);
    Tick(root, (launch > 0 ? launch : opening * 1.5f) - opening * 0.5f);
    capture(root, 9);
    Tick(root, 2.0f);
    capture(root, 10);

    // Return to the deck, skip the landing midway, launch while closing.
    doors.Release();
    assert(doors.Bind(set, root));
    assert(Sounds == 1 + departure);
    capture(root, 11);
    doors.StartLanding();
    Tick(root, opening * 0.5f);
    capture(root, 12);
    doors.FinishLanding();
    capture(root, 13);
    Tick(root, closing * 0.25f);
    capture(root, 14);
    doors.StartLaunch();
    assert(Sounds == 2 + 2 * departure);
    if (shared)
        assert(StartOffset > 0);
    else
        assert(StartOffset == 0);
    capture(root, 15);
    Tick(root, opening + closing);
    capture(root, 16);

    // Skip during the hold and again during the authored return.
    doors.Release();
    assert(doors.Bind(set, root));
    doors.StartLanding();
    Tick(root, opening + 0.5f);
    capture(root, 17);
    doors.FinishLanding();
    capture(root, 18);
    Tick(root, closing + 0.5f);
    capture(root, 19);
    if (!shared)
    {
        doors.StartLanding();
        Tick(root, landing - closing * 0.5f);
        capture(root, 20);
        doors.FinishLanding();
        capture(root, 21);
        Tick(root, closing * 0.5f + 0.1f);
        capture(root, 22);
    }
    doors.Release();
    assert(Sounds == 3 + 2 * departure + (shared ? 0 : 1));
    AnimScriptSetStopPlayback(&ambient);
    set.Destroy();
}
