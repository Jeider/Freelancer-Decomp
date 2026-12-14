// Included by server_cargo_loading.cpp. A transient rear-intake test alongside
// the existing loading yard. All model names, supplies and path points are INI data.
struct DeliveryRules {
    bool enabled=false;
    unsigned carrier=0,receiver=0,shell=0,units=0;
    unsigned unloadLimit=5;
    std::array<unsigned,2> demandCommodity{},demandLimit{};
    float requestRange=1500;
    std::array<unsigned,4> commodities{};
    char hardpoint[64]{};
    V entry,mouth,finish,liftOffset,half;
    V secondBayOffset;
    unsigned bayCount=1;
    M entryRotation;
    float align=1.2f,travel=5,lift=1.5f;
    DeliveryRules() {
        if (!NomadConfigInt("CargoDeliveryTest","enabled",0)) return;
        auto id=[](char const* key) {
            char text[128]{};NomadConfigString("CargoDeliveryTest",key,"",text,sizeof(text));
            return *text ? CreateID(text) : 0u;
        };
        auto vector=[](char const* key,V& value,char const* fallback="") {
            char text[128]{};NomadConfigString("CargoDeliveryTest",key,fallback,text,sizeof(text));
            return std::sscanf(text,"%lf , %lf , %lf",&value.x,&value.y,&value.z)==3 && finite(value);
        };
        carrier=id("carrier");receiver=id("receiver");shell=id("shell");
        for(unsigned i=0;i<commodities.size();++i) {
            char key[32];std::snprintf(key,sizeof(key),"commodity_%u",i+1);commodities[i]=id(key);
        }
        demandCommodity={commodities[0],commodities[2]};
        for(unsigned i=0;i<2;++i) {
            char key[32];std::snprintf(key,sizeof(key),"receive_limit_%u",i+1);
            int limit=NomadConfigInt("CargoDeliveryTest",key,1);
            demandLimit[i]=limit>=0 && limit<=100000?unsigned(limit):0;
        }
        int unload=NomadConfigInt("CargoDeliveryTest","unload_limit",5);
        unloadLimit=unload>=0 && unload<=100000?unsigned(unload):0;
        requestRange=NomadConfigFloat("CargoDeliveryTest","request_range",1500);
        NomadConfigString("CargoDeliveryTest","hardpoint","",hardpoint,sizeof(hardpoint));
        int count=NomadConfigInt("CargoDeliveryTest","units_per_container",30);
        align=NomadConfigFloat("CargoDeliveryTest","align_seconds",1.2f);
        travel=NomadConfigFloat("CargoDeliveryTest","travel_seconds",5);
        lift=NomadConfigFloat("CargoDeliveryTest","lift_seconds",1.5f);
        float yaw=NomadConfigFloat("CargoDeliveryTest","entry_yaw",90);
        char second[128]{};
        NomadConfigString("CargoDeliveryTest","second_bay_offset","",second,sizeof(second));
        if (*second) bayCount=2;
        enabled=carrier && receiver && shell && *hardpoint && count>0 && count<=100000 &&
            std::all_of(commodities.begin(),commodities.end(),[](unsigned id){return id!=0;}) &&
            vector("entry",entry) && vector("mouth",mouth) && vector("finish",finish) && vector("capture_half_extents",half) &&
            vector("lift_offset",liftOffset,"0, 20, 0") && liftOffset.length()>1 &&
            (bayCount==1 || (vector("second_bay_offset",secondBayOffset) && secondBayOffset.length()>1)) &&
            half.x>0 && half.y>0 && half.z>0 && (entry-mouth).length()>1 && (mouth-finish).length()>1 &&
            std::isfinite(align) && align>=.2f && std::isfinite(travel) && travel>=.5f &&
            std::isfinite(lift) && lift>=.2f && std::isfinite(yaw) &&
            demandCommodity[0]!=demandCommodity[1] && std::isfinite(requestRange) && requestRange>0;
        if (enabled) {
            double angle=yaw*std::acos(-1.)/360;
            entryRotation=rotation({std::cos(angle),0,std::sin(angle),0});
        }
        units=enabled ? unsigned(count) : 0;
        if (!enabled) FDUMP(0x100002,"CARGO_DELIVERY invalid CargoDeliveryTest configuration; intake disabled");
    }
};
DeliveryRules const& deliveryRules() {static DeliveryRules rules;return rules;}
struct DeliveryBay {
    FSimpleWatcher receiver,active;
    unsigned owner=0;
    T startRelative;
    M orientation;
    Transform safePose;
    bool collision=true;
    float elapsed=0;
    unsigned commodity=0,units=0;
};
struct Delivery {
    std::array<DeliveryBay,2> bays;
    unsigned received=0,event=0;
    // Test receipts are reset with the yard, and are not an economy or a mission.
    std::map<unsigned,unsigned> supplies;
    struct Permission {
        FSimpleWatcher receiver;
        bool loading=false,unloading=false;
        unsigned removed=0;
    };
    std::map<unsigned,Permission> permissions;
    std::array<unsigned,2> fulfilled{};
};
Delivery& delivery() {static auto* state=new Delivery;return *state;}
unsigned reservedDelivery(unsigned commodity) {
    unsigned count=0;
    for (auto const& bay:delivery().bays) if (bay.units && bay.commodity==commodity) ++count;
    return count;
}
bool queryCargoService(CShip* player,CargoLoadingTest::Packet& p) {
    using CargoLoadingTest::ServiceResult;
    auto const& rules=deliveryRules();auto& state=delivery();
    if (!rules.enabled || p.serviceTarget!=rules.receiver || !player) return false;
    auto* wrapper=Server_LookupLiveObject(p.serviceTarget);
    auto* receiver=wrapper && wrapper->Object && wrapper->Object->ObjectClass==CObject::ClassSolar?
        static_cast<CEqObj*>(wrapper->Object):nullptr;
    Transform shipPose,receiverPose;
    if (!receiver || receiver->get_hit_pts()<=0 || receiver->PhysicsSystemId!=player->PhysicsSystemId ||
        !CargoLoading::Pose(receiver,receiverPose) || !CargoLoading::Pose(player,shipPose)) return false;
    p.service=1;
    p.serviceResult=(v(shipPose.Translation)-v(receiverPose.Translation)).length()>rules.requestRange?
        ServiceResult::OutOfRange:ServiceResult::Ready;
    if (player->get_hit_pts()<=0 || player->is_launching() || player->is_jumping() ||
        player->is_using_tradelane() || player->is_cruise_active()) p.serviceResult=ServiceResult::Unavailable;
    if (p.serviceResult==ServiceResult::Ready && p.command!=CargoLoadingTest::Command::ServiceQuery) {
        auto& permission=state.permissions[p.player];
        if (permission.receiver.get()!=receiver) {
            permission.loading=false;permission.unloading=false;permission.removed=0;
        }
        permission.receiver.watch(receiver);
        if (p.command==CargoLoadingTest::Command::RequestLoading) permission.loading=true;
        if (p.command==CargoLoadingTest::Command::RequestUnloading) permission.unloading=true;
        p.serviceResult=ServiceResult::Granted;
    }
    auto found=state.permissions.find(p.player);
    if (found!=state.permissions.end() && found->second.receiver.get()==receiver) {
        p.loadingGranted=found->second.loading;p.unloadingGranted=found->second.unloading;
        p.unloadRemaining=rules.unloadLimit-(std::min)(rules.unloadLimit,found->second.removed);
    } else p.unloadRemaining=rules.unloadLimit;
    for(unsigned i=0;i<2;++i) {
        p.demandCommodity[i]=rules.demandCommodity[i];p.demandReserved[i]=reservedDelivery(rules.demandCommodity[i]);
        unsigned used=state.fulfilled[i]+p.demandReserved[i];
        p.demandRemaining[i]=rules.demandLimit[i]-(std::min)(rules.demandLimit[i],used);
    }
    if (p.serviceResult==ServiceResult::Granted &&
        ((p.command==CargoLoadingTest::Command::RequestUnloading && !p.unloadRemaining) ||
         (p.command==CargoLoadingTest::Command::RequestLoading && !p.demandRemaining[0] && !p.demandRemaining[1])))
        p.serviceResult=ServiceResult::Complete;
    return true;
}
bool canReleaseCargo(unsigned player,CEqObj* source,CargoLoading::Pod const& pod) {
    if(routeOwnsYard())return routeCanRelease(source,pod);
    auto const& rules=deliveryRules();
    if (rules.enabled && source->Id==rules.receiver) {
        auto found=delivery().permissions.find(player);
        return pod.shell && pod.shell->get_id()==rules.shell && found!=delivery().permissions.end() &&
            found->second.receiver.get()==source && found->second.unloading && found->second.removed<rules.unloadLimit;
    }
    for (auto const& vehicle:yard().vehicles) if (vehicle.owner==player && carrier(vehicle)==source) return true;
    return false;
}
void releasedCargo(unsigned player,CEqObj* source) {
    if (source->Id!=deliveryRules().receiver) return;
    auto found=delivery().permissions.find(player);
    if (found!=delivery().permissions.end() && found->second.receiver.get()==source) ++found->second.removed;
}

