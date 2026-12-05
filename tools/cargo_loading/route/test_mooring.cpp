// Real model hardpoints, DockBehavior, steering and IVP. No game/client process.
#include "common_physys_internal.h"
#include "common_archetype.h"
#include "common_cequip.h"
#include "common_universe.h"
#include "common_ini.h"
#include "common_id.h"
#include "common_newchar.h"
#include "cargo_loading_math.h"
#include "cargo_loading_native.h"
#include "../../train_consist/check_dock.h"
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <cmath>
#include <crtdbg.h>
using namespace CargoLoadingMath;
static void need(bool ok,char const* message) {
    if(!ok){std::fprintf(stderr,"FAIL: %s\n",message);std::exit(1);}
}
static void __cdecl diagnostic(int flags,char const* format,...) {
    if((flags&15)>2)return;
    va_list args;va_start(args,format);std::vfprintf(stderr,format,args);va_end(args);
    if((flags&15)<=1)std::exit(3);
}
static LONG WINAPI fault(EXCEPTION_POINTERS* error) {
    std::fprintf(stderr,"Exception %08lx at %p\n",error->ExceptionRecord->ExceptionCode,error->ExceptionRecord->ExceptionAddress);
    return EXCEPTION_EXECUTE_HANDLER;
}
// Non-exported setter; same field assignment as the production tick scheduler.
void Behavior::SetTickDelta(float dt) {*reinterpret_cast<float*>(reinterpret_cast<char*>(this)+0x1c)=dt;}

struct MoorSystem:Universe::ISystem {
    TString<64> prefix;
    std::list<Universe::FSystemZone> zones;
    unsigned GetId() const override {return 1;}
    TString<64> const& GetMsgIdPrefix() const override {return prefix;}
    char const* GetNickname() const override {return "mooring_test";}
    int GetStridName() const override {return 0;}
    int GetIdsInfo() const override {return 0;}
    char const* GetFile() const override {return "";}
    std::list<Universe::FSystemZone> const* GetZones() const override {return &zones;}
    ISpatialPartition* GetZoneTree() const override {return nullptr;}
    unsigned GetSphereProperties(Geometry::Sphere const*) const override {return 0;}
    unsigned GetNestedProperties(Geometry::Sphere const*) const override {return 0;}
    Universe::IZone const* GetSmallestZoneAt(Vector const*) const override {return nullptr;}
    Universe::IZone const* GetSmallestPhysicalZoneAt(Vector const*) const override {return nullptr;}
    Universe::IZone const* GetSmallestZoneWithPropertiesAt(Vector const*,unsigned) const override {return nullptr;}
    int GetConnectionCount() const override {return 0;}
    bool GetConnection(unsigned,Universe::FSystemConnection*) const override {return false;}
    int GetObjectCount() const override {return 0;}
    bool GetSystemObject(unsigned,Universe::FSystemObject*) const override {return false;}
    Vector const* GetPos() const override {return &Pos;}
    unsigned char GetVisit() const override {return 0;}
    void SetVisit(unsigned char) override {}
    float GetNavMapScale() const override {return 1;}
    unsigned GetSpaceMusic() const override {return 0;}
};

struct MoorWorld:IObjDB {
    MoorSystem system;
    Universe::ISystem* GetZoneDb() override {return &system;}
    std::vector<IObjRW*> objects;
    IObjRW* FindById(unsigned const* id) override {
        for(auto* object:objects)if(object->get_id()==*id)return object;
        return nullptr;
    }
    IObjRW* GetNext(void* iterator) override {
        auto& index=*static_cast<unsigned*>(iterator);
        return index<objects.size()?objects[index++]:nullptr;
    }
};
struct MoorHandle:DockHandle {
    unsigned requests=0,landings=0;
    int slot_5c(int,unsigned const*,unsigned const*,int,RequestCB*) override {++requests;return -3;}
    int slot_6c(int,int) override {++landings;return -3;}
};

struct MoorCallback:pub::AI::DirectiveCallback {
    int result=-1;
    void OnDirectiveComplete(int behavior,int value) override {if(behavior==7)result=value;}
};

