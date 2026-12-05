#include "cargo_route_config.h"
#include "cargo_route_bridge.h"
#include "cargo_route_save.h"
#include "common_id.h"
#include <cassert>
#include <cstdio>
#define FDUMP(...) ((void)0)

struct V {
    double x,y,z;
    V operator-(V b) const {return {x-b.x,y-b.y,z-b.z};}
    double length() const {return std::sqrt(x*x+y*y+z*z);}
};
V v(Vector const& value) {return {value.x,value.y,value.z};}
struct CShip {
    unsigned Id=10,PhysicsSystemId=0;
    Vector WorldPosition{};
    float health=100;
    float get_hit_pts() const {return health;}
};
CShip player,terminal;
bool terminalPresent=true,carrierPresent=true;
struct Runtime {
    CargoRoute::State saved;
    CargoRoute::Config config;
    unsigned owner=0;
} runtime;
Runtime& routeRuntime() {return runtime;}
struct YardState {unsigned onboard=10;};
struct Yard {YardState vehicles[1];} storage;
Yard& yard() {return storage;}
CShip* carrier(YardState const&) {return carrierPresent?&player:nullptr;}
CShip* playerShip(unsigned id) {return id==1?&player:nullptr;}
CShip* routeObject(std::string const& name) {
    return terminalPresent && name=="terminal"?&terminal:nullptr;
}
void routeDescribe(CargoRoute::Packet& p) {
    p.active=runtime.owner==p.player;p.accepted=runtime.saved.accepted;
    p.outcome=unsigned(runtime.saved.outcome);
    auto* step=runtime.saved.current();
    auto* port=step?runtime.config.port(step->terminal):nullptr;
    p.objective=port?CreateID(port->object.c_str()):0;
}
