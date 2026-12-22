using namespace CargoRoute;
Packet query() {
    Packet p;p.player=1;p.target=CreateID("terminal");
    assert(queryTerminal(p)==1);
    return p;
}
Result request(Command command,unsigned target=CreateID("terminal")) {
    Packet p;p.player=1;p.target=target;p.command=command;p.offer=CreateID(runtime.config.route.nickname.c_str());
    assert(requestService(p)==1);
    return p.result;
}
void checkManifest(CargoRoute::State& state) {
    terminal.Id=CreateID("om15_02_tr_point1");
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
    Dispatcher radio;
    DispatchInfo info;
    auto cue=[&] {
        Packet p;p.player=1;
        routeDescribe(p);
        routeDispatchInfo(p.player,info);
        return radio.next(p,info,5.f);
    };
    assert(cue()==Cue::RequestDelivery);
    assert(info.nearby && !info.granted && info.manifest.count==3);
    assert(info.voiceName==CreateID("gcs_refer_base_om15_02_base-"));
    assert(cue()==Cue::None);
    auto list=read();
    // Older transit saves only pick up at Matilda.
    assert(state.stages.size()==5 || state.stages.size()==6);
    bool deliversToMatilda=state.stages.size()==6;
    unsigned rows=deliversToMatilda?9:8;
    assert(list.count==rows && !list.rejected && list.unloadCount==3);
    assert(list.items[3].name==238464 && list.items[3].count==(deliversToMatilda?2u:3u));
    assert(list.items[3].commodity==CreateID("comm_basic_consumer"));
    assert(list.items[5].commodity==CreateID("comm_basic_weapons"));
    if(deliversToMatilda) {
        auto const& delivery=list.items[6];
        assert(delivery.stage==3 && delivery.name==238465 && !delivery.pickup);
        assert(delivery.commodity==CreateID("comm_basic_consumer") && delivery.count==1);
    }
    auto const& pickup=list.items[rows-2];
    assert(pickup.name==238465 && pickup.pickup && pickup.count==8);
    assert(pickup.commodity==CreateID("comm_roid_niobium") && pickup.stage==state.stages.size()-2);
    auto const& last=list.items[rows-1];
    assert(last.name==238466 && !last.pickup && last.count==8 && last.commodity==pickup.commodity);
    for(auto const& box:state.boxes)if(box.location==Location::Carrier)
        assert(list.needsUnload(CreateID(box.hardpoint.c_str()),CreateID(box.commodity.c_str()))==
               (box.destination=="bielefeld"));
    assert(!list.needsUnload(CreateID(state.find(3)->hardpoint.c_str()),CreateID("comm_basic_weapons")));
    assert(list.items[0].commodity==CreateID("comm_basic_consumer") && list.items[0].count==1);
    assert(list.items[1].commodity==CreateID("comm_basic_water") && list.items[1].count==1);
    assert(list.items[2].commodity==CreateID("comm_munitions") && list.items[2].count==1);
    player.WorldPosition.x+=801;
    assert(read().count==rows && !read().unloadCount);
    assert(request(Command::Deliver,terminal.Id)==Result::OutOfRange);
    terminalPresent=false;
    assert(read().count==rows && !read().unloadCount);
    terminalPresent=true;
    player.WorldPosition=terminal.WorldPosition;
    assert(state.openService("bielefeld","train") && state.grant(Operation::Deliver));
    assert(cue()==Cue::Leave && cue()==Cue::None);
    storage.vehicles[0].onboard=0;
    assert(cue()==Cue::Unload && info.intakeHint==239450 && cue()==Cue::None);
    held.box=8;assert(state.release(8) && read().rejected);
    assert(cue()==Cue::Wrong && cue()==Cue::None);
    held.box=7;assert(state.release(7) && !read().rejected);
    assert(state.startIntake(7,0));
    list=read();
    radio=Dispatcher{};
    assert(cue()==Cue::Unload && info.manifest.count==2);
    assert(cue()==Cue::None);
    assert(info.manifest.items[1].commodity==CreateID("comm_munitions"));
    storage.vehicles[0].onboard=player.Id;
    assert(list.count==rows-1 && list.items[1].commodity==CreateID("comm_munitions"));
    assert(list.unloadCount==2 && !list.needsUnload(CreateID(state.find(2)->hardpoint.c_str()),CreateID("comm_basic_water")));
    held.box=0;
    assert(state.finishIntake(7) && read().count==rows-1);
    state.outcome=Outcome::Complete;
    assert(!read().count && !read().unloadCount && cue()==Cue::None);
    std::puts("PASS: Bielefeld manifest before hail, range, wrong load and interchangeable water, no double count.");
}

