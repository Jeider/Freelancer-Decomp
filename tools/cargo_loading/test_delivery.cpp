int main() {
    using CargoLoadingTest::Command;
    using CargoLoadingTest::ServiceResult;
    auto const& rules=deliveryRules();assert(rules.enabled && rules.bayCount==2);
    Archetype::CargoPod shell;shell.id=rules.shell;Archetype::equipment[shell.id]=&shell;
    Archetype::Commodity water,consumer,other;
    water.id=rules.commodities[0];consumer.id=rules.commodities[2];other.id=123;
    Archetype::equipment[water.id]=&water;Archetype::equipment[consumer.id]=&consumer;
    State large;large.vehicleArch=rules.carrier;SubObjectID::EquipIdMaker ids;
    assert(seedDelivery(large,ids) && large.vehicle.Equipment.Items.size()==8);
    for(unsigned i=0;i<4;++i) {
        auto const& pod=large.vehicle.Equipment.Items[2*i];auto const& contents=large.vehicle.Equipment.Items[2*i+1];
        assert(pod.arch==shell.id && pod.count==1 && pod.equipped==1);
        assert(contents.arch==rules.commodities[i] && contents.count==rules.units && !contents.equipped);
        assert(pod.id!=contents.id && pod.hp.Value==contents.hp.Value);
    }
    assert(!seedDelivery(large,ids));
    State small;small.vehicleArch=1;assert(seedDelivery(small,ids) && small.vehicle.Equipment.Items.empty());

    CEqObj miner;miner.Id=rules.receiver;receiverWrapper.Object=&miner;
    miner.pose=native(T{rotation({.5,.5,.5,.5}),{-8000,400,-30000}});
    CShip players[3];for(auto& player:players)player.pose=miner.pose;
    CLoot cargo,second,duplicate;
    cargo.Id=15;cargo.ContentsArch=&water;cargo.Units=rules.units;
    second.Id=16;second.ContentsArch=&consumer;second.Units=rules.units;
    duplicate.Id=17;duplicate.ContentsArch=&water;duplicate.Units=rules.units;
    auto request=[&](unsigned owner,Command command,unsigned target=0) {
        CargoLoadingTest::Packet p;p.player=owner;p.command=command;p.serviceTarget=target?target:miner.Id;
        queryCargoService(&players[owner-1],p);return p;
    };
    auto place=[&](CLoot& load,unsigned bay) {
        T inlet;assert(deliveryFrame(&miner,inlet,bay));
        load.pose=native(inlet*T{M{},rules.entry});held=&load;
    };
    auto tick=[&](unsigned owner,bool suspended=false) {
        CargoLoadingTest::Packet p;p.player=owner;p.suspended=suspended;
        advanceDeliveries(&players[owner-1],p);tickDelivery(&players[owner-1],p);return p;
    };
    auto fresh=[&]() {
        resetDelivery();receiverWrapper.Object=&miner;pub::SpaceObj::destroyWorks=true;
        cargo.installing=second.installing=duplicate.installing=false;
        cargo.collision=second.collision=duplicate.collision=true;cargo.Units=rules.units;cargo.ContentsArch=&water;
        for(auto& player:players)player.pose=miner.pose;
        assert(request(1,Command::RequestLoading).loadingGranted);
        assert(request(2,Command::RequestLoading).loadingGranted);
        held=nullptr;
    };

    // Both operations are passive until explicitly requested, independently.
    place(cargo,0);assert(tick(1).zoneCount==0 && !cargo.installing && held==&cargo);
    CargoLoading::Pod pod;pod.shell=&shell;
    assert(!canReleaseCargo(1,&miner,pod));
    auto p=request(1,Command::ServiceQuery);assert(p.service && !p.loadingGranted && !p.unloadingGranted);
    assert(!request(1,Command::RequestLoading,123456).service);
    players[0].pose.Translation.x+=rules.requestRange*2;
    assert(request(1,Command::RequestUnloading).serviceResult==ServiceResult::OutOfRange);
    assert(!canReleaseCargo(1,&miner,pod));players[0].pose=miner.pose;
    assert(request(1,Command::RequestUnloading).unloadRemaining==5);
    assert(!request(1,Command::ServiceQuery).loadingGranted);
    for(unsigned i=0;i<5;++i) {
        assert(canReleaseCargo(1,&miner,pod));releasedCargo(1,&miner);
        assert(request(1,Command::RequestUnloading).unloadRemaining==4-i);
    }
    assert(!canReleaseCargo(1,&miner,pod) && !canReleaseCargo(2,&miner,pod));
    assert(request(1,Command::RequestUnloading).serviceResult==ServiceResult::Complete);
    CEqObj parked;parked.Id=300;yard().vehicles[0].carrier.watch(&parked);
    assert(canReleaseCargo(1,&parked,pod) && !canReleaseCargo(2,&parked,pod));
    yard().vehicles[0].carrier.watch(nullptr);

    // The bay captures a container at any angle and owns its subsequent alignment.
    for (V axis : {V{1,0,0},V{0,1,0},V{0,0,1}})for(double degrees:{46.274,90.,180.}) {
        fresh();place(cargo,0);
        double halfAngle=degrees*std::acos(-1.)/360;
        T pose=frame(cargo.pose);
        pose.r=rotation({std::cos(halfAngle),axis.x*std::sin(halfAngle),axis.y*std::sin(halfAngle),axis.z*std::sin(halfAngle)});
        cargo.pose=native(pose);
        assert(tick(1).status==Status::Delivering && cargo.installing && !held);
    }

    fresh();place(cargo,0);cargo.ContentsArch=&other;
    assert(tick(1).status==Status::DeliveryRejected && !cargo.installing);
    cargo.ContentsArch=&water;cargo.Units=rules.units-1;assert(tick(1).status==Status::DeliveryRejected);
    cargo.Units=rules.units;
    CargoLoading::mountAvailable=true;CargoLoading::mountPose=cargo.pose;
    cargo.pose.Translation.x+=.1;yard().vehicles[0].carrier.watch(&parked);
    CargoLoadingTest::Packet nearby;assert(!tickDelivery(&players[0],nearby));
    CargoLoading::mountAvailable=false;yard().vehicles[0].carrier.watch(nullptr);
    place(cargo,0);p=tick(1);assert(p.status==Status::Delivering && !p.cargo && !cargo.collision);
    assert(!held && cargo.installing);
    CargoLoadingTest::Packet freeMagnet;
    advanceDeliveries(&players[0],freeMagnet);
    assert(!tickDelivery(&players[0],freeMagnet)); // normal source pickup can run immediately
    p=request(1,Command::ServiceQuery);assert(p.demandRemaining[0]==0 && p.demandReserved[0]==1 && p.demandRemaining[1]==1);
    place(duplicate,1);assert(tick(2).status==Status::DeliveryRejected && !duplicate.installing);
    place(second,1);p=tick(2);assert(p.status==Status::Delivering && !held);
    auto& left=delivery().bays[0];auto& right=delivery().bays[1];
    assert(left.active.get()==&cargo && right.active.get()==&second);
    float elapsed=right.elapsed;T secondPose=frame(second.pose);
    tick(1);assert(right.elapsed==elapsed && (frame(second.pose).p-secondPose.p).length()==0);
    assert(request(2,Command::RequestLoading).serviceResult==ServiceResult::Complete);
    tick(2,true);assert(right.units && second.installing && !second.collision);
    cancelDelivery(right);assert(second.collision && !second.installing && left.units && !right.units);
    p=request(2,Command::ServiceQuery);assert(p.demandRemaining[1]==1 && p.demandReserved[1]==0);
    place(second,1);tick(2);
    miner.pose.Translation=miner.pose.Translation+V{40,60,10};miner.pose.Rotation=M{};
    for(unsigned owner=1;owner<=2;++owner) {
        tick(owner);auto& bay=delivery().bays[owner-1];T anchor;assert(deliveryFrame(&miner,anchor,owner-1));
        T expected=anchor*deliveryPose(bay.startRelative,bay.orientation,rules.entry,rules.mouth,rules.finish,
            rules.liftOffset,bay.elapsed,rules.align,rules.travel,rules.lift);
        CLoot& load=owner==1?cargo:second;
        assert((frame(load.pose).p-expected.p).length()<1e-8);
    }
    while(left.elapsed<rules.align+rules.travel+.2f)tick(1);
    assert(!delivery().received && delivery().supplies.empty());
    for(int i=0;i<100;++i) {tick(1);tick(2);}
    assert(delivery().received==2 && delivery().fulfilled[0]==1 && delivery().fulfilled[1]==1);
    assert(delivery().supplies[water.id]==rules.units && delivery().supplies[consumer.id]==rules.units);
    assert(!left.units && !right.units);
    assert(request(1,Command::RequestLoading).serviceResult==ServiceResult::Complete);
    place(duplicate,0);assert(tick(1).status==Status::DeliveryRejected && delivery().received==2);

    fresh();place(cargo,0);tick(1);pub::SpaceObj::destroyWorks=false;
    for(int i=0;i<100 && left.units;++i)p=tick(1);
    assert(p.status==Status::Cancelled && cargo.collision && !delivery().received);
    assert(request(1,Command::ServiceQuery).demandRemaining[0]==1);
    fresh();place(cargo,0);tick(1);place(second,1);tick(2);receiverWrapper.Object=nullptr;
    assert(tick(1).status==Status::Cancelled && tick(2).status==Status::Cancelled);
    assert(cargo.collision && second.collision && !delivery().received);
    fresh();place(cargo,0);tick(1);place(second,1);tick(2);resetDelivery();
    assert(cargo.collision && second.collision && delivery().permissions.empty() && delivery().supplies.empty());
    fresh();place(cargo,0);tick(1);left.active.watch(nullptr);
    assert(tick(1).status==Status::Cancelled && request(1,Command::ServiceQuery).demandRemaining[0]==1);

    // One player can hand off water and consumer goods without waiting for the
    // first animation, then keep handling cargo while both inlets are occupied.
    fresh();place(cargo,0);tick(1);place(second,1);p=tick(1);
    assert(left.active.get()==&cargo && right.active.get()==&second && right.owner==1);
    assert(left.elapsed>0 && right.elapsed==0 && !held);
    place(duplicate,0);CargoLoadingTest::Packet busy;
    advanceDeliveries(&players[0],busy);
    assert(!tickDelivery(&players[0],busy) && held==&duplicate);
    assert(left.elapsed>0 && right.elapsed>0);
    held=nullptr;
    for(int i=0;i<100;++i)tick(1);
    assert(delivery().received==2 && delivery().supplies[consumer.id]==rules.units);

    // Rejected cargo must reach carrier handling, even when the rejected miner
    // is closer than the transport. Acceptance does not depend on commodity.
    fresh();place(cargo,0);tick(1);place(duplicate,1);
    CargoLoading::mountAvailable=true;yard().vehicles[0].carrier.watch(&parked);
    CargoLoading::mountPose=duplicate.pose;CargoLoading::mountPose.Translation.x+=60;
    CargoLoadingTest::Packet rejected;
    assert(!tickDelivery(&players[0],rejected) && held==&duplicate && !duplicate.installing);
    place(second,1);auto savedUnits=second.Units;second.Units=rules.units-1;
    assert(!tickDelivery(&players[0],rejected) && held==&second);
    second.Units=savedUnits;CargoLoading::mountAvailable=false;yard().vehicles[0].carrier.watch(nullptr);
    p=tick(1);assert(p.status==Status::Delivering && right.active.get()==&second);
    resetDelivery();
    config.erase("second_bay_offset");DeliveryRules single;assert(single.enabled && single.bayCount==1);
    config["second_bay_offset"]="0,0,0";DeliveryRules overlapping;assert(!overlapping.enabled);
    config["second_bay_offset"]="36,0,0";config["finish"]="0,0,0";DeliveryRules invalid;assert(!invalid.enabled);
    std::puts("PASS: Hail quotas, one/two operators, autonomous concurrent intake, next pickup, rejected carrier return, water/consumer receipts and reset");
}
