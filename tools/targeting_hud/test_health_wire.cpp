// Standalone HUD_Health hierarchy, animation and weapon-joint regression test.
// check_health_wire.py supplies the production functions in production.inl.
#include "DALib.h"
#include "common_cequip_internal.h"
#include "common_archetype.h"
#include "common_csys.h"
#include "common_id.h"
#include "dacom_iids.h"
#include "readfile.h"
#include "render/rendcomp.h"
#include "hud_target.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdarg>
#include <fstream>
#include <string>
#include <vector>
#include <set>
#include <algorithm>

using namespace CmnCequip;
static constexpr unsigned kJointTypeRev = 2;
static I3DMathEngine* G_HudPickMath = nullptr;
static IVMeshLibrary* library = nullptr;

static void* NoInstance() { return G_InvalidEngineHandle; }
static FTransform const* InstanceTransform(void* id)
{
    return reinterpret_cast<FTransform const*>(DALib::Engine->GetInstanceTransform(id));
}

struct TestArch
{
    struct Name { const char* Value; };
    struct Group { HpAttachmentType Type; std::vector<Name> Hardpoints; };
    std::vector<Group> LegalHps;
    void* handle = nullptr;
    void* script = NoInstance();
    unsigned id = 0;
    bool bAutoTurret = false;
    unsigned *HpGunTypesBegin = nullptr, *HpGunTypesEnd = nullptr;
    long get_engine_index() const { return (long)handle; }
    int get_script_index() const { return (int)script; }
    unsigned get_id() const { return id; }
};

struct TestGun
{
    TestArch* arch;
    long root, mount;
    std::string hp;
    struct Channel
    {
        int EngineIndex = -1;
        void Bind(TestGun*, long child) { EngineIndex = child; }
    } Yaw, Pitch;
    Matrix TurretFrame;
    TestArch* GunArch() const { return arch; }
    TestArch::Name GetParentHPName() const { return {hp.c_str()}; }
    long GetRootIndex() const { return root; }
    long GetParentConnector(bool) const { return mount; }
    bool IsConnected() const { return true; }
    void ComputeTurretFrame();
};

struct TestWalk { size_t index = 0; };
struct TestShip
{
    int EngineInstanceId;
    struct Inventory
    {
        std::vector<TestGun> guns;
        TestGun* Traverse(TestWalk& cursor)
        {
            return cursor.index < guns.size() ? &guns[cursor.index++] : nullptr;
        }
    } EquipManager;
};

static int queryPart(void* part, char const* type, void** out)
{
    if (std::strcmp(type, Iids::VMeshWire) != 0) return -1;
    auto* e = DALib::Engine;
    void* arch = e->GetInstanceArchetype(part);
    int status = e->QueryEngineComponent((int)arch, (void*)type, out);
    e->ReleaseHandle(arch);
    return status;
}

void PartCacheBuildFromMeshTwice(FPartCacheEntry*, IMesh*, FTransform const*) { assert(false); }
#include "production.inl"

static void __cdecl logDump(int, char const* text, ...)
{
    va_list args;
    va_start(args, text);
    std::vfprintf(stderr, text, args);
    va_end(args);
}

static TestArch load(std::string const& file, std::string const& name)
{
    auto* e = DALib::Engine;
    IFileSystem* fs = nullptr;
    assert(e->CreateFileSystem(file.c_str(), (void**)&fs, nullptr) >= 0 && fs);
    FEngineName key = {file.c_str(), DACOM_CRC::GetCRC32(file.c_str())};
    TestArch arch;
    arch.id = CreateID(name.c_str());
    assert(library->Load(fs, -1));
    fs->OpenNode("\\");
    arch.handle = e->CreateArchetypeHandle(&key, fs);
    assert(arch.handle && arch.handle != NoInstance());
    fs->OpenNode("\\");
    arch.script = DALib::Anim->OpenScript(fs);
    fs->Release();
    return arch;
}

static void destroy(TestArch& arch)
{
    if (arch.script && arch.script != NoInstance()) DALib::Anim->CloseScript(arch.script);
    DALib::Engine->ReleaseHandle(arch.handle);
}

static void* makeInstance(TestArch const& arch)
{
    void* root = DALib::Engine->CreateInstance(arch.handle, nullptr);
    assert(root && root != NoInstance());
    return root;
}

static FPartPose snapshot(void* root)
{
    auto* e = DALib::Engine;
    FPartPose parts;
    parts[root] = *InstanceTransform(root);
    for (void* id = e->GetRelatedInstance(root, 0, NoInstance()); id != NoInstance();
         id = e->GetRelatedInstance(root, 0, id))
        parts[id] = *InstanceTransform(id);
    return parts;
}

