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
int main() {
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
    std::puts("PASS: terminal preview; 500 m boundary; wrong/missing/dead targets; read-only queries; acceptance; permissions; no evacuation timeout.");
}
