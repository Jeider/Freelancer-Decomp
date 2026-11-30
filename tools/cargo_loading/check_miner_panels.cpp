// Offline native loader, attachment pose, ray tests and cargo impacts.
#define main OriginalTrainCheck
#include "../train_consist/check.cpp"
#undef main
#include "common_ini.h"
#include <cstdarg>

static void __cdecl logDump(int, const char* format, ...)
{
    va_list args;
    va_start(args, format);
    std::vfprintf(stderr, format, args);
    va_end(args);
}

static CSolar* miner(const char* model, unsigned id)
{
    std::printf("Create miner: %s\n", model);
    auto* arch = new Archetype::Solar;
    arch->DaArchetype.Value = model;
    arch->Mass = 10000;
    arch->HitPts = 1e10f;
    auto* object = static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    object->CObject::open(arch);
    object->Id = id;
    std::printf("Load miner: %s\n", model);
    need(arch->is_loaded() && arch->create_instance(object) != -1, "miner CMP loads");
    PhySys::CreateParms p = {};
    p.Mass = 10000; p.Type = 1; p.CollisionGroupId = 1;
    p.bEnableCollisions = 1; p.bFlag1c = 1;
    _itoa(int(id), p.Name, 24);
    PhySys::BuildIVP_Real(object, p);
    need(object->BodyPtr != nullptr, "miner SUR creates physical body");
    return object;
}

static unsigned panelRays(CObject* object)
{
    unsigned hits = 0;
    for (float side : {-1.f, 1.f})
        for (float y : {-5.f, -15.f, -25.f, -40.f, -55.f})
            for (float z : {45.f, 55.f, 65.f, 80.f})
            {
                Vector a = {side * 70, y, z}, b = {side * 103, y, z};
                PhySys::RayHit found[8];
                if (PhySys::FindRayIntersect(object, a, b, found, 8) > 0) ++hits;
                if (PhySys::FindRayIntersect(object, b, a, found, 8) > 0) ++hits;
            }
    return hits;
}

static void impact(CObject* obstacle, float side)
{
    auto* arch = new Archetype::Ship;
    arch->DaArchetype.Value = "source/pod_rawmats.3db";
    arch->HitPts = 5000;
    auto* cargo = static_cast<CShip*>(CObject::Alloc(CObject::ClassShip));
    cargo->CObject::open(arch);
    cargo->Id = side > 0 ? 88003 : 88004;
    cargo->WorldPosition = {side * 75, -35, 64};
    need(arch->create_instance(cargo) != -1, "actual rawmats model loads");
    PhySys::CreateParms p = {};
    p.Mass = 100; p.Type = 2; p.CollisionGroupId = 1; p.bEnableCollisions = 1;
    _itoa(int(cargo->Id), p.Name, 24);
    PhySys::BuildIVP_Real(cargo, p);
    cargo->CollisionStateMgr->enable_collisions(true, false);
    bool contact = false;
    double furthest = 75;
    for (int step = 0; step < 240; ++step)
    {
        Vector velocity = PhySys::GetVelocity(cargo);
        PhySys::AddToVelocity(cargo, {side * 8 - velocity.x, -velocity.y, -velocity.z});
        PhySys::Update(1, .025f);
        Vector position = PhySys::GetCenterOfMass(cargo);
        furthest = (std::max)(furthest, double(side * position.x));
        PhySys::CollisionEvent const *first, *last;
        PhySys::GetCollisions(1, first, last);
        for (auto* event = first; event != last; ++event)
            if ((event->ObjectA == cargo && event->ObjectB == obstacle) ||
                (event->ObjectB == cargo && event->ObjectA == obstacle)) contact = true;
    }
    std::printf("Cargo impact side %.0f: contact %d, furthest center %.4f m\n", side, contact, furthest);
    need(contact && furthest < 90, "rawmats container cannot pass through wall");
    cargo->Release();
}

int main(int argc, char** argv)
{
    setvbuf(stdout, nullptr, _IONBF, 0);
    SetUnhandledExceptionFilter(fault);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    FDUMP = logDump;
    need(argc == 4, "DATA, original CMP, repaired CMP arguments");
    need(DALib::Startup(nullptr, "check_dacom.ini"), "headless DALib startup");
    DALib::OpenData(argv[1]);
    PhySys::Startup(1);
    std::puts("Physics ready");

    auto* original = miner(argv[2], 88001);
    auto* panelArch = new Archetype::CargoPod;
    panelArch->DaArchetype.Value = "source/mining_panels.3db";
    panelArch->HpChild.Value = "HpRoot";
    panelArch->Mass = 100000; panelArch->HitPts = 1e10f;
    auto* panel = new CECargoPod(original, 100, panelArch, false);
    need(panel->Connect("HpRoot"), "original loadout attachment connects");
    need(original->EquipManager.AddNewEquipment(panel), "original panel registered");
    const auto attached = *reinterpret_cast<Transform const*>(
        DALib::Engine->GetInstanceTransform(reinterpret_cast<void*>(panel->GetRootIndex())));
    std::printf("Original panel origin: %.4f %.4f %.4f\n",
                attached.Translation.x, attached.Translation.y, attached.Translation.z);
    need(std::abs(attached.Translation.x) < .001 && std::abs(attached.Translation.y) < .001 &&
         std::abs(attached.Translation.z + 1.5f) < .001, "confirmed original panel placement");
    unsigned before = panelRays(original);
    std::printf("Original wall rays: %u/80\n", before);
    need(before < 80, "negative control reproduces missing wall collision");
    original->Release();

    auto* repaired = miner(argv[3], 88002);
    DALib::Engine->UpdateInstance(reinterpret_cast<void*>(repaired->EngineInstanceId), 0, nullptr);
    long instance = repaired->part_to_inst(DACOM_CRC::GetCRC32("mining_panels_lod1"));
    need(instance != -1, "integrated panel has native PartMap ownership");
    const auto integrated = *reinterpret_cast<Transform const*>(
        DALib::Engine->GetInstanceTransform(reinterpret_cast<void*>(instance)));
    std::printf("Integrated panel origin: %.4f %.4f %.4f\n",
                integrated.Translation.x, integrated.Translation.y, integrated.Translation.z);
    for (int row = 0; row < 3; ++row)
        for (int column = 0; column < 3; ++column)
            need(std::abs(attached.Rotation.E[row][column] - integrated.Rotation.E[row][column]) < .0001,
                 "integrated panel orientation matches attached version");
    need((V{attached.Translation.x, attached.Translation.y, attached.Translation.z} -
          V{integrated.Translation.x, integrated.Translation.y, integrated.Translation.z}).length() < .001,
         "integrated panel position matches attached version");
    unsigned after = panelRays(repaired);
    std::printf("Repaired wall rays: %u/80\n", after);
    need(after == 80, "both panels block rays in both directions");
    PhySys::RayHit found[8];
    for (float side : {-1.f, 1.f})
        need(PhySys::FindRayIntersect(repaired, {side * 82, -52, 64},
                                     {side * 82, -66, 64}, found, 8) > 0, "lower lip collision");
    need(PhySys::FindRayIntersect(repaired, {-70, -50, 64}, {70, -50, 64}, found, 8) == 0,
         "space between panels remains empty");
    impact(repaired, -1);
    impact(repaired, 1);
    repaired->Release();
    PhySys::Shutdown(1);
    std::puts("PASS: native panel pose, SUR ownership, both walls/lips, open bay and rawmats impacts");
    return 0;
}
