// Load opt-in and fixed rings together using the real Common loader and a redirected save.
#define main ExistingTrainCheck
#include "../train_consist/check.cpp"
#undef main
#include "common_misc.h"
#include "graphics_settings.h"
#include "solar_animation.h"

struct ProbeShield : CEShield {
    using CEShield::CEShield;
    using CEShield::Activate_Internal;
};

int main(int argc, char** argv)
{
    setvbuf(stdout, nullptr, _IONBF, 0);
    SetUnhandledExceptionFilter(fault);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    need(argc == 4, "DATA, redirected SAVE, expected shape");
    need(DALib::Startup(nullptr, "check_dacom.ini"), "startup");
    char save[MAX_PATH] = {};
    need(GetUserDataPath(save) && !_stricmp(save, argv[2]), "isolated save");
    using namespace GraphicsSettings;
    int shape = atoi(argv[3]);
    need(Get(TradeLaneShape) == shape, "startup preference");
    for (int quality = 0; quality <= 3; ++quality)
        need(PresetValue(TradeLaneShape, quality) == -1, "independent of quality");
    int next = (shape + 1) % 3;
    Set(TradeLaneShape, next);
    need(Get(TradeLaneShape, true) == next && RestartRequired(), "pending change");
    DALib::OpenData(argv[1]);
    PhySys::Startup(1);
    need(Archetype::LoadSolar("rings.ini", false, nullptr) == 2, "read two archetypes");
    auto* arch = Archetype::GetSolar(CreateID("Trade_Lane_Ring"));
    auto* fixed = Archetype::GetSolar(CreateID("Trade_Lane_Ring_Vertical"));
    const char* models[] = {"solar\\dockable\\tlr_legal_lod5.cmp",
                            "solar\\dockable\\tlr_legal_lod5_vertical.cmp",
                            "solar\\dockable\\tlr_classic.3db"};
    need(arch && arch->DaArchetype.Value && !_stricmp(arch->DaArchetype.Value, models[shape]), "active model");
    need(fixed && !_stricmp(fixed->DaArchetype.Value, models[VerticalRing]), "fixed vertical");
    Set(TradeLaneShape, shape);
    need(!RestartRequired(), "cancel pending shape");

    auto* solar = static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    solar->CObject::open(arch);
    solar->Id = 123;
    need(arch->is_loaded() && arch->create_instance(solar) != -1, "load model");
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId, 0, nullptr);
    SolarAnimation::RingConfig config;
    need(SolarAnimation::GetRingConfig(arch, config) == (shape != ClassicRing), "animation matches model");
    PhySys::CreateParms p = {};
    p.Mass = 10000;
    p.CollisionGroupId = 1;
    p.Type = 1;
    p.bFlag1c = 1;
    p.bEnableCollisions = 1;
    p.LinearDamping = 1e6f;
    p.AngularDamping[0] = p.AngularDamping[1] = p.AngularDamping[2] = 1e6f;
    strcpy_s(p.Name, "tlr");
    PhySys::BuildIVP_Real(solar, p);
    Vector center;
    need(solar->BodyPtr && solar->get_physical_radius_r(center) > 400, "collision body");
    for (const char* color : {"Green", "Red"}) {
        for (int i = 1; i <= 8; ++i) {
            char name[48];
            sprintf_s(name, "Hp%sLight%02d", color, i);
            long owner = -1;
            HardpointInfo info;
            need(FindHardpoint_OS(solar->EngineInstanceId, name, owner, info), "light");
        }
    }
    auto* bubble = new Archetype::Shield;
    bubble->DaArchetype.Value = "SOLAR/DOCKABLE/tlr_shield_bubble.3db";
    bubble->HpChild.Value = "SpConnect";
    auto* shield = new ProbeShield(solar, 20, bubble, false);
    need(shield->Connect("HpMount"), "shield linked");
    shield->Activate_Internal(true);
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId, 0, nullptr);
    PhySys::Update(1, 1.f / 60);
    solar->update_tree();
    auto* xf = static_cast<const float*>(DALib::Engine->GetInstanceTransform((void*)shield->GetRootIndex()));
    float rootRadius = 0;
    Vector local;
    DALib::Engine->GetInstanceExtent((void*)solar->EngineInstanceId, 0, &rootRadius, &local.x);
    float radius = solar->get_physical_radius_r(center);
    printf("%s script=%d lights=16 root=%.2f physical=%.2f center=(%.2f,%.2f,%.2f)",
           arch->DaArchetype.Value, arch->get_script_index(), rootRadius, radius, center.x, center.y, center.z);
    for (double s : {-1., 1.}) {
        V burst{xf[9]+s*(225*xf[0]+125*xf[1]), xf[10]+s*(225*xf[3]+125*xf[4]), xf[11]+s*(225*xf[6]+125*xf[7])};
        V lane = anchor(solar, s > 0 ? "HpRightLane" : "HpLeftLane");
        double error = (burst - lane).length();
        printf(" lane(%g,%g) fx_error=%.4f", lane.x, lane.y, error);
        need(error < (shape == ClassicRing ? 4.2 : .003), "powerout alignment");
        PhySys::RayHit hits[8];
        V a = point(solar, {lane.x, lane.y, 100});
        V b = point(solar, {lane.x, lane.y, -100});
        need(!PhySys::FindRayIntersect(solar, vgame(a), vgame(b), hits, 8), "clear lane");
    }
    puts(" PASS");
    delete shield;
    solar->Release();
}
