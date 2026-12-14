#include "common_archetype.h"
#include "cargo_route_state.h"
#include "common_misc.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include "test_pod_visuals.cpp"

struct BeamFixture:Archetype::Munition {static void DisableMesh(){BEAM_ARCH_INDEX=0;}};
static void __cdecl Dump(int,char const*,...) {}

bool routeResolveModels(CargoRoute::State& restored);

int main(int argc,char** argv) {
    _set_error_mode(_OUT_TO_STDERR);_set_abort_behavior(0,_WRITE_ABORT_MSG|_CALL_REPORTFAULT);
    FDUMP=Dump;BeamFixture::DisableMesh();
    PodVisuals::check();
    assert(argc==2 && Archetype::LoadEquipment(argv[1],false,nullptr)==7);
    auto* raw=Archetype::GetEquipment(CreateID("cargopod_rawmats"));
    auto* consumer=Archetype::GetEquipment(CreateID("cargopod_consumer"));
    auto* water=Archetype::GetEquipment(CreateID("comm_basic_water"));
    auto* goods=Archetype::GetEquipment(CreateID("comm_basic_consumer"));
    auto* weapons=Archetype::GetEquipment(CreateID("comm_basic_weapons"));
    assert(water->get_pod_appearance()==raw && goods->get_pod_appearance()==consumer);
    assert(weapons->get_pod_appearance()==Archetype::GetEquipment(CreateID("cargopod_munitions")));

    CargoRoute::State state;
    for(auto location:{CargoRoute::Location::Pending,CargoRoute::Location::Source,
        CargoRoute::Location::Loose,CargoRoute::Location::Mounting,CargoRoute::Location::Carrier,
        CargoRoute::Location::Intake,CargoRoute::Location::Delivered,CargoRoute::Location::Lost}) {
        CargoRoute::Box box;box.id=unsigned(state.boxes.size())+1;
        box.commodity="comm_basic_consumer";box.shell="cargopod_rawmats";
        box.location=location;box.shellHealth=50;box.contentsHealth=73;box.units=1000;
        box.carrier="wagon";box.hardpoint="HpCargo01";
        box.original={true,raw->get_id(),water->get_id(),500,83,27};
        state.boxes.push_back(box);
    }
    CargoRoute::Vehicle wagon;wagon.name="wagon";
    wagon.equipment={{raw->get_id(),"HpCargo01",1,.5f,true},
                     {goods->get_id(),"HpCargo01",1000,.73f,false},
                     {raw->get_id(),"HpService",1,.8f,true}};
    state.fleet.vehicles.push_back(wagon);
    assert(routeResolveModels(state));
    for(auto const& box:state.boxes) {
        assert(box.shell.empty() && box.units==1000 && box.contentsHealth==73);
        assert(box.shellHealth==(box.location==CargoRoute::Location::Pending?50:150));
        assert(box.original.replaced && box.original.shell==raw->get_id() &&
            box.original.commodity==water->get_id() && box.original.units==500 && box.original.shellHealth==83);
    }
    auto const& items=state.fleet.vehicles[0].equipment;
    assert(items[0].archetype==consumer->get_id() && items[0].health==.5f);
    assert(items[1].archetype==goods->get_id() && items[1].count==1000 && items[1].health==.73f);
    assert(items[2].archetype==raw->get_id() && items[2].health==.8f); // Service attachment stays unchanged.
    assert(routeResolveModels(state));
    assert(state.boxes[2].shellHealth==150); // Repeated load must not multiply health again.
    state.boxes[0].commodity="comm_missing_pod";
    assert(!routeResolveModels(state));
    state.boxes[0].commodity="cargopod_rawmats";
    assert(!routeResolveModels(state)); // A service CargoPod is not a commodity.
    state.boxes[0].commodity="comm_basic_water";
    state.fleet.vehicles[0].equipment.erase(state.fleet.vehicles[0].equipment.begin());
    assert(!routeResolveModels(state)); // Do not restore an incomplete mounted snapshot.
    std::puts("PASS: native Commodity pod_appearance; legacy source/loose/mounted saves; health, contents and service attachments preserved.");
}
