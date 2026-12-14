#pragma once
// Server-world boundaries only. The test includes the actual intake implementation.
#include "cargo_loading_math.h"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>
using namespace CargoLoadingMath;
using Vector=V;
using Matrix=M;
struct Transform {Vector Translation;Matrix Rotation;};
inline T frame(Transform const& t){return {t.Rotation,t.Translation};}
inline Transform native(T const& t){return {t.p,t.r};}
inline V v(Vector p){return p;}
inline Vector native(V p){return p;}
inline unsigned CreateID(char const* name) {
    unsigned id=2166136261u;for(;*name;++name)id=(id^unsigned(*name))*16777619u;return id;
}
inline std::map<std::string,std::string> config;
inline void NomadConfigString(char const*,char const* key,char const* fallback,char* out,unsigned size) {
    auto it=config.find(key);strncpy_s(out,size,it==config.end()?fallback:it->second.c_str(),_TRUNCATE);
}
inline int NomadConfigInt(char const*,char const* key,int fallback) {
    auto it=config.find(key);return it==config.end()?fallback:std::stoi(it->second);
}
inline float NomadConfigFloat(char const*,char const* key,float fallback) {
    auto it=config.find(key);return it==config.end()?fallback:std::stof(it->second);
}
#define FDUMP(...) ((void)0)
inline bool routeOwnsYard(){return false;}
struct CEqObj;
namespace CargoLoading {struct Pod;}
inline bool routeCanRelease(CEqObj*,CargoLoading::Pod const&){return false;}
namespace Archetype {
enum {AClassCommodity=1};
struct Equipment {unsigned id=0;virtual ~Equipment()=default;unsigned get_id()const{return id;}virtual int get_class_type()const{return 0;}};
struct CargoPod:Equipment {};
struct Commodity:Equipment {int get_class_type()const override{return AClassCommodity;}};
inline std::map<unsigned,Equipment*> equipment;
inline Equipment* GetEquipment(unsigned id){auto it=equipment.find(id);return it==equipment.end()?nullptr:it->second;}
}
struct CacheString {char const* Value=nullptr;};
inline char const* StringAlloc(char const* text,bool){return text;}
struct EquipDesc {
    unsigned id=0,arch=0,count=0;int equipped=0;float status=0;CacheString hp;
    void set_id(unsigned x){id=x;}void set_arch_id(unsigned x){arch=x;}
    void set_count(unsigned x){count=x;}void set_equipped(int x){equipped=x;}
    void set_status(float x){status=x;}void set_hardpoint(CacheString x){hp=x;}
    CacheString get_hardpoint()const{return hp;}
};
namespace SubObjectID {struct EquipIdMaker {unsigned next=1;unsigned CreateEquipID(){return next++;}};}
struct CObject {enum {ClassSolar=1,ClassLoot=2};unsigned ObjectClass=ClassSolar;};
struct CEqObj:CObject {
    unsigned Id=0,PhysicsSystemId=1;int EngineInstanceId=1;bool BodyPtr=true,collision=true,installing=false;
    float health=100;Transform pose;float get_hit_pts()const{return health;}
};
struct CLoot:CEqObj {Archetype::Equipment* ContentsArch=nullptr;unsigned Units=63;};
struct CShip:CEqObj {
    bool launching=false;bool is_launching()const{return launching;}
    bool is_jumping()const{return false;}bool is_using_tradelane()const{return false;}bool is_cruise_active()const{return false;}
};
struct FSimpleWatcher {CEqObj* object=nullptr;CEqObj* get()const{return object;}void watch(CEqObj* x){object=x;}};
inline CLoot* loot(FSimpleWatcher const& w){return static_cast<CLoot*>(w.get());}
struct HardpointInfo {Vector Position;Matrix Orient;};
inline bool hardpointExists=true;
inline bool FindHardpoint_PS(int,char const* name,long&,HardpointInfo& hp) {
    hp.Position={-18,-20,93};return hardpointExists && std::strcmp(name,"HpDockMountB")==0;
}
namespace CargoLoadingTest {
enum class Command : unsigned {Tick, Query, Leave, ServiceQuery, RequestLoading, RequestUnloading};
enum class ServiceResult : unsigned {None, Ready, OutOfRange, Unavailable, Granted, Complete};
enum class Status {Idle,Carry,Cancelled,Delivering,Delivered,DeliveryRejected};
struct Packet {
    float dt=.1f;bool suspended=false;unsigned player=1,delivery=0,source=0,delivered=0,event=0,cargo=0,zoneCount=0;
    unsigned slots[3]{};Transform entries[3];
    unsigned deliveredCommodity=0,deliveredUnits=0;Vector deliveryPath[4];Status status=Status::Idle;
    Command command=Command::Tick;
    unsigned serviceTarget=0,service=0,loadingGranted=0,unloadingGranted=0,unloadRemaining=0;
    unsigned demandCommodity[2]{},demandRemaining[2]{},demandReserved[2]{};
    ServiceResult serviceResult=ServiceResult::None;
};
}
using CargoLoadingTest::Status;
namespace CargoLoading {
struct Pod {Archetype::CargoPod* shell=nullptr;};
struct MountPoint {std::string hardpoint;};
struct CarrierSettings {std::vector<MountPoint> mounts;};
inline CarrierSettings settings{{{"HpCargo01"},{"HpCargo02"},{"HpCargo03"},{"HpCargo04"}}};
inline CarrierSettings const& Settings(unsigned){return settings;}
struct Slot {Transform entry,seated;Vector halfExtents;};
inline bool Pose(CEqObj* object,Transform& pose){pose=object->pose;return object->BodyPtr;}
inline bool Installing(CLoot* cargo){return cargo->installing;}
inline void SetInstalling(CLoot* cargo,bool value){cargo->installing=value;}
inline bool MoveInstalling(CLoot* cargo,Transform const& pose){cargo->pose=pose;return cargo->installing;}
inline bool mountAvailable=false;inline Transform mountPose;
inline bool GetSlot(CEqObj* object,unsigned index,CLoot*,float,Slot& out) {
    out.entry=mountPose;out.halfExtents={12,8,15};return object && mountAvailable && index==1;
}
inline unsigned forgotten=0;
inline void Forget(unsigned id){forgotten=id;}
}
struct State {
    unsigned vehicleArch=0,event=0,owner=1;FSimpleWatcher carrier;
    struct {float height=3;} rules;
    struct {struct {std::vector<EquipDesc> Items;} Equipment;} vehicle;
};
struct Yard {std::array<State,3> vehicles;};
inline Yard testYard;inline Yard& yard(){return testYard;}
inline CEqObj* carrier(State const& s){return s.carrier.get();}
struct CETractor {};
inline CETractor testTractor;inline CLoot* held=nullptr;
inline CETractor* holding(CShip*,CLoot*& cargo){cargo=held;return cargo?&testTractor:nullptr;}
namespace TractorMagnet {inline void Stop(CETractor&){held=nullptr;}}
namespace PhySys {
inline void BeamR(CEqObj* object,Vector p,Matrix r,bool){object->pose={p,r};}
inline void SetCollisionState(CEqObj* object,bool enabled){object->collision=enabled;}
inline bool GetCollisionState(CEqObj* object){return object->collision;}
}
inline void velocity(CLoot*,Vector){}
inline void describeCargo(CargoLoadingTest::Packet& p,CLoot* cargo,Transform const&){p.cargo=cargo->Id;}
inline void zone(CargoLoadingTest::Packet& p,unsigned index,CargoLoading::Slot const& slot,float,bool){
    p.slots[p.zoneCount]=index;p.entries[p.zoneCount]=slot.entry;++p.zoneCount;
}
struct Wrapper {CEqObj* Object=nullptr;};
inline Wrapper receiverWrapper;
inline Wrapper* Server_LookupLiveObject(unsigned id){return receiverWrapper.Object && receiverWrapper.Object->Id==id?&receiverWrapper:nullptr;}
enum {DESTROY_NORMAL=0};
namespace pub {namespace SpaceObj {
inline bool destroyWorks=true;inline unsigned destroyed=0;
inline int Destroy(unsigned id,int){if(!destroyWorks)return -2;destroyed=id;return 0;}
}}
