// Included by server_cargo_loading.cpp. The route owns durable records; the yard
// supplies the existing boarding and physical mounting operations for one train.
extern "C" int __cdecl TrainCourierBridge(TrainCourier::Packet* packet);

struct RouteRuntime {
    CargoRoute::Config config;
    CargoRoute::State saved;
    bool configured=false, attempted=false, restoring=false, jumpArrived=false, critical=false, restoreControl=false;
    unsigned owner=0;
    std::map<unsigned,FSimpleWatcher> boxes;
    std::set<unsigned> observedBoxes;
    std::map<std::string,FSimpleWatcher> preparedSources;
    std::string snapshot;
};
RouteRuntime& routeRuntime() {static auto* value=new RouteRuntime;return *value;}
bool routeOwnsYard() {return routeRuntime().owner!=0;}
V routeVector(std::array<float,3> const& a) {return {a[0],a[1],a[2]};}
T routePose(CargoRoute::Pose const& saved) {
    Transform pose;
    pose.Translation=native(routeVector(saved.position));
    for(unsigned row=0;row<3;++row)for(unsigned col=0;col<3;++col)
        pose.Rotation.E[row][col]=saved.rotation[row*3+col];
    return frame(pose);
}
void routePose(CargoRoute::Pose& saved,T const& value) {
    Transform pose=native(value);
    saved.position={pose.Translation.x,pose.Translation.y,pose.Translation.z};
    for(unsigned row=0;row<3;++row)for(unsigned col=0;col<3;++col)
        saved.rotation[row*3+col]=pose.Rotation.E[row][col];
}
M routeRotation(std::array<float,3> const& degrees) {
    double k=std::acos(-1.)/360;
    M x=rotation({std::cos(degrees[0]*k),std::sin(degrees[0]*k),0,0});
    M y=rotation({std::cos(degrees[1]*k),0,std::sin(degrees[1]*k),0});
    M z=rotation({std::cos(degrees[2]*k),0,0,std::sin(degrees[2]*k)});
    return (T{z,{}}*T{y,{}}*T{x,{}}).r;
}
CEqObj* routeObject(unsigned id) {
    auto* live=Server_LookupLiveObject(id);
    if(!live || !live->Object)return nullptr;
    auto* o=live->Object;
    return o->ObjectClass==CObject::ClassShip || o->ObjectClass==CObject::ClassSolar?static_cast<CEqObj*>(o):nullptr;
}
CEqObj* routeObject(std::string const& name) {return routeObject(CreateID(name.c_str()));}
bool routeConfigure() {
    auto& r=routeRuntime();
    if(r.attempted)return r.configured;
    r.attempted=true;
    if(!pub::GetDataPath())return false;
    char directory[260]{},path[520]{};
    pub::GetDataPath()->GetFileSysPath(directory,sizeof(directory));
    std::snprintf(path,sizeof(path),"%s\\MISSIONS\\CargoRoute\\route.ini",directory);
    INI_Reader reader;
    r.configured=reader.open(path,false) && r.config.read(reader);
    if(r.configured)for(auto const& lot:r.config.route.lots) {
        auto* commodity=dynamic_cast<Archetype::Commodity*>(Archetype::GetEquipment(CreateID(lot.commodity.c_str())));
        if(!commodity || !commodity->get_pod_appearance()) {
            FDUMP(0x100001,"CargoRoute: commodity %s has no pod_appearance",lot.commodity.c_str());
            r.configured=false;
            break;
        }
    }
    return r.configured;
}

bool routeResolveModels(CargoRoute::State& restored) {
    // Work on the loaded snapshot before replacing any live mission objects.
    for(auto& box:restored.boxes) {
        auto* commodity=dynamic_cast<Archetype::Commodity*>(Archetype::GetEquipment(CreateID(box.commodity.c_str())));
        auto* shell=commodity?commodity->get_pod_appearance():nullptr;
        if(!shell)return false;
        // Version 1 saves from the prototype named one shell for every commodity.
        // Preserve its damage fraction when changing that shell to pod_appearance.
        if(!box.shell.empty()) {
            auto* previous=dynamic_cast<Archetype::CargoPod*>(Archetype::GetEquipment(CreateID(box.shell.c_str())));
            if(!previous || previous->HitPts<=0)return false;
            if(box.location!=CargoRoute::Location::Pending)
                box.shellHealth=box.shellHealth/previous->HitPts*shell->HitPts;
            box.shell.clear();
        }
        if(box.location==CargoRoute::Location::Carrier) {
            bool found=false;
            for(auto& vehicle:restored.vehicles)if(vehicle.name==box.carrier)
                for(auto& item:vehicle.equipment)if(item.mounted && item.hardpoint==box.hardpoint) {
                    auto* previous=dynamic_cast<Archetype::CargoPod*>(Archetype::GetEquipment(item.archetype));
                    if(!previous)return false;
                    item.archetype=shell->get_id();
                    box.shellHealth=item.health*shell->HitPts;
                    found=true;
                }
            if(!found)return false;
        }
    }
    return true;
}
bool routeFrame(CargoRoute::Port const& port,T& out) {
    auto* object=routeObject(port.object);
    Transform pose;
    if(!object || object->get_hit_pts()<=0 || !CargoLoading::Pose(object,pose))return false;
    out=frame(pose);
    if(!port.hardpoint.empty()) {
        long owner=-1;HardpointInfo hp;
        if(!FindHardpoint_PS(object->EngineInstanceId,port.hardpoint.c_str(),owner,hp))return false;
        Transform local;local.Translation=hp.Position;local.Rotation=hp.Orient;
        out=out*frame(local);
    }
    return true;
}

