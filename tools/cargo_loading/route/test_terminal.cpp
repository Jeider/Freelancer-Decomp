int main(int argc,char** argv) {
    assert(argc==9);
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
    for(int file : {1,3,4,5,6,7,8}) {
        INI_Reader reader;
        CargoRoute::Config contract;
        assert(reader.open(argv[file],false) && contract.read(reader));
        auto const& origin=contract.ports.front();
        assert(origin.berthHardpoint=="HpDockPointA02");
        State vehicle;
        auto hp=hardpoints.extract(origin.berthHardpoint);
        assert(!routePrepareVehicle(vehicle,&player,origin,{CreateID(contract.vehicle.c_str())}));
        hardpoints.insert(std::move(hp));
        assert(routePrepareVehicle(vehicle,&player,origin,{CreateID(contract.vehicle.c_str())}));
        T local=frame(terminal.pose).inverse()*vehicle.pose;
        V dock=v(hardpoints.at("HpDockPointA02").Position);
        if(contract.trailer.empty())dock.y+=60;
        assert(close(local.p,dock) && close(local.r.axes[2],{1,0,0}));
        T objective;
        assert(routeFrame(origin,objective) && close(objective.p,frame(terminal.pose).p));
    }
    std::puts("PASS: seven contracts park broadside at A02; separate heights, unchanged objective and no spawn on missing HP.");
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

    // Matilda receives the final Bismarck pod before releasing its own shipment.
    runtime.saved={};runtime.boxes.clear();
    auto& supply=runtime.saved;
    assert(supply.begin(runtime.config.route,8));
    runtime.history.start(runtime.config);
    assert(supply.capacity==8 && supply.boxes.size()==16 && supply.reward==80000);
    supply.accepted=true;
    using CargoRoute::Operation;
    struct Step {char const* terminal;Operation operation;unsigned count;};
    Step const expected[]={
        {"bismarck",Operation::Pickup,8},
        {"bielefeld",Operation::Deliver,3},
        {"leipzig",Operation::Deliver,4},
        {"matilda",Operation::Deliver,1},
        {"matilda",Operation::Pickup,8},
        {"mannheim",Operation::Deliver,8},
    };
    assert(supply.stages.size()==std::size(expected));
    for(unsigned stage=0;stage<std::size(expected);++stage) {
        auto const* step=supply.current();
        assert(step && step->terminal==expected[stage].terminal && step->operation==expected[stage].operation);
        auto const* stop=runtime.config.port(step->terminal);
        assert(stop && supply.openService(stop->nickname,"train") && supply.grant(step->operation));
        assert(supply.remaining(step->operation)==expected[stage].count);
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
                assert(supply.release(box.id));
                V entry;
                if(stop->nickname=="matilda") {
                    assert(box.commodity=="comm_basic_consumer" && !supply.grant(Operation::Pickup));
                    entry=frame(terminal.pose).point({-18,-20,128});
                } else {
                    assert(routeTerminalPath(*stop,slot,path));
                    entry=path.entry.p;
                }
                auto& load=cargo[slot];
                box.system=stop->system;
                runtime.boxes[box.id].watch(&load);
                load.pose=native(T{M{},entry-(v(load.low)+v(load.high))*.5});
                TractorMagnet::held=&load;
                if(stage==1 && box.id==8) {
                    assert(box.commodity=="comm_basic_weapons");
                    assert(!routeIntake(&player,packet) && TractorMagnet::held==&load);
                    TractorMagnet::Stop(tractor);
                    box.returnBlocked=false;
                    assert(supply.startMount(box.id,"wagon","HpCargo08") && supply.finishMount(box.id));
                    continue;
                }
                allowDelivery=false;
                assert(!routeIntake(&player,packet) && TractorMagnet::held==&load);
                allowDelivery=true;
                assert(routeIntake(&player,packet) && !TractorMagnet::held);
                assert(box.destination==stop->nickname);
            }
            ++slot;
        }
        assert(slot==expected[stage].count);
        if(step->operation==Operation::Deliver)assert(!supply.advance());
        if(stage==1) {
            assert(supply.find(1)->destination=="leipzig" && supply.find(2)->destination=="leipzig");
            assert(supply.find(5)->destination=="bielefeld" && supply.find(7)->destination=="bielefeld");
            allowDelivery=false;
            assert(runtime.history.trips.back().shipments.empty());
        }
        CargoRouteAnimate(10);
        allowDelivery=true;
        if(stage==1) {
            auto const& delivered=runtime.history.trips.back().shipments;
            assert(delivered.size()==3);
            for(auto const& event:delivered)assert(event.destination.object==stop->object);
        }
        assert(supply.advance());
        if(stage!=3)supply.closeService();
        assert(CargoRoute::saveSnapshot(supply,runtime.history,text));
        assert(CargoRoute::loadSnapshot(text,supply,runtime.history));
        if(stage==3) {
            assert(supply.serviceActive && supply.terminal=="matilda");
            assert(!supply.deliveryGranted && !supply.pickupGranted && !supply.grant(Operation::Deliver));
            assert(supply.remaining(Operation::Pickup)==8);
            auto const& delivered=runtime.history.trips.back().shipments;
            assert(delivered.size()==8 && delivered.back().stage==stage);
            assert(delivered.back().destination.object==stop->object);
            assert(supply.find(delivered.back().box)->location==CargoRoute::Location::Delivered);
        }
    }
    assert(supply.outcome==CargoRoute::Outcome::Complete && !supply.advance());
    assert(runtime.history.trips.back().shipments.size()==16);
    runtime.history.trips.clear();
    std::puts("PASS: supply route 8/3/4/1/8/8, intake animations, Matilda handoff and journal reload at every stage.");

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

    for(int file:{6,7}) {
        INI_Reader foundry;
        runtime.config={};runtime.saved={};runtime.boxes.clear();
        assert(foundry.open(argv[file],false) && runtime.config.read(foundry));
        auto const& platform=runtime.config.ports[1];
        assert(platform.terminalSlots.size()==2 && platform.sourceHardpoints.size()==2);
        auto const& pos=platform.position;
#ifdef TEST_PLATFORM_CARGO
        float yaw=file==6?-7.f:-212.f;
#else
        float yaw=file==6?114.f:170.f;
#endif
        terminal.pose=native(T{routeRotation({0,yaw,0}),{pos[0],pos[1],pos[2]}});
        root=frame(terminal.pose);
        auto& delivery=runtime.saved;
        assert(delivery.begin(runtime.config.route,52));
        delivery.accepted=true;
        for(int i=0;i<2;++i) {
            auto& box=delivery.boxes[i];
            box.location=CargoRoute::Location::Carrier;
            box.carrier="train";box.hardpoint=i?"HpCargo02":"HpCargo01";box.system="rh_biz";
        }
        assert(delivery.advance() && delivery.openService(platform.nickname,"train"));
        assert(delivery.grant(CargoRoute::Operation::Deliver));
        V drum{-31.3375,21.6807,-111.4091};
        removed=0;
        TerminalPath ends[2];
        for(unsigned i=0;i<2;++i) {
            auto& box=delivery.boxes[i];
            assert(delivery.release(box.id) && routeTerminalPath(platform,i,ends[i]));
            auto& load=cargo[i];
            runtime.boxes[box.id].watch(&load);
            V target=drum+V{i?140.:-140.,0,0};
            assert(close(root.inverse().point(ends[i].entry.p),target));
            load.pose=native(T{M{},root.point(target+V{2,-3,4})-(v(load.low)+v(load.high))*.5});
            load.installing=false;load.collision=true;TractorMagnet::held=&load;
            packet.zoneCount=0;
            assert(routeIntake(&player,packet) && !TractorMagnet::held && !load.collision);
            assert(box.location==CargoRoute::Location::Intake && box.bay==i);
        }
        CargoRouteAnimate(platform.alignSeconds);
        for(unsigned i=0;i<2;++i) {
            assert(close(centre(cargo[i]),ends[i].entry.p));
            assert(std::abs(root.inverse().r.mul(frame(cargo[i].pose).r.axes[2]).x)>.999);
        }
        CargoRouteAnimate(platform.liftSeconds);
        for(unsigned i=0;i<2;++i)
            assert(close(root.inverse().point(centre(cargo[i])),drum+V{i?95.:-95.,0,0}));
        assert(!removed && CargoRoute::save(delivery,text) && CargoRoute::load(text,delivery));
#ifdef TEST_PLATFORM_CARGO
        // The entire 32 m load must pass the recessed plate before the
        // server forgets it. Sample both lanes, including a mid-leg restore.
        double previous[2]={95,95};
        int concealed=0;
        for(int tick=1;tick<=111;++tick) {
            CargoRouteAnimate(.01f);
            for(unsigned i=0;i<2;++i) {
                V p=root.inverse().point(centre(cargo[i]))-drum;
                double distance=i?p.x:-p.x;
                assert(std::abs(p.y)<.02 && std::abs(p.z)<.02);
                assert(distance<=previous[i]+.02 && previous[i]-distance<.92);
                previous[i]=distance;
                if(removed)assert(distance+16<55.9);
            }
            if(tick==66)assert(CargoRoute::save(delivery,text) && CargoRoute::load(text,delivery));
            if(!removed && (std::max)(previous[0],previous[1])+16<55.9)++concealed;
            if(tick<110)assert(!removed);
        }
        assert(concealed>=20);
        for(unsigned i=0;i<2;++i)
            assert(close(root.inverse().point(centre(cargo[i])),drum+V{i?32.:-32.,0,0}));
        std::printf("PASS: %s, both loads fully behind plate for %d x 10 ms before removal.\n",
                    platform.nickname.c_str(),concealed);
#else
        CargoRouteAnimate(platform.travelSeconds+.01f);
        for(unsigned i=0;i<2;++i)
            assert(close(root.inverse().point(centre(cargo[i])),drum+V{i?75.:-75.,0,0}));
#endif
        assert(removed==2 && delivery.advance() && delivery.remaining(CargoRoute::Operation::Pickup)==2);
        std::printf("PASS: %s, both intakes in parallel, axial alignment, save and consumption inside the drum.\n",platform.nickname.c_str());
    }
    INI_Reader solar;
    loadSolarHardpoints();
    runtime.config={};runtime.saved={};runtime.boxes.clear();
    assert(solar.open(argv[8],false) && runtime.config.read(solar));
    auto const& plant=runtime.config.ports[1];
    assert(plant.serviceStart=="Sc_solar_fold" && plant.serviceEnd=="Sc_solar_unfold");
    assert(plant.terminalSlots.size()==1 && plant.sourceHardpoints.size()==3);
    terminal.pose=native(T{routeRotation({0,-43,0}),{25000,0,-5000}});
    root=frame(terminal.pose);
    auto& run=runtime.saved;
    assert(run.begin(runtime.config.route,77));
    run.accepted=true;
    for(unsigned i=0;i<3;++i) {
        auto& box=run.boxes[i];
        box.location=CargoRoute::Location::Carrier;
        box.carrier="wagon";box.hardpoint=plant.sourceHardpoints[i];box.system="rh_stut";
    }
    assert(run.advance() && run.openService(plant.nickname,"train"));
    assert(!runtime.config.animatedService(run));
    assert(run.grant(CargoRoute::Operation::Deliver) && runtime.config.animatedService(run)==&plant);
    TerminalPath lane;
    assert(routeTerminalPath(plant,0,lane));
    assert(close(root.inverse().point(lane.entry.p),{-.0171,-.268,125.65733}));
    removed=0;
    for(unsigned i=0;i<3;++i) {
        unsigned id=run.boxes[i].id;
        assert(run.release(id));
        auto& load=cargo[i];
        runtime.boxes[id].watch(&load);
        load.pose=native(T{M{},lane.entry.p+V{2,-3,4}-(v(load.low)+v(load.high))*.5});
        load.installing=false;load.collision=true;TractorMagnet::held=&load;
        packet.zoneCount=0;
        assert(routeIntake(&player,packet) && !TractorMagnet::held && !load.collision);
        CargoRouteAnimate(plant.alignSeconds);
        assert(close(centre(load),lane.entry.p));
        assert(root.inverse().r.mul(frame(load.pose).r.axes[2]).z>.999);
        CargoRouteAnimate(plant.liftSeconds);
        assert(close(centre(load),lane.bottom.p));
        assert(CargoRoute::save(run,text) && CargoRoute::load(text,run));
        if(!i) {
            run.closeService();
            assert(runtime.config.animatedService(run)==&plant);
        }
        CargoRouteAnimate(plant.travelSeconds+.01f);
        assert(close(centre(load),lane.hidden.p) && removed==i+1);
        if(!i) {
            assert(!runtime.config.animatedService(run));
            assert(run.openService(plant.nickname,"train") && run.grant(CargoRoute::Operation::Deliver));
        }
    }
    assert(run.advance() && runtime.config.animatedService(run)==&plant && !run.pickupGranted);
    assert(run.grant(CargoRoute::Operation::Pickup));
    run.closeService();
    assert(!runtime.config.animatedService(run));
    std::puts("PASS: Tuebingen, three serialized intakes, axial orientation, saves, fold across both operations.");
}
