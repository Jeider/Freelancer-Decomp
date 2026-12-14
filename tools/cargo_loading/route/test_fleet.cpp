#include "cargo_route_save.h"
#include "cargo_loading_math.h"
#include <cassert>
#include <cstring>
#include <cstdio>
using namespace CargoLoadingMath;
using Vector=V;
using Transform=T;
V v(V a){return a;}
T frame(T const& a){return a;}
V native(V a){return a;}
struct CObject {
    enum {ClassLoot, ClassShip, ClassSolar};
    int ObjectClass=ClassLoot;
    unsigned Id=0;
    bool managed=true;
    Transform transform{};
    bool get_surface_extents(Vector& lo, Vector& hi) {lo={-4,-3,-14};hi={6,7,16};return true;}
    float get_physical_radius_r(Vector& c) {c={-500,0,500};return 20;}
};
using CLoot=CObject;
using CShip=CObject;
using CEqObj=CObject;
namespace CargoLoading {
bool Managed(CLoot* o) {return o->managed;}
bool Pose(CLoot* o,Transform& pose){pose=o->transform;return true;}
struct SettingsData {unsigned trailer=0;} settings;
SettingsData const& Settings(unsigned) {return settings;}
}
struct FClientGameobj {CLoot* Object;float Slot178(Vector&);};
struct Watch {CObject* p=nullptr; CObject* get()const{return p;}};
CShip* ship(Watch const& w){return w.get() && w.get()->ObjectClass==CObject::ClassShip?w.get():nullptr;}
struct State {bool parkedCoupled=true;unsigned onboard=0,vehicleArch=10;Watch player,boarding,carrier;};
struct Yard {State vehicles[1];} storage;
Yard& yard(){return storage;}
struct Runtime {unsigned owner=1; CargoRoute::State saved; std::map<unsigned,Watch> boxes;} runtime;
Runtime& routeRuntime(){return runtime;}
void FDUMP(int,const char*,...) {}

#include "fleet_runtime.inl"

int main(){
    CLoot cargo;
    FClientGameobj view{&cargo};
    for(int frameIndex=0;frameIndex<500;frameIndex++){
        auto& m=cargo.transform;
        double a=frameIndex*.1;
        m.r=rotation({cos(a),0,sin(a),0});
        m.p={40000+a,100-a,42};
        V centre;float radius=view.Slot178(centre);
        assert((centre-m.point({1,2,1})).length()<1e-4);
        for(unsigned k=0;k<8;++k)
            assert((centre-corner(m,{-4,-3,-14},{6,7,16},k)).length()<radius+1e-4);
    }
    cargo.managed=false;
    V old;assert(view.Slot178(old)==20 && old.x==-500);
    CEqObj parked,driven,wagon;
    driven.ObjectClass=wagon.ObjectClass=CObject::ClassShip;
    parked.ObjectClass=CObject::ClassSolar;
    parked.Id=2;driven.Id=3;wagon.Id=4;
    auto& y=yard().vehicles[0];
    y.boarding.p=y.carrier.p=&parked;
    assert(carrier(y)==&parked);
    y.onboard=driven.Id;y.player.p=&driven;y.boarding.p=y.carrier.p=nullptr;
    assert(carrier(y)==&driven);
    CargoLoading::settings.trailer=1;y.carrier.p=&wagon;
    assert(carrier(y)==&wagon);
    y.onboard=0;y.boarding.p=&parked;
    CargoRoute::Route route;route.nickname="test";route.employer="group";route.capacity=2;
    route.stages={{"a",CargoRoute::Operation::Pickup},{"b",CargoRoute::Operation::Deliver}};
    route.lots={{"water","","a","b",2,1000,100}};
    CargoRoute::State base;
    assert(base.begin(route,30));base.accepted=true;
    CargoRoute::Vehicle train,tail;
    train.name="train";tail.name="wagon";tail.coupled=true;
    train.system=tail.system="system";train.archetype=1;tail.archetype=2;
    base.fleet.vehicles={train,tail};base.fleet.deployed=true;
    auto& state=runtime.saved;state=base;
    CargoLoadingDestroyed(123);assert(state.licensed() && state.fleet.vehicles.size()==2);
    CargoLoadingDestroyed(wagon.Id);
    assert(!state.licensed() && !state.locomotiveLost && state.fleet.vehicles.size()==1);
    assert(state.fleet.vehicles.front().name=="train");
    state=base;CargoLoadingDestroyed(parked.Id);
    assert(state.locomotiveLost && state.fleet.vehicles.size()==1 && !state.fleet.vehicles.front().coupled);
    state=base;state.outcome=CargoRoute::Outcome::Cancelled;
    CargoLoadingDestroyed(parked.Id);
    assert(state.outcome==CargoRoute::Outcome::Cancelled && !state.locomotiveLost);
    assert(state.fleet.vehicles.size()==1 && state.fleet.vehicles.front().name=="wagon");
    std::puts("PASS: 500 rotating off-centre shells, all 8 corners inside render bounds; normal loot unchanged; parked/driven transport identity, coupled wagon identity, vehicle loss with/without license.");
}