static float delta(FTransform const& a, FTransform const& b)
{
    float err = 0;
    for (int i = 0; i < 12; ++i)
    {
        float const d = std::fabs(((float const*)&a)[i] - ((float const*)&b)[i]);
        assert(std::isfinite(d));
        err = (std::max)(err, d);
    }
    return err;
}

static void same(FPartPose const& expected, FPartPose const& actual, float eps = 0)
{
    assert(expected.size() == actual.size());
    for (auto const& [part, xf] : expected) assert(delta(xf, actual.at(part)) <= eps);
}

static std::set<void*> roots()
{
    auto* e = DALib::Engine;
    std::set<void*> found;
    for (void* id = e->FindMappedInstance(NoInstance()); id != NoInstance(); id = e->FindMappedInstance(id))
        assert(found.insert(id).second);
    return found;
}

static void setAngle(long id, float angle)
{
    if (id != -1) assert(DALib::Engine->SetJointParams((void*)id, 0, &angle));
}

static void checkTypes()
{
    TestArch arch;
    TestGun gun = {&arch, -1, -1, "HpWeapon01"};
    TestArch ship;
    ship.LegalHps = {{HpTypeGunSpecial1, {{"hpweapon01"}}}, {HpTypeTurret, {{"HpTurret01"}}}};
    assert(IsForwardGun(gun, ship));
    gun.hp = "HpTurret01";
    assert(!IsForwardGun(gun, ship));
    gun.hp = "HpWeapon01";
    unsigned types[] = {HpTypeGunSpecial1, HpTypeGunSpecial10, HpTypeTurret, HpTypeTurretSpecial1,
                        HpTypeTurretSpecial10, HpTypeTorpedoSpecial1};
    arch.HpGunTypesBegin = types;
    arch.HpGunTypesEnd = types + 2;
    assert(IsForwardGun(gun, ship));
    arch.bAutoTurret = true;
    assert(!IsForwardGun(gun, ship));
    arch.bAutoTurret = false;
    ++arch.HpGunTypesEnd;
    assert(!IsForwardGun(gun, ship));
    for (int i = 2; i < 6; ++i)
    {
        arch.HpGunTypesBegin = types + i;
        arch.HpGunTypesEnd = types + i + 1;
        assert(!IsForwardGun(gun, ship));
    }
}

static void dumpWire(FPartCache& cache, TestShip& ship, char const* label)
{
    auto* e = DALib::Engine;
    std::map<void*, std::string> mounted;
    for (auto const& gun : ship.EquipManager.guns)
        for (auto const& [id, xf] : snapshot((void*)gun.root)) mounted[id] = gun.hp;
    for (unsigned i = 0; i < cache.PartCount; ++i)
    {
        auto& entry = cache.Entries[i];
        if (!entry.IndexCount) continue;
        FEngineName name;
        e->GetInstanceName(&name, entry.InstanceId);
        auto part = mounted.count(entry.InstanceId) ? mounted.at(entry.InstanceId) : "hull";
        std::printf("WIRE %s %s %s", label, part.c_str(), name.Text ? name.Text : "unnamed");
        for (unsigned j = 0; j < entry.IndexCount; ++j)
        {
            assert(entry.Indices[j] < entry.VertexCount);
            auto const& v = entry.Vertices[entry.Indices[j]];
            assert(std::isfinite(v.X) && std::isfinite(v.Y) && std::isfinite(v.Z));
            std::printf(" %.7g %.7g %.7g", v.X, v.Y, v.Z);
        }
        puts("");
    }
}

