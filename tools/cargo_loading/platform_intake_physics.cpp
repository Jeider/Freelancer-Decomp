// Load the static [Solar] with Common and probe the unchanged production SUR.
#define main TrainCheck
#include "../train_consist/check.cpp"
#undef main
#include "common_id.h"
#include <cstdarg>

static void __cdecl report(int flags, char const* format, ...) {
    if ((flags & 15) > 2) return;
    va_list args;
    va_start(args,format);
    std::vfprintf(stderr,format,args);
    va_end(args);
    std::fputc('\n',stderr);
}

int main(int argc, char** argv) {
    setvbuf(stdout,nullptr,_IONBF,0);
    SetUnhandledExceptionFilter(fault);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    FDUMP = report;
    need(argc == 3 && DALib::Startup(nullptr,"check_dacom.ini"),"startup");
    DALib::OpenData(argv[1]);
    PhySys::Startup(1);
    need(Archetype::LoadSolar(argv[2],false,nullptr) == 1,"load static [Solar]");
    auto* arch = Archetype::GetSolar(CreateID("mplatform_cargo"));
    need(arch && arch->ObjectType && arch->HitPts>0,"new station registered");
    need(arch->Loadout.Id == CreateID("mplatform_rh"),"default loadout");
    auto* solar = static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    solar->CObject::open(arch);
    solar->Id = 81001;
    solar->set_hit_pts(arch->HitPts);
    need(arch->is_loaded() && arch->create_instance(solar) != -1,"create station");
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId,0,nullptr);
    PhySys::CreateParms p = {};
    p.Mass=10000;
    p.Type=1;
    p.CollisionGroupId=1;
    p.bFlag1c=1;
    p.bEnableCollisions=1;
    strcpy_s(p.Name,"81001");
    PhySys::BuildIVP_Real(solar,p);
    need(solar->BodyPtr && solar->BodyPtr->core,"native IVP body");
    for (float side : {-1.f,1.f}) {
        PhySys::RayHit hits[8];
        Vector start = {-31.3375f+140*side, 21.6807f, -111.4091f};
        Vector end = {-31.3375f+57*side, start.y, start.z};
        int count = PhySys::FindRayIntersect(solar,start,end,hits,8);
        std::printf("Side %g, solid SUR hits %d\n",side,count);
        need(count > 0,"original cap retains collision");
    }
    std::puts("PASS mplatform_cargo, native Solar, Common and IVP");
    return 0;
}
