int main() {
    using namespace PlayerShipTransfer;
    CEqObj personal,parked,driven,restored;
    personal.Id=1;parked.Id=2;driven.Id=3;restored.Id=4;
    current=&personal;stand.carrier.watch(&parked);stand.boarding.watch(&parked);
    stand.vehicle.ShipArchetype=99;
    stand.vehicle.Equipment.Items={{1,10,"internal",1,1},{2,90,"HpRunningLight01",1,1},{3,91,"HpTurret01",1,1}};
    parked.equipment={{2,90,"HpRunningLight01",1,1},{3,91,"HpTurret01",1,.44f}};
    ShipCacheRecord inventory;
    boardingTransport(stand,&parked,inventory);
    assert(inventory.Equipment.Items.size()==3 && inventory.Equipment.Items[2].health==.44f);
    parked.equipment.pop_back();
    boardingTransport(stand,&parked,inventory);
    assert(inventory.Equipment.Items.size()==2 && inventory.Equipment.Items[1].arch==90);
    stand.vehicle.Equipment.Items={{1,10,"internal",1,1},{2,11,"ServicePod",1,.5f},
                                  {3,12,"HpCargo01",1,.9f},{4,13,"HpCargo01",63,.72f}};
    // Old cargo was removed from the parked hull; a different loaded pod replaced it.
    parked.equipment={{7,20,"HpCargo02",1,.6f},{8,21,"HpCargo02",42,.8f}};
    parked.groups={10,20};
    Packet p;p.anchor=50;
    assert(CargoLoadingShipTransfer(&p,0)==-1); // ordinary docking stays outside the stand
    p.anchor=2;enabled=false;assert(CargoLoadingShipTransfer(&p,0)==0);enabled=true;
    routeActive=true;testRoute.saved.active=false;
    assert(CargoLoadingShipTransfer(&p,0)==0 && stand.boarding.get()==&parked);
    testRoute.saved.active=true;routeActive=false;
    p.player=2;assert(CargoLoadingShipTransfer(&p,0)==0);p.player=1;
    stand.active.watch(&parked);assert(CargoLoadingShipTransfer(&p,0)==0);stand.active.watch(nullptr);
    assert(CargoLoadingShipTransfer(&p,0)==1 && p.purpose==Purpose::CargoBoard);
    assert(p.ship.Equipment.Items.size()==4 && p.ship.Equipment.Items[0].id==1 && p.ship.Equipment.Items[1].id==2);
    assert(p.ship.Equipment.Items[2].id==7 && p.ship.Equipment.Items[3].count==42);
    assert(p.ship.RelativeHealth==.75f && p.ship.Groups==parked.groups);
    assert(CargoLoadingShipTransfer(&p,0)==1 && p.ship.Groups.size()==2); // repeated authorization cannot append groups
    assert(vehicleEquipmentId(stand,1) && !vehicleEquipmentId(stand,7));
    driven.equipment=p.ship.Equipment.Items;driven.groups=p.ship.Groups;current=&driven;
    assert(CargoLoadingShipTransfer(&p,1)==1 && stand.onboard==3 && !stand.boarding.get() && destroyed==1);
    assert(stand.player.get()==&driven && canLeaveTransport(stand,&driven));
    driven.cruise=true;assert(!canLeaveTransport(stand,&driven));driven.cruise=false;
    driven.launch=true;assert(!canLeaveTransport(stand,&driven));driven.launch=false;
    assert(leaveTransport(stand,&driven) && stand.leaving && !leaveTransport(stand,&driven));
    Packet out;out.returning=true;out.purpose=Purpose::CargoLeave;out.source=3;
    driven.health=48;driven.equipment[3].count=37;
    assert(CargoLoadingShipTransfer(&out,0)==1 && stand.vehicle.RelativeHealth==.48f);
    assert(stand.vehicle.Equipment.Items[3].count==37 && stand.vehicle.Equipment.Items[0].id==1);
    assert(CargoLoadingShipTransfer(&out,2)==1 && !stand.leaving && stand.onboard==3); // failed transfer preserves ship
    current=&restored;parkWorks=false;
    assert(CargoLoadingShipTransfer(&out,1)==1 && !stand.onboard && stand.parkingPending);
    assert(stand.vehicle.Equipment.Items[3].count==37 && parkedCount==1); // failed solar spawn retains cargo for retry
    assert(!canLeaveTransport(stand,&restored));
    // Three simultaneous vehicles must retain independent inventories and exact
    // boarding identities, including native docking's base-only callback.
    testYard=Yard();testYard.count=3;parkWorks=true;
    CEqObj hulls[3];
    for(unsigned i=0;i<3;++i) {
        hulls[i].Id=100+i;hulls[i].equipment={{20,30,"HpCargo01",1,1},{21,31,"HpCargo01",40+i,1}};
        auto& vehicle=testYard.vehicles[i];vehicle.vehicleArch=200+i;
        vehicle.boarding.watch(&hulls[i]);vehicle.carrier.watch(&hulls[i]);
        vehicle.vehicle.ShipArchetype=200+i;
        vehicle.vehicle.Equipment.Items={{1,10,"internal",1,1}};
    }
    current=&personal;
    testYard.boardingTarget=101;
    Packet empty;assert(CargoLoadingShipTransfer(&empty,0)==-1);
    Packet baseOnly;baseOnly.base=15;
    assert(CargoLoadingShipTransfer(&baseOnly,0)==1 && baseOnly.anchor==101 && baseOnly.ship.ShipArchetype==201);
    for(unsigned i=0;i<3;++i) {
        Packet enter;enter.anchor=100+i;enter.source=personal.Id;
        assert(CargoLoadingShipTransfer(&enter,0)==1 && enter.ship.ShipArchetype==200+i);
        assert(enter.ship.Equipment.Items.back().count==40+i);
        driven.Id=300+i;driven.equipment=enter.ship.Equipment.Items;current=&driven;
        assert(CargoLoadingShipTransfer(&enter,1)==1);
        Packet nested;nested.anchor=100+(i+1)%3;
        assert(CargoLoadingShipTransfer(&nested,0)!=1);
        Packet leave;leave.returning=true;leave.source=driven.Id;leave.purpose=Purpose::CargoLeave;
        assert(CargoLoadingShipTransfer(&leave,0)==1);
        current=&personal;
        assert(CargoLoadingShipTransfer(&leave,3)==1 && CargoLoadingShipTransfer(&leave,1)==1);
        assert(testYard.vehicles[i].vehicle.Equipment.Items.back().count==40+i);
        for(unsigned j=i+1;j<3;++j)assert(testYard.vehicles[j].boarding.get()==&hulls[j]);
    }
    // The old coupling HUD must reuse the stand's empty train, even after
    // uncoupling and reboarding. Its initial-spawn operation must never add cargo.
    testYard=Yard();CargoLoading::settings.trailer=55;
    CEqObj wagons;wagons.Id=700;driven.Id=701;current=&driven;
    stand.onboard=driven.Id;stand.carrier.watch(&wagons);
    stand.player.watch(&driven);
    Packet leave;leave.returning=true;leave.source=driven.Id;
    assert(CargoLoadingShipTransfer(&leave,3)==1 && !stand.parkedCoupled);
    CmnTrain::Couple(&driven,&wagons);
    assert(CargoLoadingShipTransfer(&leave,3)==1 && stand.parkedCoupled && !CmnTrain::coupled);
    CmnTrain::Couple(&driven,&wagons);
    TrainYard::Packet query;query.player=1;query.operation=1;
    assert(TrainYardBridge(&query)==1 && query.trailer==700 && query.coupled && spawnCount==0);
    query.operation=3;assert(TrainYardBridge(&query)==1 && !query.coupled);
    query.operation=1;assert(TrainYardBridge(&query)==1 && query.trailer==700 && spawnCount==0);
    query.operation=2;assert(TrainYardBridge(&query)==1 && query.coupled);
    driven.Id=702;stand.onboard=702;query.operation=1;
    assert(TrainYardBridge(&query)==1 && query.trailer==700 && spawnCount==0);
    // A lost stand trailer does not authorize spawning a replacement full train.
    stand.carrier.watch(nullptr);
    assert(TrainYardBridge(&query)==1 && query.trailer==0 && spawnCount==0);
    // Loading an autosave reserves the route before its first restore tick.
    stand.onboard=0;driven.Id=703;
    routeActive=true;legacyYardEnabled=true;
    assert(TrainYardBridge(&query)==1 && query.trailer==0 && spawnCount==0);
    stand.onboard=driven.Id;stand.carrier.watch(&wagons);
    assert(TrainYardBridge(&query)==1 && query.trailer==700 && spawnCount==0);
    stand.onboard=0;stand.carrier.watch(nullptr);driven.Id=704;routeActive=false;
    // Ordinary gameplay never spawns the old test wagon. Its source is retained
    // behind an explicit opt-in, which still cannot override a managed transport.
    legacyYardEnabled=false;
    assert(TrainYardBridge(&query)==1 && !query.trailer && spawnCount==0);
    legacyYardEnabled=true;CargoLoading::settings.boardingSolar=88;driven.Id=705;
    assert(TrainYardBridge(&query)==1 && !query.trailer && spawnCount==0);
    CargoLoading::settings.boardingSolar=0;driven.Id=706;
    assert(TrainYardBridge(&query)==1 && query.trailer==999 && spawnCount==1);
    // The disabled test must not hide a registered wagon from old courier jobs.
    legacyYardEnabled=false;CargoLoading::settings.boardingSolar=88;driven.Id=707;
    couriers[1].trailer=999;
    assert(TrainYardBridge(&query)==1 && query.trailer==999 && spawnCount==1);
    return 0;
}
