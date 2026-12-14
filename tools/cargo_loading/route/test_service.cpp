using namespace CargoRoute;
Packet query() {
    Packet p;p.player=1;p.target=CreateID("terminal");
    assert(queryTerminal(p)==1);
    return p;
}
Result request(Command command) {
    Packet p;p.player=1;p.target=CreateID("terminal");p.command=command;
    assert(requestService(p)==1);
    return p.result;
}
void checkManifest(CargoRoute::State& state) {
    auto& port=runtime.config.ports[0];
    port.nickname="bielefeld";port.system="om15";port.name=238463;
    Port next;next.nickname="leipzig";next.name=238464;next.system="om15";
    runtime.config.ports.push_back(next);
    next.nickname="matilda";next.name=238465;runtime.config.ports.push_back(next);
    next.nickname="mannheim";next.name=238466;next.system="rh_stut";runtime.config.ports.push_back(next);
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("om15");
    player.WorldPosition=terminal.WorldPosition;
    auto read=[] {
        Packet hud;hud.player=1;
        Manifest list;
        hud.buffer=reinterpret_cast<char*>(&list);hud.bufferSize=sizeof(list);
        routeDescribe(hud);
        routeManifest(hud);
        assert(hud.objectiveName==238463 && !hud.pickup);
        return list;
    };
    auto list=read();
    unsigned rows=state.stages.size()==5?8:6;
    assert(list.count==rows && !list.rejected && list.unloadCount==3);
    assert(list.items[3].name==238464 && list.items[3].count==3);
    assert(list.items[5].commodity==CreateID("comm_basic_weapons"));
    if(rows==8) {
        assert(list.items[6].name==238465 && list.items[6].pickup && list.items[6].count==8);
        assert(list.items[7].name==238466 && !list.items[7].pickup && list.items[7].count==8);
    }
    for(auto const& box:state.boxes)if(box.location==Location::Carrier)
        assert(list.needsUnload(CreateID(box.hardpoint.c_str()),CreateID(box.commodity.c_str()))==
               (box.destination=="bielefeld"));
    assert(!list.needsUnload(CreateID(state.find(3)->hardpoint.c_str()),CreateID("comm_basic_weapons")));
    assert(list.items[0].commodity==CreateID("comm_basic_consumer") && list.items[0].count==1);
    assert(list.items[1].commodity==CreateID("comm_basic_water") && list.items[1].count==1);
    assert(list.items[2].commodity==CreateID("comm_munitions") && list.items[2].count==1);
    player.WorldPosition.x+=501;
    assert(read().count==rows && !read().unloadCount);
    assert(request(Command::Deliver)==Result::OutOfRange);
    terminalPresent=false;
    assert(read().count==rows && !read().unloadCount);
    terminalPresent=true;
    player.WorldPosition=terminal.WorldPosition;
    assert(state.openService("bielefeld","train") && state.grant(Operation::Deliver));
    held.box=8;assert(state.release(8) && read().rejected);
    held.box=7;assert(state.release(7) && !read().rejected);
    assert(state.startIntake(7,0));
    list=read();
    assert(list.count==rows-1 && list.items[1].commodity==CreateID("comm_munitions"));
    assert(list.unloadCount==2 && !list.needsUnload(CreateID(state.find(2)->hardpoint.c_str()),CreateID("comm_basic_water")));
    held.box=0;
    assert(state.finishIntake(7) && read().count==rows-1);
    state.outcome=Outcome::Complete;
    assert(!read().count && !read().unloadCount);
    std::puts("PASS: Bielefeld manifest before hail, range, wrong load and interchangeable water, no double count.");
}

