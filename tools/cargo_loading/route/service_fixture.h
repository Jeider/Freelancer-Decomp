#include "cargo_route_config.h"
#include "cargo_route_bridge.h"
#include "cargo_route_save.h"
#include "train_courier_bridge.h"
#include <fstream>
#include <io.h>
#include <cstring>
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
struct EquipDesc {};
struct EquipDescVector {EquipDesc* Begin=nullptr;EquipDesc* End=nullptr;};
struct CECargo {
    unsigned short id=0;
    unsigned count=63;
    bool gasShell=false;
    static CECargo* cast(CECargo* cargo) {return cargo;}
    CECargo* GetContainer() {return this;}
    unsigned short GetID() const {return id;}
    void SetCount(unsigned units) {count=units;}
};
struct CShip {
    struct {
        CECargo cargo[28];
        CECargo* FindByID(unsigned short id) {
            if(id<101 || id>128)return nullptr;
            return &cargo[id-101];
        }
    } EquipManager;
    void get_equip_desc_list(EquipDescVector&) {}
    unsigned Id=10,PhysicsSystemId=0,arch=0;
    CShip* get_archetype(){return this;}
    unsigned get_id(){return arch;}
    Vector WorldPosition{};
    bool jumping=false;
    bool is_jumping() const {return jumping;}
    float health=100;
    float get_hit_pts() const {return health;}
};
CShip player,terminal;
bool terminalPresent=true,carrierPresent=true;
struct FSimpleWatcher {
    CShip* object=nullptr;
    CShip* get() const{return object;}
    void watch(CShip* obj){object=obj;}
};
struct YardState {
    unsigned system=0,onboard=10,vehicleArch=0,vehicle=0,parkedPose=0;
    bool parkedCoupled=false,parkingPending=false,leaving=false;
    unsigned owner=0,rules=0,mounted=0,total=0;
    struct {void reset(){}} releaseDwell;
    FSimpleWatcher active,boarding,carrier,player;
};
using State=YardState;
struct Runtime {
    CargoRoute::State saved;
    CargoRoute::History history;
    CargoRoute::ShipChoice pendingChoice;
    CargoRoute::Config config;
    CargoRoute::Port issuingPoint;
    RouteOffers alternatives;
    YardState pendingVehicle;
    bool critical=false,restoreControl=false,restoring=false,jumpArrived=false;
    bool configured=false;
    std::map<unsigned,FSimpleWatcher> boxes;
    std::map<std::string,FSimpleWatcher> preparedSources;
    unsigned owner=0;
    std::string snapshot;
} runtime;
Runtime& routeRuntime() {return runtime;}
struct Yard {YardState vehicles[1];unsigned count=0,boardingTarget=0;bool attempted=false;} storage;
Yard& yard() {return storage;}
CShip* boarding(YardState const& s) {return s.boarding.get();}
CShip* carrier(YardState const& s) {return s.onboard ? (carrierPresent?&player:nullptr) : s.carrier.get();}
CShip* playerShip(unsigned id) {return id==1?&player:nullptr;}
bool generatedTerminal=false;
CShip* routeObject(std::string const& name) {
    if(generatedTerminal && CreateID(name.c_str())==terminal.Id)return &terminal;
    return terminalPresent && (name=="terminal" || name=="rh_biz_01_tr_point1" || name=="om15_66" ||
        name=="rh_stut_61" || name=="rh_stut_06_tr_point1" ||
        name=="om15_02_tr_point1" || name=="sig13_52" || name=="sig13_05_tr_point1" ||
        name=="rh_biz_51" || name=="rh_biz_52" || name=="rh_biz_02_tr_point1" || name=="rh_biz_04_tr_point1")?&terminal:nullptr;
}
struct T {Vector p;};
bool routeFrame(CargoRoute::Port const&,T&){return false;}
Vector routeVector(std::array<float,3> const& p){return {p[0],p[1],p[2]};}
Vector native(Vector p){return p;}
float tradeAttitude=0;
unsigned currentBase=0;
void clearYard(){storage={};storage.vehicles[0].onboard=0;}
namespace pub {
namespace Player {
int GetRep(unsigned,int& rep){rep=1;return 0;}
void GetBase(unsigned,unsigned& id){id=currentBase;}
}
namespace Reputation {
int GetReputationGroup(unsigned& id,char const* name){id=CreateID(name);return 0;}
int GetReputation(int,unsigned,float& attitude){attitude=tradeAttitude;return 0;}
}}
bool routeValidGoods(CargoRoute::Config const&){return true;}
bool routeResolveModels(CargoRoute::State&){return true;}
namespace CargoLoading {
struct CarrierSettings {
    unsigned loadout=1,boardingSolar=1,trailer=0;
    std::vector<int> mounts;
};
CarrierSettings Settings(unsigned id) {
    CarrierSettings s;
    if(id==CreateID("ge_train_test_player"))s.trailer=1;
    else s.mounts.resize(id==CreateID("ge_transport_player")?2:4);
    return s;
}
}
namespace Archetype {bool GetShip(unsigned id){return id!=0;}}
bool cargoPresent=false;
bool vehicleHasCargo(CShip*) {return cargoPresent;}
bool canLeaveTransport(YardState const&,CShip*) {return true;}
void cleanup(YardState& s,bool){s=YardState{};s.onboard=0;}
void vanish(FSimpleWatcher& w){w.watch(nullptr);}
void routeCapture(){runtime.saved.fleet.deployed=true;}
CargoRoute::Config supply,minerRoute,gasRoute,foundryRoute,marpingenRoute,solarRoute;
std::string directory=".\\";
std::string routeDirectory() {return directory;}
char const* NomadExeDirectory() {return ".\\";}
bool readRoute(CargoRoute::Config& config,char const* file) {
    if(directory=="catalog\\" || directory=="generated\\") {
        INI_Reader reader;
        return reader.open((directory+file).c_str(),false) && config.read(reader);
    }
    if(std::string(file)=="matilda.ini")config=minerRoute;
    else if(std::string(file)=="eberbach.ini")config=gasRoute;
    else if(std::string(file)=="wadern.ini")config=foundryRoute;
    else if(std::string(file)=="marpingen.ini")config=marpingenRoute;
    else if(std::string(file)=="tuebingen.ini")config=solarRoute;
    else config=supply;
    return !config.ports.empty();
}
#include "miner_fixture.h"
bool prepareOk=true,leaveOk=true;
CShip loco,wagon;
bool routePrepareVehicle(YardState& s,CShip*,CargoRoute::Port const&,CargoRoute::ShipChoice const& choice) {
    loco=terminal;wagon=terminal;wagon.arch=choice.trailer;loco.arch=choice.ship;
    s.onboard=0;s.vehicleArch=choice.ship;s.boarding.watch(&loco);s.carrier.watch(choice.trailer?&wagon:&loco);
    return prepareOk;
}
bool leaveTransport(YardState& s,CShip*) {s.leaving=leaveOk;return leaveOk;}

