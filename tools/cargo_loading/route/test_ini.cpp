#include "cargo_route_config.h"
#include "cargo_route_save.h"
#include <cassert>
#include <iostream>

int main(int argc,char** argv) {
    assert(argc==2);
    INI_Reader definition;
    assert(definition.open(argv[1],false));
    CargoRoute::Config config;
    assert(config.read(definition));
    assert(config.route.capacity==8 && config.route.lots.size()==8 && config.ports.size()==5);
    auto const& stages=config.route.stages;
    assert(stages.size()==6);
    assert(stages[3].terminal=="matilda" && stages[3].operation==CargoRoute::Operation::Deliver);
    assert(stages[4].terminal=="matilda" && stages[4].operation==CargoRoute::Operation::Pickup);
    auto const* miner=config.port("matilda");
    assert(miner && miner->hardpoint=="HpDockMountB");
    assert(miner->terminalSlots.empty() && miner->sourceHardpoints.size()==8);
    assert(config.ports.front().voiceName=="gcs_refer_base_rh_biz_01_base-");
    assert(config.ports.front().intakeHint==239450);
    CargoRoute::State original;
    assert(original.begin(config.route,37));
    original.accepted=true;original.flightControls=9;
    assert(original.openService("bismarck","train"));assert(original.grant(CargoRoute::Operation::Pickup));
    auto& box=original.boxes[0];box.location=CargoRoute::Location::Source;
    box.system="rh_biz";box.sourceHardpoint="dispatch_1";
    assert(original.release(box.id));original.magnetEnabled=true;original.heldBox=box.id;
    CargoRoute::Vehicle train;
    train.name="train";train.archetype=0xa0000001;train.system="rh_biz";train.driven=true;
    CargoRoute::Vehicle wagon;
    wagon.name="wagon";wagon.archetype=0xa0000002;wagon.system="rh_biz";wagon.coupled=true;
    wagon.equipment={{0xa0000003,"HpCargo02",1,1,true},{0xa0000004,"HpCargo02",1000,.92f,false}};
    original.fleet.vehicles={train,wagon};
    std::string text;assert(CargoRoute::save(original,text));
    INI_Reader native;
    assert(native.open_memory(text.data(),unsigned(text.size())) && native.find_header("CargoRouteSave"));
    std::string reconstructed="[CargoRouteSave]\n";
    while(native.read_value()) {reconstructed+=native.get_line_ptr();reconstructed+='\n';}
    assert(native.find_header("CargoFleet"));
    reconstructed+="[CargoFleet]\n";
    while(native.read_value()) {reconstructed+=native.get_line_ptr();reconstructed+='\n';}
    CargoRoute::State restored;assert(CargoRoute::load(reconstructed,restored));
    assert(restored.fleet.vehicles.size()==2 && restored.fleet.vehicles[1].coupled);
    assert(restored.fleet.vehicles[1].equipment[1].count==1000);
    std::string after;assert(CargoRoute::save(restored,after));assert(text==after);
    assert(restored.flightControls==9 && restored.serviceActive && restored.pickupGranted && restored.heldBox==1);
    std::cout << "PASS: native INI parser, authored config and exact mission save roundtrip\n";
}
