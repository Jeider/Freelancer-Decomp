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
    assert(config.route.capacity==8 && config.route.lots.size()==7 && config.ports.size()==5);
    CargoRoute::State original;
    assert(original.begin(config.route,37));
    original.accepted=true;original.flightControls=9;
    assert(original.openService("bismarck","train"));assert(original.grant(CargoRoute::Operation::Pickup));
    auto& box=original.boxes[0];box.location=CargoRoute::Location::Source;
    box.system="rh_biz";box.sourceHardpoint="dispatch_1";
    assert(original.release(box.id));original.magnetEnabled=true;original.heldBox=box.id;
    std::string text;assert(CargoRoute::save(original,text));
    INI_Reader native;
    assert(native.open_memory(text.data(),unsigned(text.size())) && native.find_header("CargoRouteSave"));
    std::string reconstructed="[CargoRouteSave]\n";
    while(native.read_value()) {reconstructed+=native.get_line_ptr();reconstructed+='\n';}
    CargoRoute::State restored;assert(CargoRoute::load(reconstructed,restored));
    std::string after;assert(CargoRoute::save(restored,after));assert(text==after);
    assert(restored.flightControls==9 && restored.serviceActive && restored.pickupGranted && restored.heldBox==1);
    std::cout << "PASS: native INI parser, authored config and exact mission save roundtrip\n";
}