bool routeInRange(CargoRoute::Port const& port,CShip const* player) {
    auto* terminal=routeObject(port.object);
    if(!player || !terminal || terminal->get_hit_pts()<=0 ||
        terminal->PhysicsSystemId!=player->PhysicsSystemId ||
        CreateID(port.system.c_str())!=player->PhysicsSystemId)return false;
    return (v(player->WorldPosition)-v(terminal->WorldPosition)).length()<=500.;
}
CargoRoute::Box* routeBox(CLoot* cargo) {
    if(!cargo)return nullptr;
    auto& r=routeRuntime();
    for(auto const& entry:r.boxes)if(entry.second.get()==cargo)return r.saved.find(entry.first);
    return nullptr;
}
CargoRoute::Box* routePod(CEqObj* source,CargoLoading::Pod const& pod) {
    if(!source || !pod.hardpoint.Value)return nullptr;
    auto& r=routeRuntime();
    for(auto& box:r.saved.boxes) {
        if(box.location==CargoRoute::Location::Source && box.sourceHardpoint==pod.hardpoint.Value) {
            auto* port=r.config.port(box.source);
            if(port && source->Id==CreateID(port->object.c_str()))return &box;
        }
        if(box.location==CargoRoute::Location::Carrier && box.hardpoint==pod.hardpoint.Value &&
            source==carrier(yard().vehicles[0]))return &box;
    }
    return nullptr;
}
bool routeCanRelease(CEqObj* source,CargoLoading::Pod const& pod) {
    auto* box=routePod(source,pod);if(!box)return false;
    auto const& state=routeRuntime().saved;
    if(state.outcome!=CargoRoute::Outcome::Active)return false;
    return box->location==CargoRoute::Location::Carrier ||
        (state.serviceActive && state.inspected && state.pickupGranted && box->source==state.terminal);
}
void routeReleased(CEqObj* source,CargoLoading::Pod const& pod,CLoot* cargo) {
    auto* box=routePod(source,pod);if(!box)return;
    auto& r=routeRuntime();
    auto* system=Universe::get_system(source->PhysicsSystemId);
    box->system=system?system->GetNickname():"";
    box->appearance=source->get_archetype()->get_id();
    box->appearanceShip=source->ObjectClass==CObject::ClassShip;
    box->shellHealth=pod.shellHealth;box->contentsHealth=pod.contentsHealth;
    routePose(box->pose,frame(pod.pose));
    if(r.saved.release(box->id)) {
        r.boxes[box->id].watch(cargo);r.observedBoxes.insert(box->id);
        // The source is addressed by its configured object name, never its archetype.
        if(auto* port=r.config.port(box->source))if(source->Id==CreateID(port->object.c_str()))box->returnCarrier=port->object;
    }
}
bool routeStartMount(CLoot* cargo,unsigned slot) {
    auto* box=routeBox(cargo);if(!box)return false;
    box->returnBlocked=CargoLoading::ReturnBlocked(cargo);
    char hp[32];std::snprintf(hp,sizeof(hp),"HpCargo%02u",slot);
    return routeRuntime().saved.startMount(box->id,"wagon",hp);
}
void routeMounted(CLoot* cargo,unsigned) {
    auto* box=routeBox(cargo);if(!box)return;
    routeRuntime().saved.finishMount(box->id);
    routeRuntime().boxes[box->id].watch(nullptr);
    routeRuntime().observedBoxes.erase(box->id);
}
void routeCancelled(CLoot* cargo) {
    auto* box=routeBox(cargo);if(!box || box->location!=CargoRoute::Location::Mounting)return;
    box->location=CargoRoute::Location::Loose;box->carrier.clear();box->hardpoint.clear();box->progress=0;
}
bool routeReadPod(CEqObj* object,std::string const& hardpoint,CargoLoading::Pod& pod) {
    if(!object)return false;
    CEquipTraverser walk(EquipTypeCargoPod);
    for(auto* item=object->EquipManager.Traverse(walk);item;item=object->EquipManager.Traverse(walk))
        if(CargoLoading::ReadPod(object,item->GetID(),pod) && pod.hardpoint.Value &&
            _stricmp(pod.hardpoint.Value,hardpoint.c_str())==0)return true;
    return false;
}
CLoot* routeSpawn(CargoRoute::Box const& box,CShip* player) {
    auto* world=SysDB_LookupSystem(CreateID(box.system.c_str()));
    auto* commodity=Archetype::GetEquipment(CreateID(box.commodity.c_str()));
    auto* shell=commodity?commodity->get_pod_appearance():nullptr;
    if(!world || !shell || !commodity || !player || !CFLIDMaker::GetInstance())return nullptr;
    FLootRecord request={};request.Id=CFLIDMaker::GetInstance()->AllocateObjectID();
    request.Arch=shell;request.HitPts=box.shellHealth;request.ContentsArch=commodity;
    request.ContentsHitPts=box.contentsHealth;request.Count=box.units;request.Field_0x18=routeRuntime().owner;
    Transform pose=native(routePose(box.pose));request.Position=pose.Translation;request.Orientation=pose.Rotation;
    request.Velocity=native(routeVector(box.pose.velocity));request.AngularVelocity=native(routeVector(box.pose.angularVelocity));
    State spawnState;spawnState.rules.mass=box.mass;
    auto* cargo=spawnCargo(spawnState,world,request);
    if(cargo) {
        Archetype::Root* appearance=nullptr;
        if(box.appearance)appearance=box.appearanceShip?static_cast<Archetype::Root*>(Archetype::GetShip(box.appearance)):
            static_cast<Archetype::Root*>(Archetype::GetSolar(box.appearance));
        CEqObj* blocked=nullptr;
        if(box.returnBlocked)blocked=box.returnCarrier=="wagon"?carrier(yard().vehicles[0]):routeObject(box.returnCarrier);
        CargoLoading::RestoreLoose(cargo,appearance,blocked);
        routeRuntime().boxes[box.id].watch(cargo);
        routeRuntime().observedBoxes.insert(box.id);
        yard().vehicles[0].loose.emplace_back(cargo);
    }
    return cargo;
}