static void checkMoor(float yaw,bool fromSide=false,bool player=false,bool cancelLocked=false) {
    auto* arch=new Archetype::Solar;
    arch->DaArchetype.Value="solar/dockable/space_docking_fixture.3db";
    arch->ObjectType=0x20;arch->HitPts=1e20f;arch->Mass=10000;
    std::string config="[Solar]\ndocking_sphere = moor_medium, HpDockMountA, 100\n";
    INI_Reader reader;
    need(reader.open_memory(config.data(),unsigned(config.size()))&&reader.find_header("Solar"),"fixture moor definition");
    while(reader.read_value())need(arch->read(reader),"native moor parser");
    auto* fixture=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    fixture->CObject::open(arch);fixture->Id=81001;fixture->set_hit_pts(arch->HitPts);
    fixture->WorldPosition={5000,1000,3000};fixture->Orientation=EulerMatrix({0,yaw,0});
    need(arch->create_instance(fixture)!=-1,"installed fixture model");
    PhySys::CreateParms fixturePhysics={};fixturePhysics.Mass=10000;fixturePhysics.Type=1;
    fixturePhysics.CollisionGroupId=1;fixturePhysics.bEnableCollisions=1;fixturePhysics.bFlag1c=1;
    strcpy_s(fixturePhysics.Name,"81001");PhySys::BuildIVP_Real(fixture,fixturePhysics);
    MoorHandle station;station.Object=fixture;
    Transform mount,nearPoint,farPoint;float radius=0;TERMINAL_TYPE type;
    need(station.get_dock_hardpoints(0,&type,&mount,&nearPoint,&farPoint,&radius)==0,"complete fixture approach rig");
    need(int(type)==4 && radius==100,"space-only medium moor");
    std::printf("Fixture yaw %.0f mount %.1f %.1f %.1f, near %.1f %.1f %.1f, far %.1f %.1f %.1f\n",yaw,
        mount.Translation.x,mount.Translation.y,mount.Translation.z,
        nearPoint.Translation.x,nearPoint.Translation.y,nearPoint.Translation.z,
        farPoint.Translation.x,farPoint.Translation.y,farPoint.Translation.z);

    auto* shipArch=new Archetype::Ship;
    shipArch->DaArchetype.Value="ships/utility/freight_train/train_locomotive.cmp";
    shipArch->Mass=500;shipArch->HitPts=500000;
    auto* head=static_cast<CShip*>(CObject::Alloc(CObject::ClassShip));
    head->bIsPlayer=player;
    head->CObject::open(shipArch);head->Id=81002;head->set_hit_pts(shipArch->HitPts);
    need(shipArch->create_instance(head)!=-1,"locomotive model");
    PhySys::CreateParms physics={};physics.Mass=500;physics.Type=2;physics.CollisionGroupId=1;
    physics.bHasInertia=1;physics.Inertia={600000,600000,600000};
    physics.bEnableCollisions=1;strcpy_s(physics.Name,"81002");
    PhySys::BuildIVP_Real(head,physics);
    shipArch->LinearDrag=1;
    shipArch->NudgeForce=150000;
    shipArch->SteeringTorqueX=shipArch->SteeringTorqueY=190000;shipArch->SteeringTorqueZ=90000;
    shipArch->AngularDragX=shipArch->AngularDragY=shipArch->AngularDragZ=900000;
    PhySys::SetDamping(head,3001.f/500,{1.5f,1.5f,1.5f});
    auto* engineArch=new Archetype::Engine;
    engineArch->ThrustMultiplier=240000;engineArch->LinearDrag=3000;
    engineArch->PowerDrawFactor=0;engineArch->ReverseFraction=.2f;engineArch->bIndestructible=true;
    auto* engine=new CEEngine(head,100,engineArch,false);
    need(head->EquipManager.AddNewEquipment(engine),"locomotive engine");
    head->Steering.EnableController();head->Steering.Activate(true);
    head->NudgeEngine.EnableController();head->NudgeEngine.Activate(true);
    T start=frame(farPoint);start.p=start.point({150,80,300});
    if(fromSide) {
        Transform pose;pose.Translation=fixture->WorldPosition;pose.Rotation=fixture->Orientation;
        start.p=frame(pose).point({-280,0,80}); // The previous blue box, beside the fixture.
    }
    PhySys::BeamR(head,native(start.p),EulerMatrix({0,yaw+90,0}),true);
    MoorHandle pilot;pilot.Object=head;
    MoorWorld world;world.objects={&pilot,&station};
    fixture->ObjectDb=&world;head->ObjectDb=&world;
    auto* manager=head->create_behavior_interface(&pilot,0);
    IStateGraph graph{};
    MoorCallback callback;
    if(player) {
        manager->StateGraph=&graph;
        manager->set_directive_callback(&callback);
    }
    head->connect(&world);
    pub::AI::DirectiveDockOp op;op.DockObjectId=fixture->Id;op.DockPortIndex=0;op.Field_14=1;
    IDirectiveInfo directive{};unsigned words[3]={1,0,7};std::memcpy(directive.Data,words,sizeof(words));
    need(manager->set_current_directive(directive,&op),"native authorized mooring directive");
    auto* dock=static_cast<DockBehavior*>(manager->BehaviorDispatchTable[7]);
    auto* sys=manager->get_sys();
    unsigned states=0;int frameIndex=0;bool cancelled=false;
    for(;frameIndex<16*180;++frameIndex) {
        sys->SelfTarget.bPosValid=0;
        states|=1u<<dock->ModeState320;
        int result=0;
        if(player)head->update(1.f/16,0);
        else {
            dock->SetTickDelta(1.f/16);
            result=dock->Slot7();
            engine->Update(1.f/16,0);
        }
        PhySys::Update(1,1.f/16);head->update_tree();
        if(cancelLocked && manager->LockManeuversByte) {
            IDirectiveInfo freeFlight{};unsigned words[3]={1,0,0x13};
            std::memcpy(freeFlight.Data,words,sizeof(words));
            need(!manager->set_current_directive(freeFlight,nullptr) && manager->CurrentBehaviorIndex==7,
                "locked native Dock refuses the old cancellation");
            manager->lock_maneuvers(false);
            need(manager->set_current_directive(freeFlight,nullptr),"owned mooring releases to free flight");
            for(int i=0;i<60;++i) {
                head->update(1.f/16,0);
                IObjRW const* port=nullptr;int portIndex=-1;
                need(manager->CurrentBehaviorIndex==0x13 && !manager->get_docking_port(port,portIndex),
                    "cancelled player moor cannot start the base-landing camera");
            }
            cancelled=true;break;
        }
        if(result==2 || manager->Field11c==7 || callback.result!=-1)break;
    }
    Vector shipMount;
    need(pilot.get_hardpoint("HpMount",&shipMount,nullptr)==0,"actual ship mount");
    double distance=(v(shipMount)-v(mount.Translation)).length();
    Transform pose;pose.Translation=head->WorldPosition;pose.Rotation=head->Orientation;
    long hpOwner=-1;HardpointInfo hp;
    need(FindHardpoint_PS(head->EngineInstanceId,"HpMount",hpOwner,hp),"server-side mount lookup");
    need((frame(pose).point(v(hp.Position))-v(shipMount)).length()<.01,"server and native docking agree on HpMount world position");
    double cosine=orientationCosine(frame(pose).r,frame(mount).r);
    std::printf("Native moor yaw %.0f: %.1f sec, states %x, result %d, mount gap %.2f, cosine %.4f, requests %u, landings %u\n",
        yaw,frameIndex/16.,states,manager->Field118,distance,cosine,pilot.requests,pilot.landings);
    if(cancelLocked)need(cancelled && callback.result==-1,"locked approach was cancelled without completing the berth");
    else {
        need(frameIndex<16*180 && manager->Field118==0,"native mooring completes");
        if(player)need(callback.result==0 && manager->CurrentBehaviorIndex==0x13,"player manager completes and returns to free flight");
        need(distance<=radius*.6+10 && cosine>std::cos(20*std::acos(-1.)/180),"server acceptance matches real native stop");
    }
    need(!pilot.requests && !pilot.landings,"no queue or base transition");
    if(!cancelLocked)need((states&(1u<<6)) && (states&(1u<<9)),"native approach and final alignment ran");
    head->disconnect(&world);head->ObjectDb=nullptr;fixture->ObjectDb=nullptr;
    pilot.Object=nullptr;station.Object=nullptr;
    head->Release();fixture->Release();
}
int main(int argc,char** argv) {
    std::setvbuf(stdout,nullptr,_IONBF,0);FDUMP=diagnostic;
    _set_error_mode(_OUT_TO_STDERR);
    _CrtSetReportMode(_CRT_ASSERT,_CRTDBG_MODE_FILE);_CrtSetReportFile(_CRT_ASSERT,_CRTDBG_FILE_STDERR);
    _set_invalid_parameter_handler([](wchar_t const* expression,wchar_t const* function,wchar_t const* file,unsigned line,uintptr_t) {
        std::fwprintf(stderr,L"Invalid parameter: %ls in %ls (%ls:%u)\n",expression,function,file,line);
        void* frames[20];unsigned count=CaptureStackBackTrace(0,20,frames,nullptr);
        for(unsigned i=0;i<count;++i) {
            HMODULE module=nullptr;char name[MAX_PATH]{};
            GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                static_cast<char const*>(frames[i]),&module);GetModuleFileNameA(module,name,MAX_PATH);
            std::fprintf(stderr,"%s + %zx\n",name,reinterpret_cast<uintptr_t>(frames[i])-reinterpret_cast<uintptr_t>(module));
        }
        std::exit(2);
    });
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);SetUnhandledExceptionFilter(fault);
    need(argc==2,"read-only DATA directory");
    need(DALib::Startup(nullptr,"check_dacom.ini"),"headless engine");
    DALib::OpenData(argv[1]);PhySys::Startup(1);
    checkMoor(0);checkMoor(90);checkMoor(180);checkMoor(0,true);checkMoor(90,true);
    checkMoor(0,false,true);checkMoor(90,true,true);
    checkMoor(0,false,true,true);
    PhySys::Shutdown(1);
    std::puts("PASS real fixture + locomotive: rotated hardpoints, player callback, locked cancellation, no landing");
}