bool seedDelivery(State& s, SubObjectID::EquipIdMaker& ids) {
    auto const& rules=deliveryRules();
    if (!rules.enabled || s.vehicleArch!=rules.carrier) return true;
    auto const& mounts=CargoLoading::Settings(s.vehicleArch).mounts;
    if (mounts.size()!=rules.commodities.size() ||
        !dynamic_cast<Archetype::CargoPod*>(Archetype::GetEquipment(rules.shell))) return false;
    for(unsigned i=0;i<rules.commodities.size();++i) {
        auto* commodity=Archetype::GetEquipment(rules.commodities[i]);
        if (!commodity || commodity->get_class_type()!=Archetype::AClassCommodity) return false;
        CacheString hp={StringAlloc(mounts[i].hardpoint.c_str(),false)};
        for (auto const& item:s.vehicle.Equipment.Items)
            if (item.get_hardpoint().Value && _stricmp(item.get_hardpoint().Value,hp.Value)==0) return false;
        EquipDesc pod;pod.set_id(ids.CreateEquipID());pod.set_arch_id(rules.shell);
        pod.set_hardpoint(hp);pod.set_equipped(1);pod.set_count(1);pod.set_status(1);
        s.vehicle.Equipment.Items.push_back(pod);
        EquipDesc contents;contents.set_id(ids.CreateEquipID());contents.set_arch_id(commodity->get_id());
        contents.set_hardpoint(hp);contents.set_equipped(0);contents.set_count(rules.units);contents.set_status(1);
        s.vehicle.Equipment.Items.push_back(contents);
    }
    return true;
}

