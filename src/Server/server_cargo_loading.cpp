#include "cargo_loading_bridge.h"
#include "cargo_loading.h"
#include "solar_satellite.h"
#include "cargo_loading_ids.h"
#include "server_cargo_loading.h"
#include "player_ship_transfer.h"
#include "common_universe.h"
#include "../Common/cargo_loading_native.h"
#include "../Common/common_train.h"
#include "server_cobject.h"
#include "server_gameobject.h"
#include "server_sysdb.h"
#include "server_createinfo.h"
#include "common_id.h"
#include "common_cequip.h"
#include "common_physys.h"
#include "tractor_magnet.h"
#include "nomad_config.h"
#include "cargo_route_bridge.h"
#include "cargo_route_config.h"
#include "cargo_route_catalog.h"
#include "cargo_route_history.h"
#include "trade_access.h"
#include "cargo_route_save.h"
#include "train_courier_bridge.h"
#include "readfile.h"
#include <algorithm>
#include <memory>
#include <vector>
#include <array>
#include <map>
#include <cstdio>
#include <cstring>
#include <io.h>

extern "C" int __cdecl PlayerShipTransferBridge(PlayerShipTransfer::Packet* packet);

namespace {
using namespace CargoLoadingMath;
using CargoLoadingTest::Status;
struct Rules {
    float height=3,mass=100,align=1.2f,descend=.6f,returnClearance=10;
    void read() {
        auto get=[](char const* key,float fallback,float lo,float hi) {
            float x=NomadConfigFloat("CargoLoadingTest",key,fallback);
            return std::isfinite(x)?float(clamp(x,lo,hi)):fallback;
        };
        height=get("rim_clearance",3,2.5f,20);mass=get("container_mass",100,1,10000);
        align=get("align_seconds",1.2f,.5f,10);descend=get("snap_seconds",.6f,.2f,3);
        returnClearance=get("return_clearance",10,0,1000);
    }
};
struct State {
    unsigned revision=0,system=0,mounted=0,event=0,total=0;
    bool attempted=false;
    FSimpleWatcher locomotive,carrier,boarding,active,player,source;
    std::vector<FSimpleWatcher> loose;
    std::vector<CargoLoading::Pod> detached;
    Rules rules;
    Dwell releaseDwell;
    unsigned slot=0;
    float elapsed=0;
    bool collision=true;
    T startRelative;
    Transform returnPose;
    Vector returnVelocity;
    Status status=Status::Idle;
    unsigned owner=0, vehicleArch=0, onboard=0;
    bool leaving=false, parkingPending=false, parkedCoupled=true;
    ShipCacheRecord vehicle;
    Transform parkedPose;
};
struct Yard {
    std::array<State,3> vehicles;
    unsigned count=0,revision=0,selected=0,boardingTarget=0;
    bool attempted=false;
    bool hasOrigin=false;
    Transform origin;
};
Yard& yard() {static auto* value=new Yard;return *value;}
void resetDelivery();
bool seedDelivery(State& s, SubObjectID::EquipIdMaker& ids);
bool canReleaseCargo(unsigned player,CEqObj* source,CargoLoading::Pod const& pod);
void releasedCargo(unsigned player,CEqObj* source);
bool routeOwnsYard();
bool routeCanRelease(CEqObj* source,CargoLoading::Pod const& pod);
void routeReleased(CEqObj* source,CargoLoading::Pod const& pod,CLoot* cargo);
bool routeStartMount(CLoot* cargo,unsigned slot);
void routeMounted(CLoot* cargo,unsigned slot);
void routeCancelled(CLoot* cargo);
CShip* ship(FSimpleWatcher const& w) {
    auto* o=w.get();return o&&o->ObjectClass==CObject::ClassShip?static_cast<CShip*>(o):nullptr;
}
CLoot* loot(FSimpleWatcher const& w) {
    auto* o=w.get();return o&&o->ObjectClass==CObject::ClassLoot?static_cast<CLoot*>(o):nullptr;
}
CEqObj* carrier(State const& s) {
    if(s.onboard && !CargoLoading::Settings(s.vehicleArch).trailer)return ship(s.player);
    auto* o=s.carrier.get();
    return o && (o->ObjectClass==CObject::ClassShip || o->ObjectClass==CObject::ClassSolar) ? static_cast<CEqObj*>(o) : nullptr;
}
CEqObj* boarding(State const& s) {
    return static_cast<CEqObj*>(s.boarding.get());
}
CShip* playerShip(unsigned player) {
    unsigned id=0;if(pub::Player::GetShip(player,id)!=0)return nullptr;
    auto* o=Server_LookupLiveObject(id);
    return o&&o->Object&&o->Object->ObjectClass==CObject::ClassShip?static_cast<CShip*>(o->Object):nullptr;
}
void vanish(FSimpleWatcher& watcher) {
    auto* o=watcher.get();if(!o)return;
    auto id=o->Id;auto* wrapper=Server_LookupLiveObject(id);
    if(wrapper&&wrapper->Object==o) {
        bool managed = o->ObjectClass==CObject::ClassLoot && CargoLoading::Managed(o);
        pub::SpaceObj::Destroy(id,DESTROY_NORMAL);
        if(managed)CargoLoading::Forget(id);
    }
    watcher.watch(nullptr);
}
void velocity(CObject* o,Vector const& desired) {
    PhySys::AddToVelocity(o,native(v(desired)-v(PhySys::GetVelocity(o))));
    PhySys::AddToAngularVelocityOS(o,native(-v(PhySys::GetAngularVelocityOS(o))));
}
void cancel(State& s) {
    if(auto* c=loot(s.active)) {
        CargoLoading::Slot slot;
        if(CargoLoading::GetSlot(carrier(s),s.slot,c,s.rules.height,slot)) {
            s.returnPose=slot.entry;s.returnVelocity=slot.velocity;
        }
        // The last clear approach remains usable if the wagon was destroyed or
        // the slot became occupied during seating. Never re-enable inside it.
        if(c->BodyPtr) {
            CargoLoading::MoveInstalling(c,s.returnPose);
            velocity(c,s.returnVelocity);
            PhySys::SetCollisionState(c,s.collision);
        }
        CargoLoading::SetInstalling(c,false);
        if(routeOwnsYard())routeCancelled(c);
        s.status=Status::Cancelled;++s.event;
    }
    s.active.watch(nullptr);s.slot=0;s.elapsed=0;
}
void cleanup(State& s,bool restore) {
    cancel(s);
    for(auto& c:s.loose)vanish(c);
    if(auto* loco=ship(s.locomotive))CmnTrain::Uncouple(loco);
    vanish(s.boarding);vanish(s.carrier);vanish(s.locomotive);s.player.watch(nullptr);
    // The stand is transient. Restore its source only after every transferred
    // copy has gone; a dead/unloaded source is never resurrected.
    if (auto* source = restore ? s.source.get() : nullptr)
        for (auto const& pod : s.detached)
            if (!CargoLoading::RestorePod(static_cast<CEqObj*>(source), pod))
                FDUMP(0x100001, "CARGO_LOADING could not restore source=%u pod=%hu", source->Id, pod.equipment);
    s.source.watch(nullptr);s.loose.clear();s.detached.clear();s.releaseDwell.reset();
    s.mounted=0;s.total=0;s.owner=0;s.vehicleArch=0;s.onboard=0;
    s.leaving=false;s.parkingPending=false;s.parkedCoupled=true;s.vehicle=ShipCacheRecord();
}
void clearYard() {
    resetDelivery();
    auto& y=yard();bool restore=true;
    for(auto& s:y.vehicles)restore&=s.onboard==0;
    // Remove all destination copies before restoring any source pods.
    for(auto& s:y.vehicles) {
        cancel(s);
        for(auto& c:s.loose)vanish(c);
        if(auto* loco=ship(s.locomotive))CmnTrain::Uncouple(loco);
        vanish(s.boarding);vanish(s.carrier);vanish(s.locomotive);
    }
    for(auto& s:y.vehicles){cleanup(s,restore);s.event=0;s.status=Status::Idle;s.system=0;}
    // vanish() forgets only this fleet's cargo. Other systems may still hold loose pods.
    y.count=0;y.selected=0;y.boardingTarget=0;y.attempted=false;y.hasOrigin=false;
}
CEqObj* cargoSource(StarSystem* world, CShip* player)
{
    CEqObj* nearest = nullptr;
    double distance = 2000;
    for (auto* node = world->Solars.Head; node; node = node->Next)
    {
        auto* wrapper = node->Data;
        if (!wrapper || wrapper->is_destroyed()) continue;
        auto* source = static_cast<CEqObj*>(wrapper->cobj());
        if (!source) continue;
        double candidate = (v(source->WorldPosition) - v(player->WorldPosition)).length();
        if (candidate >= distance) continue;
        CEquipTraverser walk(EquipTypeCargoPod);
        for (auto* item = source->EquipManager.Traverse(walk); item; item = source->EquipManager.Traverse(walk))
        {
            CargoLoading::Pod pod;
            if (!CargoLoading::ReadPod(source, item->GetID(), pod)) continue;
            nearest = source;
            distance = candidate;
            break;
        }
    }
    return nearest;
}
CLoot* spawnCargo(float mass, StarSystem* world, FLootRecord& request)
{
    CargoLoading::Prepare(request.Id, mass);
    world->create_loot(0, 4, &request, 1);
    auto* wrapper = Server_LookupLiveObject(request.Id);
    auto* object = wrapper && wrapper->Object && wrapper->Object->ObjectClass == CObject::ClassLoot ?
        static_cast<CLoot*>(wrapper->Object) : nullptr;
    if (!CargoLoading::Bind(object))
    {
        if (object) pub::SpaceObj::Destroy(request.Id, DESTROY_NORMAL);
        CargoLoading::Forget(request.Id);
        return nullptr;
    }
    return object;
}
CLoot* spawnCargo(State& s, StarSystem* world, FLootRecord& request) {
    return spawnCargo(s.rules.mass,world,request);
}
CShip* spawnShip(StarSystem* world,CShip* player,unsigned playerId,unsigned nickname,T const& pose,unsigned nameIds=0,unsigned loadout=0) {
    auto* arch=Archetype::GetShip(nickname);if(!arch)return nullptr;
    FShipCreateRequest r;r.EquipStateData=nullptr;r.MarkPlayerId=playerId;
    r.ObjId=CFLIDMaker::GetInstance()->AllocateObjectID();r.ArchetypeNickname=arch->Nickname.Id;
    Transform p=native(pose);r.Position=p.Translation;Server_MatrixToQuat(r.Orientation,p.Rotation);
    r.Velocity={0,0,0};r.HitPts=-1;
    if(loadout) {
        EquipDescVector equipment;
        if(pub::GetLoadout(equipment,loadout)!=0)return nullptr;
        for(auto* item=equipment.Begin;item!=equipment.End;++item) {
            EquipDesc copy(*item);
            copy.set_id(r.EquipIds.CreateEquipID());
            r.Equipment.add_equipment_item(copy,false);
        }
    }
    FmtStr name,empty;name.begin_mad_lib(nameIds?nameIds:arch->IdsName);name.end_mad_lib();int rep=-1;
    if(pub::Reputation::Alloc(rep,empty,name)!=0)return nullptr;
    pub::Reputation::SetAttitude(rep,player->VibeId,1);pub::Reputation::SetAttitude(player->VibeId,rep,1);
    r.VibeGroupId=rep;arch->get_undamaged_collision_group_list(r.CollisionGroups);
    auto* made=world->create_ship(r);
    if(!made){pub::Reputation::Free(rep);return nullptr;}
    return made->Object&&made->Object->ObjectClass==CObject::ClassShip?static_cast<CShip*>(made->Object):nullptr;
}
#include "cargo_transport.inl"

bool spawn(State& s,CShip* player,unsigned playerId,char const* vehicle,float side) {
    s.owner=playerId;
    s.player.watch(player);
    auto const& current= CargoLoading::Settings(player->get_archetype()->get_id());
    if(current.boardingSolar) {
        // A save made while driving retains the personal ship in ShipCache.
        s.vehicleArch=player->get_archetype()->get_id();s.onboard=player->Id;
        return true;
    }
    s.vehicleArch=*vehicle?CreateID(vehicle):0;
    bool longTrain=!s.vehicleArch || CargoLoading::Settings(s.vehicleArch).trailer;
    auto* world=SysDB_LookupSystem(player->PhysicsSystemId);
    auto* pod=dynamic_cast<Archetype::CargoPod*>(Archetype::GetEquipment(CreateID("cargopod_rawmats")));
    auto* commodity=Archetype::GetEquipment(CreateID("comm_roid_gold"));
    if(!world||!pod||!commodity||!CFLIDMaker::GetInstance())return false;
    Transform p;if(!CargoLoading::Pose(player,p))return false;
    T head;
    auto* source = cargoSource(world, player);
    if (source)
    {
        Transform minerPose;
        if (!CargoLoading::Pose(source, minerPose)) return false;
        head = frame(minerPose);
        head.p = head.point({0, -150, longTrain?-430.:0.});
        s.source.watch(source);
        CEquipTraverser walk(EquipTypeCargoPod);
        for (auto* item = source->EquipManager.Traverse(walk); item; item = source->EquipManager.Traverse(walk))
        {
            CargoLoading::Pod data;
            if (CargoLoading::ReadPod(source, item->GetID(), data)) ++s.total;
        }
    }
    else
    {
        auto& y=yard();
        if(!y.hasOrigin) {
            Vector center;
            if(pub::SpaceObj::GetEmptyPos(player->PhysicsSystemId,p,1500.f,700.f,pub::SpaceObj::POS_SEL_3D_VOLUME,center)!=0)return false;
            y.origin=p;y.origin.Translation=center;y.hasOrigin=true;
        }
        head=frame(y.origin);head.p=head.point({0,0,longTrain?-430.:0.});
        s.total=3;
    }
    head.p=head.point({side,0,0});
    T tail=head;
    if(s.vehicleArch) {
        if(!prepareTransport(s,player,head))return false;
    } else {
        auto* loco=spawnShip(world,player,playerId,CreateID("ge_train_loco_player"),head);
        s.locomotive.watch(loco);if(!loco)return false;
        tail.p=tail.point({0,0,25.37048});
        auto* wagons=spawnShip(world,player,playerId,CreateID("ge_train_wagons"),tail,CargoLoadingIds::Wagons);
        s.carrier.watch(wagons);if(!wagons)return false;
        if(CmnTrain::Couple(loco,wagons)!=1)return false;
    }
    if (s.source.get()) return true;
    for(unsigned i=0;i<3;++i) {
        FLootRecord r={};r.Id=CFLIDMaker::GetInstance()->AllocateObjectID();
        r.Arch=pod;r.HitPts=pod->HitPts;r.ContentsArch=commodity;
        r.ContentsHitPts=commodity->HitPts;r.Count=63;r.Field_0x18=playerId;
        // Put the free pods beside the first few wagons, clear of all rails.
        r.Position=native(tail.point({100,75,25.+i*65.}));r.Orientation=p.Rotation;
        r.Velocity={0,0,0};r.AngularVelocity={0,0,0};r.Field_0x68=0;
        auto* object=spawnCargo(s,world,r);
        if(!object)return false;
        s.loose.emplace_back(object);
    }
    return true;
}
void releaseCargo(State& s, CShip* player, CargoLoadingTest::Packet& packet)
{
    CEqObj* source = nullptr;
    auto* tractor = CETractor::cast(player->EquipManager.FindByID(packet.magnet));
    if (!tractor ||
        TractorMagnet::CanUse(*tractor) != TractorMagnet::Result::Ready || TractorMagnet::GetTarget(*tractor))
    {
        s.releaseDwell.reset();
        if (s.status == Status::Releasing) s.status = Status::Idle;
        return;
    }
    auto const& settings = TractorMagnet::GetSettings(*tractor->TractorArch());
    CargoLoading::Pod pod;
    Vector point = TractorMagnet::GetPoint(*tractor, true).Translation;
    double nearest = settings.captureRadius;
    auto consider = [&](CEqObj* candidate) {
        if (!candidate || candidate->OwnerPlayer || candidate->PhysicsSystemId != player->PhysicsSystemId) return;
        // A locked neighbour must not obscure an eligible pod inside the same capture radius.
        CEquipTraverser walk(EquipTypeCargoPod);
        for (auto* item = candidate->EquipManager.Traverse(walk); item; item = candidate->EquipManager.Traverse(walk)) {
            CargoLoading::Pod found;
            if (!CargoLoading::ReadPod(candidate, item->GetID(), found)) continue;
            V local = frame(found.pose).inverse().point(v(point));
            V closest{clamp(local.x,found.minimum.x,found.maximum.x),
                      clamp(local.y,found.minimum.y,found.maximum.y),
                      clamp(local.z,found.minimum.z,found.maximum.z)};
            double distance = (local-closest).length();
            if (distance > nearest || !canReleaseCargo(packet.player,candidate,found)) continue;
            nearest=distance;source=candidate;pod=found;
        }
    };
    consider(static_cast<CEqObj*>(s.source.get()));
    for (auto const& vehicle : yard().vehicles) consider(carrier(vehicle));
    if (!source)
    {
        s.releaseDwell.reset();
        if (s.status == Status::Releasing) s.status = Status::Idle;
        return;
    }
    // Permission was checked before the dwell; no selected target is needed.
    packet.cargo = source->Id;
    packet.cargoPose = pod.pose;
    packet.cargoMin = pod.minimum;
    packet.cargoMax = pod.maximum;
    s.status = Status::Releasing;
    if (!s.releaseDwell.update(source->Id, pod.equipment, true, packet.dt, .3)) return;
    s.releaseDwell.reset();
    auto* world = SysDB_LookupSystem(player->PhysicsSystemId);
    if (!world || !CFLIDMaker::GetInstance()) return;
    FLootRecord r = {};
    r.Id = CFLIDMaker::GetInstance()->AllocateObjectID();
    r.Arch = pod.shell;r.HitPts = pod.shellHealth;
    r.ContentsArch = pod.commodity;r.ContentsHitPts = pod.contentsHealth;r.Count = pod.count;
    r.Field_0x18 = packet.player;r.bMission = pod.mission;
    r.Position = pod.pose.Translation;r.Orientation = pod.pose.Rotation;r.Velocity = pod.velocity;
    auto* cargo = spawnCargo(s, world, r);
    if (!cargo) return;
    bool allowed = canReleaseCargo(packet.player,source,pod);
    auto result = allowed ? TractorMagnet::Start(*tractor, cargo) : TractorMagnet::Result::Busy;
    if (result != TractorMagnet::Result::Ready || !CargoLoading::ReleasePod(source, pod, cargo))
    {
        FDUMP(0x100001, "CARGO_LOADING release failed source=%u pod=%hu allowed=%u magnet=%u",
              source->Id, pod.equipment, unsigned(allowed), unsigned(result));
        TractorMagnet::Stop(*tractor);
        pub::SpaceObj::Destroy(r.Id, DESTROY_NORMAL);
        CargoLoading::Forget(r.Id);
        return;
    }
    releasedCargo(packet.player,source);
    if(routeOwnsYard())routeReleased(source,pod,cargo);
    // Only the persistent miner is restored when the transient stand is reset.
    // Test transports and their remaining equipment are removed as a whole.
    if (!routeOwnsYard() && source == s.source.get()) s.detached.push_back(pod);
    s.loose.emplace_back(cargo);
    packet.cargo = cargo->Id;
    s.status = Status::Released;++s.event;
    FDUMP(0x100002, "CARGO_LOADING released source=%u pod=%hu cargo=%u units=%u", source->Id, pod.equipment, cargo->Id, pod.count);
}
CETractor* holding(CShip* player,CLoot*& cargo) {
    CEquipTraverser walk(EquipTypeTractor);
    for(auto* item=player->EquipManager.Traverse(walk);item;item=player->EquipManager.Traverse(walk)) {
        auto* t=CETractor::cast(item);if(!t)continue;
        unsigned id=TractorMagnet::GetTarget(*t);if(!id)continue;
        auto* o=Server_LookupLiveObject(id);
        if(o&&o->Object&&o->Object->ObjectClass==CObject::ClassLoot) {
            auto* c=static_cast<CLoot*>(o->Object);
            if(CargoLoading::Managed(c) && !SolarSatellite::isGenerator(c->container_arch())){cargo=c;return t;}
        }
    }
    return nullptr;
}
void zone(CargoLoadingTest::Packet& p,unsigned index,CargoLoading::Slot const& slot,float distance,bool ready) {
    if(p.zoneCount>=3)return;
    auto& z=p.zones[p.zoneCount++];z.slot=index;z.seated=slot.seated;z.entry=slot.entry;
    z.halfExtents=slot.halfExtents;z.distance=distance;z.highlighted=p.zoneCount==1;z.ready=ready;
}
void describeCargo(CargoLoadingTest::Packet& packet, CLoot* cargo, Transform const& pose)
{
    if (!cargo->get_surface_extents(packet.cargoMin, packet.cargoMax)) return;
    packet.cargo = cargo->Id;
    packet.cargoPose = pose;
}
#include "cargo_delivery.inl"
bool cargoEquipmentIds(State const& s,CEqObj* target,unsigned short& podId,unsigned short& contentsId) {
    podId=contentsId=0;
    for(unsigned id=1;id<=0xffff;++id) {
        auto candidate=static_cast<unsigned short>(id);
        if(target->EquipManager.FindByID(candidate) || vehicleEquipmentId(s,id))continue;
        if(!podId)podId=candidate;
        else {
            contentsId=candidate;
            return true;
        }
    }
    return false;
}

void tick(State& s,CShip* player,CargoLoadingTest::Packet& p) {
    float dt=p.dt;
    bool usable=player&&!p.suspended&&player==s.player.get()&&player->PhysicsSystemId==s.system&&
        player->get_hit_pts()>0&&!player->is_launching()&&!player->is_jumping()&&!player->is_using_tradelane()&&!player->is_cruise_active();
    auto* carrier=::carrier(s);
    if(!usable||!carrier||carrier->get_hit_pts()<=0) {cancel(s);s.releaseDwell.reset();return;}
    if(auto* c=loot(s.active)) {
        CargoLoading::Slot slot;Transform current;
        if(c->get_hit_pts()<=0||!CargoLoading::GetSlot(carrier,s.slot,c,s.rules.height,slot)||
           !CargoLoading::Pose(c,current)||!c->BodyPtr||
           (v(slot.entry.Translation)-v(player->WorldPosition)).length()>2500) {cancel(s);return;}
        s.elapsed+=dt;
        s.returnPose=slot.entry;s.returnVelocity=slot.velocity;
        T entry=frame(slot.entry),pose;
        if(s.elapsed<s.rules.align) {
            pose=blend(entry*s.startRelative,entry,s.elapsed/s.rules.align);s.status=Status::Aligning;
        } else {
            pose=blend(entry,frame(slot.seated),(s.elapsed-s.rules.align)/s.rules.descend);s.status=Status::Seating;
        }
        Transform result=native(pose);
        if(!CargoLoading::MoveInstalling(c,result)){cancel(s);return;}
        describeCargo(p, c, result);
        zone(p,s.slot,slot,0,true);
        if(s.elapsed<s.rules.align+s.rules.descend)return;
        if(carrier->OwnerPlayer){cancel(s);return;}
        unsigned short podId=0,contentsId=0;
        if(!cargoEquipmentIds(s,carrier,podId,contentsId)){cancel(s);return;}
        if(!CargoLoading::Mount(carrier,s.slot,c,podId,contentsId)) {cancel(s);return;}
        if(routeOwnsYard())routeMounted(c,s.slot);
        // Removal is silent, only after the two native equipment entries exist.
        unsigned id=c->Id;pub::SpaceObj::Destroy(id,DESTROY_NORMAL);CargoLoading::Forget(id);
        s.active.watch(nullptr);s.slot=0;s.elapsed=0;
        ++s.mounted;++s.event;s.status=Status::Mounted;p.zoneCount=0;p.cargo=0;
        FDUMP(0x100002,"CARGO_LOADING mounted carrier=%u pod=%hu contents=%hu total=%u",carrier->Id,podId,contentsId,s.mounted);
        return;
    }
    // A deleted watched cargo releases its reservation on the next update.
    if(s.slot){s.slot=0;s.elapsed=0;s.status=Status::Cancelled;++s.event;}
    CLoot* cargo=nullptr;auto* tractor=holding(player,cargo);
    if(!tractor){releaseCargo(s,player,p);return;}
    s.releaseDwell.reset();
    s.status=Status::Carry;
    Transform pose;if(!CargoLoading::Pose(cargo,pose))return;
    describeCargo(p, cargo, pose);
    struct Candidate {unsigned index;CargoLoading::Slot slot;float distance;};
    std::vector<Candidate> candidates;
    for(unsigned i=1;i<=40;++i) {
        CargoLoading::Slot slot;if(!CargoLoading::GetSlot(carrier,i,cargo,s.rules.height,slot))continue;
        float distance=float((v(pose.Translation)-v(slot.entry.Translation)).length());
        if(distance<250)candidates.push_back({i,slot,distance});
    }
    std::sort(candidates.begin(),candidates.end(),[](Candidate const& a,Candidate const& b){return a.distance<b.distance;});
    if(candidates.empty())return;
    auto const& best=candidates.front();
    bool ready=inside(frame(best.slot.entry),v(pose.Translation),v(best.slot.halfExtents));
    s.status=ready?Status::Accepting:Status::Carry;
    for(auto const& c:candidates)zone(p,c.index,c.slot,c.distance,ready&&c.index==best.index);
    if(!ready)return;
    if(routeOwnsYard() && !routeStartMount(cargo,best.index))return;
    s.startRelative=frame(best.slot.entry).inverse()*frame(pose);s.slot=best.index;
    s.elapsed=0;s.collision=PhySys::GetCollisionState(cargo);
    s.returnPose=best.slot.entry;s.returnVelocity=best.slot.velocity;
    TractorMagnet::Stop(*tractor);CargoLoading::SetInstalling(cargo,true);
    s.active.watch(cargo);PhySys::SetCollisionState(cargo,false);
    CargoLoading::MoveInstalling(cargo,pose);
    s.status=Status::Aligning;++s.event;
}
#include "cargo_route_runtime.inl"
}

