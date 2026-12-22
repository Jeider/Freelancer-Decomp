// The issuing point offers hulls independently of the contract board.
// Both services currently share terminal A's position and berth.
namespace TradeShipyard {
using CargoRoute::ShipChoice;
using CargoRoute::ShipList;

CargoRoute::Port const* point(unsigned target) {
    auto const& point=routeRuntime().issuingPoint;
    if(point.object.empty() || target!=CreateID(point.object.c_str()))return nullptr;
    return &point;
}

unsigned selectedShip() {
    auto const& s=yard().vehicles[0];
    if(auto* wagon=ship(s.carrier))return wagon->get_archetype()->get_id();
    return s.vehicleArch;
}

ShipList availableShips() {
    auto const& catalog=config().catalog;
    ShipList list;
    list.preview=catalog.preview;
    for(unsigned i=0;i<catalog.count;++i) {
        auto choice=catalog.ships[i];
        auto const& settings=CargoLoading::Settings(choice.ship);
        if(!Archetype::GetShip(choice.ship) || !settings.loadout || !settings.boardingSolar)continue;
        if(choice.trailer) {
            if(!settings.trailer || !Archetype::GetShip(choice.trailer))continue;
        } else {
            if(settings.trailer || settings.mounts.empty())continue;
            choice.capacity=unsigned(settings.mounts.size());
        }
        list.ships[list.count++]=choice;
    }
    list.selected=selectedShip();
    return list;
}

bool canIssue(CargoRoute::Port const& port,CShip* player) {
    auto& r=routeRuntime();
    auto& s=yard().vehicles[0];
    if(!config().catalog.count || !r.owner || !routeInRange(port,player) || r.critical || r.restoring ||
       r.saved.fleet.inTransit || r.pendingChoice.ship || s.active.get() || s.leaving || s.parkingPending)
        return false;
    if(r.saved.accepted && r.saved.licensed())return false;
    if(!r.saved.fleet.deployed)return r.saved.licensed();
    // A new license can request a hull when neither a saved nor a live vehicle remains.
    if(r.saved.fleet.vehicles.empty() && !yard().count)return r.saved.licensed();
    auto* head=s.onboard?player:boarding(s);
    if(!routeInRange(port,head) || !routeInRange(port,carrier(s)))return false;
    if(s.onboard && !canLeaveTransport(s,player))return false;
    // Exchanging a leased vehicle must never discard cargo.
    for(auto const& box:r.saved.boxes)
        if(box.location==CargoRoute::Location::Carrier || box.location==CargoRoute::Location::Mounting)
            return false;
    if(vehicleHasCargo(carrier(s)))return false;
    return head==carrier(s) || !vehicleHasCargo(head);
}

void cancelExchange() {
    auto& r=routeRuntime();
    cleanup(r.pendingVehicle,false);
    r.pendingChoice={};
}

bool finishExchange(State& s) {
    auto& r=routeRuntime();
    auto& next=r.pendingVehicle;
    if(!boarding(next) || !carrier(next) || r.critical || (r.saved.accepted && r.saved.licensed())) {
        cancelExchange();
        return false;
    }
    // Change the watched objects before retiring either part of the old train.
    FSimpleWatcher oldHead(s.boarding);
    FSimpleWatcher oldTrailer;
    oldTrailer.watch(ship(s.carrier));
    s.boarding.watch(next.boarding.get());
    s.carrier.watch(next.carrier.get());
    next.boarding.watch(nullptr);
    next.carrier.watch(nullptr);
    s.owner=next.owner;
    s.system=next.system;
    s.player.watch(playerShip(r.owner));
    s.rules=next.rules;
    s.vehicleArch=next.vehicleArch;
    s.vehicle=next.vehicle;
    s.parkedPose=next.parkedPose;
    s.mounted=0;
    s.total=0;
    s.parkedCoupled=true;
    s.parkingPending=false;
    s.releaseDwell.reset();
    yard().count=1;
    yard().attempted=true;
    yard().boardingTarget=0;
    r.saved.fleet={};
    r.saved.capacity=r.pendingChoice.capacity;
    r.alternatives={};
    r.snapshot.clear();
    cancelExchange();
    vanish(oldTrailer);
    vanish(oldHead);
    routeCapture();
    return true;
}

bool select(CargoRoute::Port const& port,CShip* player,unsigned requested) {
    if(!canIssue(port,player))return false;
    auto list=availableShips();
    auto& r=routeRuntime();
    auto& s=yard().vehicles[0];
    for(unsigned i=0;i<list.count;++i) {
        auto const& choice=list.ships[i];
        if(choice.id()!=requested)continue;
        if(requested==list.selected)return true;
        if(!routePrepareVehicle(r.pendingVehicle,player,port,choice)) {
            cancelExchange();
            return false;
        }
        r.pendingChoice=choice;
        if(!s.onboard)return finishExchange(s);
        if(leaveTransport(s,player))return true;
        cancelExchange();
        return false;
    }
    return false;
}
}
