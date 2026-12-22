void checkMiner(char const* local, char const* regional, char const* pickup) {
    INI_Reader first,second,third;
    runtime={};
    runtime.owner=1;
    supply={};
    assert(first.open(local,false) && runtime.config.read(first));
    assert(second.open(regional,false) && supply.read(second));
    assert(third.open(pickup,false) && minerRoute.read(third));
    assert(runtime.saved.begin(runtime.config.route,10));
    auto& vehicle=storage.vehicles[0];
    vehicle={};vehicle.onboard=0;vehicle.vehicleArch=CreateID(runtime.config.vehicle.c_str());
    vehicle.carrier.watch(&player);vehicle.boarding.watch(&player);
    auto& origin=runtime.config.ports.front();
    assert(origin.object=="rh_biz_01_tr_point1");
    terminal.Id=CreateID(origin.object.c_str());
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("rh_biz");
    player.WorldPosition=terminal.WorldPosition;
    assert(minerRoute.route.requiredSlots()==2 && supply.route.requiredSlots()==8);
    assert(TradeShipyard::select(origin,&player,CreateID("ge_transport_player")));
    Itinerary trip;
    Packet p;p.player=1;p.target=terminal.Id;
    p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
    assert(queryTerminal(p) && p.alternative==CreateID("om15_matilda_delivery"));
    Packet oversized=p;oversized.command=Command::Accept;oversized.offer=CreateID("rh_supply_route");
    assert(requestService(oversized) && oversized.result==Result::Invalid);
    assert(TradeShipyard::select(origin,&player,CreateID("tc_wagons_04")));
    assert(queryTerminal(p) && p.alternative==CreateID("rh_supply_route"));
    p.offer=p.alternative;
    assert(queryTerminal(p) && p.alternative==CreateID("om15_matilda_delivery"));
    // Delivery and pickup are separate operations at one map stop.
    assert(p.offer==CreateID("rh_supply_route") && p.routeCount==3 && trip.count==5);
    assert(trip.stops[0].name==238462 && trip.stops[1].name==238463 && trip.stops[2].name==238464);
    assert(trip.stops[3].name==238465 && trip.stops[4].name==238466);
    p.offer=p.alternative;
    assert(queryTerminal(p) && !p.alternative && p.reward==20000 && p.title==238475);
    assert(p.routeCount==2 && trip.count==3 && trip.stops[0].name==238462);
    assert(trip.stops[1].name==238465 && trip.stops[2].name==238463);
    Archetype::shell.id=CreateID("cargopod_rawmats");
    Archetype::consumer.id=CreateID("comm_basic_consumer");
    Archetype::consumerShell.id=CreateID("consumer_shell");
    p.command=Command::Accept;
    p.offer=CreateID("om15_matilda_delivery");
    assert(requestService(p) && p.result==Result::Granted);
    auto& state=runtime.saved;
    assert(state.accepted && state.serviceActive && state.current()->terminal=="bismarck");
    assert(state.remaining(Operation::Pickup)==1 && !state.pickupGranted);
    assert(state.boxes.size()==3 && state.capacity==8 && carrier(vehicle)==&wagon);
    assert(state.route=="om15_matilda_delivery" && runtime.config.trailer=="tc_wagons_04");
    assert(!state.advance());
    std::string snapshot;
    assert(save(state,snapshot) && load(snapshot,state));
    assert(state.current()->terminal=="bismarck" && state.remaining(Operation::Pickup)==1);
    auto& goods=state.boxes.front();
    assert(goods.location==Location::Pending && goods.hardpoint.empty() && goods.carrier.empty());
    assert(goods.commodity=="comm_basic_consumer" && goods.units==1000);
    goods.system="rh_biz";
    goods.location=Location::Source;
    goods.sourceHardpoint=runtime.config.ports.front().terminalSlots.front().entry;
    assert(!state.release(goods.id));
    p.command=Command::Pickup;
    assert(requestService(p) && p.result==Result::Granted && state.pickupGranted);
    assert(!state.advance());
    assert(state.release(goods.id) && state.startMount(goods.id,"wagon","HpCargo01"));
    assert(!state.advance());
    assert(state.finishMount(goods.id) && state.advance());
    assert(state.current()->terminal=="matilda" && state.remaining(Operation::Deliver)==1);
    snapshot.clear();
    assert(save(state,snapshot) && load(snapshot,state));
    assert(state.boxes[0].location==Location::Carrier && state.boxes[1].location==Location::Pending);
    assert(state.boxes[0].hardpoint=="HpCargo01" && state.boxes[0].carrier=="wagon");

    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("om15");
    terminal.Id=CreateID("om15_66");
    auto& slots=terminal.EquipManager.cargo;
    for(unsigned short i=0;i<28;++i)slots[i].id=i+1;
    auto& miner=*runtime.config.port("matilda");
    assert(miner.hardpoint=="HpDockMountB");
    Packet request;request.command=Command::Pickup;request.player=1;request.target=terminal.Id;
    Manifest manifest;
    Packet hud;hud.player=1;hud.buffer=reinterpret_cast<char*>(&manifest);hud.bufferSize=sizeof(manifest);
    routeManifest(hud);
    assert(manifest.count==3 && manifest.unloadCount==1 && !manifest.unloadSource);
    assert(!manifest.items[0].pickup && manifest.items[0].commodity==Archetype::consumer.id);
    assert(manifest.items[1].pickup && manifest.items[1].count==2 && manifest.items[1].commodity==Archetype::ore.id);
    assert(!manifest.items[2].pickup && manifest.items[2].count==2);
    assert(manifest.needsUnload(CreateID("HpCargo01"),Archetype::consumer.id));
    assert(requestService(request) && request.result==Result::Invalid && !state.pickupGranted);
    request.command=Command::Deliver;
    assert(requestService(request) && request.result==Result::Granted);
    assert(state.release(1) && state.startIntake(1,1) && !state.advance());
    request.command=Command::Pickup;
    assert(requestService(request) && request.result==Result::Invalid);
    for(auto const& slot:slots)assert(slot.count==63);
    assert(state.finishIntake(1) && state.advance());
    assert(state.current()->terminal=="matilda" && state.current()->operation==Operation::Pickup);
    assert(!state.deliveryGranted && !state.pickupGranted);
    assert(save(state,snapshot) && load(snapshot,state));
    assert(state.remaining(Operation::Pickup)==2 && state.boxes[0].location==Location::Delivered);
    slots[1].count=0;
    assert(requestService(request) && request.result==Result::Invalid && !state.pickupGranted);
    assert(slots[0].count==63);
    slots[1].count=63;
    assert(routePrepareSource(miner,&player));
    CargoLoading::Pod pod;
    assert(routeReadPod(&terminal,miner.sourceHardpoints[0],pod) && !routeCanRelease(&terminal,pod));
    assert(requestService(request) && request.result==Result::Granted && state.pickupGranted);
    assert(!CargoLoading::swaps);
    assert(!routeCanRelease(&wagon,pod));
    for(int i=0;i<28;++i)assert(slots[i].count==(i<2?1000:63));
    pod.hardpoint={"HpCargoA03"};
    assert(!routeCanRelease(&terminal,pod));
    pod.hardpoint={"HpCargoB01"};
    assert(!routeCanRelease(&terminal,pod));
    pod.hardpoint={"HpCargoA09"};
    assert(!routeCanRelease(&terminal,pod));
    for(unsigned i=0;i<2;++i) {
        routeManifest(hud);
        assert(manifest.unloadSource==terminal.Id && manifest.unloadCount==2-i);
        assert(!manifest.needsUnload(CreateID("HpCargoA09"),Archetype::ore.id));
        auto& hp=miner.sourceHardpoints[i];
        assert(manifest.needsUnload(CreateID(hp.c_str()),Archetype::ore.id));
        assert(routeReadPod(&terminal,hp,pod) && routeCanRelease(&terminal,pod));
        if(!i)pod.hardpoint={"hpcargoa01"};
        auto* box=routePod(&terminal,pod);
        assert(box && box->units==1000 && box->original.units==63 && state.release(box->id));
        slots[i].count=0;
        assert(!routeCanRelease(&terminal,pod));
        assert(state.startMount(box->id,"wagon","HpCargo0"+std::to_string(i+1)));
        assert(state.finishMount(box->id));
        if(i==0) {
            std::string text;
            assert(save(state,text) && load(text,state));
            for(auto& slot:slots)slot.count=63;
            assert(routePrepareSource(miner,&player));
            for(int j=0;j<28;++j)assert(slots[j].count==(j==0?0:j==1?1000:63));
        }
    }
    assert(state.advance() && state.current()->terminal=="bielefeld");
    terminal.Id=CreateID("om15_02_tr_point1");
    request.target=terminal.Id;request.command=Command::Deliver;
    assert(requestService(request) && request.result==Result::Granted);
    routeManifest(hud);
    assert(manifest.unloadCount==2 && !manifest.unloadSource && manifest.count==1);
    for(auto& box:state.boxes) {
        if(box.id==1)continue;
        assert(state.release(box.id) && state.startIntake(box.id,0) && state.finishIntake(box.id));
    }
    assert(state.advance() && state.outcome==Outcome::Complete && state.cleanupPending);
    terminal.Id=CreateID("om15_66");
    routeRestoreOriginals();
    assert(!state.cleanupPending);
    for(auto& slot:slots)assert(slot.count==63);
    std::puts("PASS: manual Bismarck loading, Matilda delivery before pickup, two niobium pods, 26 untouched, reloads and Bielefeld.");

    // An existing save retains its original eight-box order and its original stages.
    auto old=minerRoute.route;
    old.lots.erase(old.lots.begin());
    old.lots.front().boxes=8;
    old.stages.erase(old.stages.begin(),old.stages.begin()+2);
    state={};
    assert(state.begin(old,11));
    state.accepted=true;
    request.target=terminal.Id;
    request.command=Command::Pickup;
    assert(requestService(request) && request.result==Result::Granted);
    for(unsigned i=0;i<4;++i) {
        assert(state.release(i+1) && state.startMount(i+1,"wagon","HpCargo0"+std::to_string(i+1)));
        assert(state.finishMount(i+1));
        slots[i].count=0;
    }
    assert(save(state,snapshot) && load(snapshot,state));
    for(auto& slot:slots)slot.count=63;
    assert(routePrepareSource(miner,&player));
    for(int j=0;j<28;++j)assert(slots[j].count==(j<4?0:j<8?1000:63));
    routeRestoreOriginals();
    for(auto const& slot:slots)assert(slot.count==63);
    std::puts("PASS: previous Matilda save with four mounted and four remaining.");
}

