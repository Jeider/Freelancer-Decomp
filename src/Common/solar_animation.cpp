#include "solar_animation.h"
#include "common_archetype.h"
#include "common_cobject.h"
#include "common_goods.h"
#include "common_ini.h"
#include "common_id.h"
#include "common_animdb.h"
#include "DALib.h"
#include "dacom.h"
#include "engine/engbase.h"
#include <map>
#include <cmath>
#include <cstring>
#include <algorithm>

namespace {
std::map<Archetype::Root const*, SolarAnimation::StarterConfig>& StarterDefinitions()
{ static std::map<Archetype::Root const*, SolarAnimation::StarterConfig> data; return data; }

// Keep the joint in AnimDB while the magnet drives it. The same channel moves
// the visible Key and its independent IVP body, including the return stroke.
struct StarterChannel final : AnimDB::VChannel
{
    int Instance = -1;
    float Angle = 0;
    int GetId() const override { return Instance; }
    void Tick(float) override
    {
        DALib::Engine->SetJointParams((void*)Instance, 0, &Angle);
    }
};
std::map<CSolar*, StarterChannel>& Starters()
{ static std::map<CSolar*, StarterChannel> data; return data; }

std::map<Archetype::Root const*, SolarAnimation::RingConfig>& RingDefinitions()
{ static std::map<Archetype::Root const*, SolarAnimation::RingConfig> data; return data; }
std::map<Archetype::Root const*, SolarAnimation::Config>& Definitions()
{ static std::map<Archetype::Root const*, SolarAnimation::Config> data; return data; }
struct Playback { int Handle = -1; unsigned Serial = 0; };
unsigned char __cdecl CountChannel(void*, void* count) { ++*static_cast<unsigned*>(count); return 1; }
std::map<CSolar*, Playback>& Playing()
{ static std::map<CSolar*, Playback> data; return data; }
void Release(Playback& p)
{
    if (p.Handle == -1) return;
    AnimDB::Rem(p.Handle);
    DALib::Anim->StopPlayback(p.Handle);
    DALib::Anim->DestroyScript(AsOpaqueDword(p.Handle));
    p.Handle = -1;
}
}
bool SolarAnimation::Read(Archetype::Root const* arch, INI_Reader& r)
{
    if (r.is_value("satellite_starter")) {
        StarterDefinitions()[arch].Enabled = r.get_value_bool(0);
        return true;
    }
    if (r.is_value("satellite_scale")) {
        float scale = r.get_value_float(0);
        if (std::isfinite(scale) && scale > 0) StarterDefinitions()[arch].Scale = scale;
        return true;
    }
    if (r.is_value("starter_capture_radius") || r.is_value("generator_capture_radius") ||
        r.is_value("generator_receive_radius")) {
        auto& c = StarterDefinitions()[arch];
        float radius = r.get_value_float(0);
        if (std::isfinite(radius) && radius > 0 && radius <= 100) {
            if (r.is_value("starter_capture_radius")) c.ArrowRadius = radius;
            else if (r.is_value("generator_capture_radius")) c.CaptureRadius = radius;
            else c.ReceiveRadius = radius;
        }
        return true;
    }
    if (r.is_value("starter_effect") || r.is_value("starter_sound") || r.is_value("starter_fuse") ||
        r.is_value("starter_grab_sound") || r.is_value("generator_mount_sound") ||
        r.is_value("generator_remove_sound")) {
        auto& c = StarterDefinitions()[arch];
        auto* name = r.get_value_string();
        if (r.is_value("starter_fuse")) {
            if (name && strlen(name) < sizeof(c.Fuse)) strcpy_s(c.Fuse, name);
            else c.Fuse[0] = 0;
        } else {
            unsigned id = name && *name && _stricmp(name,"none") ? CreateID(name) : 0;
            if (r.is_value("starter_effect")) c.Effect = id;
            else if (r.is_value("starter_grab_sound")) c.GrabSound = id;
            else if (r.is_value("generator_mount_sound")) c.MountSound = id;
            else if (r.is_value("generator_remove_sound")) c.RemoveSound = id;
            else c.Sound = id;
        }
        return true;
    }
    bool left = r.is_value("left_ring_anim"), right = r.is_value("right_ring_anim");
    if (left || right || r.is_value("physical_ring_anim")) {
        auto& c = RingDefinitions()[arch];
        if (left || right) {
            char const* name = r.get_value_string();
            char* dest = left ? c.Left : c.Right;
            if (name && strlen(name) < sizeof(c.Left)) strcpy_s(dest, sizeof(c.Left), name);
            else dest[0] = 0;
            // Let the existing client-companion settings follow their old route.
            return false;
        }
        c.Physical = r.get_value_bool(0);
        return true;
    }
    bool enabled = r.is_value("proximity_door");
    bool radius = r.is_value("door_scan_radius"), release = r.is_value("door_release_radius");
    bool delay = r.is_value("door_close_delay");
    bool open = r.is_value("anim_open"), close = r.is_value("anim_close");
    bool os = r.is_value("door_open_sound"), cs = r.is_value("door_close_sound");
    if (!(enabled || radius || release || delay || open || close || os || cs)) return false;
    auto& c = Definitions()[arch];
    if (enabled) c.Enabled = r.get_value_bool(0);
    if (radius || release || delay) {
        float v = r.get_value_float(0);
        if (std::isfinite(v) && v >= (delay ? 0.0f : 1.0f) && v <= (delay ? 3600.0f : 100000.0f))
            (radius ? c.Radius : release ? c.ReleaseRadius : c.CloseDelay) = v;
    }
    if (open || close) {
        char const* name = r.get_value_string();
        char* dest = open ? c.Open : c.Close;
        if (name && strlen(name) < sizeof(c.Open)) strcpy_s(dest, sizeof(c.Open), name);
        else { dest[0] = 0; FDUMP(0x100001, "solar animation name too long"); }
    }
    if (os || cs) (os ? c.OpenSound : c.CloseSound) = CreateID(r.get_value_string());
    return true;
}
void SolarAnimation::Copy(Archetype::Root const* to, Archetype::Root const* from)
{
    if (to == from) return;
    auto starter = StarterDefinitions().find(from);
    if (starter == StarterDefinitions().end()) StarterDefinitions().erase(to);
    else StarterDefinitions()[to] = starter->second;
    auto ring = RingDefinitions().find(from);
    if (ring == RingDefinitions().end()) RingDefinitions().erase(to); else RingDefinitions()[to] = ring->second;
    auto it = Definitions().find(from);
    if (it == Definitions().end()) Definitions().erase(to); else Definitions()[to] = it->second;
}
void SolarAnimation::ForgetDefinition(Archetype::Root const* arch)
{
    Definitions().erase(arch);
    RingDefinitions().erase(arch);
    StarterDefinitions().erase(arch);
}
bool SolarAnimation::GetStarterConfig(Archetype::Root const* arch, StarterConfig& c)
{
    auto it = StarterDefinitions().find(arch);
    if (it == StarterDefinitions().end() || !it->second.Enabled) return false;
    c = it->second;
    return true;
}
bool SolarAnimation::SetStarterAngle(CSolar* solar, float radians)
{
    if (!solar || !std::isfinite(radians)) return false;
    auto it = Starters().find(solar);
    if (it == Starters().end()) {
        long instance = -1;
        if (!FindHardpoint(solar->EngineInstanceId, "HpKeyA", instance) || instance == -1 ||
            !DALib::Engine->GetInstanceUserData((void*)instance)) return false;
        it = Starters().try_emplace(solar).first;
        it->second.Instance = instance;
    }
    it->second.Angle = std::clamp(radians, -1.57079633f, 1.57079633f);
    // AnimDB drains its VChannel list at the end of each update.
    AnimDB::Add(&it->second);
    return true;
}
void SolarAnimation::ReleaseStarter(CSolar* solar)
{
    auto it = Starters().find(solar);
    if (it == Starters().end()) return;
    AnimDB::Rem(&it->second);
    Starters().erase(it);
}
bool SolarAnimation::GetRingConfig(Archetype::Root const* arch, RingConfig& c)
{
    auto it = RingDefinitions().find(arch);
    if (it == RingDefinitions().end()) return false;
    // The classic ring is a static 3DB on the same solar archetype.
    if (arch->is_loaded() && arch->get_script_index() == -1) return false;
    c = it->second;
    return c.Physical && c.Left[0] && c.Right[0];
}
bool SolarAnimation::GetConfig(Archetype::Root const* arch, Config& c)
{
    auto it = Definitions().find(arch);
    if (it == Definitions().end()) return false;
    c = it->second;
    c.ReleaseRadius = (std::max)(c.ReleaseRadius, c.Radius + 1.0f);
    return c.Enabled && c.Open[0] && c.Close[0];
}
float SolarAnimation::Duration(CSolar const* obj, char const* name)
{
    if (!obj || !obj->Archetype || !name || !name[0]) return -1;
    float d = DALib::Anim->GetNamedDuration(AsOpaqueDword(obj->Archetype->get_script_index()), name);
    return std::isfinite(d) && d > 0 && d <= 3600 ? d : -1;
}
bool SolarAnimation::Play(CSolar* obj, SolarAnimationCommand const& cmd)
{
    if (!memchr(cmd.Name, 0, sizeof(cmd.Name)) || !std::isfinite(cmd.Time) || cmd.Time < 0 || cmd.Reverse > 1) return false;
    float d = Duration(obj, cmd.Name);
    if (d < 0) { FDUMP(0x100001, "invalid/missing finite solar animation: %s", cmd.Name); return false; }
    auto& p = Playing()[obj];
    if (cmd.Serial && p.Serial && static_cast<int>(cmd.Serial - p.Serial) <= 0) return false;
    int handle = static_cast<int>(DALib::Anim->PlayScript(AsOpaqueDword(obj->Archetype->get_script_index()),
        AsOpaqueDword(obj->EngineInstanceId), cmd.Name, nullptr, nullptr));
    if (handle == -1) return false;
    unsigned channels = 0;
    DALib::Anim->EnumObjects(reinterpret_cast<void*>(&CountChannel), handle, &channels);
    if (!channels) {
        DALib::Anim->DestroyScript(AsOpaqueDword(handle));
        FDUMP(0x100001, "solar animation has no bound channels: %s", cmd.Name);
        return false;
    }
    Release(p);
    p.Handle = handle; p.Serial = cmd.Serial;
    DALib::Anim->EvalPlayback(handle, cmd.Reverse, (std::min)(d, cmd.Time), 1.0f, nullptr,
        AsOpaqueDword(1.0f), AsOpaqueDword(1.0f), nullptr);
    // Keep the playback alive at its terminal pose. AnimDB updates model AND physics,
    // then unregisters finished channels itself. No forever frame or polling is needed.
    AnimDB::Add(handle);
    return true;
}
void SolarAnimation::Initialize(CSolar* obj)
{
    Config c;
    if (!GetConfig(obj->Archetype, c)) return;
    SolarAnimationCommand cmd;
    strcpy_s(cmd.Name, c.Close);
    cmd.Time = Duration(obj, c.Close);
    if (cmd.Time > 0) Play(obj, cmd);
}
void SolarAnimation::Forget(CSolar* obj)
{
    ReleaseStarter(obj);
    auto it = Playing().find(obj);
    if (it != Playing().end()) { Release(it->second); Playing().erase(it); }
}
