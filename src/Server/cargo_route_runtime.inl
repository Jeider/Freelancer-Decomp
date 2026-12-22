// Included by server_cargo_loading.cpp. The fleet survives mission teardown.
// The yard holds live objects only while their system is loaded.
extern "C" int __cdecl TrainCourierBridge(TrainCourier::Packet* packet);

struct RouteOffers {
    std::vector<CargoRoute::Config> items;
    std::map<unsigned,size_t> index;
    unsigned terminal=0;
};

struct RouteRuntime {
    CargoRoute::Port issuingPoint;
    CargoRoute::Config config;
    CargoRoute::State saved;
    CargoRoute::History history;
    RouteOffers alternatives;
    CargoRoute::ShipChoice pendingChoice;
    State pendingVehicle;
    bool configured=false, restoring=false, jumpArrived=false, critical=false, restoreControl=false;
    unsigned owner=0;
    std::map<unsigned,FSimpleWatcher> boxes;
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
// The trader issues the license from route.ini. Discover the remaining contracts
// in the same directory, both for the terminal and when restoring a saved route.
constexpr char LicenseRoute[]="route.ini";
constexpr char ContractCatalog[]="contracts.ini";
std::string routeDirectory() {
    if(!pub::GetDataPath())return {};
    char directory[260]{};
    pub::GetDataPath()->GetFileSysPath(directory,sizeof(directory));
    return std::string(directory)+"\\MISSIONS\\CargoRoute\\";
}
std::vector<std::string> routeFiles() {
    std::vector<std::string> files{LicenseRoute};
    auto directory=routeDirectory();
    if(directory.empty())return files;
    _finddata_t entry{};
    auto handle=_findfirst((directory+"*.ini").c_str(),&entry);
    if(handle==-1)return files;
    do {
        if(entry.attrib&_A_SUBDIR || !_stricmp(entry.name,LicenseRoute) || !_stricmp(entry.name,ContractCatalog))continue;
        auto* extension=std::strrchr(entry.name,'.');
        if(extension && !_stricmp(extension,".ini"))files.emplace_back(entry.name);
    } while(_findnext(handle,&entry)==0);
    _findclose(handle);
    std::sort(files.begin()+1,files.end());
    return files;
}
bool routeValidGoods(CargoRoute::Config const& config) {
    for(auto const& lot:config.route.lots) {
        auto* commodity=dynamic_cast<Archetype::Commodity*>(Archetype::GetEquipment(CreateID(lot.commodity.c_str())));
        if(!commodity || !commodity->get_pod_appearance()) {
            FDUMP(0x100001,"CargoRoute: commodity %s has no pod_appearance",lot.commodity.c_str());
            return false;
        }
    }
    return true;
}
bool readRoute(CargoRoute::Config& config,char const* file) {
    auto directory=routeDirectory();
    if(directory.empty())return false;
    INI_Reader reader;
    return reader.open((directory+file).c_str(),false) && config.read(reader) && routeValidGoods(config);
}
CargoRoute::Catalog const& routeCatalog() {
    static CargoRoute::Catalog catalog;
    static std::string loaded;
    auto directory=routeDirectory();
    if(directory.empty()) {
        static CargoRoute::Catalog const empty{};
        return empty;
    }
    if(loaded!=directory) {
        loaded=directory;
        catalog={};
        INI_Reader reader;
        if(reader.open((directory+ContractCatalog).c_str(),false) && !catalog.read(reader))
            FDUMP(0x100001,"CargoRoute: invalid contract catalog in %s",directory.c_str());
    }
    return catalog;
}
bool routeLicense(unsigned base,CargoRoute::Config& config) {
    CargoRoute::Config primary;
    if(readRoute(primary,LicenseRoute) && base==CreateID(primary.base.c_str())) {
        config=std::move(primary);
        return true;
    }
    auto* offer=routeCatalog().first(base);
    if(!offer || !routeValidGoods(*offer))return false;
    config=*offer;
    return true;
}
bool routeFriendly(unsigned player,CargoRoute::Port const& port) {
    auto const& points=routeCatalog().points;
    auto point=points.find(port.object);
    if(point==points.end())return true; // Older standalone routes have no local trader metadata.
    unsigned group=~0u;
    int rep=-1;
    float attitude=0;
    return pub::Player::GetRep(player,rep)==0 &&
           pub::Reputation::GetReputationGroup(group,point->second.traders.c_str())==0 &&
           pub::Reputation::GetReputation(rep,group,attitude)==0 && attitude>DockHostileAttitude;
}

bool readSavedRoute(CargoRoute::State const& restored,CargoRoute::Config& config) {
    if(auto* offer=routeCatalog().find(restored.route,restored.routeRevision)) {
        config=*offer;
        return routeValidGoods(config);
    }
    for(auto const& file:routeFiles()) {
        config=CargoRoute::Config();
        if(readRoute(config,file.c_str()) && config.route.nickname==restored.route &&
           config.route.revision==restored.routeRevision)return true;
    }
    return false;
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
            for(auto& vehicle:restored.fleet.vehicles)if(vehicle.name==box.carrier)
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
bool routeFrame(CargoRoute::Port const& port,T& out,bool berth=false) {
    auto* object=routeObject(port.object);
    Transform pose;
    if(!object || object->get_hit_pts()<=0 || !CargoLoading::Pose(object,pose))return false;
    out=frame(pose);
    auto const& hardpoint=berth?port.berthHardpoint:port.hardpoint;
    if(!hardpoint.empty()) {
        long owner=-1;HardpointInfo hp;
        if(!FindHardpoint_PS(object->EngineInstanceId,hardpoint.c_str(),owner,hp))return false;
        Transform local;local.Translation=hp.Position;local.Rotation=hp.Orient;
        out=out*frame(local);
    }
    return true;
}

#include "cargo_shipyard_config.inl"

bool routeInRange(CargoRoute::Port const& port,CEqObj const* player) {
    auto* terminal=routeObject(port.object);
    if(!player || player->get_hit_pts()<=0 || !terminal || terminal->get_hit_pts()<=0 ||
        terminal->PhysicsSystemId!=player->PhysicsSystemId ||
        CreateID(port.system.c_str())!=player->PhysicsSystemId)return false;
    float range=TradeShipyard::config().terminalRange;
    return range>0 && (v(player->WorldPosition)-v(terminal->WorldPosition)).length()<=range;
}
struct TerminalPath {
    T entry, bottom, hidden;
};
bool routeTerminalPath(CargoRoute::Port const& port,unsigned index,TerminalPath& path) {
    auto* terminal=routeObject(port.object);
    Transform pose;
    if(index>=port.terminalSlots.size() || !terminal || terminal->get_hit_pts()<=0 ||
        !CargoLoading::Pose(terminal,pose)) return false;
    auto const& slot=port.terminalSlots[index];
    char const* names[]={slot.entry.c_str(),slot.bottom.c_str(),slot.hidden.c_str()};
    T* points[]={&path.entry,&path.bottom,&path.hidden};
    for(unsigned i=0;i<3;++i) {
        long owner=-1;
        HardpointInfo hp;
        if(!FindHardpoint_PS(terminal->EngineInstanceId,names[i],owner,hp)) return false;
        Transform local;
        local.Translation=hp.Position;
        local.Rotation=hp.Orient;
        *points[i]=frame(pose)*frame(local);
    }
    return true;
}
bool routePlaceDispatch(CargoRoute::Port const& port,CargoRoute::Box const& box,CLoot* cargo,float progress) {
    TerminalPath path;
    Vector low,high;
    if(!cargo || !routeTerminalPath(port,box.bay,path) || !cargo->get_surface_extents(low,high)) return false;
    V centre=(v(low)+v(high))*.5;
    double elapsed=progress*(port.travelSeconds+port.liftSeconds);
    T pose=dispatchPose(path.hidden,path.bottom,path.entry,centre,elapsed,port.travelSeconds,port.liftSeconds);
    return CargoLoading::MoveInstalling(cargo,native(pose));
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
        if(box.location==CargoRoute::Location::Source && _stricmp(box.sourceHardpoint.c_str(),pod.hardpoint.Value)==0) {
            auto* port=r.config.port(box.source);
            if(port && source->Id==CreateID(port->object.c_str()))return &box;
        }
        if(box.location==CargoRoute::Location::Carrier && _stricmp(box.hardpoint.c_str(),pod.hardpoint.Value)==0 &&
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
        r.boxes[box->id].watch(cargo);
        // The source is addressed by its configured object name, never its archetype.
        if(auto* port=r.config.port(box->source))if(source->Id==CreateID(port->object.c_str()))box->returnCarrier=port->object;
    }
}
bool routeStartMount(CLoot* cargo,unsigned slot) {
    auto* box=routeBox(cargo);if(!box)return false;
    box->returnBlocked=CargoLoading::ReturnBlocked(cargo);
    char hp[32];std::snprintf(hp,sizeof(hp),"HpCargo%02u",slot);
    auto const& s=yard().vehicles[0];
    auto const& settings=CargoLoading::Settings(s.vehicleArch);
    if(!settings.trailer && slot && slot<=settings.mounts.size())
        return routeRuntime().saved.startMount(box->id,"train",settings.mounts[slot-1].hardpoint);
    return routeRuntime().saved.startMount(box->id,"wagon",hp);
}
void routeMounted(CLoot* cargo,unsigned) {
    auto* box=routeBox(cargo);if(!box)return;
    routeRuntime().saved.finishMount(box->id);
    FDUMP(0x100002,"CargoRoute: mounted box=%u object=%u host=%s hp=%s",box->id,cargo->Id,
          box->carrier.c_str(),box->hardpoint.c_str());
    routeRuntime().boxes[box->id].watch(nullptr);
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
        if(box.returnBlocked)blocked=(box.returnCarrier=="wagon" || box.returnCarrier=="train")?carrier(yard().vehicles[0]):routeObject(box.returnCarrier);
        CargoLoading::RestoreLoose(cargo,appearance,blocked);
        routeRuntime().boxes[box.id].watch(cargo);
        FDUMP(0x100002,"CargoRoute: spawn box=%u object=%u location=%u bay=%u",box.id,cargo->Id,unsigned(box.location),box.bay);
        yard().vehicles[0].loose.emplace_back(cargo);
    }
    return cargo;
}

// Keep the native solar attachment, body and equipment IDs when the miner
// already carries this commodity. Only the stack size belongs to the order.
bool routeChangePod(CEqObj* source, CargoLoading::Pod const& current, CargoLoading::Pod const* next) {
    if(!next || current.shell!=next->shell || current.commodity!=next->commodity)
        return CargoLoading::ReplacePod(source,current,next);
    auto* cargo=CECargo::cast(source->EquipManager.FindByID(current.contents));
    if(!cargo || !cargo->GetContainer() || cargo->GetContainer()->GetID()!=current.equipment)return false;
    cargo->SetCount(next->count);
    return true;
}

bool routePrepareMiner(CEqObj* source, CargoRoute::Port const& port, std::vector<CargoRoute::Box*> const& boxes) {
    if(port.sourceHardpoints.size()<boxes.size())return false;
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
        if(!present[i] || originals[i].shell!=pod.shell || originals[i].commodity!=pod.commodity) {
            pod.shellHealth=box.original.replaced?box.shellHealth:pod.shell->HitPts;
            pod.contentsHealth=box.original.replaced?box.contentsHealth:pod.commodity->HitPts;
        }
    }
    unsigned changed=0;
    for(;changed<boxes.size();++changed) {
        auto location=boxes[changed]->location;
        bool needed=location==CargoRoute::Location::Pending || location==CargoRoute::Location::Source;
        bool success=present[changed]?routeChangePod(source,originals[changed],needed?&replacements[changed]:nullptr):
            (!needed || CargoLoading::RestorePod(source,replacements[changed]));
        if(!success)break;
    }
    if(changed!=boxes.size()) {
        for(unsigned i=0;i<changed;++i) {
            CargoLoading::Pod current;
            if(routeReadPod(source,port.sourceHardpoints[i],current))routeChangePod(source,current,present[i]?&originals[i]:nullptr);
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
    FDUMP(0x100002,"CargoRoute: prepared %u pods on %s",unsigned(boxes.size()),port.object.c_str());
    return true;
}

bool routePrepareSource(CargoRoute::Port const& port,CShip* player) {
    auto& r=routeRuntime();auto* source=routeObject(port.object);
    if(!source)return false;
    if(r.preparedSources[port.nickname].get()==source) {
        bool missing=false;
        for(auto const& box:r.saved.boxes)
            if(box.source==port.nickname && box.location==CargoRoute::Location::Source &&
               port.sourceHardpoints.empty() && !port.terminalSlots.empty() && !r.boxes[box.id].get())missing=true;
        if(!missing)return true;
    }
    std::vector<CargoRoute::Box*> boxes;
    for(auto& box:r.saved.boxes)if(box.source==port.nickname)boxes.push_back(&box);
    if(boxes.empty())return true;
    T anchor;if(!routeFrame(port,anchor))return false;
    if(!port.sourceHardpoints.empty()) {
        if(!routePrepareMiner(source,port,boxes))return false;
    } else if(!port.terminalSlots.empty()) {
        // Validate every configured lane before creating any of its cargo.
        TerminalPath path;
        for(unsigned i=0;i<port.terminalSlots.size();++i)
            if(!routeTerminalPath(port,i,path)) return false;
        if(boxes.size()>port.terminalSlots.size()) return false;
        for(unsigned i=0;i<boxes.size();++i) {
            auto& box=*boxes[i];
            if(box.location!=CargoRoute::Location::Pending && box.location!=CargoRoute::Location::Source) continue;
            bool pending=box.location==CargoRoute::Location::Pending;
            // Migrate only uncollected prototype cargo. Loose/mounted cargo keeps its place.
            if(pending || box.sourceHardpoint.compare(0,9,"dispatch_")==0) {
                auto* commodity=Archetype::GetEquipment(CreateID(box.commodity.c_str()));
                auto* shell=commodity?commodity->get_pod_appearance():nullptr;
                if(!shell) return false;
                if(pending) {
                    box.shellHealth=shell->HitPts;
                    box.contentsHealth=commodity->HitPts;
                }
                box.location=CargoRoute::Location::Source;
                box.system=port.system;
                box.bay=i;
                box.sourceHardpoint=port.terminalSlots[i].entry;
                box.progress=0;
            }
            if(box.bay>=port.terminalSlots.size() || box.sourceHardpoint!=port.terminalSlots[box.bay].entry) return false;
            if(!r.boxes[box.id].get()) {
                routeTerminalPath(port,box.bay,path);
                routePose(box.pose,dispatchPose(path.hidden,path.bottom,path.entry,{},
                    box.progress*(port.travelSeconds+port.liftSeconds),port.travelSeconds,port.liftSeconds));
                auto* cargo=routeSpawn(box,player);
                if(!cargo) return false;
                CargoLoading::SetInstalling(cargo,true);
                PhySys::SetCollisionState(cargo,false);
                if(!routePlaceDispatch(port,box,cargo,box.progress)) return false;
                PhySys::SetCollisionState(cargo,box.progress>=1);
            }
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
    if(r.saved.fleet.inTransit || r.restoring || s.leaving || s.parkingPending)return;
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
    auto capture=[&](char const* name,CEqObj* object,unsigned arch,bool parked) {
        if(!arch || !object || object->get_hit_pts()<=0)return;
        CargoRoute::Vehicle vehicle;vehicle.name=name;
        auto* archetype=Archetype::GetShip(arch);auto* system=Universe::get_system(object->PhysicsSystemId);
        if(!archetype || !system)return;
        vehicle.archetype=archetype->get_id();vehicle.system=system->GetNickname();
        vehicle.driven=object==player;
        if(vehicle.name=="wagon")
            vehicle.coupled=s.onboard ? player && CmnTrain::Trailer(player)==object : s.parkedCoupled;
        Transform pose;if(!CargoLoading::Pose(object,pose))return;
        routePose(vehicle.pose,frame(pose));
        if(object->BodyPtr) {
            auto linear=PhySys::GetVelocity(object),angular=PhySys::GetAngularVelocityOS(object);
            vehicle.pose.velocity={linear.x,linear.y,linear.z};vehicle.pose.angularVelocity={angular.x,angular.y,angular.z};
        }
        ShipCacheRecord record;
        if(parked)boardingTransport(s,object,record);
        else snapshotTransport(object,arch,record);
        vehicle.health=record.RelativeHealth;
        for(auto const& item:record.Equipment.Items) {
            if(!item.get_arch_id() || !item.get_count())continue;
            auto* equipment=Archetype::GetEquipment(item.get_arch_id());if(!equipment)continue;
            auto* hp=item.get_hardpoint().Value;
            vehicle.equipment.push_back({equipment->get_id(),hp?hp:"",unsigned(item.get_count()),item.get_status(),item.is_equipped()!=0});
        }
        for(auto const& group:record.Groups)vehicle.groups.push_back({group.Id,group.Health});
        auto found=std::find_if(r.saved.fleet.vehicles.begin(),r.saved.fleet.vehicles.end(),
            [&](CargoRoute::Vehicle const& old){return old.name==name;});
        if(found==r.saved.fleet.vehicles.end())r.saved.fleet.vehicles.push_back(vehicle);else *found=vehicle;
    };
    if(s.onboard) {
        if(player && player->Id==s.onboard)capture("train",player,s.vehicleArch,false);
    } else capture("train",boarding(s),s.vehicleArch,true);
    if(auto* wagon=ship(s.carrier))capture("wagon",wagon,wagon->get_archetype()->get_id(),false);
    if(!r.saved.fleet.vehicles.empty())r.saved.fleet.deployed=true;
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
        bool success=present?routeChangePod(source,current,&original):CargoLoading::RestorePod(source,original);
        if(success)box.original.replaced=false;else pending=true;
    }
    r.saved.cleanupPending=pending;
}
bool routePrepareVehicle(State& vehicle,CShip* player,CargoRoute::Port const& port,
                         CargoRoute::ShipChoice const& choice) {
    T anchor;
    if(!routeFrame(port,anchor,true))return false;
    T pose=anchor*T{routeRotation(port.berthRotation),routeVector(port.berth)};
    vehicle.owner=routeRuntime().owner;
    vehicle.player.watch(player);
    vehicle.system=player->PhysicsSystemId;
    vehicle.vehicleArch=choice.ship;
    vehicle.rules.read();
    return prepareTransport(vehicle,player,pose,choice.trailer,false,choice.trailerLoadout);
}

bool vehicleHasCargo(CEqObj* vehicle) {
    EquipDescVector equipment;
    vehicle->get_equip_desc_list(equipment);
    for(auto* item=equipment.Begin;item!=equipment.End;++item)
        if(dynamic_cast<Archetype::CargoPod*>(Archetype::GetEquipment(item->get_arch_id())))return true;
    return false;
}
#include "cargo_shipyard.inl"

void routeReset() {
    auto& r=routeRuntime();
    if(r.owner) {
        routeRestoreOriginals();
        // The player ship belongs to the native save/transfer code, never the yard cleanup.
        clearYard();
    }
    TradeShipyard::cancelExchange();
    r.alternatives={};
    r.issuingPoint={};
    r.config=CargoRoute::Config();r.configured=false;
    r.saved=CargoRoute::State();r.owner=0;r.boxes.clear();r.preparedSources.clear();
    r.history.trips.clear();
    r.restoring=false;r.jumpArrived=false;r.critical=false;r.restoreControl=false;r.snapshot.clear();
}

bool routeRestoreVehicles(CShip* player) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    auto* world=SysDB_LookupSystem(player->PhysicsSystemId);if(!world)return false;
    auto& fleet=r.saved.fleet;
    if(!fleet.deployed)return false;
    {
        bool local=false;
        for(auto const& vehicle:fleet.vehicles)
            if(vehicle.driven || CreateID(vehicle.system.c_str())==player->PhysicsSystemId || fleet.inTransit)local=true;
        if(!local)return false;
        s.owner=r.owner;s.player.watch(player);s.system=player->PhysicsSystemId;s.rules.read();
        for(auto const& vehicle:r.saved.fleet.vehicles) {
            if(!vehicle.driven && CreateID(vehicle.system.c_str())!=player->PhysicsSystemId && !fleet.inTransit)continue;
            if(vehicle.name=="train") {
                if(!vehicle.driven && boarding(s))continue;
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
                if(ship(s.carrier))continue;
                s.parkedCoupled=vehicle.coupled;
                TrainCourier::Packet packet;packet.player=r.owner;packet.operation=TrainCourier::Operation::Register;
                if(!TrainCourierBridge(&packet)||packet.result!=1)return false;
                packet.operation=TrainCourier::Operation::Restore;
                auto& snapshot=packet.cargo;
                auto* arch=Archetype::GetShip(vehicle.archetype);if(!arch)return false;
                snapshot.arch=arch->get_id();snapshot.system=player->PhysicsSystemId;snapshot.hitpoints=int(vehicle.health*arch->HitPts);
                T pose=routePose(vehicle.pose);
                if(r.saved.fleet.inTransit) {Transform live;if(!CargoLoading::Pose(player,live))return false;pose=frame(live);}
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
                if(!TrainCourierBridge(&packet)||!packet.trailer || (snapshot.coupled && !packet.coupled))return false;
                s.carrier.watch(routeObject(packet.trailer));
                if(!ship(s.carrier))return false;
                if(!vehicle.coupled && carrier(s)) {
                    velocity(carrier(s),native(routeVector(vehicle.pose.velocity)));
                    PhySys::AddToAngularVelocityOS(carrier(s),native(routeVector(vehicle.pose.angularVelocity)));
                }
            }
        }
    }
    if(!s.onboard && !boarding(s) && !ship(s.carrier))return false;
    yard().count=1;yard().attempted=true;r.restoring=false;
    return true;
}

void routeRestoreBoxes(CShip* player) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    for(auto& box:r.saved.boxes) {
        if(box.system.empty() || CreateID(box.system.c_str())!=player->PhysicsSystemId || r.boxes[box.id].get())continue;
        if(box.location!=CargoRoute::Location::Loose && box.location!=CargoRoute::Location::Mounting &&
            box.location!=CargoRoute::Location::Intake)continue;
        auto* cargo=routeSpawn(box,player);if(!cargo)continue;
        if(box.location==CargoRoute::Location::Mounting) {
            unsigned slot=0;
            auto const& settings=CargoLoading::Settings(s.vehicleArch);
            if(settings.trailer)std::sscanf(box.hardpoint.c_str(),"HpCargo%u",&slot);
            else for(unsigned i=0;i<settings.mounts.size();++i)
                if(settings.mounts[i].hardpoint==box.hardpoint)slot=i+1;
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
void routeRemoveVehicle(char const* name) {
    auto& r=routeRuntime();
    r.saved.fleet.destroy(name);
    FDUMP(0x100001,"CargoFleet: destroyed player=%u role=%s",r.owner,name);
    yard().vehicles[0].parkedCoupled=false;

    // Damage to a vehicle is permanent. Only the contract owns penalties.
    if(!r.saved.licensed())return;
    for(auto& box:r.saved.boxes)
        if(box.location==CargoRoute::Location::Carrier && box.carrier==name)
            box.location=CargoRoute::Location::Lost;
    if(std::strcmp(name,"train")==0)r.saved.locomotiveLost=true;
    routeCloseService();
    r.saved.outcome=CargoRoute::Outcome::Failed;
    r.saved.cleanupPending=true;
}
void routeTransferred(State& state,bool returning) {
    auto& r=routeRuntime();
    r.saved.returnRemaining=0;
    if(returning && r.pendingChoice.ship && TradeShipyard::finishExchange(state))return;
    if(returning && r.critical) {
        routeRemoveVehicle("train");
        r.critical=false;r.saved.fleet.evacuating=false;
        vanish(state.boarding);state.parkingPending=false;
    }
    routeCapture();
}
void routeCheckService(CShip* player) {
    auto& r=routeRuntime();
    // The old abandonment countdown is disabled, including restored saves.
    r.saved.returnRemaining=0;
    if(!r.saved.serviceActive)return;
    auto* port=r.config.port(r.saved.terminal);
    if(port && r.saved.deliveryGranted && !routeFriendly(r.owner,*port))r.saved.deliveryGranted=false;
    if(port && routeInRange(*port,player))return;
    FDUMP(0x100002,"CargoRoute: out of service range port=%s",r.saved.terminal.c_str());
    routeCloseService();
}
void routeAdvanceDispatches(CShip* player,float dt) {
    if(!std::isfinite(dt) || dt<=0) return;
    auto& r=routeRuntime();
    for(auto& box:r.saved.boxes) {
        if(box.location!=CargoRoute::Location::Source || box.progress>=1 || CreateID(box.system.c_str())!=player->PhysicsSystemId) continue;
        auto* port=r.config.port(box.source);
        if(!port || !port->sourceHardpoints.empty() || port->terminalSlots.empty()) continue;
        auto* cargo=loot(r.boxes[box.id]);
        if(!cargo) continue;
        bool granted=r.saved.serviceActive && r.saved.pickupGranted && r.saved.terminal==box.source;
        float progress=box.progress;
        if(progress>0 || granted)
            progress=(std::min)(1.f,progress+dt/(port->travelSeconds+port->liftSeconds));
        // A missing model HP pauses the operation; it must not finish invisibly.
        if(!routePlaceDispatch(*port,box,cargo,progress)) continue;
        if(box.progress<1 && progress>=1) PhySys::SetCollisionState(cargo,true);
        box.progress=progress;
    }
}
void routeAdvanceIntakes(CShip* player,float dt) {
    auto& r=routeRuntime();
    for(auto& box:r.saved.boxes) {
        if(box.location!=CargoRoute::Location::Intake)continue;
        auto* port=r.config.port(box.destination);if(!port)continue;
        if(CreateID(box.system.c_str())!=player->PhysicsSystemId)continue;
        float duration=port->alignSeconds+port->travelSeconds+port->liftSeconds;
        auto* cargo=loot(r.boxes[box.id]);
        if(!cargo)continue;
        float progress=(std::min)(1.f,box.progress+dt/duration);
        float elapsed=progress*duration;
        T target;
        if(!port->terminalSlots.empty()) {
            TerminalPath path;
            Vector low,high;
            if(!routeTerminalPath(*port,box.bay,path) || !cargo->get_surface_extents(low,high))continue;
            V centre=(v(low)+v(high))*.5;
            // Reverse the same path used for dispatch, after capturing the load.
            target=dispatchPose(path.hidden,path.bottom,path.entry,centre,duration-elapsed,
                                port->travelSeconds,port->liftSeconds);
            if(elapsed<port->alignSeconds)
                target=blend(routePose(box.pose),target,elapsed/port->alignSeconds);
        } else {
            T anchor;
            Vector low,high;
            if(!routeFrame(*port,anchor) || !cargo->get_surface_extents(low,high))continue;
            V centre=(v(low)+v(high))*.5;
            anchor.p=anchor.point({double(box.bay)*port->baySpacing,0,0});
            T start=anchor.inverse()*routePose(box.pose);
            start.p=start.point(centre);
            M orientation=routeRotation({0,port->intakeYaw,0});
            V entry=routeVector(port->intake);
            target=anchor*deliveryPose(start,orientation,entry,{entry.x,entry.y,0},routeVector(port->finish),
                routeVector(port->lift),elapsed,port->alignSeconds,port->travelSeconds,port->liftSeconds);
            target.p=target.p-target.r.mul(centre);
        }
        if(!CargoLoading::MoveInstalling(cargo,native(target)))continue;
        box.progress=progress;
        if(progress<1 || !r.saved.finishIntake(box.id))continue;
        r.history.record(r.config,routeCatalog(),box,r.saved.stage,CargoRoute::Operation::Deliver);
        unsigned id=cargo->Id;
        FDUMP(0x100002,"CargoRoute: delivered box=%u object=%u port=%s bay=%u",box.id,id,port->nickname.c_str(),box.bay);
        pub::SpaceObj::Destroy(id,DESTROY_NORMAL);
        CargoLoading::Forget(id);
        r.boxes[box.id].watch(nullptr);
    }
}
bool routeIntake(CShip* player,CargoLoadingTest::Packet& p) {
    auto& r=routeRuntime();auto const* step=r.saved.current();
    if(!step || step->operation!=CargoRoute::Operation::Deliver || !r.saved.deliveryGranted || !r.saved.serviceActive)return false;
    auto const* port=r.config.port(step->terminal);if(!port || !routeFriendly(r.owner,*port))return false;
    CLoot* cargo=nullptr;auto* tractor=holding(player,cargo);auto* box=routeBox(cargo);
    if(!tractor || !box || box->location!=CargoRoute::Location::Loose)return false;
    if(!r.saved.deliveryOrder(*box))return false; // Native carrier mounting still runs.
    T anchor;Transform pose;if(!routeFrame(*port,anchor)||!CargoLoading::Pose(cargo,pose))return false;
    // Let an intentional return to the wagon win over a nearby receiving port.
    for(unsigned i=1;i<=r.saved.capacity;++i) {
        CargoLoading::Slot mount;
        if(CargoLoading::GetSlot(carrier(yard().vehicles[0]),i,cargo,3,mount) &&
            inside(frame(mount.entry),v(pose.Translation),v(mount.halfExtents)))return false;
    }
    Vector low,high;
    if(!cargo->get_surface_extents(low,high))return false;
    V centre=(v(low)+v(high))*.5;
    V position=frame(pose).point(centre);
    struct Candidate {unsigned bay;T entry;float distance;bool ready;};
    std::vector<Candidate> slots;
    unsigned count=port->terminalSlots.empty()?2:unsigned(port->terminalSlots.size());
    for(unsigned bay=0;bay<count;++bay) {
        bool busy=false;
        for(auto const& other:r.saved.boxes)
            if(other.location==CargoRoute::Location::Intake && other.destination==port->nickname && other.bay==bay)busy=true;
        if(busy)continue;
        T entry;
        if(port->terminalSlots.empty()) {
            entry=anchor*T{routeRotation({0,port->intakeYaw,0}),routeVector(port->intake)+V{bay*port->baySpacing,0,0}};
        } else {
            TerminalPath path;
            if(!routeTerminalPath(*port,bay,path))continue;
            entry=path.entry;entry.r=path.bottom.r;
        }
        float distance=float((position-entry.p).length());
        if(distance>250)continue;
        bool ready=inside(entry,position,routeVector(port->half));
        entry.p=entry.p-entry.r.mul(centre);
        slots.push_back({bay,entry,distance,ready});
    }
    if(slots.empty())return false;
    std::sort(slots.begin(),slots.end(),[](Candidate const& a,Candidate const& b) {
        if(a.ready!=b.ready)return a.ready;
        return a.distance<b.distance;
    });
    describeCargo(p,cargo,pose);
    for(auto const& candidate:slots) {
        CargoLoading::Slot slot;
        slot.entry=slot.seated=native(candidate.entry);slot.halfExtents=native(routeVector(port->half));
        zone(p,candidate.bay+1,slot,candidate.distance,candidate.ready);
    }
    auto const& best=slots.front();
    if(!best.ready || !r.saved.startIntake(box->id,best.bay))return true;
    routePose(box->pose,frame(pose));
    TractorMagnet::Stop(*tractor);
    CargoLoading::SetInstalling(cargo,true);
    PhySys::SetCollisionState(cargo,false);
    CargoLoading::MoveInstalling(cargo,pose);
    p.cargo=0;p.zoneCount=0;p.status=Status::Delivering;
    return true;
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
        if(!port->terminalSlots.empty() && box.progress<1)continue;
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
        if(!r.saved.release(box.id)) {
            TractorMagnet::Stop(*tractor);
            CargoLoading::SetInstalling(cargo,true);
            return true;
        }
        p.status=Status::Released;return true;
    }
    return false;
}
bool routePodDestroyed(CEqObj* source,std::string const& hardpoint) {
    if(!source || source->get_hit_pts()<=0)return false;
    CacheString name={StringAlloc(hardpoint.c_str(),false)};
    auto* pod=CECargoPod::cast(source->EquipManager.FindByHardpoint(name));
    if(!pod)return true;
    auto* contents=pod->GetContents();
    return pod->IsDestroyed() || pod->GetHitPoints()<=0 ||
        !contents || contents->IsDestroyed() || contents->GetHitPoints()<=0 || !contents->Count;
}
void routeDetectLoss(CShip* player) {
    auto& r=routeRuntime();auto& s=yard().vehicles[0];
    if(!r.configured || !r.saved.licensed() || r.restoring ||
       r.saved.fleet.inTransit || s.leaving || s.parkingPending)return;
    // Loss is a gameplay event. Render roots and physics surfaces may be unavailable.
    for(auto& box:r.saved.boxes) {
        if(box.system.empty() || CreateID(box.system.c_str())!=player->PhysicsSystemId)continue;
        bool lost=false;
        if(box.location==CargoRoute::Location::Carrier)
            lost=routePodDestroyed(carrier(s),box.hardpoint);
        if(box.location==CargoRoute::Location::Source) {
            auto* port=r.config.port(box.source);
            if(port && !port->sourceHardpoints.empty())if(auto* source=routeObject(port->object))
                if(r.preparedSources[port->nickname].get()==source)
                    lost=routePodDestroyed(source,box.sourceHardpoint);
        }
        if(lost) {
            FDUMP(0x100001,"CargoRoute: container lost player=%u box=%u location=%u",r.owner,box.id,unsigned(box.location));
            r.saved.lose(box.id);
            break;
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
            if(box.location==CargoRoute::Location::Source)
                if(auto* port=r.config.port(box.source))
                    if(!port->terminalSlots.empty()) routePlaceDispatch(*port,box,cargo,1);
            CargoLoading::SetInstalling(cargo,false);
            if(cargo->BodyPtr)PhySys::SetCollisionState(cargo,true);
            box.location=CargoRoute::Location::Loose;
        }
        if(cargo->PhysicsSystemId!=player->PhysicsSystemId ||
            (v(cargo->WorldPosition)-v(player->WorldPosition)).length()>25000) {
            unsigned id=cargo->Id;vanish(r.boxes[box.id]);CargoLoading::Forget(id);
        }
    }
}
bool routeResumeJump(CShip* player) {
    auto& r=routeRuntime();
    auto& fleet=r.saved.fleet;
    if(player->is_jumping())return false;
    if(!fleet.inTransit)return true;

    // Destination physics exists before JumpInAction starts. Only JumpInComplete
    // confirms the final gate pose. Loading a transit save has no live jump event.
    if(!r.restoring && !r.jumpArrived)return false;
    if(player->PhysicsSystemId!=CreateID(fleet.arrivalSystem.c_str()))return false;

    auto& s=yard().vehicles[0];
    if(auto* wagon=ship(s.carrier)) {
        unsigned wagonId=wagon->Id;
        TrainCourier::Packet packet;
        packet.player=r.owner;
        packet.operation=TrainCourier::Operation::ResumeCargo;
        if(!TrainCourierBridge(&packet) || packet.result!=1 || !packet.coupled || packet.trailer!=wagonId)
            return false;
    } else if(!routeRestoreVehicles(player))return false;

    s.system=player->PhysicsSystemId;
    for(auto& box:r.saved.boxes)
        if(box.location==CargoRoute::Location::Carrier)box.system=fleet.arrivalSystem;
    fleet.inTransit=false;
    fleet.arrivalSystem.clear();
    r.jumpArrived=false;
    FDUMP(0x100001,"CargoRoute: consist arrived player=%u system=%u",r.owner,s.system);
    return true;
}

void routeTick(float dt) {
    auto& r=routeRuntime();auto* player=playerShip(r.owner);
    if(!player || !player->BodyPtr || player->is_launching())return;
    if(!r.saved.fleet.deployed || !routeResumeJump(player))return;
    auto& s=yard().vehicles[0];
    if(s.leaving)return;
    if(s.parkingPending && !parkTransport(s,player))return;
    if(s.onboard && player->get_archetype()->get_id()!=s.vehicleArch)return;
    if(s.onboard) {
        s.onboard=player->Id;
        s.system=player->PhysicsSystemId;
    }
    s.player.watch(player);
    // Rebuild only missing local objects. Never spawn the initial loadout again
    // once the fleet has a snapshot, even after the contract has ended.
    bool restore=!yard().count;
    for(auto const& vehicle:r.saved.fleet.vehicles) {
        if(CreateID(vehicle.system.c_str())!=player->PhysicsSystemId)continue;
        if(vehicle.name=="train" && !s.onboard && !boarding(s))restore=true;
        if(vehicle.name=="wagon" && !ship(s.carrier))restore=true;
    }
    if(restore && !routeRestoreVehicles(player))return;
    if(s.system!=player->PhysicsSystemId)return;
    if(s.onboard && !CargoLoading::Settings(s.vehicleArch).trailer) {
        auto* system=Universe::get_system(player->PhysicsSystemId);
        for(auto& box:r.saved.boxes)
            if(box.location==CargoRoute::Location::Carrier && system)box.system=system->GetNickname();
    }
    if(r.critical && s.onboard==player->Id) {
        TrainCourier::Packet request;request.player=r.owner;
        if(auto* wagon=ship(s.carrier))request.trailer=wagon->Id;
        request.operation=TrainCourier::Operation::Register;TrainCourierBridge(&request);
        request.operation=TrainCourier::Operation::PrepareEvacuation;
        if(TrainCourierBridge(&request) && request.result==1) {
            routeCloseService();leaveTransport(s,player);
        }
        return;
    }
    if(r.saved.cleanupPending && r.saved.outcome!=CargoRoute::Outcome::Active)routeRestoreOriginals();
    routeDetectLoss(player);
    if(r.critical)return;
    routeFailedCargo(player);
    if(!r.configured || !r.saved.instance) {
        routeCapture();
        return;
    }
    auto const* step=r.saved.current();
    if(step && r.saved.accepted && r.saved.outcome==CargoRoute::Outcome::Active) {
        for(auto const& port:r.config.ports) {
            if(CreateID(port.system.c_str())!=player->PhysicsSystemId)continue;
            bool prepared=step->terminal==port.nickname && step->operation==CargoRoute::Operation::Pickup;
            for(auto const& box:r.saved.boxes)if(box.source==port.nickname && box.location!=CargoRoute::Location::Pending)prepared=true;
            if(prepared)routePrepareSource(port,player);
        }
    }
    if(r.saved.licensed())routeRestoreBoxes(player);
    routeCheckService(player);
    if(r.saved.advance()) {
        if(step->operation==CargoRoute::Operation::Pickup)
            for(auto const& box:r.saved.boxes)if(box.source==step->terminal)
                r.history.record(r.config,routeCatalog(),box,r.saved.stage-1,CargoRoute::Operation::Pickup);
        ++s.event;
        step=r.saved.current();
    }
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
        p.canBoard=r.configured && r.saved.licensed() && !p.onboard && parked && p.carrier==parked->Id && !s.active.get() &&
            parked->get_hit_pts()>0 && parked->PhysicsSystemId==player->PhysicsSystemId;
        if(p.canBoard)yard().boardingTarget=parked->Id;return 1;
    }
    if(p.command==CargoLoadingTest::Command::Leave) {p.canLeave=p.onboard && leaveTransport(s,player);return 1;}
    if(p.command!=CargoLoadingTest::Command::Tick)return 0;
    p.carrier=carrier(s)?carrier(s)->Id:0;
    if(p.onboard || r.saved.fleet.inTransit || p.suspended || p.dt<=0 || p.dt>.2f)return 1;
    if(!r.restoreControl)r.saved.magnetEnabled=p.magnet!=0;
    if(!r.configured || !r.saved.licensed())return 1;
    unsigned previous=s.event;
    CargoLoading::UpdateReturnBlocks(s.rules.height,s.rules.returnClearance);
    bool handled=routeReleaseDispatch(player,p) || routeIntake(player,p);
    if(!handled)tick(s,player,p);
    else if(s.active.get()) {auto mounting=p;mounting.zoneCount=0;tick(s,player,mounting);}
    p.status=handled?p.status:s.status;p.event=s.event;
    p.mounted=0;p.delivered=0;
    for(auto const& box:r.saved.boxes) {
        if(box.location==CargoRoute::Location::Carrier)++p.mounted;
        if(box.location==CargoRoute::Location::Delivered)++p.delivered;
    }
    if(s.event!=previous)routeCapture();
    return 1;
}

void routeDescribeOffer(CargoRoute::Packet& p,CargoRoute::Config const& config,
                        std::vector<CargoRoute::Stage> const& stages) {
    p.offer=CreateID(config.route.nickname.c_str());
    p.title=config.title;
    p.description=config.description;
    p.routeCount=0;
    CargoRoute::Itinerary* trip=nullptr;
    if(p.command==CargoRoute::Command::Query && p.buffer) {
        if(p.bufferSize==sizeof(CargoRoute::BoardInfo)) {
            auto& info=*reinterpret_cast<CargoRoute::BoardInfo*>(p.buffer);
            trip=&info.trip;
            info.cargoType=config.cargoType;
            info.workType=config.workType;
            info.peak=config.route.requiredSlots();
            info.capacity=routeRuntime().saved.capacity;
        } else if(p.bufferSize==sizeof(CargoRoute::Itinerary)) {
            trip=reinterpret_cast<CargoRoute::Itinerary*>(p.buffer);
        }
        if(trip)trip->count=0;
    }
    auto addStop=[&](CargoRoute::Port const* port) {
        if(!port)return;
        unsigned id=CreateID(port->system.c_str());
        if(!p.routeCount || p.routeSystems[p.routeCount-1]!=id) {
            if(p.routeCount)for(auto const& via:port->via) {
                if(p.routeCount>=std::size(p.routeSystems))return;
                p.routeSystems[p.routeCount++]=CreateID(via.c_str());
            }
            if(p.routeCount>=std::size(p.routeSystems))return;
            p.routeSystems[p.routeCount++]=id;
        }
        if(trip) {
            auto& stop=trip->stops[trip->count++];
            stop.system=id;
            stop.name=port->name;
            stop.position=native(routeVector(port->position));
            T anchor;
            if(routeFrame(*port,anchor))stop.position=native(anchor.p);
        }
    };
    if(!config.ports.empty() && !stages.empty() && stages.size()<std::size(p.routeSystems) &&
       config.ports.front().nickname!=stages.front().terminal)addStop(&config.ports.front());
    // Delivery and pickup at the same object share a single map stop.
    for(unsigned i=0;i<stages.size();++i) {
        if(i && stages[i].terminal==stages[i-1].terminal)continue;
        addStop(config.port(stages[i].terminal));
    }
    if(trip && p.bufferSize==sizeof(CargoRoute::BoardInfo)) {
        auto& info=*reinterpret_cast<CargoRoute::BoardInfo*>(p.buffer);
        info.returns=p.routeCount>1 && p.routeSystems[0]==p.routeSystems[p.routeCount-1];
        // A local return can end at another dock of the issuing base.
        if(!info.returns && !stages.empty()) {
            auto const& points=routeCatalog().points;
            auto* last=config.port(stages.back().terminal);
            if(last) {
                auto point=points.find(last->object);
                info.returns=point!=points.end() && point->second.root==config.base;
            }
        }
    }
}

bool routeWrongCargo(CShip* player) {
    CLoot* cargo=nullptr;
    if(!player || !routeRuntime().saved.deliveryGranted || !holding(player,cargo))return false;
    auto* box=routeBox(cargo);
    return box && box->location==CargoRoute::Location::Loose && !routeRuntime().saved.deliveryOrder(*box);
}

void routeFillManifest(unsigned playerId,CargoRoute::Manifest& manifest,bool currentOnly) {
    manifest.count=0;
    manifest.unloadSource=0;
    manifest.unloadCount=0;
    manifest.rejected=false;
    auto& r=routeRuntime();
    auto& state=r.saved;
    if(!state.accepted || !state.licensed() || !state.current())return;
    auto* player=playerShip(playerId);
    for(unsigned stage=state.stage;stage<state.stages.size();++stage) {
        if(currentOnly && stage!=state.stage)break;
        auto const& step=state.stages[stage];
        auto* port=r.config.port(step.terminal);
        if(!port)continue;
        bool pickup=step.operation==CargoRoute::Operation::Pickup;
        bool nearby=stage==state.stage && routeInRange(*port,player);
        // The miner changes its mounted shells as soon as the pickup stage starts.
        // The client needs their materials on approach. Only the highlights require proximity.
        bool fromSource=stage==state.stage && pickup && !port->sourceHardpoints.empty();
        if(fromSource && player && player->PhysicsSystemId==CreateID(port->system.c_str()))
            manifest.unloadSource=CreateID(port->object.c_str());
        unsigned first=manifest.count;
        for(auto const& box:state.boxes) {
            // The bay already owns cargo travelling inside the terminal.
            if(!state.outstanding(box,step) || box.location==CargoRoute::Location::Intake)continue;
            if(currentOnly && box.location==CargoRoute::Location::Mounting)continue;
            unsigned commodity=CreateID(box.commodity.c_str());
            unsigned i=first;
            while(i<manifest.count && manifest.items[i].commodity!=commodity)++i;
            if(i==manifest.count) {
                if(i==std::size(manifest.items))continue;
                manifest.items[i]={stage,port->name,commodity,0,pickup};
                ++manifest.count;
            }
            ++manifest.items[i].count;
            if(currentOnly || !nearby || manifest.unloadCount>=std::size(manifest.unload))continue;
            if(fromSource && box.location==CargoRoute::Location::Source)
                manifest.unload[manifest.unloadCount++]={CreateID(box.sourceHardpoint.c_str()),commodity};
            if(!pickup && box.location==CargoRoute::Location::Carrier && !box.hardpoint.empty())
                manifest.unload[manifest.unloadCount++]={CreateID(box.hardpoint.c_str()),commodity};
        }
    }
    manifest.rejected=routeWrongCargo(player);
}

void routeManifest(CargoRoute::Packet& p) {
    if(!p.buffer || p.bufferSize!=sizeof(CargoRoute::Manifest))return;
    routeFillManifest(p.player,*reinterpret_cast<CargoRoute::Manifest*>(p.buffer),false);
}

void routeDispatchInfo(unsigned playerId,CargoRoute::DispatchInfo& info) {
    auto const& r=routeRuntime();
    auto const& state=r.saved;
    auto const* step=state.current();
    auto* player=playerShip(playerId);
    info={};
    if(!player || !step || state.fleet.inTransit || player->is_jumping() || !state.licensed())return;
    auto const* port=state.accepted?r.config.port(step->terminal):&r.issuingPoint;
    if(!port)return;
    info.inSpace=true;
    info.aboard=yard().vehicles[0].onboard==player->Id;
    info.nearby=routeInRange(*port,player);
    if(!state.accepted)return;

    if(state.stage==0 && !state.stages.empty()) {
        if(auto* last=r.config.port(state.stages.back().terminal)) {
            info.destinationName=last->name;
            if(!last->voiceName.empty())info.destinationVoice=CreateID(last->voiceName.c_str());
        }
    }
    if(!port->voiceName.empty())info.voiceName=CreateID(port->voiceName.c_str());
    info.intakeHint=port->intakeHint;
    bool pickup=step->operation==CargoRoute::Operation::Pickup;
    info.granted=info.nearby && state.serviceActive && state.terminal==step->terminal &&
        (pickup?state.pickupGranted:state.deliveryGranted);
    routeFillManifest(playerId,info.manifest,true);
}

void routeDescribe(CargoRoute::Packet& p) {
    auto& r=routeRuntime();auto const& state=r.saved;
    p.active=r.owner==p.player;p.accepted=state.accepted;p.stage=state.stage;
    p.outcome=unsigned(state.outcome);p.reward=r.owner==p.player?state.reward:r.config.route.reward;p.paid=state.paid;p.penalties=state.penalties;
    p.locomotiveLost=state.locomotiveLost;
    p.restoreControl=r.restoreControl;p.magnetEnabled=state.magnetEnabled;
    p.employer=~0u;
    auto const& employer=r.owner==p.player?state.employer:r.config.route.employer;
    if(!employer.empty())pub::Reputation::GetReputationGroup(p.employer,employer.c_str());
    // The operator may commission a pickup elsewhere. Until a job is chosen,
    // the only destination is the local desk that issues the transport.
    auto const* step=state.accepted?state.current():nullptr;
    auto const* port=step?r.config.port(step->terminal):nullptr;
    if(!state.accepted && state.licensed())port=&r.issuingPoint;
    p.pickup=step && step->operation==CargoRoute::Operation::Pickup;
    p.remaining=step?state.remaining(step->operation):0;
    if(port && !port->object.empty()) {
        p.objective=CreateID(port->object.c_str());p.objectiveSystem=CreateID(port->system.c_str());
        p.objectivePosition=native(routeVector(port->position));p.objectiveName=port->name;
        T anchor;
        if(routeFrame(*port,anchor))p.objectivePosition=native(anchor.p);
    }
    routeDescribeOffer(p,r.config,r.owner==p.player?state.stages:r.config.route.stages);
}
void routeLoadAlternatives(unsigned terminal) {
    auto& r=routeRuntime();
    auto& offers=r.alternatives;
    if(offers.terminal==terminal || r.config.ports.empty())return;
    offers={};
    CargoRoute::Config remote;
    auto* local=&r.config;
    if(terminal!=CreateID(local->ports.front().object.c_str())) {
        auto const& terminals=routeCatalog().terminals;
        auto base=terminals.find(terminal);
        if(base==terminals.end() || !routeLicense(base->second,remote))return;
        local=&remote;
    }
    offers.terminal=terminal;
    unsigned primary=CreateID(local->route.nickname.c_str());
    if(local->route.requiredSlots()<=r.saved.capacity) {
        offers.items.push_back(*local);
        offers.index[primary]=0;
    }
    for(auto const& file:routeFiles()) {
        if(file==LicenseRoute)continue;
        CargoRoute::Config config;
        if(!readRoute(config,file.c_str()) || config.retired ||
           config.base!=local->base || config.ports.empty() ||
           config.ports.front().object!=local->ports.front().object)continue;
        // Older world builds referenced removed standalone fixtures.
        bool valid=true;
        for(auto const& port:config.ports)
            if(port.terminalSlots.empty() && port.sourceHardpoints.empty())valid=false;
        if(!valid || config.route.requiredSlots()>r.saved.capacity)continue;
        unsigned id=CreateID(config.route.nickname.c_str());
        if(!id || id==primary || !offers.index.emplace(id,offers.items.size()).second) {
            FDUMP(0x100001,"CargoRoute: duplicate or invalid offer in %s",file.c_str());
            continue;
        }
        offers.items.push_back(std::move(config));
    }
    // Keep the published order independent of the language and filesystem order.
    auto first=offers.items.begin();
    if(offers.index.count(primary))++first;
    std::stable_sort(first,offers.items.end(),[](auto const& a,auto const& b) {
        return a.title<b.title;
    });
    auto const& boards=routeCatalog().boards;
    auto board=boards.find(CreateID(local->base.c_str()));
    if(board!=boards.end())for(auto const& offer:board->second) {
        if(offer.ports.front().object!=local->ports.front().object || offer.route.capacity>r.saved.capacity)continue;
        unsigned id=CreateID(offer.route.nickname.c_str());
        if(offers.index.count(id) || !routeValidGoods(offer))continue;
        offers.index[id]=offers.items.size();
        offers.items.push_back(offer);
    }
    for(size_t i=0;i<offers.items.size();++i) {
        unsigned id=CreateID(offers.items[i].route.nickname.c_str());
        offers.index[id]=i;
    }
}

bool routeCanOrder(unsigned terminal) {
    auto& r=routeRuntime();
    auto& s=yard().vehicles[0];
    auto const* step=r.saved.current();
    if(!step || !r.saved.licensed() || r.saved.accepted || !r.saved.fleet.deployed ||
       r.restoring || r.pendingChoice.ship || r.critical || s.leaving || s.parkingPending ||
       s.active.get() || !carrier(s) || (!s.onboard && !boarding(s)))return false;
    auto* port=r.config.port(step->terminal);
    if(!port || terminal!=CreateID(port->object.c_str()))port=routeCatalog().terminal(terminal);
    if(!port || !routeFriendly(r.owner,*port))return false;
    routeLoadAlternatives(terminal);
    return !r.alternatives.items.empty();
}

bool routeAcceptContract(unsigned terminal,unsigned offer) {
    if(!routeCanOrder(terminal))return false;
    auto& r=routeRuntime();
    auto selected=r.alternatives.index.find(offer);
    if(selected==r.alternatives.index.end())return false;
    auto const& config=r.alternatives.items[selected->second];
    if(config.route.requiredSlots()>r.saved.capacity)return false;
    CargoRoute::State contract;
    if(!contract.begin(config.route,r.saved.instance))return false;
    auto const& origin=config.ports.front().nickname;
    if(contract.current()->terminal==origin && !contract.openService(origin,"train"))return false;
    contract.accepted=true;
    contract.capacity=r.saved.capacity;
    contract.fleet=r.saved.fleet;
    contract.shipyard=r.issuingPoint.object;
    contract.magnetEnabled=r.saved.magnetEnabled;
    r.history.start(config);
    r.config=config;
    r.saved=std::move(contract);
    r.alternatives={};
    r.snapshot.clear();
    return true;
}

int routeQueryTerminal(CargoRoute::Packet& p) {
    using CargoRoute::Result;
    auto& r=routeRuntime();
    CargoRoute::TerminalActions* available=nullptr;
    if(p.buffer && p.bufferSize==sizeof(CargoRoute::TerminalActions)) {
        available=reinterpret_cast<CargoRoute::TerminalActions*>(p.buffer);
        *available={};
    }
    auto* desk=TradeShipyard::point(p.target);
    auto* player=playerShip(p.player);
    auto const* port=desk;
    for(auto const& candidate:r.config.ports)
        if(CreateID(candidate.object.c_str())==p.target) {port=&candidate;break;}
    if(!port && r.saved.licensed() && !r.saved.accepted)port=routeCatalog().terminal(p.target);
    if(!port)return 0;
    unsigned requested=p.offer;
    routeDescribe(p);
    p.result=routeInRange(*port,player)?Result::Ready:Result::OutOfRange;
    p.canAccept=0;
    p.alternative=0;
    if(p.result!=Result::Ready || !p.active)return 1;
    p.canAccept=routeCanOrder(p.target);
    if(available) {
        auto& actions=*available;
        if(desk) {
            actions.ships=TradeShipyard::canIssue(*desk,player);
            actions.exchanging=r.pendingChoice.ship!=0;
            actions.selectedShip=TradeShipyard::selectedShip();
        }
        actions.contracts=p.canAccept!=0;
        if(p.accepted && !p.outcome && p.objective==p.target && p.remaining && carrier(yard().vehicles[0])) {
            actions.pickup=p.pickup && !r.saved.pickupGranted;
            actions.deliver=!p.pickup && !r.saved.deliveryGranted && routeFriendly(p.player,*port);
        }
    }
    if(!p.buffer || (p.bufferSize!=sizeof(CargoRoute::Itinerary) && p.bufferSize!=sizeof(CargoRoute::BoardInfo)))return 1;
    if(!p.canAccept)return 0;
    auto const& offers=r.alternatives;
    size_t index=0;
    if(requested) {
        auto found=offers.index.find(requested);
        if(found==offers.index.end())return 0;
        index=found->second;
    }
    auto const& config=offers.items[index];
    routeDescribeOffer(p,config,config.route.stages);
    p.reward=config.route.reward;
    if(index+1<offers.items.size())p.alternative=CreateID(offers.items[index+1].route.nickname.c_str());
    return 1;
}

int routeDispatch(CargoRoute::Packet& p) {
    using CargoRoute::Command;using CargoRoute::Result;
    auto& r=routeRuntime();
    if(p.command==Command::Reset) {if(r.owner==p.player)routeReset();return 1;}
    if(p.command==Command::Available) {
        CargoRoute::Config license;
        if(!routeLicense(p.base,license))p.result=Result::None;
        else p.result=!r.owner || r.saved.paid?Result::Ready:Result::Invalid;
        return 1;
    }
    if(p.command==Command::Issue) {
        unsigned base=0;pub::Player::GetBase(p.player,base);
        if(r.owner && (r.owner!=p.player || !r.saved.paid))return 0;
        CargoRoute::Config license;
        CargoRoute::State next;
        if(!routeLicense(base,license) || !next.begin(license.route,r.saved.instance+1))return 0;
        if(!r.owner)clearYard();
        else {
            routeRestoreOriginals();
            if(!r.history.trips.empty())r.history.trips.back().outcome=r.saved.outcome;
            next.fleet=r.saved.fleet;
            next.capacity=r.saved.capacity;
            next.magnetEnabled=r.saved.magnetEnabled;
        }
        r.boxes.clear();r.preparedSources.clear();r.snapshot.clear();r.alternatives={};
        r.config=std::move(license);r.configured=true;r.issuingPoint=r.config.ports.front();
        next.shipyard=r.issuingPoint.object;
        r.saved=std::move(next);
        r.owner=p.player;p.result=Result::Ready;routeDescribe(p);return 1;
    }
    if(p.command==Command::Load) {
        if(!p.buffer || p.bytes>p.bufferSize || !p.bytes)return 0;
        CargoRoute::State restored;
        CargoRoute::History history;
        if(!CargoRoute::loadSnapshot(std::string(p.buffer,p.bytes),restored,history))return 0;
        CargoRoute::Config config;
        bool matched=false;
        if(restored.instance) {
            matched=readSavedRoute(restored,config);
            for(auto const& step:restored.stages)if(!config.port(step.terminal))matched=false;
            if(matched && !routeResolveModels(restored))matched=false;
            for(auto const& box:restored.boxes)
                if(box.original.replaced && (!Archetype::GetEquipment(box.original.shell) ||
                   !Archetype::GetEquipment(box.original.commodity)))matched=false;
            if(!matched && !restored.fleet.deployed)return 0;
        }
        for(auto const& vehicle:restored.fleet.vehicles) {
            if(!Archetype::GetShip(vehicle.archetype))return 0;
            for(auto const& item:vehicle.equipment)if(!Archetype::GetEquipment(item.archetype))return 0;
        }
        routeReset();
        r.configured=matched;
        r.config=matched?std::move(config):CargoRoute::Config{};
        if(matched)r.issuingPoint=r.config.ports.front();
        if(!restored.shipyard.empty() && restored.shipyard!=r.issuingPoint.object) {
            auto* point=routeCatalog().terminal(CreateID(restored.shipyard.c_str()));
            r.issuingPoint=point?*point:CargoRoute::Port{};
        }
        r.history=std::move(history);
        if(matched && restored.accepted && r.history.trips.empty())r.history.start(r.config);
        if(restored.deliveryGranted) {
            auto* receiver=r.config.port(restored.terminal);
            if(!receiver || !routeFriendly(p.player,*receiver))restored.deliveryGranted=false;
        }
        r.saved=restored;r.owner=p.player;
        // A previous lease can leave an empty CargoFleet. Only saved vehicles need restoring.
        r.restoring=!restored.fleet.vehicles.empty();
        r.restoreControl=matched && restored.magnetEnabled;
        r.critical=restored.fleet.evacuating;
        routeDescribe(p);return 1;
    }
    if(p.command==Command::Query && p.target)return routeQueryTerminal(p);
    if(!r.owner || r.owner!=p.player)return 0;
    if(p.command==Command::Ships || p.command==Command::SelectShip) {
        auto* point=TradeShipyard::point(p.target);
        auto* player=playerShip(p.player);
        if(!point)return 0;
        p.result=Result::Invalid;
        if(!routeInRange(*point,player)) {p.result=Result::OutOfRange;return 1;}
        if(p.command==Command::SelectShip) {
            if(TradeShipyard::select(*point,player,p.offer))
                p.result=r.pendingChoice.ship?Result::Exchanging:Result::Granted;
        } else if(p.buffer && p.bufferSize==sizeof(CargoRoute::ShipList) && TradeShipyard::canIssue(*point,player)) {
            *reinterpret_cast<CargoRoute::ShipList*>(p.buffer)=TradeShipyard::availableShips();
            p.result=Result::Ready;
        }
        return 1;
    }
    if(p.command==Command::AcknowledgePenalty) {
        if(r.saved.outcome!=CargoRoute::Outcome::Failed && r.saved.outcome!=CargoRoute::Outcome::Cancelled)return 0;
        r.saved.penalties|=p.penalties;
        return 1;
    }
    unsigned requested=p.offer;
    routeDescribe(p);
    if(p.command==Command::Query && !p.target) {
        if(p.buffer && p.bufferSize==sizeof(CargoRoute::DispatchInfo))
            routeDispatchInfo(p.player,*reinterpret_cast<CargoRoute::DispatchInfo*>(p.buffer));
        else
            routeManifest(p);
        return 1;
    }
    if(p.command==Command::Save) {
        if(r.snapshot.empty()) {routeCapture();if(!CargoRoute::saveSnapshot(r.saved,r.history,r.snapshot))return 0;}
        p.bytes=unsigned(r.snapshot.size());
        if(!p.buffer || r.snapshot.size()+1>p.bufferSize)return 0;
        std::memcpy(p.buffer,r.snapshot.c_str(),r.snapshot.size()+1);r.snapshot.clear();return 1;
    }
    if(p.command==Command::Tick) {
        if(std::isfinite(p.dt) && p.dt>0 && p.dt<=1)routeTick(p.dt);
        routeDescribe(p);return 1;
    }
    if(p.command==Command::Abort && r.saved.licensed()) {r.saved.outcome=CargoRoute::Outcome::Cancelled;r.saved.cleanupPending=true;routeCloseService();return 1;}
    if(p.command==Command::AcknowledgePayment) {if(r.saved.outcome==CargoRoute::Outcome::Complete)r.saved.paid=true;return 1;}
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
        if(!player || !p.system)return 0;
        if(r.saved.fleet.inTransit)return 1;
        auto* system=Universe::get_system(p.system);if(!system)return 0;
        routeCapture();
        routeCloseService();
        if(!ship(s.carrier) || CmnTrain::Trailer(player)!=ship(s.carrier))return 1;
        TrainCourier::Packet request;request.player=p.player;request.operation=TrainCourier::Operation::Register;request.trailer=carrier(s)->Id;
        if(!TrainCourierBridge(&request)||request.result!=1)return 0;
        request.operation=TrainCourier::Operation::SuspendCargo;request.system=p.system;
        if(!TrainCourierBridge(&request)||request.result!=1)return 0;
        r.jumpArrived=false;
        r.saved.fleet.inTransit=true;
        r.saved.fleet.arrivalSystem=system->GetNickname();
        return 1;
    }
    if(p.command==Command::JumpEnd) {
        if(r.saved.fleet.inTransit && p.system==CreateID(r.saved.fleet.arrivalSystem.c_str())) {
            r.jumpArrived=true;
            FDUMP(0x100001,"CargoRoute: jump-in complete player=%u system=%u",p.player,p.system);
        }
        return 1;
    }
    auto const* step=r.saved.current();
    auto* port=step?r.config.port(step->terminal):nullptr;
    if(p.command==Command::Accept && (!port || p.target!=CreateID(port->object.c_str())))
        port=routeCatalog().terminal(p.target);
    if(!port || p.target!=CreateID(port->object.c_str()))return 0;
    if(!routeInRange(*port,player)) {p.result=Result::OutOfRange;return 1;}
    p.result=Result::Invalid;
    if(r.saved.outcome!=CargoRoute::Outcome::Active || !carrier(s))return 1;
    if(p.command==Command::Accept) {
        if(routeAcceptContract(p.target,requested))p.result=Result::Granted;
    } else if(p.command==Command::Pickup || p.command==Command::Deliver) {
        if(!r.saved.accepted || (p.command==Command::Pickup)!=(step->operation==CargoRoute::Operation::Pickup))return 1;
        if(p.command==Command::Deliver && !routeFriendly(p.player,*port))return 1;
        if(p.command==Command::Pickup && !port->sourceHardpoints.empty() &&
           !routePrepareSource(*port,player)) {
            FDUMP(0x100001,"CargoRoute: unable to prepare pickup on %s",port->object.c_str());
            return 1;
        }
        if(r.saved.openService(port->nickname,"train") &&
            r.saved.grant(p.command==Command::Pickup?CargoRoute::Operation::Pickup:CargoRoute::Operation::Deliver)) {
            r.saved.returnRemaining=0;p.result=Result::Granted;
            FDUMP(0x100002,"CargoRoute: service granted port=%s pickup=%u",port->nickname.c_str(),unsigned(r.saved.pickupGranted));
        }
    }
    routeDescribe(p);return 1;
}