void checkJump(char const* regional,char const* saveFile) {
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

    // Console switches have no gate messages. Wait for the server to move
    // the player and keep every loaded container on the same wagon.
    player.PhysicsSystemId=CreateID("rh_biz");
    state.boxes[0].system="rh_biz";
    assert(CargoRouteSystemSwitch(1,jumpTarget,false));
    assert(suspends==3 && !attached && state.fleet.inTransit);
    assert(!CargoRouteSystemSwitch(1,jumpTarget,false));
    player.PhysicsSystemId=jumpTarget;
    assert(!routeResumeJump(&player));
    assert(CargoRouteSystemSwitch(1,CreateID("rh_biz"),true));
    assert(!routeResumeJump(&player));
    assert(CargoRouteSystemSwitch(1,jumpTarget,true));
    assert(routeResumeJump(&player) && attached && attempts==6);
    assert(!state.fleet.inTransit && state.boxes[0].system=="om15");
    assert(vehicle.carrier.get()==&wagon && vehicle.system==jumpTarget);
    attached=false;
    assert(CargoRouteSystemSwitch(1,jumpTarget,false));
    assert(CargoRouteSystemSwitch(1,jumpTarget,true));
    assert(routeResumeJump(&player) && !attached && suspends==3 && attempts==6);
    attached=true;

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
    assert(routeResumeJump(&player) && restores==1 && attempts==6);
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
    INI_Reader definition;
    runtime.config={};
    assert(definition.open(regional,false) && runtime.config.read(definition));
    assert(runtime.config.route.stages.size()==6);
    if(!saveFile) {
        state={};assert(state.begin(runtime.config.route,3));state.stage=1;state.accepted=true;
        for(auto& box:state.boxes) {
            if(box.source!="bismarck")continue;
            box.system="om15";box.location=Location::Carrier;box.carrier="wagon";
            box.hardpoint="HpCargo0"+std::to_string(box.id);
        }
    }
    checkManifest(state);
    std::puts("PASS: jump event order, foreign events, resume retries, exact coupling, repeat jump, transit load.");
}

#include "test_miner.cpp"

void checkNavigation() {
    Packet p;
    Briefing b;
    b.updateBriefing(p);
    assert(b.Field_0x68.MadLibId==CargoRouteIds::ChooseContract);
    p.accepted=1;p.title=238441;p.description=238442;
    b.lastStage=0;
    b.updateBriefing(p);
    assert(b.Field_0x50.MadLibId==p.title && b.Field_0x68.MadLibId==p.description && b.lastStage==~0u);
    b.lastStage=0;
    b.updateBriefing(p);
    assert(!b.lastStage);
    p.description=238473;
    b.updateBriefing(p);
    assert(b.Field_0x68.MadLibId==238473 && b.lastStage==~0u);

    assert(!BestPathLocksWaypoints());
    G_BestPaths[1].Text=b.Field_0x68;
    auto& points=G_BestPaths[1].Waypoints;
    points.resize(1);
    points[0].Marker.begin_mad_lib(CargoRouteIds::Objective);
    points[0].Marker.end_mad_lib();
    points[0].Field_0x18=0xb0;
    assert(BestPathHasText() && !BestPathLocksWaypoints());
    BestPathObjectivesChanged();
    BestPathObjectivesChanged();
    assert(!clears && stars==3 && !points[0].Field_0x18);
    points[0].Marker.begin_mad_lib(123);
    points[0].Marker.end_mad_lib();
    assert(BestPathLocksWaypoints());
    BestPathObjectivesChanged();
    assert(clears==1);
    points.clear();
    assert(!BestPathLocksWaypoints());
    BestPathObjectivesChanged();
    assert(clears==2);
    auto& path=G_BestPaths[1];
    path.Text.begin_mad_lib(CargoRouteIds::ChooseContract);
    path.Text.end_mad_lib();
    points.resize(1);
    points[0].Marker.begin_mad_lib(CargoRouteIds::LaunchIntoSpace);
    points[0].Marker.end_mad_lib();
    points[0].Field_0x18=0x10;
    assert(!BestPathLocksWaypoints());
    BestPathObjectivesChanged();
    BestPathObjectivesChanged();
    assert(clears==2 && stars==4);
    path.Text=b.Field_0x68;
    assert(BestPathLocksWaypoints());
    points.clear();
}

