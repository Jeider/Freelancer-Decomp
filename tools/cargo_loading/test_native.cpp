// Real Common/EngBase/IVP, current installed CMP/SUR, no client or game process.
#define main OriginalTrainCheck
#include "../train_consist/check.cpp"
#undef main
#include "cargo_loading.h"
#include "cargo_route_save.h"
#include "cargo_loading_native.h"
#include "common_id.h"
#include "common_ini.h"
#include "common_cobjdb.h"
#include "common_csys.h"
#include "common_universe.h"
#include "tractor_magnet.h"
#include "common_train.h"
#include "common_server_asteroid.h"
#include <string>
#include <crtdbg.h>
#include <cstdarg>
using namespace CargoLoadingMath;

static void __cdecl diagnostic(int flags,char const* format,...)
{
    if ((flags & 15) > 2) return;
    va_list args;va_start(args,format);
    std::vfprintf(stderr,format,args);std::fputc('\n',stderr);
    va_end(args);
    if ((flags & 15) <= 1) std::exit(3);
}

// Only the world/zone lookup is a fixture; object initialization and physics are native.
struct LoadingSystem : Universe::ISystem {
    TString<64> prefix;
    std::list<Universe::FSystemZone> zones;
    unsigned GetId() const override {return 1;}
    TString<64> const& GetMsgIdPrefix() const override {return prefix;}
    char const* GetNickname() const override {return "loading_test";}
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
struct LoadingWorld : IObjDB {
    LoadingSystem system;
    IObjRW* GetNext(void*) override {return nullptr;}
    IObjRW* FindById(unsigned const*) override {return nullptr;}
    Universe::ISystem* GetZoneDb() override {return &system;}
};
static LoadingWorld loadingWorld;

struct SolarPhysicsAccess : CSolar {
    static void Start(CSolar& solar,Vector const& velocity) {
        auto method=&SolarPhysicsAccess::init_physics;
        (solar.*method)(velocity,Vector{});
    }
};
static void asteroidCollision()
{
    Archetype::Solar arch;
    arch.DaArchetype.Value="solar/asteroids/models/ast_beryl_30.3db";
    arch.ObjectType=SERVER_ASTEROID_TYPE;arch.Mass=1000;arch.HitPts=1e30f;
    CSolar* rocks[2];
    for(int i=0;i<2;++i) {
        auto* rock=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
        rocks[i]=rock;rock->CObject::open(&arch);rock->Id=0xfffffffeu+unsigned(i);
        rock->TypeBits=SERVER_ASTEROID_TYPE;rock->ObjectDb=&loadingWorld;rock->set_hit_pts(arch.HitPts);
        rock->WorldPosition={i ? 100.f : -100.f,5000,0};
        need(arch.create_instance(rock)!=-1,"server asteroid render/SUR instance");
        SolarPhysicsAccess::Start(*rock,{i ? -20.f : 20.f,0,0});
        need(rock->BodyPtr && !(rock->BodyPtr->core->Flags&0xc),"server asteroid has dynamic physics");
    }
    auto* a=rocks[0]->BodyPtr;auto* b=rocks[1]->BodyPtr;
    need(strcmp(a->name,b->name)!=0 && strlen(a->name)<8 && strlen(b->name)<8,"unique bounded asteroid tags, including full uint32 IDs");
    auto* filter=a->core->Environment->collision_filter;
    need(filter->check_objects_for_collision_detection(a,b)==1,"native filter allows two server asteroids");
    need(filter->check_objects_for_collision_detection(a,a)==0,"same object's parts remain filtered");
    bool touched=false;
    for(int i=0;i<400;++i) {
        PhySys::Update(1,.025f);
        PhySys::CollisionEvent const* first=nullptr;PhySys::CollisionEvent const* last=nullptr;
        PhySys::GetCollisions(1,first,last);
        for(auto* hit=first;hit!=last;++hit)
            if((hit->ObjectA==rocks[0] && hit->ObjectB==rocks[1]) ||
               (hit->ObjectA==rocks[1] && hit->ObjectB==rocks[0])) touched=true;
    }
    auto va=PhySys::GetVelocity(rocks[0]),vb=PhySys::GetVelocity(rocks[1]);
    need(touched && va.x<19 && vb.x>-19,"server asteroid contact changes both physical velocities");
    for(auto* rock:rocks) {rock->ObjectDb=nullptr;rock->Release();}
    std::printf("PASS: two native server asteroids collide (velocities %.3f / %.3f), same-body filtering preserved\n",va.x,vb.x);
}

static CShip* carrier(char const* model="ships/utility/freight_train/train_wagons.cmp", unsigned id=71001, float mass=250) {
    auto* arch=new Archetype::Ship;
    arch->DaArchetype.Value=model;arch->HitPts=500000;
    auto* object=static_cast<CShip*>(CObject::Alloc(CObject::ClassShip));
    object->CObject::open(arch);object->Id=id;object->set_hit_pts(500000);
    need(arch->is_loaded()&&arch->create_instance(object)!=-1,"current installed train CMP");
    PhySys::CreateParms p={};p.Mass=mass;p.Type=2;p.CollisionGroupId=1;p.bEnableCollisions=1;
    _itoa(int(id),p.Name,24);PhySys::BuildIVP_Real(object,p);
    need(object->BodyPtr!=nullptr,"train physical body");return object;
}
static void trainVisibility(CShip* train)
{
    auto* last = find(train->EngineInstanceId, "TrainWagon20");
    need(last && last->BodyPtr, "last of 20 physical wagons");
    auto checkTail = [&] {
        Vector center;
        float radius = train->get_physical_radius_r(center);
        Vector end = vgame(point(last, anchor(last, "HpCoupleRear")));
        need((v(end)-v(center)).length() < radius, "draw sphere contains the last wagon's rear coupling");
        need(radius > train->BodyPtr->core->UpperLimitRadius*3, "draw sphere covers the group, not only its first wagon");
        return radius;
    };
    train->cache_physical_props();
    float parkedRadius = checkTail();
    auto* loco = carrier("ships/utility/freight_train/train_locomotive.cmp", 71010, 500);
    Vector position = vgame(point(train, anchor(train, "HpCoupleFront"))-point(loco, anchor(loco, "HpCoupleRear")));
    PhySys::BeamR(loco, position, train->Orientation, false);
    need(CmnTrain::Couple(loco, train) == 1 && CmnTrain::IsDriven(train), "real locomotive couples to trailer");
    need(checkTail() >= parkedRadius-.01f, "coupling does not shrink the trailer's draw bounds");
    // Move only the tail; the root and its previously cached bounds stay put.
    Transform original;
    need(CargoLoading::Pose(last, original), "last wagon pose");
    PhySys::BeamR(last, {parkedRadius+200, 0, 0}, original.Rotation, false);
    train->update_tree();
    need(checkTail() > parkedRadius+150, "draw bounds follow articulation without a root cache refresh");
    PhySys::BeamR(last, original.Translation, original.Rotation, false);
    train->update_tree();
    need(CmnTrain::Uncouple(loco), "uncouple after visibility check");
    checkTail();loco->Release();
    std::printf("PASS: 20-wagon draw bounds, parked/coupled/uncoupled, moving tail; radius %.3f m\n", parkedRadius);
}
static CLoot* loose(unsigned id,Archetype::CargoPod* pod,Archetype::Commodity* commodity,Transform const* pose=nullptr) {
    auto* c=static_cast<CLoot*>(CObject::Alloc(CObject::ClassLoot));c->open(pod);
    need(pod->create_instance(c)!=-1,"current installed cargo pod 3DB");
    CargoLoading::Prepare(id,100);
    CLoot::CreateParms p;
    p.Id=id;p.ObjDb=&loadingWorld;p.HitPts=1234;p.ContentsArch=commodity;p.Units=63;p.ContentsHitPts=72;
    if(pose) {p.Pos=pose->Translation;p.Orient=pose->Rotation;}
    c->init(p);
    need(CargoLoading::Bind(c),"loose cargo registered");
    need(c->BodyPtr->core->InvMass>0&&std::abs(1/c->BodyPtr->core->InvMass-100)<.01,"instance mass permits gravity capture");
    need(pod->Mass==0&&CargoLoading::SpawnMass(id,0)==0,"archetype untouched and pending mass consumed");
    return c;
}
static Transform nativeMountPose(CEqObj* owner, Archetype::CargoPod* arch, char const* hp) {
    CECargoPod reference(owner,65000,arch,false);
    reference.SetFate(DamageEntry::SubObjFate::HealthProxy);
    need(reference.Connect(hp)&&reference.IsConnected(),"reference native equipment connection");
    return *reinterpret_cast<Transform const*>(DALib::Engine->GetInstanceTransform((void*)reference.GetRootIndex()));
}
static void neighborCollision(CShip* train, CLoot* cargo, CEqObj* source, CargoLoading::Pod const& original,
                              unsigned short neighborId, bool turn)
{
    CargoLoading::Pod neighbor;
    need(CargoLoading::ReadPod(source,neighborId,neighbor),"solid neighbor remains attached");
    auto* shell=CECargoPod::cast(source->EquipManager.FindByID(neighborId));
    auto* obstacle=shell->GetPhysicsOwner();
    struct World : IObjDB {
        IObjRW* GetNext(void*) override {return nullptr;}
        IObjRW* FindById(unsigned const*) override {return nullptr;}
        Universe::ISystem* GetZoneDb() override {return nullptr;}
    } world;
    char const config[]="[Tractor]\nmagnet_force = 200\nmagnet_offset = 0, 0, -100\nmagnet_break_range = 500\nmax_length = 1500\n";
    INI_Reader reader;
    need(reader.open_memory(config,sizeof(config)-1)&&reader.find_header("Tractor"),"collision test tractor");
    Archetype::Tractor arch;arch.HitPts=100;
    while(reader.read_value())arch.read(reader);
    CETractor tractor(train,80,&arch,false);tractor.SetHitPoints(100);
    train->set_power(10000);
    train->ObjectDb=&world;cargo->ObjectDb=&world;
    train->enable_collisions_r(false);
    Transform initial;
    need(CargoLoading::Pose(cargo,initial),"released cargo pose before collision");
    V offset=v(TractorMagnet::GetPoint(tractor,false).Translation);
    V start=v(initial.Translation), end=v(neighbor.pose.Translation);
    V direction=(end-start)*(1/(end-start).length());
    PhySys::BeamR(train,native(start+direction*4.5-offset),train->Orientation,false);
    need(TractorMagnet::Start(tractor,cargo)==TractorMagnet::Result::Ready,"magnet starts next to real neighbor");
    // Exercise the native spawn-overlap guard on an awake replacement while
    // its original shell still occupies the same space. No synthetic physics.
    PhySys::SetCollisionState(cargo,false);
    PhySys::SetCollisionState(cargo,true);
    need(!cargo->CollisionStateMgr->get_actual_collision_state()&&cargo->BodyPtr->first_child,
         "regression starts in native spawn-overlap phantom");
    need(CargoLoading::ReleasePod(source,original,cargo),"native release while magnet already owns replacement");
    need(cargo->CollisionStateMgr->get_actual_collision_state()&&!cargo->BodyPtr->first_child,
         "release is solid before any further movement or physics step");
    if(turn)need(TractorMagnet::AlignSide(tractor),"rotation beside neighboring containers");
    PhySys::Update(1,.2f);tractor.Update(.2f,0);cargo->CObject::update(.2f,0);
    bool touched=false;
    double closest=1e9;
    for(int step=0;step<200;++step) {
        double fraction=(std::min)(1.,step/100.);
        PhySys::BeamR(train,native(start+(end-start)*fraction-offset),train->Orientation,false);
        PhySys::Update(1,.025f);tractor.Update(.025f,0);cargo->CObject::update(.025f,0);
        Transform pose;
        need(CargoLoading::Pose(cargo,pose),"cargo survives collision");
        closest=(std::min)(closest,(v(pose.Translation)-end).length());
        PhySys::CollisionEvent const* first=nullptr;PhySys::CollisionEvent const* last=nullptr;
        PhySys::GetCollisions(1,first,last);
        for(auto* hit=first;hit!=last;++hit)
            if((hit->ObjectA==cargo&&hit->ObjectB==obstacle)||(hit->ObjectB==cargo&&hit->ObjectA==obstacle))touched=true;
    }
    need(touched,"held cargo produces a real collision with the attached neighbor");
    need(closest>5,"magnet cannot pull the cargo centre through its neighbor");
    need(cargo->CollisionStateMgr->get_actual_collision_state()&&obstacle->CollisionStateMgr->get_actual_collision_state(),
         "contact preserves solid cargo and neighbor");
    std::printf("PASS: immediate solid release, %s against attached neighbor, closest centres %.3f m\n",
        turn?"rotation and pull":"pull",closest);
    TractorMagnet::Stop(tractor);
    train->ObjectDb=nullptr;cargo->ObjectDb=nullptr;
    PhySys::BeamR(train,{0,0,0},train->Orientation,false);
    train->enable_collisions_r(true);
}
static void minerTransfer(char const* dataRoot, Archetype::CargoPod* pod, Archetype::Commodity* commodity,
                          char const* archetype, char const* model, char const* loadout, unsigned count)
{
    bool cargoPlatform = !_stricmp(archetype, "mplatform_cargo");
    bool foundry = cargoPlatform || !_stricmp(archetype, "mplatform");
    auto* rockArch=new Archetype::Solar;
    rockArch->DaArchetype.Value="solar/asteroids_mod/ku_tgk/ku_tgk_xast_gen.3db";
    rockArch->Mass=10000;rockArch->HitPts=1e10f;
    auto* rock=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    rock->CObject::open(rockArch);rock->Id=72002;rock->set_hit_pts(rockArch->HitPts);
    rock->WorldPosition={-8000,5,-30235};rock->Orientation=EulerMatrix({145,-30,34});
    need(rockArch->create_instance(rock)!=-1,"actual mining asteroid beside the depot");
    PhySys::CreateParms rockPhysics={};
    rockPhysics.Mass=10000;rockPhysics.Type=1;rockPhysics.CollisionGroupId=1;
    rockPhysics.bEnableCollisions=1;rockPhysics.bFlag1c=1;
    _itoa(int(rock->Id),rockPhysics.Name,24);PhySys::BuildIVP_Real(rock,rockPhysics);
    auto* minerArch=new Archetype::Solar;
    minerArch->Nickname.Id=CreateID(archetype);
    minerArch->DaArchetype.Value=model;
    minerArch->Mass=10000;minerArch->HitPts=1e10f;
    auto* miner=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    miner->CObject::open(minerArch);miner->Id=72000;miner->set_hit_pts(minerArch->HitPts);
    miner->WorldPosition={-8000,0,-30000};
    need(minerArch->create_instance(miner)!=-1,"miner with integrated cargo mounts");
    PhySys::CreateParms minerPhysics={};
    minerPhysics.Mass=10000;minerPhysics.Type=1;minerPhysics.CollisionGroupId=1;
    minerPhysics.bEnableCollisions=1;minerPhysics.bFlag1c=1;
    _itoa(int(miner->Id),minerPhysics.Name,24);PhySys::BuildIVP_Real(miner,minerPhysics);
    auto* source = miner;
    need(source->BodyPtr != nullptr, "native miner physics without a child depot");
    if (foundry) {
        long drum=-1,cap=-1;HardpointInfo hp;
        need(FindHardpoint_PS(miner->EngineInstanceId,"HpCargo01",drum,hp),"first rib on foundry");
        need(FindHardpoint_PS(miner->EngineInstanceId,"HpFoundry01",cap,hp),"first axial intake");
        need(drum!=cap && cap==miner->EngineInstanceId,"rotating rack separate from stationary intake");
    }
    if (!_stricmp(archetype,"Roid_Miner2")) {
        long owner=-1;HardpointInfo hp;
        need(FindHardpoint_PS(miner->EngineInstanceId,"HpDockMountB",owner,hp),"rear intake hardpoint exists on installed miner");
        need((v(hp.Position)-V{-18,-20,93}).length()<.01,"rear mouth is the inspected native bay");
        Transform nativeHp;nativeHp.Translation=hp.Position;nativeHp.Rotation=hp.Orient;
        need(orientationCosine(frame(nativeHp).r,M{})>.9999,"positive local Z faces out of rear mouth");
        T path=frame(nativeHp);
        need(path.point({0,0,35}).z-15>101.72,"aligned rawmats container clears rear hull before travel");
        // The 90-degree turn leaves only 5 m of container depth along Z.
        V turn=path.point({0,0,-18});
        need(turn.z-5>57.03 && turn.z+5<86.26,"container turns upward inside the rear niche");
        V hidden=turn+V{0,20,0};
        need(hidden.y-5>-11.74 && hidden.y+5<20.35,"container disappears above the niche ceiling");
        V right=path.point({36,0,-18});
        need(std::abs(right.x+turn.x)<.01 && std::abs(right.z-turn.z)<.01,"second intake mirrors the first across the niche");
        need(right.x-15>turn.x+15,"parallel sideways containers retain a gap");
    }
    INI_Reader reader;
    std::string path = std::string(dataRoot) + (cargoPlatform ? "/SOLAR/loadout_gen.ini" : "/SOLAR/loadouts.ini");
    need(reader.open(path.c_str(), false), "read actual miner loadout");
    unsigned short next = 100;
    std::vector<unsigned short> ids;
    while (reader.read_header())
    {
        if (!reader.is_header("Loadout")) continue;
        bool selected = false;
        while (reader.read_value())
        {
            if (reader.is_value("nickname")) selected = !_stricmp(reader.get_value_string(0), loadout);
            if (!selected) continue;
            if (cargoPlatform && reader.is_value("equip"))
            {
                std::string alias=reader.get_value_string(0);
                if (alias.compare(0,9,"cargopod_")!=0) continue;
                pod=new Archetype::CargoPod;
                pod->Nickname.Id=CreateID(alias.c_str());
                std::string asset="Equipment/models/commodities/crates_old/"+alias.substr(5)+".3db";
                pod->DaArchetype.Value=StringAlloc(asset.c_str(),false);
                pod->HpChild.Value="HpConnect";pod->Mass=0;pod->HitPts=5000;
            }
            if (reader.is_value("equip") && CreateID(reader.get_value_string(0)) == pod->get_id())
            {
                auto* shell = new CECargoPod(source, next++, pod, false);
                shell->SetHitPoints(1234);
                need(shell->Connect(reader.get_value_string(1)), "native miner cargo hardpoint");
                need(source->EquipManager.AddNewEquipment(shell), "miner shell registered");
                ids.push_back(shell->GetID());
            }
            if (reader.is_value("cargo"))
            {
                if (cargoPlatform)
                {
                    commodity=new Archetype::Commodity;
                    commodity->HitPts=100;
                    commodity->Nickname.Id=CreateID(reader.get_value_string(0));
                }
                need(CreateID(reader.get_value_string(0)) == commodity->get_id(), "expected actual source commodity");
                auto* stack = new CECargo(source, next++, commodity, false);
                CacheString hp = {StringAlloc(reader.get_value_string(2), false)};
                stack->Init(.72f, reader.get_value_int(1), hp);
                need(source->EquipManager.AddNewEquipment(stack), "miner contents registered");
            }
        }
    }
    need(ids.size() == count && source->EquipManager.Size() == count * 2, "all real miner loadout pods with contents");
    // The real source has been in the world for many frames before a pickup.
    // Register its broad-phase contacts before spawning the overlapping replacement.
    for(int step=0;step<4;++step)PhySys::Update(1,.025f);
    for(auto id:ids) {
        auto* shell=CECargoPod::cast(source->EquipManager.FindByID(id));
        auto* body=shell->GetPhysicsOwner();
        Transform physicsPose;CargoLoading::Pose(body,physicsPose);
        CargoLoading::Pod description;CargoLoading::ReadPod(source,id,description);
        if (foundry) {
            V center=frame(description.pose).point((v(description.minimum)+v(description.maximum))*.5);
            V offset=center-v(miner->WorldPosition)-V{-31.3375,21.6807,-111.4091};
            auto axis=frame(description.pose).r.axes[2];
            std::printf("Rib %u: drum offset %.2f %.2f %.2f, radius %.2f, long axis %.2f %.2f %.2f\n",
                        id,offset.x,offset.y,offset.z,std::hypot(offset.y,offset.z),axis.x,axis.y,axis.z);
            if (cargoPlatform) {
                auto up=frame(description.pose).r.axes[1];
                auto radius=std::hypot(offset.y,offset.z);
                need(axis.x>.999 && std::abs(offset.x+45.08)<.2,"container runs along the drum");
                need((up.y*offset.y+up.z*offset.z)/radius>.9999,"base faces the rib, apex faces out");
                bool triangular=description.shell->get_id()==CreateID("cargopod_refinedmats");
                double height=triangular?3.4:5.;
                need(radius-height>33.9 && radius-height<34.6,"bottom rests on the rib");
            } else {
                need(std::abs(axis.x)>.999 && std::abs(offset.x+45.08)<.2 && std::abs(std::hypot(offset.y,offset.z)-41.62)<.2,
                     "scrap pod stands on a rib, long axis parallel to drum");
            }
        }
        need(body->CollisionStateMgr->get_actual_collision_state(),"all source containers are solid");
        need((v(physicsPose.Translation)-v(description.pose.Translation)).length()<.01,"source collision matches its visible pod");
    }
    need(!source->EquipManager.RemoveDestroyedEquipment(ids.front()), "explicit removal refuses living equipment");
    if(foundry) {
        long drum=-1;HardpointInfo hp;
        need(FindHardpoint_PS(miner->EngineInstanceId,"HpCargo01",drum,hp),"rotating cargo owner");
        CargoLoading::Pod start,turned,hit;
        need(CargoLoading::ReadPod(source,ids.front(),start),"read before drum rotation");
        float angle=.45f;
        need(DALib::Engine->SetJointParams((void*)drum,0,&angle)!=0,"advance native drum joint");
        DALib::Engine->UpdateInstance((void*)miner->EngineInstanceId,0,nullptr);
        need(CargoLoading::ReadPod(source,ids.front(),turned),"read after drum rotation");
        need((v(start.pose.Translation)-v(turned.pose.Translation)).length()>15,"pod follows drum joint");
        need(CargoLoading::FindPod(source,turned.pose.Translation,2,hit) && hit.equipment==ids.front(),"magnet sees moved rib");
        angle=0;
        DALib::Engine->SetJointParams((void*)drum,0,&angle);
        DALib::Engine->UpdateInstance((void*)miner->EngineInstanceId,0,nullptr);
    }
    {
        CargoLoading::Pod original, changed;
        need(CargoLoading::ReadPod(source,ids.front(),original),"route source original pod");
        CargoRoute::Route route;route.nickname="native_route";route.employer="trade";
        route.stages={{"miner",CargoRoute::Operation::Pickup},{"terminal",CargoRoute::Operation::Deliver}};
        route.lots={{"ore","pod","miner","terminal",1,1000,100}};
        CargoRoute::State record;
        need(record.begin(route,1),"native route record");
        auto& box=record.boxes.front();box.sourceHardpoint=original.hardpoint.Value;
        box.appearance=source->get_archetype()->get_id();
        box.original={true,original.shell->get_id(),original.commodity->get_id(),original.count,
            original.shellHealth,original.contentsHealth};
        std::string serialized;CargoRoute::State restoredRecord;
        need(CargoRoute::save(record,serialized) && CargoRoute::load(serialized,restoredRecord),"native archetype save roundtrip");
        auto const& restoredBox=restoredRecord.boxes.front();
        need(restoredBox.original.shell==original.shell->get_id() &&
             restoredBox.original.commodity==original.commodity->get_id() &&
             restoredBox.appearance==source->get_archetype()->get_id(),
             "saved native archetype IDs preserve the original shell, contents and material owner");
        auto contract=original;contract.count=1000;
        need(CargoLoading::ReplacePod(source,original,&contract),"replace only one mission source with 1000 units");
        need(CargoLoading::ReadPod(source,ids.front(),changed) && changed.count==1000,"native mission contents use full quantity");
        need(!CargoLoading::ReplacePod(source,original,nullptr),"stale original cannot erase the replacement");
        need(CargoLoading::ReplacePod(source,changed,&original),"restore original after mission cleanup");
        need(CargoLoading::ReadPod(source,ids.front(),changed) && changed.count==original.count,"cleanup restores the original quantity");
        need(CargoLoading::ReplacePod(source,changed,nullptr),"mission save removes an already collected source");
        need(!source->EquipManager.FindByID(changed.equipment) && !source->EquipManager.FindByID(changed.contents),"removal consumes both equipment and contents");
        need(CargoLoading::RestorePod(source,original),"restore source for remaining native tests");
        std::puts("PASS: native mission source: 1000 units, rollback, exact saved archetype/material IDs");
    }
    auto* train = carrier();
    std::vector<CargoLoading::Pod> removed;
    for (unsigned i = 0; i < ids.size(); ++i)
    {
        CargoLoading::Pod original, candidate;
        need(CargoLoading::ReadPod(source, ids[i], original), "read attached depot shell, contents and physical bounds");
        need(original.count == 63 && original.shellHealth == 1234 && std::abs(original.contentsHealth - 72) < .001,
             "source health and count");
        Vector center = native(frame(original.pose).point((v(original.minimum) + v(original.maximum)) * .5));
        need(CargoLoading::FindPod(source, center, 5, candidate) && candidate.equipment == ids[i], "manual beam-tip pickup finds actual pod without targeting");
        need(!CargoLoading::FindPod(source, {-8000, 1005, -30000}, 5, candidate), "distant source is not selectable by magnet");
        auto* cargo = loose(73000 + i, original.shell, static_cast<Archetype::Commodity*>(original.commodity), &original.pose);
        int const sourceRefs = minerArch->GetRef();
        need(!CargoLoading::SourceArchetype(cargo), "fresh cargo has no inherited appearance");
        cargo->Units = 62;
        need(!CargoLoading::ReleasePod(source, original, cargo), "incomplete replacement preserves original");
        need(!CargoLoading::SourceArchetype(cargo) && minerArch->GetRef() == sourceRefs,
             "failed detach leaves appearance and source references unchanged");
        need(CargoLoading::ReadPod(source, ids[i], candidate), "failed detach leaves source connected");
        cargo->Units = 63;
        if(i<2) {
            unsigned short nearest=0;double distance=1e9;
            for(auto id:ids) {
                CargoLoading::Pod adjacent;
                if(id==original.equipment||!CargoLoading::ReadPod(source,id,adjacent))continue;
                double gap=(v(adjacent.pose.Translation)-v(original.pose.Translation)).length();
                if(gap<distance) {distance=gap;nearest=id;}
            }
            neighborCollision(train,cargo,source,original,nearest,i==1);
        } else need(CargoLoading::ReleasePod(source, original, cargo), "native depot detaches after replacement is ready");
        need(CargoLoading::SourceArchetype(cargo) == minerArch && minerArch->GetRef() == sourceRefs + 1,
             "detached cargo retains its source archetype for appearance");
        need(cargo->CollisionStateMgr->get_actual_collision_state(),"every detached container is immediately solid");
        need(!source->EquipManager.FindByID(original.equipment) && !source->EquipManager.FindByID(original.contents),
             "both solar entries removed despite retail CanDelete restriction");
        need(!CargoLoading::ReleasePod(source, original, cargo), "same pod cannot be detached twice");
        if (i+1 < ids.size())
        {
            CargoLoading::Pod nextPod;
            need(CargoLoading::ReadPod(source, ids[i+1], nextPod), "next source remains available");
            need(!CargoLoading::ReleasePod(source, nextPod, cargo), "one replacement cannot consume two source pods");
        }
        need(source->EquipManager.Size() == int(count * 2 - 2 - 2*i), "only one shell and stack removed");
        need(CargoLoading::Mount(train, i+1, cargo, 200 + 2*i, 201 + 2*i), "released miner pod seats on train");
        cargo->Release();CargoLoading::Forget(73000 + i);
        need(minerArch->GetRef() == sourceRefs, "cargo cleanup releases source appearance reference");
        removed.push_back(original);
    }
    need(train->EquipManager.Size() == count * 2, "train receives all shells and stacks exactly once");
    train->Release();
    for (auto const& original : removed)
    {
        need(CargoLoading::RestorePod(source, original), "transient stand reset restores original source");
        need(!CargoLoading::RestorePod(source, original), "reset cannot duplicate restored source");
        CargoLoading::Pod restored;
        need(CargoLoading::ReadPod(source, original.equipment, restored), "restored source can be picked up again");
        need((v(restored.pose.Translation) - v(original.pose.Translation)).length() < .01, "restored source exact native pose");
    }
    need(source->EquipManager.Size() == count * 2, "reset restores all containers");
    CargoLoading::Pod last;
    need(CargoLoading::ReadPod(source, ids.front(), last), "read cargo before removing source");
    auto* remaining = loose(73999, last.shell, static_cast<Archetype::Commodity*>(last.commodity), &last.pose);
    need(CargoLoading::ReleasePod(source, last, remaining), "detach cargo before removing source");
    miner->Release();
    rock->Release();
    need(CargoLoading::SourceArchetype(remaining) == minerArch && minerArch->GetRef() > 0,
         "appearance survives removal of the source object");
    remaining->Release();CargoLoading::Forget(73999);
    std::printf("PASS: %s, %u beam-tip pickups, collision, no duplication, train transfer and reset without DEPOT\n", loadout, count);
}
static void transportSlots(Archetype::CargoPod* pod, Archetype::Commodity* commodity)
{
    for (bool large : {false,true}) for (bool parked : {false,true}) {
        unsigned count=large?4:2;
        std::string name=large?"ge_large_transport_player":"ge_transport_player";
        std::printf("CHECK: %s %s\n",name.c_str(),parked?"parked":"ship");std::fflush(stdout);
        std::string path="ships/utility/cargo_transports/"+name+".cmp";
        auto* arch=parked?static_cast<Archetype::EqObj*>(new Archetype::Solar):new Archetype::Ship;
        arch->Nickname.Id=CreateID((name+(parked?"_parked":"")).c_str());
        arch->DaArchetype.Value=StringAlloc(path.c_str(),false);
        arch->HitPts=100000;arch->Mass=1000;
        std::string config="[Carrier]\nboarding_solar = test_parked\nboarding_ship = test_ship\nboarding_loadout = test_loadout\n";
        for(unsigned i=1;i<=count;++i)config+="cargo_mount = HpCargo0"+std::to_string(i)+", 0, -1, 0, 18\n";
        config+="docking_sphere = berth, HpDockMountD, 5\n";
        INI_Reader reader;need(reader.open_memory(config.data(),unsigned(config.size()))&&reader.find_header("Carrier"),"transport mount configuration");
        while(reader.read_value())need(arch->read(reader),"native archetype accepts carrier settings");
        auto const& settings=CargoLoading::Settings(arch->Nickname.Id);
        need(settings.mounts.size()==count && settings.boardingSolar==CreateID("test_parked"),"transport settings parsed without archetype-name dispatch");
        auto* object=static_cast<CEqObj*>(CObject::Alloc(parked?CObject::ClassSolar:CObject::ClassShip));
        object->CObject::open(arch);object->Id=78000+unsigned(large)*10+unsigned(parked);
        object->set_hit_pts(100000);object->ObjectDb=&loadingWorld;
        object->WorldPosition={10000,10000,10000};object->Orientation=EulerMatrix({23,42,-17});
        need(arch->create_instance(object)!=-1,"staged transport CMP/SUR loads");
        PhySys::CreateParms physics={};physics.Mass=1000;physics.Type=parked?1:2;
        physics.CollisionGroupId=1;physics.bEnableCollisions=1;physics.bFlag1c=parked?1:0;
        strcpy_s(physics.Name,parked?"parked":"carrier");PhySys::BuildIVP_Real(object,physics);
        need(object->BodyPtr!=nullptr,"parked and playable transports both have collision");
        if (!parked) {
            static_cast<Archetype::Ship*>(arch)->NumExhaustNozzles=3;
            Archetype::Engine engineArch;
            CEEngine engine(static_cast<CShip*>(object),90,&engineArch,false);
            need(engine.NozzleInfos().size()==3,"both transport models expose three real engine nozzles");
        }
        DockHandle inspect;inspect.Object=object;Transform mount,inner,outer;
        need(inspect.get_dock_hardpoints(0,nullptr,&mount,&inner,&outer,nullptr)==0,"transport has complete native boarding rig");
        need((v(outer.Translation)-v(inner.Translation)).length()>40,"boarding approach has distinct points");
        for(unsigned i=1;i<=count;++i) {
            auto* cargo=loose(79000+i,pod,commodity);
            CargoLoading::Slot slot;
            need(CargoLoading::GetSlot(object,i,cargo,3,slot),"transport slot works for ship and parked solar");
            need(slot.body==object,"container attaches to transport itself, without wagons");
            Transform pose;need(CargoLoading::Pose(object,pose),"transport physical pose");
            V approach=v(slot.entry.Translation)-v(slot.seated.Translation);
            need(approach.dot(frame(pose).r.axes[1])<-2.99,"all transport slots approach from below");
            Vector cargoMin,cargoMax;
            need(cargo->get_surface_extents(cargoMin,cargoMax),"container height available");
            double loweredDistance=3+1.5*(cargoMax.y-cargoMin.y);
            need(std::abs(approach.length()-loweredDistance)<.002,"capture lowered by one and a half container heights from the previous three-metre offset");
            // Approach alternating slots backwards, including a rotated carrier.
            T desired = frame(slot.entry);
            if (i%2) desired.r = (desired*halfTurn()).r;
            Transform input = native(desired);
            PhySys::BeamR(cargo,input.Translation,input.Rotation,false);
            PhySys::AddToVelocity(cargo,{200, -100, 400});
            need(CargoLoading::GetSlot(object,i,cargo,3,slot),"reversed approach finds same native slot");
            need(orientationCosine(desired.r,frame(slot.entry).r)>.99999,"guide uses nearest equivalent orientation");
            Transform expected = nativeMountPose(object,pod,settings.mounts[i-1].hardpoint.c_str());
            need(CargoLoading::Mount(object,i,cargo,static_cast<unsigned short>(100+2*i),static_cast<unsigned short>(101+2*i)),"real native transport mount");
            auto* fitted=CECargoPod::cast(object->EquipManager.FindByID(static_cast<unsigned short>(100+2*i)));
            need(fitted && fitted->GetContents()->Count==63 && fitted->GetHitPoints()==1234,"loaded transport preserves cargo and damage");
            need(fitted->GetPhysicsOwner()->BodyPtr->core==object->BodyPtr->core,"transport owns container collision");
            Transform actual=*reinterpret_cast<Transform const*>(DALib::Engine->GetInstanceTransform((void*)fitted->GetRootIndex()));
            need(orientationCosine(frame(actual).r,frame(expected).r)>.99999 &&
                 (v(actual.Translation)-v(expected.Translation)).length()<.01,"commit uses ordinary native orientation, even after reversed approach");
            EquipDesc description;need(fitted->GetEquipDesc(description),"mounted descriptor available");
            need(description.bEquipped==1,"ordinary cargo descriptor without extra orientation state");
            need(!CargoLoading::GetSlot(object,i,cargo,3,slot),"occupied transport slot disappears");
            cargo->Release();CargoLoading::Forget(79000+i);
        }
        auto* extra=loose(79999,pod,commodity);CargoLoading::Slot slot;
        need(!CargoLoading::GetSlot(object,count+1,extra,3,slot),"capacity limited by configured mounts");
        CargoLoading::Pod removed;
        need(CargoLoading::ReadPod(object,102,removed),"read first mounted transport container for release");
        auto* released=loose(79998,pod,commodity,&removed.pose);
        need(CargoLoading::ReleasePod(object,removed,released),"detach transport cargo without disabling its other mounts");
        need(!CargoLoading::GetSlot(object,1,released,3,slot),"just-detached cargo cannot snap back");
        need(!CargoLoading::Mount(object,1,released,350,351),"native commit also enforces return block");
        need(CargoLoading::GetSlot(object,1,extra,3,slot),"another container can use the freed mount immediately");
        for(int frame=0;frame<100;++frame)CargoLoading::UpdateReturnBlocks(3,10);
        need(!CargoLoading::GetSlot(object,1,released,3,slot),"waiting never rearms return");
        Transform moving,loadPose;CargoLoading::Pose(object,moving);CargoLoading::Pose(released,loadPose);
        moving.Translation.x+=700;loadPose.Translation.x+=700;
        PhySys::BeamR(object,moving.Translation,moving.Rotation,false);
        PhySys::BeamR(released,loadPose.Translation,loadPose.Rotation,false);
        CargoLoading::UpdateReturnBlocks(3,10);
        need(!CargoLoading::GetSlot(object,1,released,3,slot),"source motion cannot clear a relative return block");
        need(CargoLoading::GetSlot(object,1,extra,3,slot),"moving carrier acceptance zone available");
        Transform clear=slot.entry;clear.Translation=native(v(clear.Translation)+frame(moving).r.axes[1]*-300);
        PhySys::BeamR(released,clear.Translation,clear.Rotation,false);CargoLoading::UpdateReturnBlocks(3,10);
        need(CargoLoading::GetSlot(object,1,released,3,slot),"leaving all source zones rearms this container");
        PhySys::BeamR(released,slot.entry.Translation,slot.entry.Rotation,false);CargoLoading::UpdateReturnBlocks(3,10);
        need(CargoLoading::GetSlot(object,1,released,3,slot),"return permission stays armed after coming back");
        need(CargoLoading::Mount(object,1,released,350,351),"container can be mounted back after the distance excursion");
        released->Release();CargoLoading::Forget(79998);
        extra->Release();CargoLoading::Forget(79999);
        object->ObjectDb=nullptr;object->Release();
        std::printf("PASS: %s %s: %u configured slots, native boarding, cargo and collision\n",name.c_str(),parked?"parked":"playable",count);
    }
}

int main(int argc,char** argv) {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    // DACOM's default sink opens modal windows. Headless checks must log and
    // fail on engine errors instead of asking the user to dismiss a dialog.
    FDUMP=diagnostic;
    _set_error_mode(_OUT_TO_STDERR);
    _CrtSetReportMode(_CRT_ASSERT,_CRTDBG_MODE_FILE);
    _CrtSetReportFile(_CRT_ASSERT,_CRTDBG_FILE_STDERR);
    _set_invalid_parameter_handler([](wchar_t const* expression,wchar_t const* function,wchar_t const* file,unsigned line,uintptr_t) {
        std::fwprintf(stderr,L"Invalid parameter: %ls in %ls (%ls:%u)\n",expression,function,file,line);
        std::exit(2);
    });
    SetUnhandledExceptionFilter(fault);
    setvbuf(stdout,nullptr,_IONBF,0);SetUnhandledExceptionFilter(fault);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    bool racks=argc==5 && !strcmp(argv[2],"--platform");
    need(argc==3 || racks,"model DATA and transport DATA, or --platform, loadout and source DATA");
    need(DALib::Startup(nullptr,"check_dacom.ini"),"headless DALib startup");
    DALib::OpenData(argv[1]);PhySys::Startup(1);
    if (racks) {
        minerTransfer(argv[4],nullptr,nullptr,"mplatform_cargo","solar/dockable/manufacturing_platform_cargo.cmp",argv[3],8);
        return 0;
    }
    asteroidCollision();
    auto* train=carrier();
    auto* pod=new Archetype::CargoPod;
    pod->Nickname.Id=CreateID("cargopod_rawmats");
    pod->DaArchetype.Value="Equipment/models/commodities/crates_old/pod_rawmats.3db";
    pod->HpChild.Value="HpConnect";pod->Mass=0;pod->HitPts=5000;
    auto* commodity=new Archetype::Commodity;commodity->HitPts=100;
    commodity->Nickname.Id=CreateID("comm_roid_gold");
    auto* cargo=loose(71002,pod,commodity);
    need(CargoLoading::Managed(cargo),"watcher identity registered");
    {
        struct World : IObjDB {
            IObjRW* GetNext(void*) override { return nullptr; }
            IObjRW* FindById(unsigned const*) override { return nullptr; }
            Universe::ISystem* GetZoneDb() override { return nullptr; }
        } world;
        char const config[] = "[Tractor]\nmagnet_force = 200\nmagnet_offset = 0, 0, -100\nmagnet_move_power = 4\nmax_length = 1500\n";
        INI_Reader reader;
        need(reader.open_memory(config,sizeof(config)-1)&&reader.find_header("Tractor"),"in-memory tractor definition");
        Archetype::Tractor arch;arch.HitPts=100;
        while(reader.read_value())arch.read(reader);
        CETractor tractor(train,80,&arch,false);tractor.SetHitPoints(100);
        train->ObjectDb=&world;cargo->ObjectDb=&world;
        cargo->FlagsA0&=~1;
        need(!cargo->is_targetable(),"real non_targetable cargo");
        auto point=TractorMagnet::GetPoint(tractor,true);
        PhySys::BeamR(cargo,point.Translation,point.Rotation,false);
        // This real static asteroid caused the 2026-11-28 beam crash. Its mass
        // is positive, but IVP refuses to attach controllers to its fixed core.
        Archetype::Solar rockArch;
        rockArch.DaArchetype.Value="solar/asteroids_mod/ku_tgk/ku_tgk_xast_gen.3db";
        rockArch.Mass=10000;rockArch.HitPts=1e30f;
        auto* rock=static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
        rock->CObject::open(&rockArch);rock->Id=71009;rock->set_hit_pts(rockArch.HitPts);
        rock->WorldPosition=point.Translation;rock->ObjectDb=&world;rock->FlagsA0&=~1;
        need(rockArch.create_instance(rock)!=-1,"actual ku_tgk mining asteroid from crash");
        PhySys::CreateParms fixed={};fixed.Mass=rockArch.Mass;fixed.Type=1;fixed.bFlag1c=1;
        fixed.CollisionGroupId=1;fixed.bEnableCollisions=1;strcpy_s(fixed.Name,"rock");
        PhySys::BuildIVP_Real(rock,fixed);
        need(rock->BodyPtr && (rock->BodyPtr->core->Flags&0xc) && rock->BodyPtr->core->InvMass>0,
             "native fixed asteroid retains positive inverse mass");
        int rockControllers=rock->BodyPtr->core->Controllers.n_elems;
        for(int i=0;i<32;++i) {
            need(TractorMagnet::CanGrab(tractor,rock)==TractorMagnet::Result::Immovable,"fixed asteroid rejected before controller registration");
            need(TractorMagnet::Start(tractor,rock)==TractorMagnet::Result::Immovable,"cannot start magnet on static asteroid");
            tractor.Update(.025f,0);TractorMagnet::Stop(tractor);
            need(!TractorMagnet::GetTarget(tractor) && rock->BodyPtr->core->Controllers.n_elems==rockControllers,
                 "repeated fixed pickup attempts leave controller lists intact");
        }
        rock->ObjectDb=nullptr;rock->Release();
        need(TractorMagnet::CanGrab(tractor,cargo)==TractorMagnet::Result::Ready,"non_targetable physical pickup at beam tip");
        int cargoControllers=cargo->BodyPtr->core->Controllers.n_elems;
        for(int i=0;i<32;++i) {
            PhySys::BeamR(cargo,point.Translation,point.Rotation,false);
            need(TractorMagnet::Start(tractor,cargo)==TractorMagnet::Result::Ready,"native magnet controller starts without selection");
            need(TractorMagnet::GetTarget(tractor)==cargo->Id,"native controller owns the intended cargo");
            if(i%2) {
                Vector outsideRange=point.Translation;outsideRange.x+=200;
                PhySys::BeamR(cargo,outsideRange,point.Rotation,false);
                tractor.Update(.025f,0);
            } else TractorMagnet::Stop(tractor);
            need(!TractorMagnet::GetTarget(tractor) && cargo->BodyPtr->core->Controllers.n_elems==cargoControllers,
                 "manual and range release detach native controller safely");
        }
        std::puts("PASS: real fixed asteroid rejection and 32 movable non_targetable pickups with manual/range release");
        PhySys::BeamR(cargo,point.Translation,point.Rotation,false);
        train->set_power(1000);
        need(TractorMagnet::Start(tractor,cargo)==TractorMagnet::Result::Ready,"powered orientation hold starts");
        need(TractorMagnet::AlignSide(tractor),"native broadside alignment accepted");
        for(int i=0;i<240;++i) {PhySys::Update(1,.025f);tractor.Update(.025f,0);}
        Transform held;Vector minimum,maximum;
        need(TractorMagnet::GetHeldPose(tractor,held,minimum,maximum),"orientation hold survives finite torque and energy cost");
        need(frame(held).r.axes[2].dot({1,0,0})>.999,"container long axis turns across the cockpit");
        need((v(held.Translation)-v(point.Translation)).length()<.1,"turn does not translate the cargo");
        need(train->get_power()<1000 && train->get_power()>0,"native turn consumes rotational work");
        Matrix upside=point.Rotation;upside.E[0][0]=-1;upside.E[2][2]=-1;
        need(TractorMagnet::SetOrientation(tractor,upside),"native 180 degree orientation accepted");
        for(int i=0;i<240;++i) {PhySys::Update(1,.025f);tractor.Update(.025f,0);}
        need(TractorMagnet::GetHeldPose(tractor,held,minimum,maximum) && frame(held).r.axes[2].dot({0,0,-1})>.999,
             "native half-turn converges without a singularity");
        train->set_power(1000);
        PhySys::BeamR(train,{20,0,0},train->Orientation,false);
        for(int i=0;i<20;++i) {PhySys::Update(1,.025f);tractor.Update(.025f,0);}
        need(TractorMagnet::GetTarget(tractor)==cargo->Id && train->get_power()<999 && train->get_power()>0,
             "moving the load consumes energy on the native physics step");
        TractorMagnet::Stop(tractor);
        PhySys::BeamR(train,{0,0,0},train->Orientation,false);
        Transform returnPose;need(CargoLoading::Pose(cargo,returnPose),"pose before kinematic handoff");
        need(!CargoLoading::MoveInstalling(cargo,returnPose),"free cargo cannot be moved by installation helper");
        CargoLoading::SetInstalling(cargo,true);PhySys::SetCollisionState(cargo,false);
        need(TractorMagnet::CanGrab(tractor,cargo)==TractorMagnet::Result::Busy,"magnet cannot reclaim an installing container");
        auto* core=cargo->BodyPtr->core;
        for(float dt:{1.f/240,1.f/60,1.f/30})for(int step=0;step<40;++step) {
            // Simulate residual velocity and impulses pending at handoff. Three
            // placements before a physics step must not queue three corrections.
            core->Speed={12,-3,27};core->SpeedChange={3,7,-4};
            core->RotSpeed={.7f,.2f,-.5f};core->RotSpeedChange={.1f,-.3f,.6f};
            Transform commanded=native(T{rotation({std::sqrt(.5),0,std::sqrt(.5),0}),{300.+step,150,220}});
            for(int repeat=0;repeat<3;++repeat)need(CargoLoading::MoveInstalling(cargo,commanded),"kinematic cargo placement");
            need(v(core->Speed).length()==0 && v(core->SpeedChange).length()==0 &&
                v(core->RotSpeed).length()==0 && v(core->RotSpeedChange).length()==0,"handoff clears current and queued impulses");
            PhySys::Update(1,dt);
            Transform actual;need(CargoLoading::Pose(cargo,actual),"pose after native physics step");
            need((v(actual.Translation)-v(commanded.Translation)).length()<.01 &&
                orientationCosine(frame(actual).r,frame(commanded).r)>.99999,"native physics does not pull installing cargo back");
        }
        need(CargoLoading::MoveInstalling(cargo,returnPose),"restore cargo after kinematic check");
        CargoLoading::SetInstalling(cargo,false);PhySys::SetCollisionState(cargo,true);
        std::puts("PASS: native installation handoff clears residual/queued impulses at 30, 60 and 240 FPS; magnet stays detached");
        std::puts("PASS: native broadside/half-turn control with finite torque, rotation and translation energy");
        train->ObjectDb=nullptr;cargo->ObjectDb=nullptr;
    }
    trainVisibility(train);
    for(unsigned i=1;i<=40;++i) {
        CargoLoading::Slot s;need(CargoLoading::GetSlot(train,i,cargo,3,s),"all 40 empty slots accepted");
        need(s.body&&s.body->BodyPtr,"every slot resolves its physical wagon");
        double travel = (v(s.entry.Translation)-v(s.seated.Translation)).length();
        need(travel >= 2.99 && travel < 45, "short travel from wagon rim");
        Vector wagonMin, wagonMax, cargoMin, cargoMax;
        need(s.body->get_surface_extents(wagonMin,wagonMax)&&cargo->get_surface_extents(cargoMin,cargoMax), "real collision bounds for guides");
        Transform bodyPose;need(CargoLoading::Pose(s.body,bodyPose),"physical wagon frame");
        T local=frame(bodyPose).inverse()*frame(s.entry);
        double lower=1e30,upper=-1e30;
        for(int corner=0;corner<8;++corner) {
            double y=local.point({corner&1?cargoMax.x:cargoMin.x,corner&2?cargoMax.y:cargoMin.y,corner&4?cargoMax.z:cargoMin.z}).y;
            lower=(std::min)(lower,y);upper=(std::max)(upper,y);
        }
        double gap=i%2?lower-wagonMax.y:wagonMin.y-upper;
        need(gap>=2.99,"entry shell clears the actual upper/lower wagon rim");
        need(s.halfExtents.x>=12 && s.halfExtents.y>=8 && s.halfExtents.z>=12,"expanded container capture volume");
        if(i<=2)std::printf("Slot %u root %.3f %.3f %.3f, travel %.3f, gap %.3f; cargo bounds %.3f %.3f %.3f / %.3f %.3f %.3f\n",i,s.seated.Translation.x,s.seated.Translation.y,s.seated.Translation.z,travel,gap,cargoMin.x,cargoMin.y,cargoMin.z,cargoMax.x,cargoMax.y,cargoMax.z);
    }
    CargoLoading::Slot s;need(!CargoLoading::GetSlot(train,41,cargo,45,s),"invalid slot rejected");
    need(CargoLoading::GetSlot(train,5,cargo,3,s),"third wagon slot");
    double approachDistance=(v(s.entry.Translation)-v(s.seated.Translation)).length();
    CObject* wagon=s.body;need(wagon!=train,"non-root wagon ownership");
    Transform original;CargoLoading::Pose(wagon,original);T rotated=frame(original);rotated.r=rotation({.5,.5,.5,.5});
    Transform pose=native(rotated);PhySys::BeamR(wagon,pose.Translation,pose.Rotation,false);train->update_tree();
    need(CargoLoading::GetSlot(train,5,cargo,3,s),"articulated rotated wagon slot");
    Transform expectedMount=nativeMountPose(train,pod,"HpCargo05");
    need((v(s.entry.Translation)-v(s.seated.Translation)-rotated.r.axes[1]*approachDistance).length()<.002,"approach rotates with wagon");
    auto count=train->EquipManager.Size();
    need(!CargoLoading::Mount(train,5,cargo,10,10)&&train->EquipManager.Size()==count,"duplicate equipment IDs cannot lose cargo");
    CargoLoading::SetInstalling(cargo,true);need(CargoLoading::Installing(cargo),"magnet excluded during seating");
    need(CargoLoading::Mount(train,5,cargo,10,11),"native shell/content transaction");
    auto* mounted=CECargoPod::cast(train->EquipManager.FindByID(10));
    auto* contents=CECargo::cast(train->EquipManager.FindByID(11));
    need(mounted&&contents&&mounted->GetContents()==contents,"bidirectional cargo linkage");
    need(mounted->GetPhysicsOwner()->BodyPtr->core==wagon->BodyPtr->core,"collision attached to actual articulated wagon");
    std::printf("Mounted HP %.9g contents HP %.9g count %u\n",mounted->GetHitPoints(),contents->GetHitPoints(),contents->Count);
    need(mounted->GetHitPoints()==1234&&std::abs(contents->GetHitPoints()-72)<.001&&contents->Count==63,"shell HP, contents HP and units preserved");
    need(train->EquipManager.Size()==count+2,"exactly one shell and one contents entry");
    need(cargo->Units==63&&cargo->get_hit_pts()==1234,"caller retains original until commit verified");
    need(!CargoLoading::GetSlot(train,5,cargo,45,s),"occupied slot disappears");
    need(!CargoLoading::Mount(train,6,cargo,12,13),"committed loose object cannot duplicate cargo");
    Transform mountedPose=*reinterpret_cast<Transform const*>(DALib::Engine->GetInstanceTransform((void*)mounted->GetRootIndex()));
    need((v(mountedPose.Translation)-v(expectedMount.Translation)).length()<.01 &&
         orientationCosine(frame(mountedPose).r,frame(expectedMount).r)>.99999,"commit uses the original train attachment orientation");
    // Native ordinary tractor must never absorb a manually handled container.
    {
        Archetype::Tractor tractorArch;CETractor tractor(train,80,&tractorArch,false);
        need(tractor.VerifyTarget(cargo)==TractorNoContents,"ordinary tractor excludes managed cargo");
    }
    auto* other=loose(71003,pod,commodity);
    need(!CargoLoading::Mount(train,5,other,12,13),"another container cannot take an occupied slot");
    need(other->Units==63&&CargoLoading::Managed(other),"failed installation leaves free cargo intact");
    need(CargoLoading::Mount(train,6,other,12,13),"second container uses next free slot");
    cargo->Release();other->Release();
    need(!CargoLoading::Installing(nullptr),"deleted watcher safe");
    auto* reused=static_cast<CLoot*>(CObject::Alloc(CObject::ClassLoot));reused->Id=71002;
    need(!CargoLoading::Managed(reused),"reused object ID does not inherit management");reused->Release();
    CargoLoading::Clear();train->Release();
    minerTransfer(argv[1], pod, commodity, "Roid_Miner2", "ships/utility/mining/mining_with_panels.cmp", "roid_miner_ku_tgk", 28);
    auto* gasPod=new Archetype::CargoPod;
    gasPod->Nickname.Id=CreateID("cargopod_transparts");
    gasPod->DaArchetype.Value="Equipment/models/commodities/crates_old/pod_transparts.3db";
    gasPod->HpChild.Value="HpConnect";gasPod->Mass=0;gasPod->HitPts=5000;
    commodity->Nickname.Id = CreateID("comm_gas_balloons");
    minerTransfer(argv[1], gasPod, commodity, "gas_miner_old", "solar/dockable/gas_miner_b_lod.cmp", "gas_miner_old_li", 15);
    auto* scrapPod=new Archetype::CargoPod;
    scrapPod->Nickname.Id=CreateID("cargopod_refinedmats");
    scrapPod->DaArchetype.Value="Equipment/models/commodities/crates_old/pod_refinedmats.3db";
    scrapPod->HpChild.Value="HpConnect";scrapPod->Mass=0;scrapPod->HitPts=5000;
    commodity->Nickname.Id = CreateID("comm_scrap_metal");
    minerTransfer(argv[1], scrapPod, commodity, "mplatform", "solar/dockable/manufacturing_platform_lod.cmp", "mplatform_rh_debris", 8);
    CargoLoading::Clear();
    DALib::CloseData();DALib::OpenData(argv[2]);
    for (char const* name : {"comm_basic_water","comm_basic_consumer"}) {
        auto* supply=new Archetype::Commodity;
        INI_Reader reader;
        std::string source=std::string(argv[1])+"/EQUIPMENT/GENERATED/comm_equip.ini";
        need(reader.open(source.c_str(),false),"actual supply commodity definitions");
        bool found=false;
        while (reader.read_header()) {
            if (!reader.is_header("Commodity")) continue;
            bool selected=false;
            while (reader.read_value()) {
                if (reader.is_value("nickname")) selected=!_stricmp(reader.get_value_string(0),name);
                // The stand explicitly uses its rawmats shell. Retail automatic
                // loot/pod appearances require the full equipment DB and are not
                // involved in this manual transfer; retain the real commodity data.
                if (selected && !reader.is_value("pod_appearance") && !reader.is_value("loot_appearance"))
                    supply->read(reader);
            }
            if (selected) {found=true;break;}
        }
        need(found && supply->get_id()==CreateID(name),"actual water and consumer archetypes load");
        std::printf("CHECK: transport release/return with %s\n",name);
        transportSlots(pod,supply);
    }
    std::puts("PASS: current CMP/SUR, 40 slots, articulation, atomic mounts, ownership, health/count, occupancy, deletion and ID reuse");
}