bool deliveryFrame(CEqObj* receiver,T& result,unsigned bay=0) {
    if (!receiver || !receiver->BodyPtr || receiver->get_hit_pts()<=0) return false;
    long owner=-1;HardpointInfo hp;Transform pose;
    if (!FindHardpoint_PS(receiver->EngineInstanceId,deliveryRules().hardpoint,owner,hp) ||
        !CargoLoading::Pose(receiver,pose)) return false;
    Transform local;local.Translation=hp.Position;local.Rotation=hp.Orient;
    result=frame(pose)*frame(local);
    if (bay==1) result.p=result.point(deliveryRules().secondBayOffset);
    return finite(result.p);
}

void cancelDelivery(DeliveryBay& d) {
    if (auto* cargo=loot(d.active)) {
        if (cargo->BodyPtr) {
            CargoLoading::MoveInstalling(cargo,d.safePose);
            PhySys::SetCollisionState(cargo,d.collision);
        }
        CargoLoading::SetInstalling(cargo,false);
    }
    d.active.watch(nullptr);d.receiver.watch(nullptr);
    d.owner=0;d.elapsed=0;d.commodity=0;d.units=0;
}
void resetDelivery() {
    auto& state=delivery();
    for (auto& bay:state.bays) cancelDelivery(bay);
    state.received=0;state.event=0;state.supplies.clear();state.permissions.clear();state.fulfilled={};
}