void checkDispatch() {
    checkNavigation();
    Archetype::consumer.id=CreateID("comm_basic_consumer");
    Archetype::ore.id=CreateID("comm_roid_niobium");
    Archetype::shell.id=CreateID("cargopod_rawmats");
    Dispatcher radio;
    Packet p;
    DispatchInfo info;
    p.active=1;
    assert(radio.next(p,info,5)==Cue::None);
    info.inSpace=true;
    assert(radio.next(p,info,5)==Cue::License && radio.next(p,info,5)==Cue::None);
    p.accepted=p.pickup=p.remaining=1;
    info.manifest.count=1;
    info.manifest.items[0]={0,238465,Archetype::ore.id,2,true};
    assert(radio.next(p,info,1)==Cue::Collect);
    assert(radio.next(p,info,1)==Cue::Board);
    info.nearby=true;
    assert(radio.next(p,info,1)==Cue::RequestPickup);
    info.destinationName=238467;
    info.destinationVoice=CreateID("gcs_refer_base_rh_stut_01_base-");
    assert(radio.next(p,info,1)==Cue::Destination && radio.next(p,info,1)==Cue::None);
    info.granted=true;
    assert(radio.next(p,info,1)==Cue::Load && radio.next(p,info,1)==Cue::None);
    info.nearby=info.granted=false;
    assert(radio.next(p,info,1)==Cue::None);
    info.nearby=true;
    assert(radio.next(p,info,1)==Cue::RequestPickup);

    dispatchMessage(1,10,radio,Cue::Load,&info);
    assert(clips.size()==2 && clips[1]==CreateID("cr_magnet_hint-"));
    assert(caption.MadLibId==CargoRouteIds::RadioInstruction && caption.Head->Next->Value==239469);
    dispatchMessage(1,10,radio,Cue::Load,&info);
    assert(clips.size()==1);
    Archetype::ore.IdsName=12345;
    for(unsigned family=1;family<unsigned(Cue::Count);++family) {
        auto cue=Cue(family);
        unsigned seen=0;
        for(int i=0;i<10;++i) {
            dispatchMessage(1,10,radio,cue,&info);
            bool briefing=cue==Cue::Collect || cue==Cue::Deliver || cue==Cue::Destination;
            unsigned n=caption.MadLibId-RadioTemplates[family].first;
            assert(n<10);
            seen|=1u<<n;
            char name[64];
            sprintf_s(name,"%s_%02u%c",RadioTemplates[family].code,n+1,briefing?'+':'-');
            assert(speaker==CreateID("dispatcher01") && clips[0]==CreateID(name));
            if(briefing) {
                unsigned site=cue==Cue::Destination?info.destinationVoice:CreateID("cr_site_238465-");
                assert(caption.Head->Value==(cue==Cue::Destination?info.destinationName:238465));
                assert(!caption.Head->Next && clips.size()==2 && clips[1]==site);
            } else assert(clips.size()==1);
        }
        assert(seen==1023);
    }
    language="en";
    info.voiceName=CreateID("gcs_refer_base_om15_02_base-");
    info.manifest.count=2;
    info.manifest.items[1]={0,238465,Archetype::consumer.id,1,true};
    dispatchMessage(1,10,radio,Cue::Deliver,&info);
    assert(speaker==CreateID("atc_leg_m01_new") && clips.size()==2 && clips[1]==info.voiceName);
    silent=info.voiceName;
    dispatchMessage(1,10,radio,Cue::Deliver,&info);
    assert(clips.empty() && caption.Head->Value==238465);
    silent=0;
    for(unsigned i=2;i<5;++i)info.manifest.items[i]=info.manifest.items[0];
    info.manifest.count=5;
    dispatchMessage(1,10,radio,Cue::Deliver,&info);
    assert(!caption.Head->Next && clips.size()==2);
    info.intakeHint=239452;
    dispatchMessage(1,10,radio,Cue::Unload,&info);
    assert(clips.size()==1);
    std::puts("PASS: native dispatcher 13 x 10, one magnet hint, RU/EN, NavMap briefing and waypoint refresh.");
}

