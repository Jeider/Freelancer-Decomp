// Compare the active collision bodies for the same cargo station, before and after !fxd.
#include "../../src/Common/common_physys_internal.h"
#include "common_archetype.h"
#include "common_animdb.h"
#include "solar_animation.h"
#include "../../src/Common/train_joint_math.h"
#include <cstdio>
#include <cstdlib>
#include <set>
using TrainJoint::V;

static void need(bool ok,const char* message) {
    if (!ok) {
        std::fprintf(stderr,"FAIL: %s\n",message);
        std::exit(1);
    }
}

static CObject* find(long parent,const char* name) {
    for(void* p=DALib::Engine->GetRelatedInstance((void*)parent,1,(void*)-1);p!=(void*)-1;
        p=DALib::Engine->GetRelatedInstance((void*)parent,1,p)) {
        FEngineName n;DALib::Engine->GetInstanceName(&n,p);
        if(n.Text && _stricmp(n.Text,name)==0)return static_cast<CObject*>(DALib::Engine->GetInstanceUserData(p));
        if(auto* r=find((long)p,name))return r;
    }
    return nullptr;
}
static V point(CObject* o,V p) {
    const Matrix& r=o->Orientation;
    return {o->WorldPosition.x+r.E[0][0]*p.x+r.E[0][1]*p.y+r.E[0][2]*p.z,
            o->WorldPosition.y+r.E[1][0]*p.x+r.E[1][1]*p.y+r.E[1][2]*p.z,
            o->WorldPosition.z+r.E[2][0]*p.x+r.E[2][1]*p.y+r.E[2][2]*p.z};
}

static Vector vgame(V v) {return {(float)v.x,(float)v.y,(float)v.z};}

struct Panel {
    const char* name;
    V local;
    V deployed;
    CObject* body;
};

static bool hit(CObject* panel, V where) {
    PhySys::RayHit hits[8];
    return PhySys::FindRayIntersect(panel,vgame(where+V{0,0,9}),vgame(where-V{0,0,9}),hits,8)>0;
}

static void impact(CSolar* solar, const Panel& panel, bool solid) {
    auto* test = CObject::Alloc(CObject::ClassObject);
    test->WorldPosition = vgame(panel.deployed + V{0,0,16});
    PhySys::CreateParms p = {};
    p.Mass=500; p.CollisionGroupId=1; p.bEnableCollisions=1;
    strcpy_s(p.Name,"impact");
    PhySys::BuildIVP_Sphere(test,3,p);
    PhySys::AddToVelocity(test,{0,0,-20});
    unsigned contacts=0;
    for (int tick=0; tick<96; ++tick) {
        PhySys::Update(1,1.f/60);
        solar->update_tree();
        PhySys::CollisionEvent const *first,*last;
        PhySys::GetCollisions(1,first,last);
        for (auto e=first; e!=last; ++e) {
            if ((e->ObjectA==test && e->ObjectB==panel.body) ||
                (e->ObjectB==test && e->ObjectA==panel.body)) ++contacts;
        }
    }
    const double z=PhySys::GetCenterOfMass(test).z-panel.deployed.z;
    std::printf("%s contacts %u, final Z relative to panel %g\n",panel.name,contacts,z);
    need(solid ? contacts>0 && z>0 : contacts==0 && z<-8,"sphere passage");
    test->Release();
}

int main(int argc, char** argv) {
    setvbuf(stdout,nullptr,_IONBF,0);
    // Run without the interactive crash dialog.
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    need(argc==3,"directory and expected state");
    const bool repaired=std::strcmp(argv[2],"after")==0;
    need(DALib::Startup(nullptr,"check_dacom.ini"),"startup");
    DALib::OpenData(argv[1]);
    PhySys::Startup(1);
    auto* arch=new Archetype::Solar;
    arch->DaArchetype.Value="solar_plant_big.cmp";
    arch->Mass=10000;
    auto* solar=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    solar->CObject::open(arch);
    solar->Id=81001;
    need(arch->is_loaded() && arch->create_instance(solar)!=-1,"load cargo model");
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId,0,nullptr);
    PhySys::CreateParms p={};
    p.Mass=10000; p.Type=1; p.CollisionGroupId=1; p.bFlag1c=1; p.bEnableCollisions=1;
    p.LinearDamping=1e6f;
    p.AngularDamping[0]=p.AngularDamping[1]=p.AngularDamping[2]=1e6f;
    strcpy_s(p.Name,"81001");
    PhySys::BuildIVP_Real(solar,p);
    need(solar->BodyPtr && find(solar->EngineInstanceId,"solar1_lod1")==solar,"centre blade on root");
    Panel panels[]={
        {"solar2_lod1",{62,75,0},{62,75,90}},
        {"solar3_lod1",{76,10,0},{76,14,113}},
        {"solar4_lod1",{-64,74,0},{-64,75,93}},
        {"solar5_lod1",{-77,14,0},{-77,19,114}}
    };
    for(int tick=0;tick<30;++tick) {
        PhySys::Update(1,1.f/60);
        solar->update_tree();
    }
    std::set<CObject*> bodies{solar};
    need(hit(solar,{0,120,75}),"centre blade blocks ray");
    for(auto& panel:panels) {
        panel.body=find(solar->EngineInstanceId,panel.name);
        need(panel.body && panel.body->BodyPtr,"panel physics owner");
        bodies.insert(panel.body);
        bool contact=hit(panel.body,panel.deployed);
        std::printf("%s independent %d ray %d\n",panel.name,panel.body!=solar,contact);
        need(contact==repaired && !hit(solar,panel.deployed),"no fixed duplicate in Root");
    }
    need(bodies.size()==(repaired?5:1),"body count");
    for(auto& panel:panels) impact(solar,panel,repaired);
    if(repaired) {
        unsigned serial=0;
        for(const char* clip:{"Sc_solar_fold","Sc_solar_unfold"}) {
            SolarAnimationCommand cmd;
            strcpy_s(cmd.Name,clip);
            cmd.Serial=++serial;
            need(SolarAnimation::Play(solar,cmd),"animation binds");
            for(int frame=0;frame<390;++frame) {
                AnimDB::Update(1.f/60);
                PhySys::Update(1,1.f/60);
                solar->update_tree();
                for(auto& panel:panels)
                    need(hit(panel.body,point(panel.body,panel.local)),"surface follows blade");
            }
            for(auto& panel:panels) {
                auto centre=point(panel.body,panel.local);
                const bool present=hit(panel.body,panel.deployed);
                std::printf("%s %s travel %.2f deployed hit %d\n",clip,panel.name,(centre-panel.deployed).length(),present);
                need(present==(serial==2),"vacate and return");
            }
        }
    }
    solar->Release();
    PhySys::Shutdown(1);
    std::printf("PASS %s\n",argv[2]);
}
