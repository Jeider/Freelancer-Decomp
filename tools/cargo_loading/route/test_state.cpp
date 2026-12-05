#include "cargo_route_save.h"
#include <cassert>
#include <iostream>

using namespace CargoRoute;
Route example(unsigned units) {
    Route route;
    route.nickname="supply_ore"; route.employer="trade"; route.reward=80000;
    route.stages={{"origin",Operation::Pickup},{"police",Operation::Deliver},
        {"service",Operation::Deliver},{"miner",Operation::Pickup},{"destination",Operation::Deliver}};
    route.lots={
        {"consumer","pod","origin","police",1,units,100},
        {"water","pod","origin","police",1,units,100},
        {"munitions","pod","origin","police",1,units,100},
        {"consumer","pod","origin","service",3,units,100},
        {"water","pod","origin","service",1,units,100},
        {"weapons","pod","origin","service",1,units,100},
        {"ore","pod","miner","destination",8,units,100}};
    return route;
}
void roundtrip(State& state) {
    std::string first, second;
    assert(save(state,first));
    State restored; assert(load(first,restored));
    assert(save(restored,second)); assert(first==second);
    state=restored;
}
void mount(State& state, unsigned id, unsigned slot) {
    auto* box=state.find(id); assert(box);
    assert(state.release(id));
    roundtrip(state);
    box=state.find(id);
    assert(state.startMount(id,"wagon","HpCargo"+std::to_string(slot)));
    roundtrip(state);
    assert(state.finishMount(id));
}
void pickup(State& state) {
    auto terminal=state.current()->terminal;
    assert(state.openService(terminal,"train"));
    assert(state.grant(Operation::Pickup));
    unsigned slot=0;
    for (auto& box:state.boxes) if (box.source==terminal) {
        box.location=Location::Source; box.system="system";
        box.sourceHardpoint="Source"+std::to_string(++slot);
    }
    std::vector<unsigned> ids;
    for (auto const& box:state.boxes) if (box.source==terminal) ids.push_back(box.id);
    slot=0;
    for (auto id:ids) mount(state,id,++slot);
    assert(state.remaining(Operation::Pickup)==0);
    assert(state.advance()); state.closeService(); roundtrip(state);
}
void deliver(State& state) {
    auto terminal=state.current()->terminal;
    assert(state.openService(terminal,"train")); assert(state.grant(Operation::Deliver));
    std::vector<unsigned> ids;
    for(auto const& box:state.boxes) if(box.destination==terminal) ids.push_back(box.id);
    for(unsigned i=0;i<ids.size();++i) {
        auto id=ids[i]; assert(state.release(id));
        state.magnetEnabled=true; state.heldBox=id;
        assert(state.startIntake(id,i%2)); assert(!state.heldBox);
        roundtrip(state);
        if(i%2==1 || i+1==ids.size()) {
            assert(state.finishIntake(id));
            assert(!state.finishIntake(id));
            if(i%2==1) assert(state.finishIntake(ids[i-1]));
        }
    }
    assert(state.advance()); state.closeService(); roundtrip(state);
}
int main() {
    for(unsigned units:{500u,1000u,5000u}) {
        State state; auto route=example(units);
        assert(state.begin(route,17)); assert(state.boxes.size()==16);
        assert(!state.begin(route,18)); assert(!state.grant(Operation::Pickup));
        state.accepted=true; roundtrip(state); pickup(state); deliver(state); deliver(state);
        pickup(state); deliver(state);
        assert(state.outcome==Outcome::Complete && state.stage==5);
        std::uint64_t total=0;
        for(auto const& box:state.boxes) { assert(box.location==Location::Delivered); total+=box.units; }
        assert(total==16ull*units);
        state.paid=true; roundtrip(state);
        assert(!state.advance() && !state.lose(1));
    }
    State partial; assert(partial.begin(example(1000),1)); partial.accepted=true; pickup(partial);
    assert(partial.openService("police","train")); assert(partial.grant(Operation::Deliver));
    assert(partial.release(1)); assert(partial.startIntake(1,0));
    assert(partial.release(2)); assert(partial.startIntake(2,1));
    assert(partial.release(8)); // Weapons belong to a different recipient.
    assert(!partial.startIntake(8,0));
    assert(!partial.startMount(8,"wagon","HpCargo8")); // Still inside the departure volume.
    partial.find(8)->returnBlocked=false;
    assert(partial.startMount(8,"wagon","HpCargo8")); assert(partial.finishMount(8));
    assert(partial.release(3)); partial.magnetEnabled=true; partial.heldBox=3;
    roundtrip(partial);
    assert(partial.find(1)->location==Location::Intake && partial.find(2)->location==Location::Intake);
    assert(partial.heldBox==3 && partial.remaining(Operation::Deliver)==3);
    Vehicle train;train.name="train";train.archetype=0xa0000001;train.system="system";
    train.driven=true;train.health=.63f;train.pose.velocity={0,0,45};
    train.equipment.push_back({0xa0000002,"HpEngine01",1,.8f,true});
    train.groups.push_back({3,.4f});
    Vehicle wagon;wagon.name="wagon";wagon.archetype=0xa0000003;wagon.system="system";
    wagon.coupled=true;wagon.pose.position={12,40,70};
    wagon.equipment.push_back({0xa0000004,"HpCargo08",1000,.7f,true});
    partial.vehicles={train,wagon};partial.flightControls=9;
    partial.find(9)->sourceHardpoint="HpCargoA01";
    partial.find(9)->original={true,0xa0000005,0xa0000006,63,900,500};
    roundtrip(partial);
    assert(partial.vehicles[1].equipment[0].count==1000 && partial.vehicles[0].pose.velocity[2]==45);
    assert(partial.find(9)->original.units==63 && partial.flightControls==9);
    partial.inTransit=true;partial.arrivalSystem="next_system";roundtrip(partial);
    assert(partial.vehicles[1].coupled && partial.arrivalSystem=="next_system");
    partial.inTransit=false;partial.arrivalSystem.clear();
    partial.closeService(); // Receiver-owned intake completes even after departure.
    assert(partial.finishIntake(1)); assert(partial.finishIntake(2)); roundtrip(partial);
    std::string saved; assert(save(partial,saved));
    State unchanged=partial;
    assert(!load(saved.substr(0,saved.find("end =")),unchanged));
    assert(unchanged.heldBox==3 && unchanged.find(1)->location==Location::Delivered);
    std::string future=saved; future.replace(future.find("version = 1"),11,"version = 9");
    assert(!load(future,unchanged));
    auto corrupt=partial; corrupt.boxes[1].id=corrupt.boxes[0].id; assert(!corrupt.valid());
    corrupt=partial; corrupt.find(3)->pose.rotation[0]=0; assert(!corrupt.valid());
    assert(partial.lose(3)); assert(!partial.lose(3)); roundtrip(partial);
    assert(partial.outcome==Outcome::Failed && !partial.heldBox);
    partial.locomotiveLost=true;partial.penalties=3;roundtrip(partial);
    assert(partial.locomotiveLost && partial.penalties==3);
    State away;assert(away.begin(example(1000),4));away.accepted=true;
    away.returnRemaining=23; // Old save made while its abandonment timer was running.
    std::string legacy;assert(save(away,legacy));State restoredAway;
    assert(load(legacy,restoredAway));
    assert(restoredAway.returnRemaining==0 && !restoredAway.locomotiveLost && restoredAway.outcome==Outcome::Active);
    roundtrip(restoredAway);
    std::cout << "PASS: full 5-stop route at 500/1000/5000 units; independent intake; rejected return; partial/held saves; strict restore; loss\n";
}