void checkGasMiner(char const* local, char const* gas) {
    INI_Reader reader;
    assert(reader.open(gas,false) && gasRoute.read(reader));
    Archetype::gas.id=CreateID("comm_gas_balloons");
    Archetype::gasShell.id=CreateID("cargopod_transparts");
    for(bool nativeShell:{false,true})
    for(bool onboard:{false,true}) {
        INI_Reader first;
        runtime={};runtime.owner=1;held.box=0;
        assert(first.open(local,false) && runtime.config.read(first));
        auto& state=runtime.saved;
        assert(state.begin(runtime.config.route,28));state.fleet.deployed=true;
        auto& vehicle=storage.vehicles[0];
        vehicle={};vehicle.onboard=onboard?player.Id:0;
        vehicle.vehicleArch=CreateID("ge_transport_player");
        vehicle.boarding.watch(&loco);vehicle.carrier.watch(&loco);
        auto* transport=carrier(vehicle);
        player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("rh_biz");
        player.WorldPosition=terminal.WorldPosition;
        terminal.Id=CreateID("rh_biz_01_tr_point1");
        Packet p;p.player=1;p.target=terminal.Id;
        Itinerary trip;p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
        p.offer=CreateID("om15_matilda_delivery");
        assert(queryTerminal(p) && !p.alternative);
        p.offer=CreateID("sig13_eberbach_delivery");
        assert(gasRoute.retired && !queryTerminal(p));
        p.command=Command::Accept;
        p.offer=CreateID("sig13_eberbach_delivery");
        assert(requestService(p) && p.result==Result::Invalid && !state.accepted);
        // An existing job can resume even though new crews cannot take it.
        state=CargoRoute::State{};
        assert(state.begin(gasRoute.route,28));
        state.fleet.deployed=true;
        assert(state.openService("bismarck","train"));
        state.accepted=true;
        std::string snapshot;
        assert(save(state,snapshot) && load(snapshot,state));
        assert(readSavedRoute(state,runtime.config) && runtime.config.retired);
        p.command=Command::Query;
        p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
        routeDescribeOffer(p,runtime.config,state.stages);
        assert(state.reward==30000 && p.title==238477);
        assert(trip.count==3 && p.routeCount==4 && p.routeSystems[1]==CreateID("sig8"));
        assert(p.routeSystems[2]==CreateID("rh_ber") && p.routeSystems[3]==CreateID("sig13"));
        assert(carrier(vehicle)==transport && !vehicle.leaving && !runtime.pendingChoice.ship);
        assert(state.capacity==2 && runtime.config.trailer.empty() && state.remaining(Operation::Pickup)==1);
        assert(state.boxes[0].location==Location::Pending && state.boxes[0].commodity=="comm_basic_consumer");
        p.command=Command::Pickup;
        assert(requestService(p) && p.result==Result::Granted);
        auto& goods=state.boxes[0];
        goods.location=Location::Source;goods.system="rh_biz";
        assert(state.release(1) && state.startMount(1,"train","HpCargo01") && state.finishMount(1));
        goods.system="sig13";
        assert(state.advance() && state.current()->terminal=="eberbach");
        player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("sig13");
        p.target=terminal.Id=CreateID("sig13_52");
        assert(requestService(p) && p.result==Result::Invalid);
        p.command=Command::Deliver;
        assert(requestService(p) && p.result==Result::Granted);
        assert(state.release(1) && state.startIntake(1,3) && state.finishIntake(1) && state.advance());
        auto& slots=terminal.EquipManager.cargo;
        for(unsigned i=0;i<15;++i)slots[i]={static_cast<unsigned short>(i+1),63,nativeShell};
        CargoLoading::swaps=0;
        auto const& station=*runtime.config.port("eberbach");
        assert(routePrepareSource(station,&player));
        if(nativeShell)assert(CargoLoading::swaps==0);
        CargoLoading::Pod pod;
        assert(routeReadPod(&terminal,"HpCargo01",pod) && !routeCanRelease(&terminal,pod));
        Manifest list;Packet hud;hud.player=1;hud.buffer=reinterpret_cast<char*>(&list);hud.bufferSize=sizeof(list);
        player.WorldPosition.x=terminal.WorldPosition.x+801;
        routeManifest(hud);
        assert(list.unloadSource==terminal.Id && !list.unloadCount);
        player.WorldPosition=terminal.WorldPosition;
        routeManifest(hud);
        assert(list.unloadCount==2 && list.unloadSource==terminal.Id);
        assert(!routeCanRelease(&terminal,pod));
        p.command=Command::Pickup;
        assert(requestService(p) && p.result==Result::Granted);
        routeManifest(hud);
        assert(list.unloadCount==2 && list.unloadSource==terminal.Id);
        for(unsigned i=0;i<15;++i) {
            assert(slots[i].count==(i<2?1000:63) && slots[i].gasShell==(nativeShell || i<2));
            char hp[16];
            std::snprintf(hp,sizeof(hp),"HpCargo%02u",i+1);
            assert(routeReadPod(&terminal,hp,pod) && routeCanRelease(&terminal,pod)==(i<2));
        }
        for(unsigned i=0;i<2;++i) {
            unsigned id=2+i;
            assert(state.release(id) && state.startMount(id,"train",station.sourceHardpoints[i]));
            assert(state.finishMount(id));
            slots[i].count=0;
            std::string text;
            assert(save(state,text) && load(text,state));
            for(auto& slot:slots){slot.count=63;slot.gasShell=nativeShell;}
            assert(routePrepareSource(station,&player));
            assert(!slots[0].count && slots[1].count==(i?0:1000));
        }
        assert(state.advance() && state.current()->terminal=="freeport");
        p.target=terminal.Id=CreateID("sig13_05_tr_point1");p.command=Command::Deliver;
        assert(requestService(p) && p.result==Result::Granted);
        for(unsigned id:{2,3})
            assert(state.release(id) && state.startIntake(id,id) && state.finishIntake(id));
        assert(state.advance() && state.outcome==Outcome::Complete && state.reward==30000);
        terminal.Id=CreateID("sig13_52");
        routeRestoreOriginals();
        for(unsigned i=0;i<15;++i)assert(slots[i].count==63 && slots[i].gasShell==nativeShell);
    }
    std::puts("PASS: Eberbach retired for new offers, saved job resumes with parked/piloted transport and both gas pods.");
}