void checkJump(char const* saveFile) {
    auto& state=runtime.saved;
    auto& vehicle=storage.vehicles[0];
    wagon.Id=52;
    vehicle.onboard=player.Id;
    vehicle.carrier.watch(&wagon);
    player.PhysicsSystemId=CreateID("rh_biz");
    jumpTarget=CreateID("om15");
    unsigned departure[]={player.Id,1};
    unsigned arrival[]={jumpTarget,player.Id};
    unsigned wrongShip[]={jumpTarget,99},wrongSystem[]={CreateID("rh_biz"),player.Id};
    state.boxes[0].location=Location::Carrier;
    state.boxes[0].system="rh_biz";
    CargoFleetJump(false,departure);
    CargoFleetJump(false,departure);
    assert(state.fleet.inTransit && suspends==1 && !attached);
    auto snapshot=state;
    player.PhysicsSystemId=jumpTarget;
    // The destination is live for several ticks before JumpInAction exists.
    for(int i=0;i<60;++i)assert(!routeResumeJump(&player));
    CargoFleetJump(true,wrongShip);
    CargoFleetJump(true,wrongSystem);
    assert(!routeResumeJump(&player) && !attempts);
    player.jumping=true;
    CargoFleetJump(true,arrival);
    assert(!routeResumeJump(&player) && !attempts);
    player.jumping=false;
    player.PhysicsSystemId=CreateID("rh_biz");
    assert(!routeResumeJump(&player) && !attempts);
    player.PhysicsSystemId=jumpTarget;
    for(int i=0;i<3;++i) {
        assert(!routeResumeJump(&player) && state.fleet.inTransit);
        assert(state.boxes[0].system=="rh_biz");
    }
    assert(routeResumeJump(&player) && !state.fleet.inTransit && attached);
    assert(vehicle.system==jumpTarget && state.boxes[0].system=="om15");
    CargoFleetJump(true,arrival);
    assert(routeResumeJump(&player) && attempts==4 && !restores);
    // A manually detached wagon stays behind. The next jump must wait again.
    attached=false;CargoFleetJump(false,departure);
    assert(!state.fleet.inTransit && suspends==1);
    attached=true;CargoFleetJump(false,departure);
    assert(!routeResumeJump(&player) && attempts==4 && suspends==2);
    CargoFleetJump(true,arrival);
    assert(routeResumeJump(&player) && attempts==5);

    if(saveFile) {
        std::ifstream input(saveFile);
        std::string text((std::istreambuf_iterator<char>(input)),{});
        assert(load(text,snapshot) && snapshot.fleet.inTransit);
        assert(snapshot.fleet.vehicles.size()==2 && snapshot.fleet.vehicles[1].coupled);
        assert(snapshot.current()->terminal=="bielefeld" && snapshot.boxes.size()==16);
    }
    state=snapshot;
    runtime.restoring=true;
    vehicle.carrier.watch(nullptr);
    player.PhysicsSystemId=CreateID("rh_biz");
    assert(!routeResumeJump(&player) && !restores);
    player.PhysicsSystemId=jumpTarget;
    assert(routeResumeJump(&player) && restores==1 && !state.fleet.inTransit);
    assert(routeResumeJump(&player) && restores==1 && attempts==5);
    unsigned loaded=0;
    for(auto const& box:state.boxes)if(box.location==Location::Carrier) {
        assert(box.system=="om15");
        ++loaded;
    }
    if(saveFile) {
        assert(loaded==8);
        std::string text;
        assert(save(state,text) && load(text,state));
        std::puts("PASS: actual transit autosave, coupled wagon, eight loads in Omega-15, save roundtrip.");
    }
    if(!saveFile) {
        Route definition;
        definition.nickname="supply";definition.employer="trade";
        definition.stages={{"bismarck",Operation::Pickup},{"bielefeld",Operation::Deliver},{"leipzig",Operation::Deliver}};
        definition.lots={{"comm_basic_consumer","","bismarck","bielefeld",1,1000},
                         {"comm_basic_water","","bismarck","bielefeld",1,1000},
                         {"comm_munitions","","bismarck","bielefeld",1,1000},
                         {"comm_basic_consumer","","bismarck","leipzig",3,1000},
                         {"comm_basic_water","","bismarck","leipzig",1,1000},
                         {"comm_basic_weapons","","bismarck","leipzig",1,1000}};
        state={};assert(state.begin(definition,3));state.stage=1;state.accepted=true;
        for(auto& box:state.boxes) {
            box.system="om15";box.location=Location::Carrier;
            box.hardpoint="HpCargo0"+std::to_string(box.id);
        }
    }
    checkManifest(state);
    std::puts("PASS: jump event order, foreign events, resume retries, exact coupling, repeat jump, transit load.");
}