void checkCatalog() {
    directory="catalog\\";
    runtime={};
    runtime.owner=1;
    assert(readRoute(runtime.config,LicenseRoute));
    assert(runtime.saved.begin(runtime.config.route,100));
    runtime.saved.fleet.deployed=true;
    auto& vehicle=storage.vehicles[0];
    vehicle={};
    vehicle.onboard=0;
    vehicle.vehicleArch=CreateID("ge_transport_player");
    vehicle.carrier.watch(&loco);
    vehicle.boarding.watch(&loco);
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("rh_biz");
    terminal.Id=CreateID("rh_biz_01_tr_point1");
    player.WorldPosition=terminal.WorldPosition;
    Itinerary trip;
    Packet p;p.player=1;p.target=terminal.Id;
    p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
    assert(queryTerminal(p) && p.offer==CreateID("rh_bremen_delivery"));
    for(unsigned i=0;i<120;++i) {
        auto nickname="extra_"+std::to_string(i);
        assert(p.alternative==CreateID(nickname.c_str()));
        p.offer=p.alternative;
        assert(queryTerminal(p) && p.title==300000+i && trip.count==2);
    }
    assert(!p.alternative);
    p.command=Command::Accept;
    assert(requestService(p) && p.result==Result::Granted && runtime.saved.route=="extra_119");
    std::string snapshot;
    CargoRoute::State restored;
    Config config;
    assert(save(runtime.saved,snapshot) && load(snapshot,restored));
    assert(readSavedRoute(restored,config) && config.title==300119);
    ++restored.routeRevision;
    assert(!readSavedRoute(restored,config));
    std::puts("PASS: 121 offers from directory, invalid, foreign and duplicate entries skipped, accept last and reload by revision.");
}