void advanceDeliveries(CShip* player,CargoLoadingTest::Packet& p) {
    auto const& rules=deliveryRules();auto& state=delivery();
    if (!rules.enabled || !player) return;
    for (unsigned index=0;index<rules.bayCount;++index) {
        auto& bay=state.bays[index];
        if (!bay.units || bay.owner!=p.player) continue;
        auto* cargo=loot(bay.active);
        auto* receiver=static_cast<CEqObj*>(bay.receiver.get());
        auto* wrapper=Server_LookupLiveObject(rules.receiver);
        T anchor;
        if (!cargo || cargo->get_hit_pts()<=0 || !receiver || !wrapper || wrapper->Object!=receiver ||
            receiver->PhysicsSystemId!=player->PhysicsSystemId || !deliveryFrame(receiver,anchor,index) ||
            !cargo->ContentsArch || cargo->ContentsArch->get_id()!=bay.commodity || cargo->Units!=bay.units) {
            cancelDelivery(bay);++state.event;p.status=Status::Cancelled;continue;
        }
        // The miner owns a captured container. Moving it no longer occupies the
        // player's magnet, even while the player handles cargo in the other bay.
        bay.elapsed+=p.dt;
        T local=deliveryPose(bay.startRelative,bay.orientation,rules.entry,rules.mouth,rules.finish,rules.liftOffset,
                             bay.elapsed,rules.align,rules.travel,rules.lift);
        bay.safePose=native(anchor*T{bay.orientation,rules.entry});
        if (!CargoLoading::MoveInstalling(cargo,native(anchor*local))) {
            cancelDelivery(bay);++state.event;p.status=Status::Cancelled;continue;
        }
        if (bay.elapsed<rules.align+rules.travel+rules.lift) continue;
        unsigned id=cargo->Id,commodity=bay.commodity,units=bay.units;
        if (pub::SpaceObj::Destroy(id,DESTROY_NORMAL)!=0) {
            cancelDelivery(bay);++state.event;p.status=Status::Cancelled;continue;
        }
        CargoLoading::Forget(id);bay.active.watch(nullptr);bay.receiver.watch(nullptr);
        bay.owner=0;bay.elapsed=0;bay.commodity=0;bay.units=0;
        state.supplies[commodity]+=units;
        for (unsigned i=0;i<2;++i) if (rules.demandCommodity[i]==commodity) ++state.fulfilled[i];
        ++state.received;++state.event;
        p.status=Status::Delivered;p.deliveredCommodity=commodity;p.deliveredUnits=units;
        FDUMP(0x100002,"CARGO_DELIVERY received receiver=%u bay=%u commodity=%u units=%u containers=%u",rules.receiver,index+1,commodity,units,state.received);
    }
    p.delivered=state.received;p.event=state.event;
}