void checkFoundry(char const* local, char const* foundry, bool marpingen) {
    INI_Reader first,route;
    runtime={};runtime.owner=1;held.box=0;
    assert(first.open(local,false) && runtime.config.read(first));
    assert(route.open(foundry,false) && (marpingen?marpingenRoute:foundryRoute).read(route));
    auto platform=marpingen?"marpingen":"wadern";
    auto object=CreateID(marpingen?"rh_biz_52":"rh_biz_51");
    unsigned reward=marpingen?18000:15000;
    auto& state=runtime.saved;
    assert(state.begin(runtime.config.route,52));state.fleet.deployed=true;
    auto& vehicle=storage.vehicles[0];
    vehicle={};vehicle.onboard=0;vehicle.vehicleArch=CreateID("ge_transport_player");
    vehicle.boarding.watch(&loco);vehicle.carrier.watch(&loco);
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("rh_biz");
    player.WorldPosition=terminal.WorldPosition;
    Packet p;p.player=1;p.target=terminal.Id=CreateID("rh_biz_01_tr_point1");
    Itinerary trip;p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
    p.offer=CreateID("om15_matilda_delivery");
    assert(queryTerminal(p) && p.alternative==CreateID("rh_wadern_delivery"));
    p.offer=p.alternative;
    if(marpingen) {
        assert(queryTerminal(p) && p.alternative==CreateID("rh_marpingen_delivery"));
        p.offer=p.alternative;
    }
    assert(queryTerminal(p) && !p.alternative && p.reward==reward && p.title==(marpingen?238484:238481));
    assert(trip.count==3 && p.routeCount==1);
    assert(trip.stops[1].name==(marpingen?238486:238483) && trip.stops[2].name==(marpingen?238487:238474));
    p.command=Command::Accept;
    assert(requestService(p) && p.result==Result::Granted && state.accepted && carrier(vehicle)==&loco);
    assert(state.capacity==2 && state.boxes.size()==4 && runtime.config.trailer.empty());
    p.command=Command::Pickup;
    assert(requestService(p) && p.result==Result::Granted);
    for(unsigned id:{1,2}) {
        auto& cargo=state.boxes[id-1];
        auto goods=marpingen?(id==1?"comm_smelter_parts":"comm_basic_consumer"):"comm_basic_water";
        assert(cargo.commodity==goods && cargo.location==Location::Pending);
        cargo.location=Location::Source;cargo.system="rh_biz";
        assert(state.release(id) && state.startMount(id,"train",id==1?"HpCargo01":"HpCargo02") && state.finishMount(id));
    }
    assert(state.advance() && state.current()->terminal==platform);
    p.target=terminal.Id=object;
    assert(requestService(p) && p.result==Result::Invalid);
    p.command=Command::Deliver;
    assert(requestService(p) && p.result==Result::Granted);
    for(unsigned id:{1,2})assert(state.release(id) && state.startIntake(id,id-1) && state.finishIntake(id));
    assert(state.advance() && !state.pickupGranted);
    Archetype::scrap.id=CreateID("comm_scrap_metal");
    Archetype::scrapShell.id=CreateID("cargopod_refinedmats");
    Archetype::glass.id=CreateID("comm_glass");
    Archetype::alloy.id=CreateID("comm_alloy_basic");
    Archetype::industrialShell.id=CreateID("cargopod_industrial");
    auto& slots=terminal.EquipManager.cargo;
    for(unsigned i=0;i<8;++i)slots[i]={static_cast<unsigned short>(i+1),63,false};
    CargoLoading::swaps=0;
    auto const& port=*runtime.config.port(platform);
    assert(port.terminalSlots.size()==2 && port.sourceHardpoints.size()==2);
    assert(routePrepareSource(port,&player) && !CargoLoading::swaps);
    CargoLoading::Pod pod;
    assert(routeReadPod(&terminal,"HpCargo01",pod) && !routeCanRelease(&terminal,pod));
    p.command=Command::Pickup;
    assert(requestService(p) && p.result==Result::Granted);
    for(unsigned i=0;i<8;++i) {
        char hp[16];std::snprintf(hp,sizeof(hp),"HpCargo%02u",i+1);
        bool marked=i==0 || i==4;
        assert(slots[i].count==(marked?1000:63));
        assert(routeReadPod(&terminal,hp,pod) && routeCanRelease(&terminal,pod)==marked);
        if(marked) {
            auto const& box=state.boxes[i==0?2:3];
            assert(box.commodity==(marpingen?(i==0?"comm_glass":"comm_alloy_basic"):"comm_scrap_metal"));
            assert(box.original.commodity==CreateID(box.commodity.c_str()) && box.original.shell==pod.shell->get_id());
        }
    }
    for(unsigned id:{3,4}) {
        Manifest manifest;
        Packet hud;hud.player=1;hud.buffer=reinterpret_cast<char*>(&manifest);hud.bufferSize=sizeof(manifest);
        routeManifest(hud);
        assert(manifest.unloadSource==object && manifest.unloadCount==5-id);
        auto const& box=state.boxes[id-1];
        assert(manifest.needsUnload(CreateID(box.sourceHardpoint.c_str()),CreateID(box.commodity.c_str())));
        assert(state.release(id) && state.startMount(id,"train",id==3?"HpCargo01":"HpCargo02") && state.finishMount(id));
        std::string text;
        assert(save(state,text) && load(text,state));
        for(auto& slot:slots)slot.count=63;
        assert(routePrepareSource(port,&player));
        assert(!slots[0].count && slots[4].count==(id==3?1000:0));
        for(unsigned i=0;i<8;++i)if(i!=0 && i!=4)assert(slots[i].count==63);
    }
    assert(state.advance() && state.current()->terminal==(marpingen?"muenster":"bremen"));
    p.target=terminal.Id=CreateID(marpingen?"rh_biz_04_tr_point1":"rh_biz_02_tr_point1");p.command=Command::Deliver;
    assert(requestService(p) && p.result==Result::Granted);
    for(unsigned id:{3,4})assert(state.release(id) && state.startIntake(id,id) && state.finishIntake(id));
    assert(state.advance() && state.outcome==Outcome::Complete && state.reward==reward);
    terminal.Id=object;
    routeRestoreOriginals();
    assert(!state.cleanupPending);
    for(unsigned i=0;i<8;++i)assert(slots[i].count==63);
    std::printf("PASS: %s delivery, two marked pods, load after each pickup, completion and restoration.\n",platform);
}