void checkEmptyFleet(char const* base,char const* object) {
    Config config;
    assert(readRoute(config,LicenseRoute));
    clearYard();

    CargoRoute::State completed;
    assert(completed.begin(config.route,1));
    completed.accepted=completed.paid=true;
    completed.outcome=Outcome::Complete;
    completed.stage=unsigned(completed.stages.size());
    for(auto& box:completed.boxes)box.location=Location::Delivered;
    completed.fleet.deployed=true;
    History history;
    history.start(config);
    auto reload=[](CargoRoute::State const& state,History& journal) {
        std::string text;
        assert(saveSnapshot(state,journal,text));
        Packet load;load.player=1;load.command=Command::Load;
        load.buffer=text.data();load.bytes=load.bufferSize=unsigned(text.size());
        assert(issueRequest(load));
    };
    auto actions=[] {
        TerminalActions result;
        Packet p;p.player=1;p.target=terminal.Id;
        p.buffer=reinterpret_cast<char*>(&result);p.bufferSize=sizeof(result);
        assert(queryTerminal(p) && p.result==Result::Ready && p.objective==terminal.Id);
        assert(p.active && !p.accepted && !p.remaining && !p.canAccept);
        assert(!result.contracts && !result.pickup && !result.deliver);
        return result;
    };

    // Load the paid trip, renew the license in the bar, then load the launch autosave.
    reload(completed,history);
    currentBase=CreateID(base);
    Packet issue;issue.player=1;issue.command=Command::Issue;
    assert(issueRequest(issue) && issue.result==Result::Ready && !issue.accepted);
    terminal.Id=CreateID(object);
    assert(issue.objective==terminal.Id && runtime.issuingPoint.object==object);
    player.PhysicsSystemId=terminal.PhysicsSystemId=issue.objectiveSystem;
    player.WorldPosition=terminal.WorldPosition;
    player.WorldPosition.x+=184;
    assert(actions().ships);
    reload(runtime.saved,runtime.history);
    assert(!runtime.restoring && runtime.saved.fleet.deployed && runtime.saved.fleet.vehicles.empty());
    assert(actions().ships);
    assert(runtime.history.trips.size()==1 && runtime.history.trips.front().outcome==Outcome::Complete);
    ShipList list;
    Packet ships;ships.player=1;ships.target=terminal.Id;ships.command=Command::Ships;
    ships.buffer=reinterpret_cast<char*>(&list);ships.bufferSize=sizeof(list);
    assert(shipRequest(ships) && ships.result==Result::Ready && list.count==12 && !list.selected);

    Vehicle parked;parked.name="train";parked.system=config.ports.front().system;
    parked.archetype=CreateID("ge_transport_player");
    runtime.saved.fleet.vehicles.push_back(parked);
    reload(runtime.saved,runtime.history);
    assert(runtime.restoring && !actions().ships);
    assert(shipRequest(ships) && ships.result==Result::Invalid);
    std::printf("PASS: %s, Hail at 184 m after reissue and reload, 12 ships, parked vehicle protection.\n",object);
}

