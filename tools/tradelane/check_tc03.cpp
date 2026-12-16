#define main ExistingTrainCheck
#include "../train_consist/check.cpp"
#undef main
#include "common_animdb.h"
#include "solar_animation.h"
#include "common_ini.h"

struct ProbeShield : CEShield {
    using CEShield::CEShield;
    using CEShield::Activate_Internal;
};

static bool hit(CObject* object, V local) {
    PhySys::RayHit hits[8];
    return PhySys::FindRayIntersect(object,vgame(point(object,{local.x,local.y,80})),
        vgame(point(object,{local.x,local.y,-80})),hits,8)>0;
}
int main(int argc,char** argv) {
    setvbuf(stdout,nullptr,_IONBF,0);SetUnhandledExceptionFilter(fault);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    need(argc==2 || (argc==3 && !strcmp(argv[2],"--vertical")),"DATA root [--vertical]");
    const bool vertical=argc==3;
    auto orient=[vertical](V v){ return vertical ? V{-v.y,v.x,v.z} : v; };
    need(DALib::Startup(nullptr,"check_dacom.ini"),"startup");DALib::OpenData(argv[1]);PhySys::Startup(1);
    auto* arch=new Archetype::Solar;
    INI_Reader reader;char const config[]="[Solar]\nleft_ring_anim = Sc_activate left\nright_ring_anim = Sc_activate right\nphysical_ring_anim = true\n";
    need(reader.open_memory(config,sizeof(config)-1)&&reader.read_header(),"config reader");
    while(reader.read_value())need(arch->read(reader),"native solar accepts physical ring keys");
    SolarAnimation::RingConfig ringConfig;
    need(SolarAnimation::GetRingConfig(arch,ringConfig)&&!strcmp(ringConfig.Left,"Sc_activate left")&&!strcmp(ringConfig.Right,"Sc_activate right"),"native ring config retained without client companion");
    arch->DaArchetype.Value=vertical ? "SOLAR/DOCKABLE/tlr_legal_lod5_vertical.cmp" : "SOLAR/DOCKABLE/tlr_legal_lod5.cmp";
    arch->Mass=10000;
    auto* solar=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));solar->CObject::open(arch);solar->Id=123;
    need(arch->is_loaded()&&arch->create_instance(solar)!=-1,"model loaded");
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId,0,nullptr);
    PhySys::CreateParms p={};p.Mass=10000;p.CollisionGroupId=1;p.Type=1;p.bFlag1c=1;p.bEnableCollisions=1;
    p.LinearDamping=1e6f;p.AngularDamping[0]=p.AngularDamping[1]=p.AngularDamping[2]=1e6f;strcpy_s(p.Name,"tlr");
    PhySys::BuildIVP_Real(solar,p);
    auto* left=find(solar->EngineInstanceId,"tlr2_lod1");auto* right=find(solar->EngineInstanceId,"tlr1_lod1");
    need(left&&right&&left!=right&&left->BodyPtr&&right->BodyPtr,"two distinct rotor collision bodies");
    Vector boundsCenter;need(solar->get_physical_radius_r(boundsCenter)>400,"parent bounds include rotating parts");
    printf("Physical bounds centre %g %g %g\n",boundsCenter.x,boundsCenter.y,boundsCenter.z);
    const double half=std::hypot(225.,125.);
    need((anchor(solar,"HpRightLane")-orient({half,0,0})).length()<.002,"right axis");
    need((anchor(solar,"HpLeftLane")-orient({-half,0,0})).length()<.002,"left axis");
    need((anchor(solar,"HpDockPointA02")-orient({-half,0,-200})).length()<.002,"approach");
    need(hit(solar,{0,0,0}) && hit(solar,orient({0,60,0})) && !hit(solar,orient({44,0,0})),"new core collision");
    need(anchor(solar,"HpRoot").length()<.001 && anchor(solar,"HpShield01").length()<.001,"centred core HPs");
    for (double z:{-30.,-8.,0.,8.,30.}) {
        PhySys::RayHit hits[8];
        bool solid=PhySys::FindRayIntersect(solar,vgame(point(solar,orient({70,2,z}))),
            vgame(point(solar,orient({-70,2,z}))),hits,8)>0;
        need(solid==(std::abs(z)<10),"side view: root occupies z=0 with no old offset collider");
    }
    puts("PASS side view: central collision at Z=0, clear at Z=+/-30");
    need(!hit(solar,orient({half,0,0})) && !hit(solar,orient({-half,0,0})),"clear lane approaches");
    auto* lightArch=new Archetype::Light;
    std::vector<CELightEquip*> lights;
    std::vector<CObject*> owners;
    std::vector<V> positions;
    for (const char* color:{"Green","Red"}) for(int i=1;i<=8;i++) {
        char name[48];
        sprintf_s(name,"Hp%sLight%02d",color,i);
        auto* lamp=new CELightEquip(solar,1+lights.size(),lightArch,false);
        need(lamp->Connect(name),"lamp connects");
        lights.push_back(lamp);
        long owner=-1;
        HardpointInfo info;
        auto* rotor=((i<=4)==(color[0]=='G')) ? left:right;
        need(FindHardpoint_OS(solar->EngineInstanceId,name,owner,info) && owner==rotor->EngineInstanceId,"rotor owns lamp");
        owners.push_back(rotor);
        positions.push_back(anchor(rotor,name));
        HardpointToWorld(owner,info);
        printf("%s %g %g %g\n",name,info.Position.x,info.Position.y,info.Position.z);
        need((info.Position.z>0)==(i<=4),"approach side");
    }
    puts("PASS 16 CELightEquip attachments and correct faces");
    auto* shieldArch=new Archetype::Shield;
    shieldArch->DaArchetype.Value="SOLAR/DOCKABLE/tlr_shield_bubble.3db";
    shieldArch->HpChild.Value="SpConnect";
    auto* shield=new ProbeShield(solar,20,shieldArch,false);
    need(shield->Connect("HpMount"),"shield linked");
    shield->Activate_Internal(true);
    DALib::Engine->UpdateInstance((void*)solar->EngineInstanceId,0,nullptr);
    auto* body=shield->GetPhysicsOwner();
    need(body && body->BodyPtr,"shield physics owner");
    printf("shield on parent=%d\n",body==solar);
    PhySys::Update(1,1.f/60);
    solar->update_tree();
    V at=point(body,{0,0,0});
    Vector bc;
    printf("shield origin %g %g %g radius %g\n",at.x,at.y,at.z,body->get_physical_radius_r(bc));
    int total=0;
    for(int x=-250;x<=250;x+=10)for(int y=-500;y<=500;y+=10)
        total+=hit(body,{double(x),double(y),0});
    printf("shield body coverage %d\n",total);
    auto* xf=static_cast<const float*>(DALib::Engine->GetInstanceTransform((void*)shield->GetRootIndex()));
    for (double s:{-1.,1.}) {
        V burst{xf[9]+s*(225*xf[0]+125*xf[1]),xf[10]+s*(225*xf[3]+125*xf[4]),xf[11]+s*(225*xf[6]+125*xf[7])};
        printf("gf_TLR_powerout %g %g %g\n",burst.x,burst.y,burst.z);
        need((burst-orient({s*half,0,0})).length()<.003,"collapse on transit axis");
        int obstructed=0;
        for(int x=-100;x<=100;x+=5) for(int y=-100;y<=100;y+=5){
            if(x*x+y*y>10000)continue;
            need(!hit(solar,orient({s*half+x,double(y),0})),"clear lane through root");
            need(!hit(left,{double(x),double(y),0}) && !hit(right,{double(x),double(y),0}),"clear lane through rotors");
            PhySys::RayHit hits[8];
            obstructed+=PhySys::FindRayIntersect(body,vgame(point(solar,orient({s*half+x,double(y),80}))),
                vgame(point(solar,orient({s*half+x,double(y),-80}))),hits,8)>0;
        }
        printf("Shield online, radius 100, hits %d\n",obstructed);
        need(obstructed==0,"shield leaves lane centre open");
    }
    delete shield;
    need(!hit(left,{0,0,0})&&!hit(right,{0,0,0}),"both passage centres are open");
    for(auto* rotor:{left,right}) {
        const char* lamp=rotor==left?"HpGreenLight01":"HpRedLight01";
        V local=anchor(rotor,lamp);
        V start=point(rotor,local);
        unsigned moved=0;
        V sample{};bool found=false;
        for(int x=-240;x<=240&&!found;x+=5)for(int y=-240;y<=240&&!found;y+=5){
            if(x*x+y*y<180*180 || x*x+y*y>230*230)continue;
            if(hit(rotor,{double(x),double(y),0})&&hit(rotor,{double(x+2),double(y),0})&&hit(rotor,{double(x-2),double(y),0})){
                sample={double(x),double(y),0};found=true;
            }
        }
        need(found,"rotor has solid material to probe");
        auto const oldA=vgame(point(rotor,{sample.x,sample.y,80}));auto const oldB=vgame(point(rotor,{sample.x,sample.y,-80}));
        SolarAnimationCommand cmd;strcpy_s(cmd.Name,rotor==left?"Sc_activate left":"Sc_activate right");
        cmd.Serial=rotor==left?1:2;need(SolarAnimation::Play(solar,cmd),"server animation binds native physics parts");
        unsigned vacated=0;
        for(int i=0;i<420;++i){
            AnimDB::Update(1.f/60);PhySys::Update(1,1.f/60);solar->update_tree();
            for(size_t n=0;n<lights.size();++n) {
                Vector world;
                need(lights[n]->GetConnectionPosition(&world,nullptr),"equipped light position");
                V actual{world.x,world.y,world.z};
                need((actual-point(owners[n],positions[n])).length()<.03,"equipped light matches rotor");
            }
            long owner=-1;
            HardpointInfo hp;
            need(FindHardpoint_OS(solar->EngineInstanceId,lamp,owner,hp),"moving lamp");
            HardpointToWorld(owner,hp);
            V current{hp.Position.x,hp.Position.y,hp.Position.z};
            moved+=(current-start).length()>50;
            need((current-point(rotor,local)).length()<.03,"lamp follows IVP");
            need(hit(rotor,sample),"collision follows the animated rotor");
            need(!hit(rotor,{0,0,0}),"animation never seals passage centre");
            PhySys::RayHit hits[8];vacated+=PhySys::FindRayIntersect(rotor,oldA,oldB,hits,8)==0;
        }
        need(moved>30 && vacated>30,"collider vacates its old pose during rotation");
        printf("PASS rotor: moving solid, open centre, old pose vacated %u/420 frames\n",vacated);
    }
    for(auto* lamp:lights) delete lamp;
    solar->Release();
    puts("PASS TC03 physical rotation and lights");
}