void checkSolar(char const* local,char const* solar) {
    INI_Reader first,route;
    runtime={};runtime.owner=1;
    assert(first.open(local,false) && runtime.config.read(first));
    assert(route.open(solar,false) && solarRoute.read(route));
    auto& state=runtime.saved;
    assert(state.begin(runtime.config.route,77));
    auto& vehicle=storage.vehicles[0];
    vehicle={};vehicle.onboard=0;
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("rh_biz");
    player.WorldPosition=terminal.WorldPosition;
    Packet p;p.player=1;p.target=terminal.Id=CreateID("rh_biz_01_tr_point1");
    Itinerary trip;p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
    assert(solarRoute.route.requiredSlots()==3);
    assert(TradeShipyard::select(runtime.config.ports.front(),&player,CreateID("tc_wagons_02")));
    assert(state.capacity==4 && carrier(vehicle)==&wagon);
    p.offer=CreateID("rh_marpingen_delivery");
    assert(queryTerminal(p) && p.alternative==CreateID("rh_tuebingen_delivery"));
    p.offer=p.alternative;
    assert(queryTerminal(p) && !p.alternative && p.reward==45000 && p.title==239464);
    assert(p.routeCount==3 && trip.count==3 && trip.stops[1].name==239466 && trip.stops[2].name==239467);
    p.command=Command::Accept;
    assert(requestService(p) && p.result==Result::Granted && carrier(vehicle)==&wagon);
    p.command=Command::Pickup;
    assert(requestService(p) && p.result==Result::Granted && state.boxes.size()==6);
    auto const& site=*runtime.config.port("tuebingen");
    for(unsigned i=0;i<3;++i) {
        auto& box=state.boxes[i];
        assert(box.commodity=="comm_solarplant_parts");
        box.location=Location::Source;box.system="rh_biz";
        assert(state.release(box.id) && state.startMount(box.id,"wagon",site.sourceHardpoints[i]) && state.finishMount(box.id));
        box.system="rh_stut";
    }
    assert(state.advance());
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("rh_stut");
    p.target=terminal.Id=CreateID("rh_stut_61");
    assert(requestService(p) && p.result==Result::Invalid);
    p.command=Command::Deliver;
    assert(requestService(p) && p.result==Result::Granted && runtime.config.animatedService(state)==&site);
    for(unsigned id:{1,2,3})assert(state.release(id) && state.startIntake(id,0) && state.finishIntake(id));
    assert(state.advance() && !state.pickupGranted && runtime.config.animatedService(state)==&site);
    Archetype::cells.id=CreateID("comm_power_solar");
    Archetype::hightech.id=CreateID("cargopod_hightech");
    auto& slots=terminal.EquipManager.cargo;
    for(unsigned i=0;i<3;++i)slots[i]={static_cast<unsigned short>(i+1),63,false};
    CargoLoading::swaps=0;
    assert(routePrepareSource(site,&player) && !CargoLoading::swaps);
    CargoLoading::Pod pod;
    assert(routeReadPod(&terminal,"HpCargo01",pod) && !routeCanRelease(&terminal,pod));
    p.command=Command::Pickup;
    assert(requestService(p) && p.result==Result::Granted);
    for(unsigned i=0;i<3;++i) {
        auto const& hp=site.sourceHardpoints[i];
        assert(routeReadPod(&terminal,hp,pod) && pod.count==1000 && routeCanRelease(&terminal,pod));
        assert(state.release(4+i) && state.startMount(4+i,"wagon",hp) && state.finishMount(4+i));
        std::string text;
        assert(save(state,text) && load(text,state));
        for(unsigned j=0;j<3;++j)slots[j].count=63;
        assert(routePrepareSource(site,&player));
        for(unsigned j=0;j<3;++j)assert(slots[j].count==(j<=i?0:1000));
    }
    assert(state.advance() && !runtime.config.animatedService(state));
    p.command=Command::Deliver;p.target=terminal.Id=CreateID("rh_stut_06_tr_point1");
    assert(requestService(p) && p.result==Result::Granted);
    for(unsigned id:{4,5,6})assert(state.release(id) && state.startIntake(id,0) && state.finishIntake(id));
    assert(state.advance() && state.outcome==Outcome::Complete && state.reward==45000);
    terminal.Id=CreateID("rh_stut_61");
    routeRestoreOriginals();
    assert(!state.cleanupPending);
    for(unsigned i=0;i<3;++i)assert(slots[i].count==63);
    std::puts("PASS: Tuebingen, three parts, three mounted cells, reload after each, payout and restoration.");
}