bool tickDelivery(CShip* player,CargoLoadingTest::Packet& p) {
    auto const& rules=deliveryRules();auto& state=delivery();
    if (!rules.enabled) return false;
    if (p.suspended || !player || player->get_hit_pts()<=0 || player->is_launching() ||
        player->is_jumping() || player->is_using_tradelane() || player->is_cruise_active()) return false;
    CLoot* cargo=nullptr;auto* tractor=holding(player,cargo);
    if (!tractor || !cargo || CargoLoading::Installing(cargo)) return false;
    auto* wrapper=Server_LookupLiveObject(rules.receiver);
    auto* receiver=wrapper && wrapper->Object && wrapper->Object->ObjectClass==CObject::ClassSolar ?
        static_cast<CEqObj*>(wrapper->Object) : nullptr;
    T base;Transform pose;
    bool valid=receiver && receiver->PhysicsSystemId==player->PhysicsSystemId &&
        deliveryFrame(receiver,base) && CargoLoading::Pose(cargo,pose) && cargo->get_hit_pts()>0;
    if (!valid) return false;
    auto permission=state.permissions.find(p.player);
    if (permission==state.permissions.end() || permission->second.receiver.get()!=receiver || !permission->second.loading) return false;
    unsigned demand=2;
    if (cargo->ContentsArch) for(unsigned i=0;i<2;++i)
        if (rules.demandCommodity[i]==cargo->ContentsArch->get_id()) demand=i;
    bool accepted=demand<2 && cargo->Units==rules.units &&
        state.fulfilled[demand]+reservedDelivery(rules.demandCommodity[demand])<rules.demandLimit[demand];
    T anchors[2],entries[2];float distances[2]{};
    unsigned selected=rules.bayCount;
    for (unsigned i=0;i<rules.bayCount;++i) {
        anchors[i]=base;
        if (i==1) anchors[i].p=base.point(rules.secondBayOffset);
        entries[i]=anchors[i]*T{rules.entryRotation,rules.entry};
        T reversed=entries[i]*halfTurn();
        if(orientationCosine(frame(pose).r,reversed.r)>orientationCosine(frame(pose).r,entries[i].r))entries[i].r=reversed.r;
        distances[i]=float((frame(pose).p-entries[i].p).length());
        if (!state.bays[i].units && (selected==rules.bayCount || distances[i]<distances[selected])) selected=i;
    }
    if (selected==rules.bayCount) return false;
    auto& d=state.bays[selected];T const& anchor=anchors[selected];T const& entry=entries[selected];
    float distance=distances[selected];
    if (distance>100) return false;
    // A rejected order cannot take precedence over returning cargo to a carrier.
    // A carrier ready to seat also wins over a nearby, but not yet reached, inlet.
    for(auto const& vehicle:yard().vehicles)for(unsigned i=1;i<=40;++i) {
        CargoLoading::Slot slot;
        if (!CargoLoading::GetSlot(carrier(vehicle),i,cargo,vehicle.rules.height,slot)) continue;
        float mountDistance=float((v(slot.entry.Translation)-frame(pose).p).length());
        bool ready=inside(frame(slot.entry),frame(pose).p,v(slot.halfExtents));
        if (ready || mountDistance<distance || (!accepted && mountDistance<250)) return false;
    }
    p.delivery=1;p.source=receiver->Id;p.delivered=state.received;
    p.event=state.event;for(auto const& vehicle:yard().vehicles)p.event+=vehicle.event;
    V path[]={rules.entry,rules.mouth,rules.finish,rules.finish+rules.liftOffset};
    for(unsigned i=0;i<4;++i)p.deliveryPath[i]=native(anchor.point(path[i]));
    describeCargo(p,cargo,pose);
    CargoLoading::Slot slot;slot.entry=native(entry);slot.seated=slot.entry;slot.halfExtents=native(rules.half);
    // The intake aligns the container after capture, whatever its approach angle.
    bool ready=accepted && inside(entry,frame(pose).p,rules.half);
    zone(p,selected+1,slot,distance,ready);
    // Keep both free mouths visible; movement arrows follow the nearest one.
    for (unsigned i=0;i<rules.bayCount;++i) if(i!=selected && !state.bays[i].units) {
        CargoLoading::Slot other;other.entry=native(entries[i]);other.seated=other.entry;other.halfExtents=native(rules.half);
        zone(p,i+1,other,distances[i],false);
    }
    p.status=accepted?Status::Carry:Status::DeliveryRejected;
    if (!ready) return true;
    d.startRelative=anchor.inverse()*frame(pose);d.orientation=(anchor.inverse()*entry).r;
    d.commodity=cargo->ContentsArch->get_id();d.units=cargo->Units;
    d.safePose=slot.entry;d.collision=PhySys::GetCollisionState(cargo);d.elapsed=0;
    d.active.watch(cargo);d.receiver.watch(receiver);d.owner=p.player;
    ++state.event;++p.event;
    TractorMagnet::Stop(*tractor);CargoLoading::SetInstalling(cargo,true);
    PhySys::SetCollisionState(cargo,false);
    CargoLoading::MoveInstalling(cargo,pose);
    p.status=Status::Delivering;p.cargo=0;p.zoneCount=0;
    return true;
}