struct CLoot { unsigned box=0; } held;
bool holding(CShip*,CLoot*& cargo) {cargo=&held;return held.box!=0;}
CargoRoute::Box* routeBox(CLoot* cargo) {return runtime.saved.find(cargo->box);}

unsigned routePlayer=1, attempts=0, restores=0, suspends=0, jumpTarget=0;
bool attached=true;
CShip* ship(FSimpleWatcher const& watcher) {return watcher.get();}
namespace CmnTrain { CShip* Trailer(CShip*) {return attached?&wagon:nullptr;} }
namespace Universe {
struct System { char const* GetNickname() const {return "om15";} } destination;
System* get_system(unsigned id) {return id==CreateID("om15")?&destination:nullptr;}
}
namespace pub {
namespace Player {void GetShip(unsigned,unsigned& id) {id=player.Id;}}
namespace SpaceObj {int GetJumpTarget(unsigned,unsigned& id,unsigned&) {id=jumpTarget;return 0;}}
}
int TrainCourierBridge(TrainCourier::Packet* p) {
    using Op=TrainCourier::Operation;
    assert(p->player==routePlayer);
    p->result=1;
    if(p->operation==Op::Register)return 1;
    if(p->operation==Op::SuspendCargo) {
        assert(attached && p->system==jumpTarget);
        ++suspends;attached=false;
        return 1;
    }
    assert(p->operation==Op::ResumeCargo);
    ++attempts;
    p->result=attempts!=1;
    p->coupled=attempts>=3;
    p->trailer=attempts==3?77:wagon.Id;
    attached=attempts>=4;
    return 1;
}
bool routeRestoreVehicles(CShip*) {
    assert(runtime.restoring && runtime.saved.fleet.inTransit);
    assert(!storage.vehicles[0].carrier.get());
    storage.vehicles[0].carrier.watch(&wagon);
    runtime.restoring=false;
    ++restores;
    return true;
}