bool routePrepareSource(CargoRoute::Port const& port,CShip* player) {
    auto& r=routeRuntime();auto* source=routeObject(port.object);
    if(!source)return false;
    if(r.preparedSources[port.nickname].get()==source)return true;
    std::vector<CargoRoute::Box*> boxes;
    for(auto& box:r.saved.boxes)if(box.source==port.nickname)boxes.push_back(&box);
    if(boxes.empty())return true;
    T anchor;if(!routeFrame(port,anchor))return false;
    if(!port.sourceHardpoints.empty()) {
        if(port.sourceHardpoints.size()!=boxes.size())return false;
        std::vector<CargoLoading::Pod> originals(boxes.size());
        std::vector<bool> present(boxes.size());
        // Validate the entire source before changing any of its equipment.
        for(unsigned i=0;i<boxes.size();++i) {
            present[i]=routeReadPod(source,port.sourceHardpoints[i],originals[i]);
            if(!present[i] && !boxes[i]->original.replaced)return false;
        }
        std::vector<CargoLoading::Pod> replacements=originals;
        unsigned candidate=1;
        for(unsigned i=0;i<boxes.size();++i) {
            auto& box=*boxes[i];auto& pod=replacements[i];
            pod.commodity=Archetype::GetEquipment(CreateID(box.commodity.c_str()));pod.count=box.units;
            pod.shell=pod.commodity?pod.commodity->get_pod_appearance():nullptr;
            if(!pod.shell || !pod.commodity)return false;
            pod.hardpoint={StringAlloc(port.sourceHardpoints[i].c_str(),false)};
            if(!present[i]) {
                // Reserve distinct free IDs for all missing source parts before mutation.
                while(candidate<65535 && source->EquipManager.FindByID(static_cast<unsigned short>(candidate)))++candidate;
                if(candidate>=65535)return false;
                pod.equipment=static_cast<unsigned short>(candidate++);
                while(candidate<65535 && source->EquipManager.FindByID(static_cast<unsigned short>(candidate)))++candidate;
                if(candidate>=65535)return false;
                pod.contents=static_cast<unsigned short>(candidate++);
            }
            pod.shellHealth=box.original.replaced?box.shellHealth:pod.shell->HitPts;
            pod.contentsHealth=box.original.replaced?box.contentsHealth:pod.commodity->HitPts;
        }
        unsigned changed=0;
        for(;changed<boxes.size();++changed) {
            auto location=boxes[changed]->location;
            bool needed=location==CargoRoute::Location::Pending || location==CargoRoute::Location::Source;
            bool success=present[changed]?CargoLoading::ReplacePod(source,originals[changed],needed?&replacements[changed]:nullptr):
                (!needed || CargoLoading::RestorePod(source,replacements[changed]));
            if(!success)break;
        }
        if(changed!=boxes.size()) {
            for(unsigned i=0;i<changed;++i) {
                CargoLoading::Pod current;
                if(routeReadPod(source,port.sourceHardpoints[i],current))CargoLoading::ReplacePod(source,current,present[i]?&originals[i]:nullptr);
                else if(present[i])CargoLoading::RestorePod(source,originals[i]);
            }
            return false;
        }
        for(unsigned i=0;i<boxes.size();++i) {
            auto& box=*boxes[i];auto const& original=originals[i];
            if(!box.original.replaced) {
                box.original={true,original.shell->get_id(),original.commodity->get_id(),
                    original.count,original.shellHealth,original.contentsHealth};
                box.shellHealth=replacements[i].shellHealth;box.contentsHealth=replacements[i].contentsHealth;
            }
            box.sourceHardpoint=port.sourceHardpoints[i];
            if(box.location==CargoRoute::Location::Pending)box.location=CargoRoute::Location::Source;
            if(box.location==CargoRoute::Location::Source)box.system=port.system;
        }
    } else {
        for(unsigned i=0;i<boxes.size();++i) {
            auto& box=*boxes[i];
            if(box.location!=CargoRoute::Location::Pending && box.location!=CargoRoute::Location::Source)continue;
            if(box.location==CargoRoute::Location::Pending) {
                auto* commodity=Archetype::GetEquipment(CreateID(box.commodity.c_str()));
                auto* shell=commodity?commodity->get_pod_appearance():nullptr;
                if(!shell || !commodity)return false;
                box.shellHealth=shell->HitPts;box.contentsHealth=commodity->HitPts;
                box.location=CargoRoute::Location::Source;box.system=port.system;
                box.sourceHardpoint="dispatch_"+std::to_string(i+1);
                T pose=anchor;V offset=routeVector(port.dispatch);
                offset.x+=double(i%4)*port.sourceSpacing;offset.y+=double(i/4)*port.sourceSpacing;
                pose.p=anchor.point(offset);routePose(box.pose,pose);
            }
            if(!r.boxes[box.id].get()) {
                auto* cargo=routeSpawn(box,player);if(!cargo)return false;
                CargoLoading::SetInstalling(cargo,true);
                CargoLoading::MoveInstalling(cargo,native(routePose(box.pose)));
            }
        }
    }
    r.preparedSources[port.nickname].watch(source);return true;
}

void routeCapture() {
    auto& r=routeRuntime();if(!yard().count)return;
    auto& s=yard().vehicles[0];auto* player=playerShip(r.owner);
    if(r.saved.inTransit)return;
    for(auto& box:r.saved.boxes) {
        if(auto* cargo=loot(r.boxes[box.id])) {
            box.shellHealth=cargo->get_hit_pts();box.contentsHealth=cargo->ContentsHitPts;
            if(box.location==CargoRoute::Location::Loose || box.location==CargoRoute::Location::Source) {
                Transform pose;if(CargoLoading::Pose(cargo,pose))routePose(box.pose,frame(pose));
                Vector linear=PhySys::GetVelocity(cargo),angular=PhySys::GetAngularVelocityOS(cargo);
                box.pose.velocity={linear.x,linear.y,linear.z};box.pose.angularVelocity={angular.x,angular.y,angular.z};
                box.returnBlocked=CargoLoading::ReturnBlocked(cargo);
            } else if(box.location==CargoRoute::Location::Mounting && s.active.get()==cargo) {
                CargoLoading::Slot slot;
                if(CargoLoading::GetSlot(carrier(s),s.slot,cargo,s.rules.height,slot))
                    routePose(box.pose,frame(slot.entry)*s.startRelative);
                box.progress=float(clamp(s.elapsed/(s.rules.align+s.rules.descend),0,1));
            }
        } else if(box.location==CargoRoute::Location::Carrier) {
            CargoLoading::Pod pod;
            if(routeReadPod(carrier(s),box.hardpoint,pod)) {
                box.shellHealth=pod.shellHealth;box.contentsHealth=pod.contentsHealth;
            }
        }
    }
    if(!r.restoreControl)r.saved.heldBox=0;
    if(player && !r.restoreControl) {
        CLoot* cargo=nullptr;
        if(holding(player,cargo))if(auto* box=routeBox(cargo)) {
            r.saved.heldBox=box->id;r.saved.magnetEnabled=true;
        }
    }
    // Keep parked vehicles in unloaded systems. Only replace records observed live.
    auto capture=[&](char const* name,CEqObj* object,unsigned arch,ShipCacheRecord const* cache) {
        if(!object || object->get_hit_pts()<=0)return;
        CargoRoute::Vehicle vehicle;vehicle.name=name;
        auto* archetype=Archetype::GetShip(arch);auto* system=Universe::get_system(object->PhysicsSystemId);
        if(!archetype || !system)return;
        vehicle.archetype=archetype->get_id();vehicle.system=system->GetNickname();
        vehicle.driven=object==player;vehicle.coupled=player && CmnTrain::Trailer(player)==object;
        Transform pose;if(!CargoLoading::Pose(object,pose))return;
        routePose(vehicle.pose,frame(pose));
        if(object->BodyPtr) {
            auto linear=PhySys::GetVelocity(object),angular=PhySys::GetAngularVelocityOS(object);
            vehicle.pose.velocity={linear.x,linear.y,linear.z};vehicle.pose.angularVelocity={angular.x,angular.y,angular.z};
        }
        ShipCacheRecord record;
        if(cache)record=*cache;else snapshotTransport(object,arch,record);
        vehicle.health=object->get_hit_pts()/object->get_max_hit_pts();
        for(auto const& item:record.Equipment.Items) {
            auto* equipment=Archetype::GetEquipment(item.get_arch_id());if(!equipment)continue;
            auto* hp=item.get_hardpoint().Value;
            vehicle.equipment.push_back({equipment->get_id(),hp?hp:"",unsigned(item.get_count()),item.get_status(),item.is_equipped()!=0});
        }
        for(auto const& group:record.Groups)vehicle.groups.push_back({group.Id,group.Health});
        auto found=std::find_if(r.saved.vehicles.begin(),r.saved.vehicles.end(),
            [&](CargoRoute::Vehicle const& old){return old.name==name;});
        if(found==r.saved.vehicles.end())r.saved.vehicles.push_back(vehicle);else *found=vehicle;
    };
    capture("train",s.onboard?player:boarding(s),s.vehicleArch,s.onboard?nullptr:&s.vehicle);
    auto* wagon=carrier(s);if(wagon)capture("wagon",wagon,wagon->get_archetype()->get_id(),nullptr);
}