#include "solar_satellite.inl"

extern "C" __declspec(dllexport) int __cdecl CargoRouteBridge(CargoRoute::Packet* p) {
    if(!p || p->size!=sizeof(*p) || p->version!=5 || !SinglePlayer())return 0;
    return routeDispatch(*p);
}

bool CargoRouteSystemSwitch(unsigned player, unsigned system, bool arriving) {
    auto& r=routeRuntime();
    if(r.owner!=player)return true;
    if(!arriving && r.saved.fleet.inTransit)return false;
    CargoRoute::Packet packet;
    packet.player=player;
    packet.system=system;
    packet.command=arriving?CargoRoute::Command::JumpEnd:CargoRoute::Command::JumpBegin;
    return routeDispatch(packet)!=0;
}

extern "C" __declspec(dllexport) int __cdecl CargoLoadingTestBridge(CargoLoadingTest::Packet* p) {
    if(!p||p->size!=sizeof(*p)||p->version!=8||!SinglePlayer())return 0;
    if(p->command==CargoLoadingTest::Command::Contacts) {
        p->contactCount=0;
        auto* player=playerShip(p->player);if(!player)return 1;
        for(auto const& s:yard().vehicles) {
            auto* parked=boarding(s);
            if(s.owner==p->player && parked && parked->get_hit_pts()>0 &&
               parked->PhysicsSystemId==player->PhysicsSystemId)
                p->contacts[p->contactCount++]=parked->Id;
        }
        return 1;
    }
    if(routeOwnsYard())return routeCargoTick(*p);
    auto& y=yard();p->zoneCount=0;p->cargo=0;
    if(p->reset){clearYard();return 1;}
    if(!NomadConfigInt("CargoLoadingTest","enabled",0))return 0;
    auto* player=playerShip(p->player);if(!player||!player->PhysicsSystemId)return 0;
    if (p->command==CargoLoadingTest::Command::ServiceQuery ||
        p->command==CargoLoadingTest::Command::RequestLoading || p->command==CargoLoadingTest::Command::RequestUnloading)
        return queryCargoService(player,*p)?1:0;
    State* aboard=nullptr;
    for(auto& s:y.vehicles)if(s.owner==p->player && s.onboard==player->Id)aboard=&s;
    p->onboard=aboard!=nullptr;p->canLeave=aboard && canLeaveTransport(*aboard,player);
    if(p->command==CargoLoadingTest::Command::Query) {
        p->canBoard=0;
        for(auto& s:y.vehicles) {
            auto* parked=boarding(s);
            if(!aboard && s.owner==p->player && !s.active.get() && parked &&
               p->carrier==parked->Id && parked->get_hit_pts()>0 && parked->PhysicsSystemId==player->PhysicsSystemId) {
                p->canBoard=1;y.boardingTarget=parked->Id;
            }
        }
        return 1;
    }
    if(p->command==CargoLoadingTest::Command::Leave) {
        p->canLeave=aboard && leaveTransport(*aboard,player);return 1;
    }
    if(!std::isfinite(p->dt)||p->dt<=0||p->dt>.2f)return 0;
    if(y.revision!=p->revision||!y.attempted) {
        clearYard();y.revision=p->revision;
        if(p->suspended||player->is_launching()||player->is_jumping())return 0;
        char vehicle[64];NomadConfigString("CargoLoadingTest","vehicle","",vehicle,sizeof(vehicle));
        bool all=_stricmp(vehicle,"all")==0;
        // A loaded save already owns one vehicle. Do not clone it three times.
        if(CargoLoading::Settings(player->get_archetype()->get_id()).boardingSolar)all=false;
        y.count=all?3:1;y.attempted=true;
        char const* variants[]={"ge_train_test_player","ge_transport_player","ge_large_transport_player"};
        float sides[]={0,-250,250};
        for(unsigned i=0;i<y.count;++i) {
            auto& s=y.vehicles[i];s.system=player->PhysicsSystemId;s.rules.read();
            if(!spawn(s,player,p->player,all?variants[i]:vehicle,all?sides[i]:0)) {
                clearYard();y.attempted=true;p->status=Status::Failed;
                FDUMP(0x100001,"CARGO_LOADING yard spawn failed");return 1;
            }
        }
    }
    if(!y.count)return 0;
    advanceDeliveries(player,*p);
    aboard=nullptr;
    for(auto& s:y.vehicles)if(s.onboard==player->Id)aboard=&s;
    if(aboard) {
        aboard->system=player->PhysicsSystemId;
        p->onboard=1;p->canLeave=canLeaveTransport(*aboard,player);
        return 1;
    }
    if(player->PhysicsSystemId!=y.vehicles[y.selected].system){clearYard();return 0;}
    for(auto& s:y.vehicles)if(s.parkingPending)parkTransport(s,player);
    auto& selected=y.vehicles[y.selected];
    CargoLoading::UpdateReturnBlocks(selected.rules.height,selected.rules.returnClearance);
    p->carrier=selected.carrier.get()?selected.carrier.get()->Id:0;
    if (tickDelivery(player,*p)) return 1;
    // One source/one cargo transaction per frame. Choose the destination by its
    // actual free mount, not the centre of a long train or a selected target.
    unsigned chosen=y.selected;bool installing=false;
    for(unsigned i=0;i<y.count;++i)if(y.vehicles[i].active.get()){chosen=i;installing=true;break;}
    CLoot* cargo=nullptr;
    if(!installing && holding(player,cargo)) {
        Transform pose;
        if(CargoLoading::Pose(cargo,pose)) {
            double nearest=1e30;
            for(unsigned i=0;i<y.count;++i)for(unsigned slot=1;slot<=40;++slot) {
                CargoLoading::Slot mount;
                if(!CargoLoading::GetSlot(carrier(y.vehicles[i]),slot,cargo,y.vehicles[i].rules.height,mount))continue;
                double distance=(v(pose.Translation)-v(mount.entry.Translation)).length();
                if(distance<nearest){nearest=distance;chosen=i;}
            }
        }
    }
    for(unsigned i=0;i<y.count;++i)if(i!=chosen)y.vehicles[i].releaseDwell.reset();
    y.selected=chosen;auto& s=y.vehicles[chosen];
    tick(s,player,*p);
    p->locomotive=s.locomotive.get()?s.locomotive.get()->Id:0;p->carrier=s.carrier.get()?s.carrier.get()->Id:0;
    p->loose=0;p->mounted=0;p->event=0;
    for(auto const& other:y.vehicles) {
        p->mounted+=other.mounted;p->event+=other.event;
        for(auto const& w:other.loose)if(w.get()&&w.get()->get_hit_pts()>0)++p->loose;
    }
    p->status=s.status;p->source=s.source.get()?s.source.get()->Id:0;p->total=s.total;
    p->event+=delivery().event;p->delivered=delivery().received;
    return 1;
}

