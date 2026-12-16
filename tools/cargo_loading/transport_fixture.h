#pragma once
#include <algorithm>
#include <cassert>
#include <cstring>
#include <string>
#include <vector>
#include <array>
#include <map>
#include "../../src/include/train_yard_bridge.h"
struct Vector {float x=0,y=0,z=0;};
struct Matrix {};
struct Transform {Vector Translation;Matrix Rotation;};
struct CacheString {char const* Value=nullptr;};
namespace Archetype {
struct Equipment {virtual ~Equipment() = default;} standard;
struct Light: Equipment {} lamp;
struct Gun: Equipment {} turret;
Equipment* GetEquipment(unsigned id) {
    if(id==90)return &lamp;
    if(id==91)return &turret;
    return &standard;
}
}
struct EquipDesc {
    bool is_equipped() const {return true;}
    unsigned get_arch_id() const {return arch;}
    unsigned short id;unsigned arch;char const* hp;unsigned count;float health;
    unsigned short get_id() const{return id;}
    CacheString get_hardpoint() const{return {hp};}
};
struct EquipDescList {std::vector<EquipDesc> Items;};
struct EquipDescVector {std::vector<EquipDesc> storage;EquipDesc* Begin=nullptr;EquipDesc* End=nullptr;};
struct ShipCacheRecord {
    unsigned ShipArchetype=0;float RelativeHealth=1;
    std::vector<unsigned> Groups;EquipDescList Equipment;
};
struct CEqObj {
    unsigned OwnerPlayer=1;
    struct Archetype {unsigned get_id() const{return 99;}} arch;
    Archetype const* get_archetype() const{return &arch;}
    unsigned Id=0,PhysicsSystemId=1,DockingBaseId=15;float health=75,maximum=100;
    void* BodyPtr=this;std::vector<EquipDesc> equipment;std::vector<unsigned> groups;
    bool launch=false,jump=false,lane=false,cruise=false;
    float get_hit_pts() const{return health;}float get_max_hit_pts() const{return maximum;}
    void get_collision_group_description(std::vector<unsigned>& out){out.insert(out.end(),groups.begin(),groups.end());}
    void get_equip_desc_list(EquipDescVector& out){out.storage=equipment;out.Begin=out.storage.data();out.End=out.Begin+out.storage.size();}
    bool is_launching()const{return launch;}bool is_jumping()const{return jump;}
    bool is_using_tradelane()const{return lane;}bool is_cruise_active()const{return cruise;}
};
using CShip=CEqObj;
struct Watcher {CEqObj* value=nullptr;CEqObj* get() const{return value;}void watch(CEqObj* next){value=next;}};
struct Dwell {void reset(){}};
namespace CargoLoading {
struct MountPoint{std::string hardpoint;};
struct CarrierSettings{std::vector<MountPoint> mounts;unsigned trailer=0,boardingSolar=0;};
inline CarrierSettings settings{{{"HpCargo01"},{"HpCargo02"}}};
inline CarrierSettings const& Settings(unsigned){return settings;}
inline bool Pose(CEqObj* object,Transform& pose){pose.Translation.x=float(object->Id);return object->BodyPtr!=nullptr;}
}
namespace PlayerShipTransfer {
enum class Purpose {Normal,Evacuate,Emergency,Reboard,CargoBoard,CargoLeave};
enum class Operation {QueueReturn};
inline bool CargoTransfer(Purpose p){return p==Purpose::CargoBoard || p==Purpose::CargoLeave;}
struct Packet {unsigned player=1,anchor=0,base=0,source=0;bool returning=false;Purpose purpose=Purpose::Normal;
    Operation operation=Operation::QueueReturn;Vector position;Matrix orientation;ShipCacheRecord ship;int result=0;};
}
inline void FDUMP(int,const char*,unsigned,unsigned) {}
struct State {
    unsigned owner=1,vehicleArch=99,onboard=0;bool leaving=false,parkingPending=false,parkedCoupled=true;
    Watcher carrier,boarding,player,active;Transform parkedPose;ShipCacheRecord vehicle;Dwell dwell,releaseDwell;
};
struct Yard {std::array<State,3> vehicles;unsigned count=1,boardingTarget=0;};
inline Yard testYard;
inline State& stand=testYard.vehicles[0];
inline CShip* current=nullptr;
inline bool enabled=true,parkWorks=true;
inline int destroyed=0,parkedCount=0;
inline Yard& yard(){return testYard;}
inline CShip* ship(Watcher const& watcher){return watcher.get();}
inline CEqObj* boarding(State const& s){return s.boarding.get();}
namespace CmnTrain {
inline CShip* coupled=nullptr;
inline bool IsLocomotive(CShip* object){return object!=nullptr;}
inline CShip* Trailer(CShip*){return coupled;}
inline bool IsCoupling(CShip*){return false;}
inline bool Uncouple(CShip*){coupled=nullptr;return true;}
inline int Couple(CShip*,CShip* trailer){coupled=trailer;return 1;}
inline bool RestoreCoupling(CShip* object,CShip* trailer){return Couple(object,trailer)==1;}
inline int BeginCouple(CShip* object,CShip* trailer){return Couple(object,trailer);}
inline bool CancelCoupling(CShip*){return true;}
inline int CanCouple(CShip*,CShip*,float*){return coupled?-2:1;}
}
inline CEqObj* carrier(State const& s){return s.carrier.get();}
inline CShip* playerShip(unsigned){return current;}
inline bool legacyYardEnabled=false;
inline int NomadConfigInt(char const* section,char const*,int){return std::strcmp(section,"TrainYardTest")==0?legacyYardEnabled:enabled;}
inline void vanish(Watcher& w){if(w.get())++destroyed;w.watch(nullptr);}
inline bool parkTransport(State& s,CShip*){++parkedCount;if(parkWorks)s.parkingPending=false;return parkWorks;}
inline int PlayerShipTransferBridge(PlayerShipTransfer::Packet* p){p->result=1;return 1;}
struct LegacyYard {unsigned revision=0,locomotive=0,trailer=0;bool spawned=false;};
struct Courier {unsigned trailer=0;};
inline std::map<unsigned,LegacyYard> yards;
inline std::map<unsigned,Courier> couriers;
inline unsigned spawnCount=0;
inline CShip legacyTrailer;
inline bool SinglePlayer(){return true;}
namespace pub {namespace Player {inline int GetShip(unsigned,unsigned& id){id=current?current->Id:0;return 0;}}}
inline CShip* ship(unsigned id){
    if(current && current->Id==id)return current;
    for(auto const& s:yard().vehicles)if(s.carrier.get() && s.carrier.get()->Id==id)return s.carrier.get();
    return legacyTrailer.Id==id?&legacyTrailer:nullptr;
}
inline unsigned spawn(CShip*,unsigned){++spawnCount;legacyTrailer.Id=999;return legacyTrailer.Id;}
inline bool routeActive=false;
struct RouteRuntime {
    struct Pending {unsigned ship=0;} pendingChoice;
    unsigned owner=1;
    bool configured=true;
    struct License {bool active=true;bool licensed()const{return active;}} saved;
};
inline RouteRuntime testRoute;
inline RouteRuntime& routeRuntime(){return testRoute;}
inline bool routeOwnsYard(){return routeActive;}
namespace TradeShipyard {inline void cancelExchange(){testRoute.pendingChoice.ship=0;}}
inline void routeTransferred(State&,bool){}