void routeRestoreOriginals() {
    auto& r=routeRuntime();bool pending=false;
    for(auto& box:r.saved.boxes) {
        if(!box.original.replaced)continue;
        auto* port=r.config.port(box.source);
        auto* source=port?routeObject(port->object):nullptr;
        if(!source){pending=true;continue;}
        CargoLoading::Pod current,original;
        bool present=routeReadPod(source,box.sourceHardpoint,current);
        original.hardpoint={StringAlloc(box.sourceHardpoint.c_str(),false)};
        original.shell=dynamic_cast<Archetype::CargoPod*>(Archetype::GetEquipment(box.original.shell));
        original.commodity=Archetype::GetEquipment(box.original.commodity);
        original.count=box.original.units;original.shellHealth=box.original.shellHealth;original.contentsHealth=box.original.contentsHealth;
        if(!original.shell || !original.commodity){pending=true;continue;}
        if(present) {original.equipment=current.equipment;original.contents=current.contents;}
        else {
            unsigned id=1;
            while(id<65535 && source->EquipManager.FindByID(static_cast<unsigned short>(id)))++id;
            if(id>=65535){pending=true;continue;}
            original.equipment=static_cast<unsigned short>(id++);
            while(id<65535 && source->EquipManager.FindByID(static_cast<unsigned short>(id)))++id;
            if(id>=65535){pending=true;continue;}
            original.contents=static_cast<unsigned short>(id);
        }
        bool success=present?CargoLoading::ReplacePod(source,current,&original):CargoLoading::RestorePod(source,original);
        if(success)box.original.replaced=false;else pending=true;
    }
    r.saved.cleanupPending=pending;
}
void routeReset() {
    auto& r=routeRuntime();
    if(r.owner) {
        routeRestoreOriginals();
        // The player ship belongs to the native save/transfer code, never the yard cleanup.
        clearYard();
    }
    r.saved=CargoRoute::State();r.owner=0;r.boxes.clear();r.preparedSources.clear();r.observedBoxes.clear();
    r.restoring=false;r.jumpArrived=false;r.critical=false;r.restoreControl=false;r.snapshot.clear();
}

bool routeRestoreVehicles(CShip* player) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    auto* world=SysDB_LookupSystem(player->PhysicsSystemId);if(!world)return false;
    if(r.saved.vehicles.empty()) {
        auto const& port=r.config.ports.front();T anchor;if(!routeFrame(port,anchor))return false;
        // Retain the authored initial train offset; no docking sphere is involved.
        T pose=anchor*T{routeRotation(port.berthRotation),routeVector(port.berth)};
        pose.p=pose.point({0,0,-300});
        s.owner=r.owner;s.player.watch(player);s.system=player->PhysicsSystemId;s.vehicleArch=CreateID(r.config.vehicle.c_str());s.rules.read();
        if(!prepareTransport(s,player,pose,CreateID(r.config.trailer.c_str()),false))return false;
    } else {
        bool local=false;
        for(auto const& vehicle:r.saved.vehicles)
            if(CreateID(vehicle.system.c_str())==player->PhysicsSystemId || r.saved.inTransit)local=true;
        if(!local)return false;
        s.owner=r.owner;s.player.watch(player);s.system=player->PhysicsSystemId;s.rules.read();
        for(auto const& vehicle:r.saved.vehicles) {
            if(CreateID(vehicle.system.c_str())!=player->PhysicsSystemId && !r.saved.inTransit)continue;
            if(vehicle.name=="train") {
                s.vehicleArch=vehicle.archetype;s.vehicle=ShipCacheRecord();
                s.vehicle.ShipArchetype=s.vehicleArch;s.vehicle.RelativeHealth=vehicle.health;
                SubObjectID::EquipIdMaker ids;
                for(auto const& entry:vehicle.equipment) {
                    EquipDesc item;item.set_id(ids.CreateEquipID());item.set_arch_id(entry.archetype);
                    item.set_count(entry.count);item.set_status(entry.health);item.set_equipped(entry.mounted);
                    item.set_hardpoint({StringAlloc(entry.hardpoint.c_str(),false)});s.vehicle.Equipment.Items.push_back(item);
                }
                for(auto const& group:vehicle.groups)s.vehicle.Groups.push_back({static_cast<unsigned short>(group.first),0,group.second});
                s.parkedPose=native(routePose(vehicle.pose));
                if(vehicle.driven) {
                    if(player->get_archetype()->get_id()!=s.vehicleArch)return false;
                    s.onboard=player->Id;
                } else if(!boarding(s) && !parkTransport(s,player))return false;
            } else if(vehicle.name=="wagon") {
                if(carrier(s))continue;
                TrainCourier::Packet packet;packet.player=r.owner;packet.operation=TrainCourier::Operation::Register;
                if(!TrainCourierBridge(&packet)||packet.result!=1)return false;
                packet.operation=TrainCourier::Operation::Restore;
                auto& snapshot=packet.cargo;
                auto* arch=Archetype::GetShip(vehicle.archetype);if(!arch)return false;
                snapshot.arch=arch->get_id();snapshot.system=player->PhysicsSystemId;snapshot.hitpoints=int(vehicle.health*arch->HitPts);
                T pose=routePose(vehicle.pose);
                if(r.saved.inTransit) {Transform live;if(!CargoLoading::Pose(player,live))return false;pose=frame(live);}
                auto p=native(pose);snapshot.position=p.Translation;snapshot.orientation=p.Rotation;
                snapshot.coupled=vehicle.coupled && s.onboard!=0;
                if(vehicle.equipment.size()>TrainCourier::CargoSnapshot::MaxEquipment || vehicle.groups.size()>TrainCourier::CargoSnapshot::MaxGroups)return false;
                for(auto const& entry:vehicle.equipment) {
                    auto& out=snapshot.equipment[snapshot.equipmentCount++];
                    out.arch=entry.archetype;out.count=entry.count;out.health=entry.health;out.mounted=entry.mounted;
                    std::snprintf(out.hardpoint,sizeof(out.hardpoint),"%s",entry.hardpoint.c_str());
                }
                for(auto const& group:vehicle.groups)snapshot.groups[snapshot.groupCount++]={group.first,group.second};
                if(!TrainCourierBridge(&packet)||packet.result!=1)return false;
                packet.operation=TrainCourier::Operation::Query;
                if(!TrainCourierBridge(&packet)||!packet.trailer)return false;
                s.carrier.watch(routeObject(packet.trailer));
                if(!vehicle.coupled && carrier(s)) {
                    velocity(carrier(s),native(routeVector(vehicle.pose.velocity)));
                    PhySys::AddToAngularVelocityOS(carrier(s),native(routeVector(vehicle.pose.angularVelocity)));
                }
            }
        }
    }
    if(!carrier(s) || (!s.onboard && !boarding(s)))return false;
    yard().count=1;yard().attempted=true;r.restoring=false;
    if(r.saved.inTransit) {
        auto* system=Universe::get_system(player->PhysicsSystemId);
        for(auto& box:r.saved.boxes)if(box.location==CargoRoute::Location::Carrier && system)box.system=system->GetNickname();
    }
    r.saved.inTransit=false;r.saved.arrivalSystem.clear();
    return true;
}