#include "test_miner.cpp"

int main(int argc,char** argv) {
    Port port;port.nickname="origin";port.object="terminal";port.system="system";
    runtime.config.ports.push_back(port);
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("system");
    terminal.WorldPosition={1000,2000,3000};
    player.WorldPosition={1500,2000,3000};
    // Preview has no contract owner, train, docking behavior or control interface.
    carrierPresent=false;
    assert(query().result==Result::Ready && !query().canAccept);
    assert(!runtime.saved.instance && !runtime.saved.serviceActive);
    player.WorldPosition.x=1500.01f;
    assert(query().result==Result::OutOfRange);
    player.WorldPosition={1300,2400,3000};
    assert(query().result==Result::Ready); // Exact 500 m in two dimensions.
    player.WorldPosition.z=3001;
    assert(query().result==Result::OutOfRange);
    player.WorldPosition=terminal.WorldPosition;
    terminal.PhysicsSystemId=CreateID("elsewhere");
    assert(query().result==Result::OutOfRange);
    terminal.PhysicsSystemId=player.PhysicsSystemId;
    terminal.health=0;assert(query().result==Result::OutOfRange);terminal.health=100;
    terminalPresent=false;assert(query().result==Result::OutOfRange);terminalPresent=true;
    Packet unknown;unknown.player=1;unknown.target=CreateID("ordinary_base");
    assert(queryTerminal(unknown)==0 && unknown.result==Result::None);

    Route route;route.nickname="supply";route.employer="trade";
    route.stages={{"origin",Operation::Pickup},{"destination",Operation::Deliver}};
    route.lots={{"water","pod","origin","destination",1,1000,100}};
    runtime.config.route=route;
    runtime.config.vehicle="transport";
    storage.vehicles[0].vehicleArch=CreateID("transport");
    storage.vehicles[0].carrier.watch(&player);
    assert(runtime.saved.begin(route,1));runtime.owner=1;carrierPresent=true;
    assert(query().canAccept);
    std::string before,after;
    assert(save(runtime.saved,before));query();assert(save(runtime.saved,after));assert(before==after);
    assert(request(Command::Accept)==Result::Granted);
    assert(runtime.saved.accepted && runtime.saved.serviceActive);
    assert(query().result==Result::Ready && !query().canAccept); // Reopen for inspection.
    assert(request(Command::Accept)==Result::Invalid); // No duplicate acceptance.
    assert(request(Command::Deliver)==Result::Invalid);
    assert(request(Command::Pickup)==Result::Granted && runtime.saved.pickupGranted);
    runtime.saved.boxes[0].location=Location::Source;
    runtime.saved.boxes[0].system="system";runtime.saved.boxes[0].sourceHardpoint="HpCargo01";
    // Leaving range revokes permission; no new container can be detached.
    player.WorldPosition.x+=501;routeCheckService(&player);
    assert(!runtime.saved.serviceActive && !runtime.saved.pickupGranted);
    assert(!runtime.saved.release(1) && request(Command::Pickup)==Result::OutOfRange);
    assert(runtime.saved.returnRemaining==0); // Still aboard the train.
    player.WorldPosition=terminal.WorldPosition;
    assert(request(Command::Pickup)==Result::Granted && runtime.saved.release(1));
    storage.vehicles[0].onboard=0;
    player.WorldPosition.x+=501;routeCheckService(&player);
    assert(runtime.saved.returnRemaining==0);
    runtime.saved.returnRemaining=50;routeCheckService(&player);
    assert(runtime.saved.returnRemaining==0); // Old countdowns are discarded too.
    // Being outside the service area never abandons or penalizes the train.
    for(unsigned i=0;i<600;++i) {
        routeCheckService(&player);
        assert(runtime.saved.returnRemaining==0 && runtime.saved.outcome==Outcome::Active);
        assert(!runtime.saved.locomotiveLost && !runtime.saved.penalties);
    }
    player.WorldPosition=terminal.WorldPosition;routeCheckService(&player);
    assert(request(Command::Pickup)==Result::Granted && runtime.saved.returnRemaining==0);
    // Service can move to the next terminal without an obsolete Unmoor action.
    runtime.saved.stage=1;
    assert(runtime.saved.openService("destination","train"));
    assert(!runtime.saved.pickupGranted && runtime.saved.grant(Operation::Deliver));
    routeCheckService(&player);
    assert(runtime.saved.returnRemaining==0 && runtime.saved.outcome==Outcome::Active);
    // Reopen the board before accepting the local contract.
    assert(load(before,runtime.saved));
    supply=runtime.config;
    supply.route.nickname="regional";supply.route.reward=80000;supply.title=238441;
    supply.vehicle="locomotive";supply.trailer="four_sections";
    supply.ports[0].terminalSlots.resize(12);
    Port far=port;far.nickname="destination";far.system="other";far.object="far";far.name=99;
    supply.ports.push_back(far);
    Itinerary trip;
    auto preview=[&](unsigned offer) {
        Packet p;p.player=1;p.target=CreateID("terminal");p.offer=offer;
        p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
        assert(queryTerminal(p)==1);
        return p;
    };
    assert(!preview(0).alternative); // A removed fixture cannot be offered.
    supply.ports.back().terminalSlots.resize(12);
    unsigned id=CreateID("regional");
    assert(preview(0).alternative==id);
    auto second=preview(id);
    assert(second.title==238441 && second.reward==80000 && second.routeCount==2);
    assert(trip.count==2 && trip.stops[1].name==99);
    assert(save(runtime.saved,after) && before==after);
    auto accept=[&](unsigned offer) {
        Packet p;p.player=1;p.target=CreateID("terminal");p.offer=offer;p.command=Command::Accept;
        assert(requestService(p)==1);
        return p.result;
    };
    auto& vehicle=storage.vehicles[0];vehicle.onboard=player.Id;
    assert(accept(id+1)==Result::Invalid);
    prepareOk=false;assert(accept(id)==Result::Invalid);
    prepareOk=true;leaveOk=false;assert(accept(id)==Result::Invalid);
    assert(!runtime.pendingContract.instance && save(runtime.saved,after) && before==after);
    leaveOk=true;assert(accept(id)==Result::Granted && vehicle.leaving);
    assert(!runtime.saved.accepted && !query().canAccept && accept(id)==Result::Invalid);
    routeCancelExchange();vehicle.leaving=false;
    assert(!runtime.saved.accepted && !runtime.pendingContract.instance);
    assert(accept(id)==Result::Granted);
    vehicle.leaving=false;vehicle.onboard=0;
    assert(routeFinishExchange(vehicle) && carrier(vehicle)==&wagon && boarding(vehicle)==&loco);
    assert(runtime.saved.route=="regional" && runtime.saved.accepted && runtime.saved.serviceActive);
    assert(!preview(0).alternative && accept(id)==Result::Invalid);
    assert(request(Command::Pickup)==Result::Granted);
    assert(save(runtime.saved,after));
    CargoRoute::State restored;assert(load(after,restored) && restored.route=="regional");
    assert(load(before,runtime.saved));runtime.config.route=route;runtime.config.vehicle="transport";
    runtime.config.trailer.clear();vehicle.vehicleArch=CreateID("transport");
    vehicle.carrier.watch(&player);vehicle.boarding.watch(&player);
    assert(preview(0).alternative==id);
    assert(accept(id)==Result::Granted && runtime.saved.accepted && !vehicle.leaving);
    assert(carrier(vehicle)==&wagon && boarding(vehicle)==&loco);
    checkJump(argc>5?argv[5]:nullptr);
    checkMiner(argv[1],argv[2],argv[3]);
    checkGasMiner(argv[1],argv[4]);
    std::puts("PASS: preview, offer identity, parked and piloted exchanges, rollback, save, permissions.");
    std::puts("PASS: terminal preview; 500 m boundary; wrong/missing/dead targets; read-only queries; acceptance; permissions; no evacuation timeout.");
}
