int main(int argc,char** argv) {
    assert(argc==6);
    INI_Reader ini;
    assert(ini.open(argv[1],false) && runtime.config.read(ini));
    auto const& port=runtime.config.ports[0];
    assert(port.terminalSlots.size()==12);
    assert(port.object=="rh_biz_01_tr_point1");
    loadHardpoints();
    terminal.pose=native(T{rotation({.8,.2,.3,.4}),{42000,1000,-10000}});
    CargoRoute::Route definition;
    definition.nickname="terminal_test";definition.employer="trade";definition.capacity=12;
    definition.stages={{"bismarck",CargoRoute::Operation::Pickup},{"destination",CargoRoute::Operation::Deliver}};
    definition.lots={{"goods","","bismarck","destination",12,1000,100}};
    assert(runtime.saved.begin(definition,7));runtime.saved.accepted=true;
    assert(runtime.saved.openService("bismarck","train"));
    CShip player;
    activePlayer=&player;
    CLoot cargo[12];
    for(unsigned i=0;i<12;++i) {
        auto& box=runtime.saved.boxes[i];
        box.location=CargoRoute::Location::Source;box.system="rh_biz";box.bay=i;
        box.sourceHardpoint=port.terminalSlots[i].entry;
        cargo[i].Id=i+10;runtime.boxes[box.id].object=&cargo[i];
    }
    auto centre=[](CLoot const& box) {return frame(box.pose).point((v(box.low)+v(box.high))*.5);};
    auto close=[](V a,V b) {return (a-b).length()<.02;};
    for(int file : {1,3,4,5}) {
        INI_Reader reader;
        CargoRoute::Config contract;
        assert(reader.open(argv[file],false) && contract.read(reader));
        auto const& origin=contract.ports.front();
        assert(origin.berthHardpoint=="HpDockPointA02");
        State vehicle;
        auto hp=hardpoints.extract(origin.berthHardpoint);
        assert(!routePrepareVehicle(vehicle,&player,contract));
        hardpoints.insert(std::move(hp));
        assert(routePrepareVehicle(vehicle,&player,contract));
        T local=frame(terminal.pose).inverse()*vehicle.pose;
        V dock=v(hardpoints.at("HpDockPointA02").Position);
        if(contract.trailer.empty())dock.y+=60;
        assert(close(local.p,dock) && close(local.r.axes[2],{1,0,0}));
        T objective;
        assert(routeFrame(origin,objective) && close(objective.p,frame(terminal.pose).p));
    }
    std::puts("PASS: four contracts park broadside at A02; separate heights, unchanged objective and no spawn on missing HP.");
    routeAdvanceDispatches(&player,.1f);
    TerminalPath path;
    assert(routeTerminalPath(port,0,path));
    assert(runtime.saved.boxes[0].progress==0 && close(centre(cargo[0]),path.hidden.p));
    assert(runtime.saved.grant(CargoRoute::Operation::Pickup));
    // Pauses, system transit and an absent player must not advance cargo.
    player.launching=true;CargoRouteAnimate(1);player.launching=false;
    player.jumping=true;CargoRouteAnimate(1);player.jumping=false;
    runtime.saved.fleet.inTransit=true;CargoRouteAnimate(1);runtime.saved.fleet.inTransit=false;
    activePlayer=nullptr;CargoRouteAnimate(1);activePlayer=&player;
    CargoRouteAnimate(0);CargoRouteAnimate(-1);
    assert(runtime.saved.boxes[0].progress==0);
    // The old gate discarded every real one-second heartbeat. Also cover hitches.
    CargoRouteAnimate(1);
    assert(runtime.saved.boxes[0].progress>0);
    CargoRouteAnimate(.5f);
    for(int tick=0;tick<10;++tick) CargoRouteAnimate(.1f);
    for(unsigned i=0;i<12;++i) {
        assert(routeTerminalPath(port,i,path));
        assert(close(centre(cargo[i]),path.bottom.p));
        assert(!cargo[i].collision && cargo[i].installing);
    }
    CargoLoadingTest::Packet packet;
    TractorMagnet::point=cargo[0].pose;
    assert(!routeReleaseDispatch(&player,packet) && !TractorMagnet::held);
    // Saving halfway preserves all twelve lanes and their independent progress.
    std::string text;assert(CargoRoute::save(runtime.saved,text));
    CargoRoute::State restored;assert(CargoRoute::load(text,restored));
    runtime.saved=restored;
    auto missing=hardpoints.extract(port.terminalSlots[11].entry);
    float paused=runtime.saved.boxes[11].progress;
    for(int tick=0;tick<25;++tick) routeAdvanceDispatches(&player,.1f);
    assert(runtime.saved.boxes[11].progress==paused);
    hardpoints.insert(std::move(missing));
    // The terminal completes started work even if the player leaves Hail range.
    runtime.saved.closeService();
    for(int tick=0;tick<26;++tick) routeAdvanceDispatches(&player,.1f);
    for(unsigned i=0;i<12;++i) {
        assert(routeTerminalPath(port,i,path));
        assert(runtime.saved.boxes[i].progress==1 && close(centre(cargo[i]),path.entry.p));
        assert(orientationCosine(frame(cargo[i].pose).r,path.bottom.r)>.99999);
        assert(cargo[i].collision && cargo[i].installing);
    }
    assert(!routeReleaseDispatch(&player,packet));
    assert(runtime.saved.openService("bismarck","train"));
    assert(runtime.saved.grant(CargoRoute::Operation::Pickup));
    // All twelve places can be captured without selecting a target.
    for(unsigned i=0;i<12;++i) {
        TractorMagnet::point.Translation=native(centre(cargo[i]));
        if(i==0) {
            TractorMagnet::deny=true;
            for(int tick=0;tick<4;++tick) routeReleaseDispatch(&player,packet);
            assert(runtime.saved.boxes[i].location==CargoRoute::Location::Source && cargo[i].installing);
            TractorMagnet::deny=false;
        }
        for(int tick=0;tick<4;++tick) routeReleaseDispatch(&player,packet);
        assert(TractorMagnet::held==&cargo[i] && !cargo[i].installing && cargo[i].collision);
        assert(runtime.saved.boxes[i].location==CargoRoute::Location::Loose);
        auto pose=cargo[i].pose;
        routeAdvanceDispatches(&player,.1f);
        assert(close(v(pose.Translation),v(cargo[i].pose.Translation)));
        TractorMagnet::Stop(tractor);
    }
    assert(CargoRoute::save(runtime.saved,text) && CargoRoute::load(text,restored));
    std::puts("PASS: dispatch, permission and capture at 12 real terminal hardpoints.");

    // Run the exported five-stop definition, with the terminal animation and a save at every stop.
    runtime.saved={};runtime.boxes.clear();
    auto& supply=runtime.saved;
    assert(supply.begin(runtime.config.route,8));
    assert(supply.capacity==8 && supply.boxes.size()==16 && supply.reward==80000);
    supply.accepted=true;
    unsigned const counts[]={8,3,5,8,8};
    for(unsigned stage=0;stage<5;++stage) {
        auto const* step=supply.current();
        auto const* stop=runtime.config.port(step->terminal);
        assert(stop && supply.openService(stop->nickname,"train") && supply.grant(step->operation));
        assert(supply.remaining(step->operation)==counts[stage]);
        unsigned slot=0;
        for(auto& box:supply.boxes) {
            if(step->operation==CargoRoute::Operation::Pickup) {
                if(box.source!=stop->nickname)continue;
                box.location=CargoRoute::Location::Source;box.system=stop->system;box.bay=slot;
                if(stop->sourceHardpoints.empty())
                    box.sourceHardpoint=stop->terminalSlots.at(slot).entry;
                else
                    box.sourceHardpoint=stop->sourceHardpoints.at(slot);
                assert(supply.release(box.id));
                assert(supply.startMount(box.id,"wagon","HpCargo0"+std::to_string(slot+1)));
                assert(supply.finishMount(box.id));
            } else {
                // Bielefeld receives the last water and a different consumer pod.
                // The original two must remain usable in Leipzig after saving.
                if(stage==1) {
                    if(box.id!=3 && box.id!=5 && box.id!=7 && box.id!=8)continue;
                } else if(box.destination!=stop->nickname)continue;
                assert(supply.release(box.id) && routeTerminalPath(*stop,slot,path));
                auto& load=cargo[slot];
                box.system=stop->system;
                runtime.boxes[box.id].watch(&load);
                load.pose=native(T{M{},path.entry.p-(v(load.low)+v(load.high))*.5});
                TractorMagnet::held=&load;
                if(stage==1 && box.id==8) {
                    assert(box.commodity=="comm_basic_weapons");
                    assert(!routeIntake(&player,packet) && TractorMagnet::held==&load);
                    TractorMagnet::Stop(tractor);
                    box.returnBlocked=false;
                    assert(supply.startMount(box.id,"wagon","HpCargo08") && supply.finishMount(box.id));
                    continue;
                }
                assert(routeIntake(&player,packet) && !TractorMagnet::held);
                assert(box.destination==stop->nickname);
            }
            ++slot;
        }
        assert(slot==counts[stage]);
        if(stage==1) {
            assert(supply.find(1)->destination=="leipzig" && supply.find(2)->destination=="leipzig");
            assert(supply.find(5)->destination=="bielefeld" && supply.find(7)->destination=="bielefeld");
        }
        CargoRouteAnimate(10);
        assert(supply.advance());
        supply.closeService();
        assert(CargoRoute::save(supply,text) && CargoRoute::load(text,supply));
    }
    assert(supply.outcome==CargoRoute::Outcome::Complete && !supply.advance());
    std::puts("PASS: generated supply route, 8/3/5/8/8, receipt animations and save at every stop.");

    // Play the local contract in six pairs to cover every receiving bay.
    CargoRoute::Config local;
    INI_Reader bremen;
    assert(bremen.open(argv[2],false) && local.read(bremen));
    assert(local.vehicle=="ge_transport_player" && local.trailer.empty() && local.route.capacity==2);
    assert(local.ports.size()==2 && local.ports[1].object=="rh_biz_02_tr_point1");
    assert(local.route.reward==10000 && local.ports[1].terminalSlots.size()==12);
    runtime.config=local;
    auto const& destination=runtime.config.ports[1];
    for(unsigned first=0;first<12;first+=2) {
        runtime.saved={};runtime.boxes.clear();
        auto& state=runtime.saved;
        assert(state.begin(local.route,first+1) && state.boxes.size()==2);
        state.accepted=true;
        assert(state.openService("bismarck","train") && state.grant(CargoRoute::Operation::Pickup));
        for(unsigned i=0;i<2;++i) {
            auto& box=state.boxes[i];
            box.location=CargoRoute::Location::Source;box.system="rh_biz";
            box.bay=i;box.sourceHardpoint=local.ports[0].terminalSlots[i].entry;
            cargo[i].installing=true;cargo[i].collision=false;
            runtime.boxes[box.id].watch(&cargo[i]);
        }
        CargoRouteAnimate(5);
        for(unsigned i=0;i<2;++i) {
            assert(state.boxes[i].progress==1);
            TractorMagnet::point.Translation=native(centre(cargo[i]));
            for(int tick=0;tick<4;++tick)routeReleaseDispatch(&player,packet);
            assert(TractorMagnet::held==&cargo[i]);
            TractorMagnet::Stop(tractor);
            assert(state.startMount(i+1,"train",i?"HpCargo02":"HpCargo01"));
            assert(state.finishMount(i+1));
        }
        assert(state.advance() && state.current()->terminal=="bremen");
        state.closeService();
        assert(state.openService("bremen","train"));
        removed=0;
        for(unsigned i=0;i<2;++i) {
            assert(state.release(i+1));
            assert(routeTerminalPath(destination,first+i,path));
            auto& load=cargo[i];
            load.pose=native(T{M{},path.entry.p-(v(load.low)+v(load.high))*.5});
            TractorMagnet::held=&load;
            if(!i) {
                assert(!routeIntake(&player,packet) && TractorMagnet::held==&load);
                assert(state.grant(CargoRoute::Operation::Deliver));
            }
            assert(routeIntake(&player,packet));
            assert(!TractorMagnet::held && load.installing && !load.collision);
            assert(state.boxes[i].location==CargoRoute::Location::Intake && state.boxes[i].bay==first+i);
            assert(!state.advance());
        }
        state.closeService();
        CargoRouteAnimate(destination.alignSeconds);
        assert(close(centre(cargo[1]),path.entry.p));
        auto absent=hardpoints.extract(destination.terminalSlots[first].bottom);
        float progress=state.boxes[0].progress;
        CargoRouteAnimate(destination.liftSeconds);
        assert(state.boxes[0].progress==progress && close(centre(cargo[1]),path.bottom.p));
        assert(CargoRoute::save(state,text) && CargoRoute::load(text,state));
        CargoRouteAnimate(destination.travelSeconds);
        assert(removed==1 && !state.advance() && close(centre(cargo[1]),path.hidden.p));
        hardpoints.insert(std::move(absent));
        CargoRouteAnimate(5);
        assert(removed==2 && state.advance() && state.outcome==CargoRoute::Outcome::Complete);
        assert(!state.advance());
        CargoRouteAnimate(1);
        assert(removed==2);
    }
    std::puts("PASS: Bismarck to Bremen, two slots, denied before grant, two simultaneous receipts, all 12 bays, missing HP pause, save/resume and completion once.");

    INI_Reader matilda;
    runtime.config={};
    assert(matilda.open(argv[3],false) && runtime.config.read(matilda));
    auto const& miner=*runtime.config.port("matilda");
    assert(miner.hardpoint=="HpDockMountB" && miner.terminalSlots.empty());
    T root=frame(terminal.pose);
    for(unsigned bay=0;bay<2;++bay) {
        runtime.saved={};runtime.boxes.clear();
        auto& state=runtime.saved;
        assert(state.begin(runtime.config.route,20+bay));
        state.accepted=true;
        auto& box=state.boxes.front();
        assert(state.openService("bismarck","train"));
        assert(state.grant(CargoRoute::Operation::Pickup));
        box.location=CargoRoute::Location::Source;
        box.sourceHardpoint=runtime.config.ports.front().terminalSlots.front().entry;
        box.system="rh_biz";
        auto& load=cargo[0];
        load.installing=true;load.collision=false;
        runtime.boxes[box.id].watch(&load);
        CargoRouteAnimate(5);
        assert(box.progress==1 && load.collision);
        TractorMagnet::point.Translation=native(centre(load));
        for(int tick=0;tick<4;++tick)routeReleaseDispatch(&player,packet);
        assert(TractorMagnet::held==&load);
        TractorMagnet::Stop(tractor);
        assert(state.startMount(box.id,"wagon","HpCargo04") && state.finishMount(box.id));
        box.system="om15";
        assert(state.advance() && state.openService("matilda","train"));
        assert(!state.grant(CargoRoute::Operation::Pickup));
        assert(state.release(box.id));
        const double x=bay?18:-18;
        V entry=root.point({x,-20,128});
        load.pose=native(T{M{},entry-(v(load.low)+v(load.high))*.5});
        load.installing=false;load.collision=true;
        TractorMagnet::held=&load;
        assert(!routeIntake(&player,packet) && TractorMagnet::held==&load);
        assert(state.grant(CargoRoute::Operation::Deliver));
        auto missing=hardpoints.extract(miner.hardpoint);
        assert(!routeIntake(&player,packet) && TractorMagnet::held==&load);
        hardpoints.insert(std::move(missing));
        removed=0;
        assert(routeIntake(&player,packet) && box.location==CargoRoute::Location::Intake);
        assert(!TractorMagnet::held && !load.collision && load.installing && box.bay==bay);
        CargoRouteAnimate(miner.alignSeconds);
        assert(close(centre(load),entry));
        auto axis=root.inverse().r.mul(frame(load.pose).r.axes[2]);
        assert(std::abs(axis.x)>.999);
        CargoRouteAnimate(miner.travelSeconds);
        assert(close(centre(load),root.point({x,-20,75})) && !state.advance());
        assert(CargoRoute::save(state,text) && CargoRoute::load(text,state));
        CargoRouteAnimate(miner.liftSeconds+.01f);
        assert(close(centre(load),root.point({x,0,75})) && removed==1);
        assert(state.advance() && state.current()->terminal=="matilda");
        assert(!state.pickupGranted && state.remaining(CargoRoute::Operation::Pickup)==2);
        assert(state.grant(CargoRoute::Operation::Pickup));
    }
    std::puts("PASS: Matilda, two rotated rear bays, magnet release, alignment, travel, reload, lift and pickup.");

    INI_Reader gas;
    runtime.config={};
    assert(gas.open(argv[5],false) && runtime.config.read(gas));
    auto const& station=*runtime.config.port("eberbach");
    assert(station.terminalSlots.size()==4 && station.sourceHardpoints.size()==2);
    terminal.pose=native(T{routeRotation({0,20,0}),{42000,0,25000}});
    root=frame(terminal.pose);
    constexpr double flatCeiling[] = {92,48,21,-27};
    for(unsigned bay=0;bay<4;++bay) {
        runtime.saved={};runtime.boxes.clear();
        auto& state=runtime.saved;
        assert(state.begin(runtime.config.route,40+bay));
        state.accepted=true;
        auto& box=state.boxes.front();
        box.location=CargoRoute::Location::Carrier;
        box.carrier="train";box.hardpoint="HpCargo01";box.system="sig13";
        assert(state.advance() && state.openService(station.nickname,"train"));
        assert(state.grant(CargoRoute::Operation::Deliver) && state.release(box.id));
        TerminalPath lane;
        assert(routeTerminalPath(station,bay,lane));
        auto& load=cargo[0];
        runtime.boxes[box.id].watch(&load);
        V target=root.inverse().point(lane.entry.p);
        assert(close(target,{0,26,flatCeiling[bay]}));
        auto positionLoad=[&](V position) {
            load.pose=native(T{M{},root.point(position)-(v(load.low)+v(load.high))*.5});
        };
        load.installing=false;load.collision=true;TractorMagnet::held=&load;
        // The old external pickup, rear lip, lower racks, and outside roof must stay passive.
        for(V miss : {V{0,30,225},V{0,30,123},V{0,19,target.z},V{0,33,target.z},V{0,-12,target.z},V{0,85,target.z}}) {
            positionLoad(miss);
            packet.zoneCount=0;
            routeIntake(&player,packet);
            assert(TractorMagnet::held==&load && load.collision && !load.installing);
            assert(box.location==CargoRoute::Location::Loose);
        }
        positionLoad(target);
        auto hidden=hardpoints.extract(station.terminalSlots[bay].hidden);
        packet.zoneCount=0;
        routeIntake(&player,packet);
        assert(TractorMagnet::held==&load && box.location==CargoRoute::Location::Loose);
        hardpoints.insert(std::move(hidden));
        // Drop the box away from the exact HP. It should centre itself under the ceiling.
        positionLoad(target+V{2,-5,bay==0?24.0:-10.0});
        packet.zoneCount=0;
        removed=0;
        assert(routeIntake(&player,packet) && !TractorMagnet::held && !load.collision);
        assert(box.location==CargoRoute::Location::Intake && box.bay==bay);
        CargoRouteAnimate(station.alignSeconds);
        assert(close(centre(load),lane.entry.p));
        assert(std::abs(root.inverse().r.mul(frame(load.pose).r.axes[2]).x)>.999);
        CargoRouteAnimate(station.liftSeconds*.5f);
        V halfway=root.inverse().point(centre(load));
        assert(halfway.y>target.y && halfway.y<46 && !removed);
        assert(std::abs(halfway.x)<.01 && std::abs(halfway.z-target.z)<.01);
        assert(CargoRoute::save(state,text) && CargoRoute::load(text,state));
        CargoRouteAnimate(station.liftSeconds*.5f);
        assert(close(centre(load),lane.bottom.p) && !removed);
        assert(close(root.inverse().point(lane.bottom.p),{0,46,target.z}));
        CargoRouteAnimate(station.travelSeconds*.5f);
        auto rise=root.inverse().r.mul(centre(load)-lane.bottom.p);
        assert(rise.y>0 && std::abs(rise.x)<.01 && std::abs(rise.z)<.01 && !removed);
        CargoRouteAnimate(station.travelSeconds*.5f+.01f);
        assert(close(centre(load),lane.hidden.p) && removed==1);
        assert(close(root.inverse().point(lane.hidden.p),{0,58,target.z}));
        assert(state.advance() && state.remaining(CargoRoute::Operation::Pickup)==2);
    }
    std::puts("PASS: Eberbach, four internal intakes, passive exterior and floor, ceiling capture, vertical lift, save and consumption.");
}