State* transferVehicle(PlayerShipTransfer::Packet const& p) {
    auto& y=yard();
    if(!p.returning && !p.anchor && !p.base)return nullptr;
    unsigned anchor=p.anchor?p.anchor:y.boardingTarget;
    for(auto& s:y.vehicles) {
        if(p.returning) {if(s.onboard && s.onboard==p.source)return &s;}
        else if(auto* parked=boarding(s)) {
            if(!p.anchor && p.base!=parked->DockingBaseId)continue;
            if(anchor==parked->Id || (!anchor && y.count==1 && p.base==parked->DockingBaseId))return &s;
        }
    }
    return nullptr;
}
bool CargoLoadingTrailer(CShip const* locomotive, unsigned& trailer) {
    if (!locomotive) return false;
    trailer=0;
    for (auto const& s : yard().vehicles) {
        if (s.onboard != locomotive->Id || !CargoLoading::Settings(s.vehicleArch).trailer) continue;
        auto* wagons = ship(s.carrier);
        trailer = wagons ? wagons->Id : 0;
        return true;
    }
    // Reserve ownership before routeRestoreVehicles has recreated the wagons.
    // The HUD may query between loading the save and the first mission tick.
    return routeOwnsYard() && locomotive->OwnerPlayer==routeRuntime().owner;
}
void CargoLoadingDestroyed(unsigned id) {
    auto& r=routeRuntime();
    if(!r.owner || !id)return;
    auto& s=yard().vehicles[0];
    if(s.boarding.get() && s.boarding.get()->Id==id)routeRemoveVehicle("train");
    else if(ship(s.carrier) && ship(s.carrier)->Id==id)routeRemoveVehicle("wagon");
    else for(auto const& entry:r.boxes) {
        if(entry.second.get() && entry.second.get()->Id==id) {
            r.saved.lose(entry.first);
            return;
        }
    }
}
bool CargoRouteProtectHull(CShip* locomotive,float& hitpoints) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    if(!r.owner || !locomotive || s.onboard!=locomotive->Id || locomotive->OwnerPlayer!=r.owner)return false;
    r.critical=true;r.saved.fleet.evacuating=true;
    hitpoints=locomotive->get_max_hit_pts()*.05f;return true;
}
bool CargoRoutePrepareSave(unsigned player) {
    auto& r=routeRuntime();if(r.owner!=player)return true;
    routeCapture();r.snapshot.clear();
    if(!CargoRoute::saveSnapshot(r.saved,r.history,r.snapshot)) {
        FDUMP(0x100001,"CargoRoute: save refused before opening file, player=%u stage=%u",player,r.saved.stage);
        r.snapshot.clear();return false;
    }
    return true;
}
CargoServiceAnimation CargoRouteAnimation() {
    auto& r=routeRuntime();
    auto* port=r.config.animatedService(r.saved);
    if(!r.owner || r.critical || !port)return {};
    return {CreateID(port->object.c_str()),port->serviceStart.c_str(),port->serviceEnd.c_str()};
}
void CargoRouteAnimate(float dt) {
    // Terminal motion uses the simulation clock, not the one-second mission heartbeat.
    if(!std::isfinite(dt) || dt<=0)return;
    auto& r=routeRuntime();
    if(!r.owner || !yard().count || r.saved.fleet.inTransit || r.critical ||
       r.saved.outcome!=CargoRoute::Outcome::Active)return;
    auto* player=playerShip(r.owner);
    if(!player || !player->BodyPtr || player->is_launching() || player->is_jumping())return;
    routeAdvanceDispatches(player,dt);
    routeAdvanceIntakes(player,dt);
}
int CargoLoadingShipTransfer(PlayerShipTransfer::Packet* p,int phase) {
    using PlayerShipTransfer::Purpose;
    auto* selected=transferVehicle(*p);
    if(!selected)return PlayerShipTransfer::CargoTransfer(p->purpose)?0:-1;
    auto& s=*selected;auto* parked=boarding(s);
    bool boarding=parked && !p->returning;
    if((!routeOwnsYard() && !NomadConfigInt("CargoLoadingTest","enabled",0)) || p->player!=s.owner || !s.vehicleArch)return 0;
    auto* player=playerShip(p->player);
    if(!player)return 0;
    if(phase==2) {
        if(s.leaving && routeRuntime().pendingChoice.ship)TradeShipyard::cancelExchange();
        s.leaving=false;
        return 1;
    }
    if(phase==3) {
        if(p->returning)if(auto* old=ship(s.player)) {
            s.parkedCoupled=ship(s.carrier) && CmnTrain::Trailer(old)==ship(s.carrier);
            CmnTrain::Uncouple(old);
        }
        return 1;
    }
    if(phase==0) {
        if(p->returning) {
            if(s.onboard!=player->Id || p->purpose!=Purpose::CargoLeave || !CargoLoading::Pose(player,s.parkedPose))return 0;
            snapshotTransport(player,s.vehicleArch,s.vehicle);
        } else {
            for(auto const& other:yard().vehicles)if(other.onboard)return 0;
            if(routeOwnsYard() && (!routeRuntime().configured || !routeRuntime().saved.licensed()))return 0;
            if(!boarding || s.active.get() || parked->get_hit_pts()<=0 ||
               parked->PhysicsSystemId!=player->PhysicsSystemId || !CargoLoading::Pose(parked,s.parkedPose))return 0;
            p->purpose=Purpose::CargoBoard;p->anchor=parked->Id;p->base=parked->DockingBaseId;
            boardingTransport(s,parked,p->ship);
        }
        p->position=s.parkedPose.Translation;p->orientation=s.parkedPose.Rotation;
        return 1;
    }
    if(phase!=1)return 0;
    yard().boardingTarget=0;
    for(auto& other:yard().vehicles)other.player.watch(player);
    s.leaving=false;
    if(p->returning) {
        s.onboard=0;s.parkingPending=true;
        if(!routeRuntime().pendingChoice.ship)parkTransport(s,player);
    } else {
        vanish(s.boarding);s.onboard=player->Id;
        if(s.parkedCoupled && CargoLoading::Settings(s.vehicleArch).trailer) {
            if(auto* wagons=ship(s.carrier)) {
                if(!CmnTrain::RestoreCoupling(player,wagons))
                    FDUMP(0x100001,"Cargo: coupling failed, ship=%u wagon=%u",player->Id,wagons->Id);
            }
        }
    }
    s.releaseDwell.reset();
    if(routeOwnsYard())routeTransferred(s,p->returning);
    return 1;
}