void routeRestoreBoxes(CShip* player) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    for(auto& box:r.saved.boxes) {
        if(CreateID(box.system.c_str())!=player->PhysicsSystemId || r.boxes[box.id].get())continue;
        if(box.location!=CargoRoute::Location::Loose && box.location!=CargoRoute::Location::Mounting &&
            box.location!=CargoRoute::Location::Intake)continue;
        auto* cargo=routeSpawn(box,player);if(!cargo)continue;
        if(box.location==CargoRoute::Location::Mounting) {
            unsigned slot=0;std::sscanf(box.hardpoint.c_str(),"HpCargo%u",&slot);
            CargoLoading::Slot mount;
            if(slot && CargoLoading::GetSlot(carrier(s),slot,cargo,s.rules.height,mount)) {
                s.slot=slot;s.active.watch(cargo);s.collision=true;
                s.startRelative=frame(mount.entry).inverse()*routePose(box.pose);
                s.elapsed=box.progress*(s.rules.align+s.rules.descend);
                s.returnPose=mount.entry;s.returnVelocity=mount.velocity;
                CargoLoading::SetInstalling(cargo,true);PhySys::SetCollisionState(cargo,false);
            } else {box.location=CargoRoute::Location::Loose;box.carrier.clear();box.hardpoint.clear();}
        } else if(box.location==CargoRoute::Location::Intake) {
            CargoLoading::SetInstalling(cargo,true);PhySys::SetCollisionState(cargo,false);
        }
    }
}
void routeCloseService() {
    routeRuntime().saved.closeService();
}
void routeTransferred(State& state,bool returning) {
    auto& r=routeRuntime();
    r.saved.returnRemaining=0;
    if(returning && r.critical) {
        routeCloseService();r.saved.outcome=CargoRoute::Outcome::Failed;r.saved.cleanupPending=true;r.critical=false;
        vanish(state.boarding);vanish(state.carrier);state.parkingPending=false;
    }
    routeCapture();
}
void routeCheckService(CShip* player) {
    auto& r=routeRuntime();
    // The old abandonment countdown is disabled, including restored saves.
    r.saved.returnRemaining=0;
    if(!r.saved.serviceActive)return;
    auto* port=r.config.port(r.saved.terminal);
    if(port && routeInRange(*port,player))return;
    routeCloseService();
}
void routeAdvanceIntakes(CShip* player,float dt) {
    auto& r=routeRuntime();
    for(auto& box:r.saved.boxes) {
        if(box.location!=CargoRoute::Location::Intake)continue;
        auto* port=r.config.port(box.destination);if(!port)continue;
        if(CreateID(box.system.c_str())!=player->PhysicsSystemId)continue;
        float duration=port->alignSeconds+port->travelSeconds+port->liftSeconds;
        box.progress=(std::min)(1.f,box.progress+dt/duration);
        auto* cargo=loot(r.boxes[box.id]);T anchor;
        if(cargo && routeFrame(*port,anchor)) {
            anchor.p=anchor.point({double(box.bay)*port->baySpacing,0,0});
            T start=anchor.inverse()*routePose(box.pose);
            M orientation=routeRotation({0,port->intakeYaw,0});
            V entry=routeVector(port->intake);
            T local=deliveryPose(start,orientation,entry,{entry.x,entry.y,0},routeVector(port->finish),
                routeVector(port->lift),box.progress*duration,port->alignSeconds,port->travelSeconds,port->liftSeconds);
            CargoLoading::MoveInstalling(cargo,native(anchor*local));
        }
        if(box.progress>=1) {
            if(cargo) {
                unsigned id=cargo->Id;pub::SpaceObj::Destroy(id,DESTROY_NORMAL);CargoLoading::Forget(id);
                r.boxes[box.id].watch(nullptr);
                r.observedBoxes.erase(box.id);
            }
            r.saved.finishIntake(box.id);
        }
    }
    (void)player;
}
bool routeIntake(CShip* player,CargoLoadingTest::Packet& p) {
    auto& r=routeRuntime();auto const* step=r.saved.current();
    if(!step || step->operation!=CargoRoute::Operation::Deliver || !r.saved.deliveryGranted || !r.saved.serviceActive)return false;
    auto const* port=r.config.port(step->terminal);if(!port)return false;
    CLoot* cargo=nullptr;auto* tractor=holding(player,cargo);auto* box=routeBox(cargo);
    if(!tractor || !box || box->location!=CargoRoute::Location::Loose)return false;
    if(box->destination!=step->terminal)return false; // Native carrier mounting still runs.
    T anchor;Transform pose;if(!routeFrame(*port,anchor)||!CargoLoading::Pose(cargo,pose))return false;
    // Let an intentional return to the wagon win over a nearby receiving port.
    for(unsigned i=1;i<=r.saved.capacity;++i) {
        CargoLoading::Slot mount;
        if(CargoLoading::GetSlot(carrier(yard().vehicles[0]),i,cargo,3,mount) &&
            inside(frame(mount.entry),v(pose.Translation),v(mount.halfExtents)))return false;
    }
    for(unsigned bay=0;bay<2;++bay) {
        bool busy=false;
        for(auto const& other:r.saved.boxes)
            if(other.location==CargoRoute::Location::Intake && other.destination==port->nickname && other.bay==bay)busy=true;
        if(busy)continue;
        T frame=anchor;frame.p=anchor.point({double(bay)*port->baySpacing,0,0});
        CargoLoading::Slot slot;T entry=frame;entry.p=frame.point(routeVector(port->intake));
        entry.r=(frame*T{routeRotation({0,port->intakeYaw,0}),{}}).r;
        slot.entry=slot.seated=native(entry);slot.halfExtents=native(routeVector(port->half));
        float distance=float((v(pose.Translation)-entry.p).length());
        if(distance>250)continue;
        bool ready=inside(entry,v(pose.Translation),routeVector(port->half));
        zone(p,bay+1,slot,distance,ready);describeCargo(p,cargo,pose);
        if(!ready)continue;
        if(!r.saved.startIntake(box->id,bay))continue;
        routePose(box->pose,CargoLoadingMath::frame(pose));
        TractorMagnet::Stop(*tractor);CargoLoading::SetInstalling(cargo,true);PhySys::SetCollisionState(cargo,false);
        CargoLoading::MoveInstalling(cargo,pose);p.cargo=0;p.zoneCount=0;p.status=Status::Delivering;
        return true;
    }
    return p.zoneCount!=0;
}
bool routeReleaseDispatch(CShip* player,CargoLoadingTest::Packet& p) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    if(!r.saved.serviceActive || !r.saved.pickupGranted)return false;
    auto* port=r.config.port(r.saved.terminal);
    if(!port || !port->sourceHardpoints.empty())return false;
    auto* tractor=CETractor::cast(player->EquipManager.FindByID(p.magnet));
    if(!tractor || TractorMagnet::GetTarget(*tractor) || TractorMagnet::CanUse(*tractor)!=TractorMagnet::Result::Ready)return false;
    auto point=v(TractorMagnet::GetPoint(*tractor,true).Translation);
    auto const& settings=TractorMagnet::GetSettings(*tractor->TractorArch());
    for(auto& box:r.saved.boxes) {
        if(box.source!=r.saved.terminal || box.location!=CargoRoute::Location::Source)continue;
        auto* cargo=loot(r.boxes[box.id]);Transform pose;Vector lo,hi;
        if(!cargo || !CargoLoading::Pose(cargo,pose) || !cargo->get_surface_extents(lo,hi))continue;
        V local=frame(pose).inverse().point(point);
        V closest{clamp(local.x,lo.x,hi.x),clamp(local.y,lo.y,hi.y),clamp(local.z,lo.z,hi.z)};
        if((local-closest).length()>settings.captureRadius)continue;
        describeCargo(p,cargo,pose);p.status=Status::Releasing;
        if(!s.releaseDwell.update(cargo->Id,box.id,true,p.dt,.3))return true;
        s.releaseDwell.reset();CargoLoading::SetInstalling(cargo,false);
        if(TractorMagnet::Start(*tractor,cargo)!=TractorMagnet::Result::Ready) {
            CargoLoading::SetInstalling(cargo,true);return true;
        }
        r.saved.release(box.id);p.status=Status::Released;return true;
    }
    return false;
}
void routeDetectLoss(CShip* player) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    if(r.saved.outcome!=CargoRoute::Outcome::Active || r.restoring || r.saved.inTransit)return;
    // Missing watchers only mean destruction in the same live world. A parked
    // train in an unloaded system remains in the save until that system returns.
    if(yard().count && s.system==player->PhysicsSystemId && !s.leaving && !s.parkingPending) {
        auto* train=s.onboard==player->Id?static_cast<CEqObj*>(player):boarding(s);
        auto* wagon=carrier(s);
        if(!train || train->get_hit_pts()<=0 || !wagon || wagon->get_hit_pts()<=0) {
            FDUMP(0x100001,"CargoRoute: vehicle lost player=%u train=%u hp=%.3f wagon=%u hp=%.3f",
                r.owner,train?train->Id:0,train?train->get_hit_pts():0,wagon?wagon->Id:0,wagon?wagon->get_hit_pts():0);
            r.saved.locomotiveLost=true;
            if(s.onboard==player->Id)r.critical=true;
            else {
                routeCloseService();r.saved.outcome=CargoRoute::Outcome::Failed;r.saved.cleanupPending=true;
                cancel(s);vanish(s.boarding);vanish(s.carrier);
            }
            return;
        }
    }
    for(auto& box:r.saved.boxes) {
        if(CreateID(box.system.c_str())!=player->PhysicsSystemId) {
            if(!r.boxes[box.id].get())r.observedBoxes.erase(box.id);
            continue;
        }
        bool lost=false;
        if(r.observedBoxes.count(box.id)) {
            auto* live=r.boxes[box.id].get();lost=!live || live->get_hit_pts()<=0;
        }
        if(box.location==CargoRoute::Location::Carrier && carrier(s)) {
            CargoLoading::Pod pod;lost=!routeReadPod(carrier(s),box.hardpoint,pod);
        }
        if(box.location==CargoRoute::Location::Source) {
            auto* port=r.config.port(box.source);
            if(port && !port->sourceHardpoints.empty())if(auto* source=routeObject(port->object))
                if(r.preparedSources[port->nickname].get()==source) {
                    CargoLoading::Pod pod;lost=!routeReadPod(source,box.sourceHardpoint,pod);
                }
        }
        if(lost) {
            FDUMP(0x100001,"CargoRoute: container lost player=%u box=%u location=%u",r.owner,box.id,unsigned(box.location));
            routeCloseService();r.saved.lose(box.id);break;
        }
    }
}
void routeFailedCargo(CShip* player) {
    auto& r=routeRuntime();
    if(r.saved.outcome!=CargoRoute::Outcome::Failed && r.saved.outcome!=CargoRoute::Outcome::Cancelled)return;
    cancel(yard().vehicles[0]);
    for(auto& box:r.saved.boxes)if(auto* cargo=loot(r.boxes[box.id])) {
        // A failed contract must not leave an animation frozen with no physics.
        if(box.location==CargoRoute::Location::Intake || box.location==CargoRoute::Location::Source) {
            CargoLoading::SetInstalling(cargo,false);
            if(cargo->BodyPtr)PhySys::SetCollisionState(cargo,true);
            box.location=CargoRoute::Location::Loose;
        }
        if(cargo->PhysicsSystemId!=player->PhysicsSystemId ||
            (v(cargo->WorldPosition)-v(player->WorldPosition)).length()>25000) {
            unsigned id=cargo->Id;vanish(r.boxes[box.id]);CargoLoading::Forget(id);r.observedBoxes.erase(box.id);
        }
    }
}
void routeTick(float dt) {
    auto& r=routeRuntime();auto* player=playerShip(r.owner);
    if(!player || !player->BodyPtr || player->is_launching())return;
    if(r.saved.inTransit && !r.jumpArrived)return;
    if(r.saved.inTransit && player->PhysicsSystemId!=CreateID(r.saved.arrivalSystem.c_str()))return;
    if(r.saved.inTransit && r.jumpArrived && carrier(yard().vehicles[0])) {
        TrainCourier::Packet packet;packet.player=r.owner;packet.operation=TrainCourier::Operation::ResumeCargo;
        if(!TrainCourierBridge(&packet)||packet.result!=1)return;
        r.saved.inTransit=false;r.saved.arrivalSystem.clear();r.jumpArrived=false;
        yard().vehicles[0].system=player->PhysicsSystemId;
        auto* system=Universe::get_system(player->PhysicsSystemId);
        for(auto& box:r.saved.boxes)if(box.location==CargoRoute::Location::Carrier && system)box.system=system->GetNickname();
    }
    if(player->is_jumping())return;
    if(r.critical && r.restoring && !yard().count && !routeRestoreVehicles(player))return;
    if(r.critical && yard().vehicles[0].onboard==player->Id) {
        TrainCourier::Packet request;request.player=r.owner;request.trailer=carrier(yard().vehicles[0])?carrier(yard().vehicles[0])->Id:0;
        request.operation=TrainCourier::Operation::Register;TrainCourierBridge(&request);
        request.operation=TrainCourier::Operation::PrepareEvacuation;
        if(TrainCourierBridge(&request) && request.result==1) {
            routeCloseService();leaveTransport(yard().vehicles[0],player);
        }
        return;
    }
    if(r.saved.cleanupPending && r.saved.outcome!=CargoRoute::Outcome::Active)routeRestoreOriginals();
    routeDetectLoss(player);
    if(r.critical)return;
    routeFailedCargo(player);
    auto& vehicle=yard().vehicles[0];
    if(yard().count && !r.saved.inTransit && vehicle.system!=player->PhysicsSystemId &&
        !boarding(vehicle) && !carrier(vehicle)) {yard().count=0;vehicle.onboard=0;}
    if(!yard().count && (r.saved.locomotiveLost || !routeRestoreVehicles(player)))return;
    auto& s=yard().vehicles[0];s.player.watch(player);
    if(s.parkingPending)parkTransport(s,player);
    auto const* step=r.saved.current();
    if(step && r.saved.accepted && r.saved.outcome==CargoRoute::Outcome::Active) {
        for(auto const& port:r.config.ports) {
            if(CreateID(port.system.c_str())!=player->PhysicsSystemId)continue;
            bool prepared=step->terminal==port.nickname && step->operation==CargoRoute::Operation::Pickup;
            for(auto const& box:r.saved.boxes)if(box.source==port.nickname && box.location!=CargoRoute::Location::Pending)prepared=true;
            if(prepared)routePrepareSource(port,player);
        }
    }
    if(r.saved.outcome==CargoRoute::Outcome::Active)routeRestoreBoxes(player);
    routeCheckService(player);
    if(r.saved.outcome==CargoRoute::Outcome::Active)routeAdvanceIntakes(player,dt);
    if(r.saved.advance())++s.event;
    if(step)if(auto* port=r.config.port(step->terminal))s.source.watch(routeObject(port->object));
    routeCapture();
}
int routeCargoTick(CargoLoadingTest::Packet& p) {
    auto& r=routeRuntime();if(p.player!=r.owner)return 0;
    p.zoneCount=0;p.cargo=0;
    // HUD teardown is not mission teardown. Content owns load/reset and saves first.
    if(p.reset)return 1;
    auto* player=playerShip(p.player);if(!player || !yard().count)return 1;
    auto& s=yard().vehicles[0];
    p.onboard=s.onboard==player->Id;p.canLeave=p.onboard && canLeaveTransport(s,player);
    if(p.command==CargoLoadingTest::Command::Query) {
        auto* parked=boarding(s);
        p.canBoard=!p.onboard && parked && p.carrier==parked->Id && !s.active.get() &&
            parked->get_hit_pts()>0 && parked->PhysicsSystemId==player->PhysicsSystemId;
        if(p.canBoard)yard().boardingTarget=parked->Id;return 1;
    }
    if(p.command==CargoLoadingTest::Command::Leave) {p.canLeave=p.onboard && leaveTransport(s,player);return 1;}
    if(p.command!=CargoLoadingTest::Command::Tick)return 0;
    if(p.onboard || r.saved.inTransit || p.suspended || p.dt<=0 || p.dt>.2f)return 1;
    if(!r.restoreControl)r.saved.magnetEnabled=p.magnet!=0;
    if(r.saved.outcome!=CargoRoute::Outcome::Active)return 1;
    CargoLoading::UpdateReturnBlocks(s.rules.height,s.rules.returnClearance);
    bool handled=routeReleaseDispatch(player,p) || routeIntake(player,p);
    if(!handled)tick(s,player,p);
    else if(s.active.get()) {auto mounting=p;mounting.zoneCount=0;tick(s,player,mounting);}
    p.carrier=carrier(s)?carrier(s)->Id:0;p.status=handled?p.status:s.status;p.event=s.event;
    p.mounted=0;p.delivered=0;
    for(auto const& box:r.saved.boxes) {
        if(box.location==CargoRoute::Location::Carrier)++p.mounted;
        if(box.location==CargoRoute::Location::Delivered)++p.delivered;
    }
    routeCapture();return 1;
}