static void test(std::string const& name, std::string const& path, std::vector<std::string> const& mounts,
                 TestArch& weapon)
{
    std::printf("SHIP %s\n", name.c_str());
    auto* e = DALib::Engine;
    auto* a = DALib::Anim;
    auto initialRoots = roots();
    TestArch arch = load(path, name);
    void* live = makeInstance(arch);
    e->UpdateInstance(live, 0, nullptr);
    TestShip ship = {(int)live};
    auto const dock = snapshot(live);
    auto& guns = ship.EquipManager.guns;
    for (auto const& hp : mounts)
    {
        long parent = -1;
        if (!FindHardpoint((long)live, hp.c_str(), parent))
        {
            printf("MISSING %s %s\n", name.c_str(), hp.c_str());
            continue;
        }
        void* root = makeInstance(weapon);
        assert(ConnectAttachedHardpoints(parent, hp.c_str(), (long)root, "HpConnect"));
        TestGun gun = {&weapon, (long)root, parent, hp};
        BindTurretJoints(gun, gun.root);
        gun.ComputeTurretFrame();
        guns.push_back(gun);
    }
    for (auto const& gun : guns)
    {
        setAngle(gun.Yaw.EngineIndex, .41f);
        setAngle(gun.Pitch.EngineIndex, -.29f);
    }
    e->UpdateInstance(live, 0, nullptr);
    FPartCache cache = {};
    assert(PartCacheBuild(&cache, live, 1));
    dumpWire(cache, ship, "before");
    PartCacheClear(&cache);
    auto const liveBefore = snapshot(live);
    auto const liveRoots = roots();
    FPartPose pose;
    buildPose(&ship, &arch, pose);
    assert(roots() == liveRoots);
    same(liveBefore, snapshot(live));
    assert(pose.size() == liveBefore.size());
    // The same mesh classified as a turret must retain both live angles, even
    // if the HUD moves its parent wing from the dock pose to the flight pose.
    weapon.bAutoTurret = true;
    FPartPose turrets;
    buildPose(&ship, &arch, turrets);
    weapon.bAutoTurret = false;
    same(liveBefore, snapshot(live));
    for (auto const& gun : guns)
    {
        void* mount = (void*)gun.mount;
        static auto* const math = Acquire3DMathEngine();
        FMatrix inverse;
        math->Inverse(inverse, liveBefore.at(mount).Rotation);
        for (auto const& [id, xf] : snapshot((void*)gun.root))
        {
            FTransform local, expected;
            math->MulMatrix(local.Rotation, inverse, xf.Rotation);
            math->InverseTransform(local.Translation, liveBefore.at(mount), xf.Translation);
            math->MulTransform(expected, pose.at(mount), local);
            assert(delta(expected, turrets.at(id)) < .0001f);
        }
    }
    assert(PartCacheBuild(&cache, live, 1, &pose));
    same(liveBefore, snapshot(live));
    dumpWire(cache, ship, "after");
    unsigned int const edges = cache.TotalIndices / 2;
    assert(pose.size() == cache.PartCount);
    int picked = 0;
    for (auto const& gun : guns)
    {
        void* id = (void*)gun.root;
        auto& p = pose.at(id).Translation;
        FVector from = {p.X + .015f, p.Y + 40.f, p.Z};
        FVector to = {from.X, p.Y, p.Z};
        FHudSpherePick pick(1);
        pick.Setup(&from, &to);
        if (pick.Test(id, .4f, &pose)) ++picked;
        PartCacheMarkHidden(&cache, id, true);
        PartCacheClearHiddenActive(&cache);
        assert(!PartCacheFindRecord(&cache, id)->bActive);
        assert(PartCacheActivatePart(&cache, id, true, 0xffff0000));
        assert(PartCacheFindRecord(&cache, id)->bActive);
    }
    PartCacheClear(&cache);
    // Compare with the real flight animation on the live test object. A ship
    // without either clip and rh_elite both use the original rest transforms.
    bool const fold = a->GetNamedDuration(arch.script, "Sc_extend wing") > 0;
    bool const launch = a->GetNamedDuration(arch.script, "Sc_launch extend") > 0;
    if (fold || launch)
    {
        auto playback = a->PlayScript(arch.script, live, fold ? "Sc_extend wing" : "Sc_launch extend",
                                      nullptr, nullptr);
        assert(playback != ~0ul);
        float const t = a->GetScriptDuration(AsOpaqueDword(playback));
        assert(a->EvalPlayback(playback, fold ? 1 : 0, fold ? t : 0.f, 1.f, nullptr,
                               AsOpaqueDword(1.f), AsOpaqueDword(1.f), nullptr) != ~0ul);
        a->MixerWalk((unsigned long)live, t);
        a->DestroyScript(AsOpaqueDword(playback));
    }
    for (auto const& gun : guns)
    {
        setAngle(gun.Yaw.EngineIndex, -.6f);
        setAngle(gun.Pitch.EngineIndex, .5f);
    }
    e->UpdateInstance(live, 0, nullptr);
    auto const flight = snapshot(live);
    int moving = 0;
    for (auto const& [id, base] : dock)
    {
        if (delta(base, flight.at(id)) > .001f) ++moving;
        auto const& expected = name == "rh_elite" ? base : flight.at(id);
        if (delta(expected, pose.at(id)) > .001f)
            printf("POSE ERROR %s %.6f\n", name.c_str(), delta(expected, pose.at(id)));
        assert(delta(expected, pose.at(id)) < .001f);
    }
    if (name == "rh_elite")
    {
        assert(moving);
        assert(PartCacheBuild(&cache, live, 1));
        dumpWire(cache, ship, "flight");
        PartCacheClear(&cache);
    }
    int changed = 0, limited = 0;
    for (auto const& gun : guns)
    {
        void* mount = (void*)gun.mount;
        void* part = (void*)gun.root;
        if (delta(dock.at(mount), flight.at(mount)) > .001f) ++changed;
        auto* rel = InstanceRelative(gun.root);
        FVector p, q;
        static auto* const math = Acquire3DMathEngine();
        math->TransformXform(p, pose.at(mount), (FVector const&)rel->ParentPos);
        math->TransformXform(q, pose.at(part), (FVector const&)rel->ChildPos);
        assert(std::fabs(p.X-q.X) + std::fabs(p.Y-q.Y) + std::fabs(p.Z-q.Z) < .001f);
        auto const& barrel = pose.at(gun.Pitch.EngineIndex != -1 ? (void*)gun.Pitch.EngineIndex : part);
        // Check the physical bore against the neutral connector and the real
        // stop angles. A spinning barrel contributes roll only. Some models
        // also scale a barrel, which must not change its direction.
        FMatrix frame;
        math->MulMatrix(frame, pose.at(mount).Rotation, (FMatrix const&)rel->Orient);
        FVector local;
        math->TransposeTransform(local, frame, FVector{0, 0, -1});
        auto* pitch = InstanceRelative(gun.Pitch.EngineIndex);
        float yaw = std::atan2(-local.X, -local.Z);
        float turn = gun.Yaw.EngineIndex == -1 ? 0.f : (std::clamp)(yaw, rel->Min, rel->Max);
        float desired = std::atan2(local.Y, std::hypot(local.X, local.Z));
        float reachable = pitch && std::fabs(pitch->Axis.x) > .99f ?
            (std::clamp)(desired, pitch->Min, pitch->Max) : 0.f;
        if (std::fabs(desired - reachable) > .0001f) ++limited;
        FVector aim = {std::sin(turn) * std::cos(reachable), -std::sin(reachable),
                       std::cos(turn) * std::cos(reachable)};
        FVector expected;
        math->TransformMatrix(expected, frame, aim);
        auto const& r = barrel.Rotation.D;
        float scale = std::hypot(r[0][2], r[1][2], r[2][2]);
        float diff = std::hypot(expected.X - r[0][2]/scale, expected.Y - r[1][2]/scale,
                                expected.Z - r[2][2]/scale);
        if (diff >= .0001f) printf("AXIS ERROR %s %s %.6f yaw %.6f %.6f pitch %.6f %.6f\n",
                                    name.c_str(), gun.hp.c_str(), diff, yaw, turn, desired, reachable);
        assert(diff < .0001f);
        printf("AIM %s %s %.6f %.6f %.6f %.6f %.6f %.6f\n", name.c_str(), gun.hp.c_str(),
               p.X, p.Y, p.Z, -r[0][2]/scale, -r[1][2]/scale, -r[2][2]/scale);
    }
    FTransform world = {{{{0, 0, -1}, {0, 1, 0}, {1, 0, 0}}}, {72055, 19012, -107800}};
    e->SetInstanceMatrix(live, &world);
    e->UpdateInstance(live, 0, nullptr);
    auto const turned = snapshot(live);
    FPartPose again;
    buildPose(&ship, &arch, again);
    same(turned, snapshot(live));
    same(pose, again, .0001f);
    assert(roots() == liveRoots);
    e->DestroyInstance(live);
    destroy(arch);
    assert(roots() == initialRoots);
    assert(picked == int(guns.size()));
    std::printf("PASS %s guns=%d moving_mounts=%d picked=%d edges=%u animated=%d pitch_limited=%d\n",
                name.c_str(), int(guns.size()), changed, picked, edges, int(moving > 0), limited);
}

