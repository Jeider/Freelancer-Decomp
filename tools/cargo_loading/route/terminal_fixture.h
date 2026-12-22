#include "cargo_route_config.h"
#include "cargo_route_save.h"
#include "cargo_route_history.h"
#include "cargo_loading_math.h"
#include <cassert>
#include <cstdio>
#include <map>

using namespace CargoLoadingMath;
void FDUMP(int,const char*,...) {}
struct Transform { Vector Translation{}; M Rotation; };
V v(Vector a) {return {a.x,a.y,a.z};}
Vector native(V a) {return {float(a.x),float(a.y),float(a.z)};}
T frame(Transform a) {return {a.Rotation,v(a.Translation)};}
Transform native(T a) {return {native(a.p),a.r};}
struct HardpointInfo { Vector Position{}; M Orient; };
std::map<std::string,HardpointInfo> hardpoints;
bool FindHardpoint_PS(int,char const* name,long&,HardpointInfo& hp) {
    auto it=hardpoints.find(name);
    if(it==hardpoints.end()) return false;
    hp=it->second;return true;
}
struct Object {
    unsigned Id=1,PhysicsSystemId=1;
    int EngineInstanceId=1;
    Transform pose;
    float get_hit_pts() const {return 100;}
};
struct CLoot:Object {
    Vector low{-4,-2,-9},high{6,8,11}; // Deliberately off-centre origin.
    bool installing=true,collision=false;
    bool get_surface_extents(Vector& a,Vector& b) {a=low;b=high;return true;}
};
struct CETractor {
    static CETractor* cast(CETractor* p) {return p;}
    int* TractorArch() {static int value=0;return &value;}
} tractor;
struct CShip:Object {
    bool launching=false,jumping=false;
    void* BodyPtr=this;
    bool is_launching() const {return launching;}
    bool is_jumping() const {return jumping;}
    struct Equipment {CETractor* FindByID(unsigned) {return &tractor;}} EquipManager;
};
Object terminal;
bool terminalPresent=true;
Object* routeObject(std::string const&) {return terminalPresent?&terminal:nullptr;}
unsigned CreateID(char const*) {return 1;}
namespace CargoLoading {
bool Pose(Object const* o,Transform& pose) {pose=o->pose;return true;}
bool MoveInstalling(CLoot* o,Transform const& pose) {
    assert(o->installing);o->pose=pose;return true;
}
void SetInstalling(CLoot* o,bool value) {o->installing=value;}
}
namespace PhySys {void SetCollisionState(CLoot* o,bool value) {o->collision=value;}}
namespace TractorMagnet {
enum class Result {Ready,Busy};
struct Settings {double captureRadius=5;} settings;
CLoot* held=nullptr;
Transform point;
bool deny=false;
Result CanUse(CETractor&) {return Result::Ready;}
unsigned GetTarget(CETractor&) {return held?held->Id:0;}
Transform GetPoint(CETractor&,bool) {return point;}
Settings const& GetSettings(int) {return settings;}
Result Start(CETractor&,CLoot* cargo) {
    assert(!cargo->installing && cargo->collision);
    if(deny) return Result::Busy;
    held=cargo;return Result::Ready;
}
void Stop(CETractor&) {held=nullptr;}
}
struct Watcher {
    CLoot* object=nullptr;
    CLoot* get() const {return object;}
    void watch(CLoot* cargo) {object=cargo;}
};
CLoot* loot(Watcher w) {return w.get();}
struct Runtime {
    unsigned owner=1;
    bool critical=false;
    CargoRoute::Config config;
    CargoRoute::State saved;
    CargoRoute::History history;
    std::map<unsigned,Watcher> boxes;
} runtime;
Runtime& routeRuntime() {return runtime;}
CargoRoute::Catalog const& routeCatalog(){static CargoRoute::Catalog catalog;return catalog;}
bool allowDelivery=true;
bool routeFriendly(unsigned,CargoRoute::Port const&){return allowDelivery;}
struct State {
    unsigned owner=0,system=0,vehicleArch=0;
    struct {void watch(CShip*) {}} player;
    struct {void read() {}} rules;
    T pose;
};
bool prepareTransport(State& vehicle,CShip*,T const& pose,unsigned,bool,unsigned) {
    vehicle.pose=pose;
    return true;
}
struct Yard {unsigned count=1;struct Vehicle {Dwell releaseDwell;} vehicles[1];} storage;
Yard& yard() {return storage;}
CShip* activePlayer=nullptr;
CShip* playerShip(unsigned) {return activePlayer;}
enum class Status {Releasing,Released,Delivering};
namespace CargoLoadingTest {
struct Packet {
    unsigned magnet=1,cargo=0,zoneCount=0;
    float dt=.1f;
    Status status{};
};
}
V routeVector(std::array<float,3> const& a) {return {a[0],a[1],a[2]};}
T routePose(CargoRoute::Pose const& saved) {
    T t;
    t.p=routeVector(saved.position);
    for(unsigned i=0;i<3;++i)
        t.r.axes[i]={saved.rotation[i],saved.rotation[i+3],saved.rotation[i+6]};
    return t;
}
void routePose(CargoRoute::Pose& saved,T const& value) {
    saved.position={float(value.p.x),float(value.p.y),float(value.p.z)};
    for(unsigned i=0;i<3;++i) {
        saved.rotation[i]=float(value.r.axes[i].x);
        saved.rotation[i+3]=float(value.r.axes[i].y);
        saved.rotation[i+6]=float(value.r.axes[i].z);
    }
}
Object* carrier(Yard::Vehicle&) {return nullptr;}
CETractor* holding(CShip*,CLoot*& cargo) {
    cargo=TractorMagnet::held;
    return cargo ? &tractor : nullptr;
}
namespace CargoLoading {
struct Slot {Transform entry,seated;Vector halfExtents;};
bool GetSlot(Object*,unsigned,CLoot*,float,Slot&) {return false;}
void Forget(unsigned) {}
}
void zone(CargoLoadingTest::Packet& p,unsigned,CargoLoading::Slot const&,float,bool) {++p.zoneCount;}
constexpr unsigned DESTROY_NORMAL=0;
unsigned removed=0;
namespace pub::SpaceObj {
void Destroy(unsigned,unsigned kind) {assert(kind==DESTROY_NORMAL);++removed;}
}
void describeCargo(CargoLoadingTest::Packet&,CLoot*,Transform const&) {}