void checkGeneratedBoards() {
    directory="generated\\";
    if(!std::ifstream(directory+ContractCatalog))return;
    generatedTerminal=true;
    checkEmptyFleet("br_avl_01_base","br_avl_01_tr_point1");
    runtime={};
    auto const& catalog=routeCatalog();
    assert(!catalog.boards.empty());
    struct Summary {unsigned jumps,stops,peak;bool returns;};
    std::map<unsigned,Summary> expected;
    std::ifstream input(directory+"expected.txt");
    std::string name;
    Summary summary;
    while(input>>name>>summary.jumps>>summary.stops>>summary.peak>>summary.returns)
        assert(expected.emplace(CreateID(name.c_str()),summary).second);
    assert(expected.size()==catalog.index.size());
    unsigned offers=0;
    for(auto const& board:catalog.boards) {
        currentBase=board.first;
        Packet p;p.player=1;p.base=currentBase;p.command=Command::Available;
        assert(issueRequest(p) && p.result==Result::Ready);
        p.command=Command::Issue;
        assert(issueRequest(p) && p.result==Result::Ready);
        assert(!p.accepted && !p.pickup && !p.remaining);
        assert(p.objective==CreateID(runtime.issuingPoint.object.c_str()));
        assert(p.objectiveSystem==CreateID(runtime.issuingPoint.system.c_str()));
        assert(!issueRequest(p));
        auto& vehicle=storage.vehicles[0];
        vehicle.onboard=0;
        vehicle.carrier.watch(&loco);vehicle.boarding.watch(&loco);
        runtime.saved.fleet.deployed=true;
        auto& port=runtime.issuingPoint;
        player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID(port.system.c_str());
        terminal.Id=CreateID(port.object.c_str());
        player.WorldPosition=terminal.WorldPosition;
        p.target=terminal.Id;
        auto other=catalog.boards.begin();
        if(other->first==currentBase)++other;
        auto const& remote=*catalog.first(other->first);
        auto const& remotePort=remote.ports.front();
        unsigned remoteId=CreateID(remotePort.object.c_str());
        runtime.saved.capacity=40;
        assert(routeCanOrder(remoteId));
        assert(runtime.issuingPoint.object==port.object);
        for(auto const& offer:runtime.alternatives.items)assert(offer.base==remote.base);
        for(unsigned slots:{2u,4u,8u,40u}) {
            runtime.alternatives={};runtime.saved.capacity=slots;
            assert(routeCanOrder(terminal.Id));
            auto const& list=runtime.alternatives;
            for(auto const& offer:board.second) {
                auto id=CreateID(offer.route.nickname.c_str());
                assert(list.index.count(id)==(offer.route.capacity<=slots));
            }
        }
        BoardInfo view;
        p.command=Command::Query;p.buffer=reinterpret_cast<char*>(&view);p.bufferSize=sizeof(view);
        p.offer=0;
        do {
            assert(queryTerminal(p) && view.trip.count>=2);
            assert(view.capacity==40 && view.peak>=1 && view.peak<=40);
            if(catalog.index.count(p.offer)) {
                assert(view.cargoType>=239520 && view.cargoType<=239525);
                assert(view.workType>=239526 && view.workType<=239530);
                auto const& row=expected.at(p.offer);
                assert(row.jumps+1==p.routeCount && row.stops==view.trip.count);
                assert(row.peak==view.peak && row.returns==view.returns);
                expected.erase(p.offer);
            } else {
                // This fixture also loads the separate, authored Bremen license.
                assert(p.offer==CreateID("rh_bremen_delivery"));
            }
            p.offer=p.alternative;
            ++offers;
        } while(p.offer);
        auto const& chosen=board.second.back();
        p.command=Command::Accept;p.offer=CreateID(chosen.route.nickname.c_str());
        tradeAttitude=DockHostileAttitude;
        assert(!routeCanOrder(terminal.Id) && requestService(p) && p.result!=Result::Granted);
        tradeAttitude=DockHostileAttitude+.01f;
        p.offer=CreateID(chosen.route.nickname.c_str()); // The previous reply describes the current license.
        assert(requestService(p) && p.result==Result::Granted);
        assert(runtime.saved.route==chosen.route.nickname);
        assert(runtime.saved.shipyard==port.object);
        assert(p.accepted && p.pickup && p.remaining);
        assert(p.objective==CreateID(chosen.port(runtime.saved.current()->terminal)->object.c_str()));
        Config restored;
        assert(readSavedRoute(runtime.saved,restored) && restored.base==chosen.base);
        auto& state=runtime.saved;
        while(state.current() && state.current()->operation==Operation::Pickup)++state.stage;
        assert(state.current());
        auto* receiver=restored.port(state.current()->terminal);
        player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID(receiver->system.c_str());
        p.target=terminal.Id=CreateID(receiver->object.c_str());
        p.command=Command::Deliver;
        assert(requestService(p) && p.result==Result::Granted);
        tradeAttitude=-1;
        routeCheckService(&player);
        assert(!state.deliveryGranted && requestService(p) && p.result!=Result::Granted);
        tradeAttitude=0;
        state.outcome=Outcome::Complete;state.paid=true;
    }
    assert(expected.empty() && runtime.history.trips.size()==catalog.boards.size());
    std::printf("PASS: %zu generated boards, %u previews, selection, capacity, hostility, reissue and restoration.\n",
                catalog.boards.size(),offers);
}
int main(int argc,char** argv) {
    Port port;port.nickname="origin";port.object="terminal";port.system="system";
    runtime.config.ports.push_back(port);
    runtime.issuingPoint=port;
    player.PhysicsSystemId=terminal.PhysicsSystemId=CreateID("system");
    terminal.WorldPosition={1000,2000,3000};
    player.WorldPosition={1800,2000,3000};
    // Preview has no contract owner, train, docking behavior or control interface.
    carrierPresent=false;
    assert(query().result==Result::Ready && !query().canAccept);
    assert(!runtime.saved.instance && !runtime.saved.serviceActive);
    player.WorldPosition.x=1800.01f;
    assert(query().result==Result::OutOfRange);
    player.WorldPosition={1480,2640,3000};
    assert(query().result==Result::Ready); // Exact 800 m in two dimensions.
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
    auto actions=[] {
        TerminalActions result;
        Packet p;p.player=1;p.target=CreateID("terminal");
        p.buffer=reinterpret_cast<char*>(&result);p.bufferSize=sizeof(result);
        assert(queryTerminal(p));
        return result;
    };
    auto choose=[](unsigned id) {
        Packet p;p.player=1;p.target=CreateID("terminal");p.command=Command::SelectShip;p.offer=id;
        assert(shipRequest(p));
        return p.result;
    };
    auto& vehicle=storage.vehicles[0];vehicle={};vehicle.onboard=0;
    assert(actions().ships && !actions().contracts && !actions().pickup && !actions().deliver);
    assert(!query().canAccept && request(Command::Accept)==Result::Invalid);
    // A shipyard can issue a hull without also offering a job board.
    runtime.issuingPoint.object="rh_biz_01_tr_point1";
    assert(!actions().ships && !actions().contracts);
    Packet remote;remote.player=1;remote.target=CreateID("rh_biz_01_tr_point1");
    TerminalActions services;remote.buffer=reinterpret_cast<char*>(&services);remote.bufferSize=sizeof(services);
    assert(queryTerminal(remote) && services.ships && !services.contracts);
    player.WorldPosition.x+=801;
    assert(queryTerminal(remote) && !services.ships);
    player.WorldPosition=terminal.WorldPosition;
    runtime.issuingPoint=port;
    ShipList list;
    Packet ships;ships.player=1;ships.target=CreateID("terminal");ships.command=Command::Ships;
    ships.buffer=reinterpret_cast<char*>(&list);ships.bufferSize=sizeof(list);
    assert(shipRequest(ships) && list.count==12 && list.ships[0].capacity==2 && list.ships[1].capacity==4);
    auto const& camera=list.preview;
    assert(camera.fov==30 && camera.margin==.05f && camera.ypr[0]==114 && camera.ypr[1]==-30);
    assert(list.ships[0].title==CargoRouteIds::Transport && list.ships[1].title==CargoRouteIds::LongTransport);
    assert(list.ships[2].title==CargoRouteIds::Train && list.ships[2].trailerLoadout==CreateID("tc_freight_02"));
    assert(list.ships[11].trailerLoadout==CreateID("tc_freight_20"));
    for(unsigned i=2;i<12;++i) {
        assert(list.ships[i].wagons==2*(i-1) && list.ships[i].capacity==4*(i-1));
        assert(choose(list.ships[i].id())==Result::Granted && runtime.saved.capacity==list.ships[i].capacity);
    }
    assert(choose(42)==Result::Invalid);
    loco.WorldPosition.x+=801;
    assert(!actions().ships && choose(list.ships[0].id())==Result::Invalid);
    loco.WorldPosition=terminal.WorldPosition;wagon.WorldPosition.x+=801;
    assert(!actions().ships && choose(list.ships[0].id())==Result::Invalid);
    wagon.WorldPosition=terminal.WorldPosition;
    cargoPresent=true;assert(!actions().ships);cargoPresent=false;
    assert(choose(list.ships[0].id())==Result::Granted);
    assert(query().canAccept && actions().ships && actions().contracts && !actions().pickup);
    std::string before,after;
    assert(save(runtime.saved,before));query();assert(save(runtime.saved,after));assert(before==after);
    assert(request(Command::Accept)==Result::Granted);
    assert(runtime.saved.accepted && runtime.saved.serviceActive);
    assert(!actions().ships && !actions().contracts && actions().pickup && !actions().deliver);
    assert(choose(list.ships[1].id())==Result::Invalid);
    assert(query().result==Result::Ready && !query().canAccept); // Reopen for inspection.
    assert(request(Command::Accept)==Result::Invalid); // No duplicate acceptance.
    assert(request(Command::Deliver)==Result::Invalid);
    assert(request(Command::Pickup)==Result::Granted && runtime.saved.pickupGranted);
    assert(!actions().pickup);
    runtime.saved.boxes[0].location=Location::Source;
    runtime.saved.boxes[0].system="system";runtime.saved.boxes[0].sourceHardpoint="HpCargo01";
    // Leaving range revokes permission; no new container can be detached.
    player.WorldPosition.x+=801;routeCheckService(&player);
    assert(!runtime.saved.serviceActive && !runtime.saved.pickupGranted);
    assert(!runtime.saved.release(1) && request(Command::Pickup)==Result::OutOfRange);
    assert(runtime.saved.returnRemaining==0); // Still aboard the train.
    player.WorldPosition=terminal.WorldPosition;
    assert(request(Command::Pickup)==Result::Granted && runtime.saved.release(1));
    storage.vehicles[0].onboard=0;
    player.WorldPosition.x+=801;routeCheckService(&player);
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
    runtime.alternatives={};
    supply=runtime.config;
    supply.route.nickname="regional";supply.route.reward=80000;supply.title=238441;
    supply.vehicle="locomotive";supply.trailer="four_sections";
    supply.ports[0].terminalSlots.resize(12);
    Port otherPort=port;otherPort.nickname="destination";otherPort.system="other";otherPort.object="far";otherPort.name=99;
    supply.ports.push_back(otherPort);
    Itinerary trip;
    auto preview=[&](unsigned offer) {
        Packet p;p.player=1;p.target=CreateID("terminal");p.offer=offer;
        p.buffer=reinterpret_cast<char*>(&trip);p.bufferSize=sizeof(trip);
        assert(queryTerminal(p)==1);
        return p;
    };
    assert(!preview(0).alternative); // A removed fixture cannot be offered.
    supply.ports.back().terminalSlots.resize(12);
    runtime.alternatives={};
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
    vehicle.onboard=player.Id;
    assert(accept(id+1)==Result::Invalid);
    unsigned train=list.ships[3].id();
    prepareOk=false;assert(choose(train)==Result::Invalid);
    prepareOk=true;leaveOk=false;assert(choose(train)==Result::Invalid);
    assert(!runtime.pendingChoice.ship && save(runtime.saved,after) && before==after);
    leaveOk=true;assert(choose(train)==Result::Exchanging && vehicle.leaving && actions().exchanging);
    assert(!runtime.saved.accepted && !query().canAccept && accept(id)==Result::Invalid);
    TradeShipyard::cancelExchange();vehicle.leaving=false;
    assert(!runtime.saved.accepted && !runtime.pendingChoice.ship);
    assert(choose(train)==Result::Exchanging);
    vehicle.leaving=false;vehicle.onboard=0;
    assert(TradeShipyard::finishExchange(vehicle) && carrier(vehicle)==&wagon && boarding(vehicle)==&loco);
    assert(runtime.saved.capacity==8 && !runtime.saved.accepted && !actions().exchanging);
    prepareOk=false; // No replacement on contract acceptance.
    assert(accept(id)==Result::Granted && carrier(vehicle)==&wagon && boarding(vehicle)==&loco);
    assert(runtime.saved.route=="regional" && runtime.saved.accepted && runtime.saved.serviceActive);
    assert(!query().canAccept && accept(id)==Result::Invalid);
    assert(request(Command::Pickup)==Result::Granted);
    assert(save(runtime.saved,after));
    CargoRoute::State restored;assert(load(after,restored) && restored.route=="regional" && restored.capacity==8);
    prepareOk=true;
    checkJump(argv[2],argc>8?argv[8]:nullptr);
    checkDispatch();
    freight::checkWaypoint();
    checkMiner(argv[1],argv[2],argv[3]);
    checkGasMiner(argv[1],argv[4]);
    checkFoundry(argv[1],argv[5],false);
    checkFoundry(argv[1],argv[6],true);
    checkSolar(argv[1],argv[7]);
    checkCatalog();
    checkEmptyFleet("rh_biz_01_base","rh_biz_01_tr_point1");
    checkGeneratedBoards();
    std::puts("PASS: preview, offer identity, parked and piloted exchanges, rollback, save, permissions.");
    std::puts("PASS: terminal preview; 800 m boundary; wrong/missing/dead targets; read-only queries; acceptance; permissions; no evacuation timeout.");
}