int main(int argc, char** argv)
{
    FDUMP = logDump;
    setvbuf(stdout, nullptr, _IONBF, 0);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    assert(argc == 4);
    DALib::Dacom = DACOM_Acquire();
    assert(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0);
    DALib::OpenData(".");
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    assert(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&DALib::Engine) >= 0);
    auto* e = DALib::Engine;
    assert(e->LoadEngineComponents(nullptr) >= 0);
    assert(e->QueryInterface(Iids::Animation2, (void**)&DALib::Anim) >= 0);
    assert(e->QueryInterface(Iids::Hardpoint, (void**)&DALib::Hardpoint) >= 0);
    e->SetFilesystem(DALib::Data);
    struct Library { unsigned size; const char* name; void* outer; void* inner; const char* value; };
    Library lib = {20, "VMeshLibrary", nullptr, nullptr, nullptr};
    IDAComponent* component = nullptr;
    assert(DALib::Dacom->CreateInstance((AGGDESC*)&lib, (void**)&component) >= 0);
    assert(component->QueryInterface(Iids::VMeshLibrary, (void**)&library) >= 0);
    checkTypes();
    auto gun = load(argv[3], "gun");
    unsigned type = HpTypeGunSpecial1;
    gun.HpGunTypesBegin = &type;
    gun.HpGunTypesEnd = &type + 1;
    std::ifstream input(argv[2]);
    std::string name, path;
    int count;
    while (input >> name >> path >> count)
    {
        std::vector<std::string> mounts(count);
        for (auto& hp : mounts) input >> hp;
        test(name, path, mounts, gun);
    }
    destroy(gun);
}