void routeDescribe(CargoRoute::Packet& p) {
    auto& r=routeRuntime();auto const& state=r.saved;
    p.active=r.owner==p.player;p.accepted=state.accepted;p.stage=state.stage;
    p.outcome=unsigned(state.outcome);p.reward=r.owner==p.player?state.reward:r.config.route.reward;p.paid=state.paid;p.penalties=state.penalties;
    p.locomotiveLost=state.locomotiveLost;
    p.restoreControl=r.restoreControl;p.magnetEnabled=state.magnetEnabled;
    p.employer=~0u;
    auto const& employer=r.owner==p.player?state.employer:r.config.route.employer;
    pub::Reputation::GetReputationGroup(p.employer,employer.c_str());
    p.title=r.config.title;p.description=r.config.description;
    auto const* step=state.current();
    if(step) {
        p.pickup=step->operation==CargoRoute::Operation::Pickup;p.remaining=state.remaining(step->operation);
        if(auto* port=r.config.port(step->terminal)) {
            p.objective=CreateID(port->object.c_str());p.objectiveSystem=CreateID(port->system.c_str());
            p.objectivePosition=native(routeVector(port->position));p.objectiveName=port->name;
            T anchor;
            if(routeFrame(*port,anchor))p.objectivePosition=native(anchor.p);
        }
    }
    p.routeCount=0;
    auto const& stages=r.owner==p.player?state.stages:r.config.route.stages;
    for(auto const& stage:stages)if(auto* port=r.config.port(stage.terminal)) {
        unsigned id=CreateID(port->system.c_str());
        if(!p.routeCount || p.routeSystems[p.routeCount-1]!=id)p.routeSystems[p.routeCount++]=id;
    }
}
int routeDispatch(CargoRoute::Packet& p) {
    using CargoRoute::Command;using CargoRoute::Result;
    auto& r=routeRuntime();
    if(p.command==Command::Reset) {if(r.owner==p.player)routeReset();return 1;}
    if(!routeConfigure())return 0;
    if(p.command==Command::Available) {
        p.result=p.base==CreateID(r.config.base.c_str()) && !r.owner?Result::Ready:Result::None;return 1;
    }
    if(p.command==Command::Issue) {
        unsigned base=0;pub::Player::GetBase(p.player,base);
        if(r.owner || base!=CreateID(r.config.base.c_str()))return 0;
        clearYard();
        if(!r.saved.begin(r.config.route,1))return 0;
        r.owner=p.player;p.result=Result::Ready;routeDescribe(p);return 1;
    }
    if(p.command==Command::Load) {
        if(!p.buffer || p.bytes>p.bufferSize || !p.bytes)return 0;
        CargoRoute::State restored;
        if(!CargoRoute::load(std::string(p.buffer,p.bytes),restored) || restored.route!=r.config.route.nickname)return 0;
        for(auto const& step:restored.stages)if(!r.config.port(step.terminal))return 0;
        if(!routeResolveModels(restored))return 0;
        for(auto const& box:restored.boxes) {
            if(box.original.replaced && (!Archetype::GetEquipment(box.original.shell) || !Archetype::GetEquipment(box.original.commodity)))return 0;
        }
        for(auto const& vehicle:restored.vehicles) {
            if(!Archetype::GetShip(vehicle.archetype))return 0;
            for(auto const& item:vehicle.equipment)if(!Archetype::GetEquipment(item.archetype))return 0;
        }
        routeReset();r.saved=restored;r.owner=p.player;r.restoring=true;r.jumpArrived=restored.inTransit;
        r.restoreControl=restored.magnetEnabled;
        r.critical=restored.locomotiveLost && restored.outcome==CargoRoute::Outcome::Active;
        routeDescribe(p);return 1;
    }
    if(p.command==Command::Query && p.target) {
        for(auto const& port:r.config.ports)if(p.target==CreateID(port.object.c_str())) {
            routeDescribe(p);
            p.result=routeInRange(port,playerShip(p.player))?Result::Ready:Result::OutOfRange;
            p.canAccept=p.result==Result::Ready && p.active && !p.accepted && !p.outcome &&
                p.objective==p.target && carrier(yard().vehicles[0]);
            return 1;
        }
        return 0;
    }
    if(r.owner!=p.player)return 0;
    routeDescribe(p);
    if(p.command==Command::Query && !p.target)return 1;
    if(p.command==Command::Save) {
        if(r.snapshot.empty()) {routeCapture();if(!CargoRoute::save(r.saved,r.snapshot))return 0;}
        if(!p.buffer || r.snapshot.size()+1>p.bufferSize)return 0;
        std::memcpy(p.buffer,r.snapshot.c_str(),r.snapshot.size()+1);p.bytes=unsigned(r.snapshot.size());r.snapshot.clear();return 1;
    }
    if(p.command==Command::Tick) {
        if(std::isfinite(p.dt) && p.dt>0 && p.dt<=1)routeTick(p.dt);
        routeDescribe(p);return 1;
    }
    if(p.command==Command::Abort) {r.saved.outcome=CargoRoute::Outcome::Cancelled;r.saved.cleanupPending=true;routeCloseService();return 1;}
    if(p.command==Command::AcknowledgePayment) {if(r.saved.outcome==CargoRoute::Outcome::Complete)r.saved.paid=true;return 1;}
    if(p.command==Command::AcknowledgePenalty) {r.saved.penalties|=p.penalties;return 1;}
    auto* player=playerShip(p.player);auto& s=yard().vehicles[0];
    if(p.command==Command::RestoreControl) {
        if(!player || !yard().count)return 0;
        auto* tractor=CETractor::cast(player->EquipManager.FindByID(static_cast<unsigned short>(p.magnet)));
        if(!tractor) {r.saved.heldBox=0;r.saved.magnetEnabled=false;r.restoreControl=false;return 1;}
        if(r.saved.heldBox) {
            auto* cargo=loot(r.boxes[r.saved.heldBox]);
            if(!cargo)return 0;
            if(TractorMagnet::Start(*tractor,cargo)!=TractorMagnet::Result::Ready)r.saved.heldBox=0;
        }
        r.restoreControl=false;return 1;
    }
    if(p.command==Command::JumpBegin) {
        if(!player || !carrier(s) || CmnTrain::Trailer(player)!=carrier(s) || !p.system)return 0;
        routeCapture();
        TrainCourier::Packet request;request.player=p.player;request.operation=TrainCourier::Operation::Register;request.trailer=carrier(s)->Id;
        if(!TrainCourierBridge(&request)||request.result!=1)return 0;
        request.operation=TrainCourier::Operation::SuspendCargo;request.system=p.system;
        if(!TrainCourierBridge(&request)||request.result!=1)return 0;
        auto* system=Universe::get_system(p.system);if(!system)return 0;
        r.saved.inTransit=true;r.saved.arrivalSystem=system->GetNickname();routeCloseService();return 1;
    }
    if(p.command==Command::JumpEnd) {r.jumpArrived=true;return 1;}
    auto const* step=r.saved.current();
    auto* port=step?r.config.port(step->terminal):nullptr;
    if(!port || p.target!=CreateID(port->object.c_str()))return 0;
    if(!routeInRange(*port,player)) {p.result=Result::OutOfRange;return 1;}
    p.result=Result::Invalid;
    if(r.saved.outcome!=CargoRoute::Outcome::Active || !carrier(s))return 1;
    if(p.command==Command::Accept && !r.saved.accepted) {
        if(r.saved.openService(port->nickname,"train")) {
            r.saved.accepted=true;r.saved.returnRemaining=0;p.result=Result::Granted;
        }
    } else if(p.command==Command::Pickup || p.command==Command::Deliver) {
        if(r.saved.accepted && r.saved.openService(port->nickname,"train") &&
            r.saved.grant(p.command==Command::Pickup?CargoRoute::Operation::Pickup:CargoRoute::Operation::Deliver)) {
            r.saved.returnRemaining=0;p.result=Result::Granted;
        }
    }
    routeDescribe(p);return 1;
}
