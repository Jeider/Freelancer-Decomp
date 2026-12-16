#include "cargo_loading_math.h"
#include <cassert>
#include <string>
#include <vector>
using namespace CargoLoadingMath;
struct Transform {V Translation;M Rotation;};
Transform native(T p) {return {p.p,p.r};}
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
    unsigned get_arch_id() const {return id;}
    unsigned id=0;
    void set_id(unsigned n) {id=n;}
    CacheString get_hardpoint() const {return {"internal"};}
};
struct EquipDescList {std::vector<EquipDesc> Items;};
struct EquipDescVector {
    EquipDesc* Begin=nullptr;EquipDesc* End=nullptr;
    EquipDescVector()=default;
    explicit EquipDescVector(EquipDescList const&) {}
};
struct ShipCacheRecord {
    unsigned ShipArchetype=0;
    float RelativeHealth=1;
    EquipDescList Equipment;
    std::vector<unsigned> Groups;
};
namespace SubObjectID {struct EquipIdMaker {unsigned CreateEquipID() {return 1;}};}
struct CSimple {unsigned Id=0,VibeId=1,PhysicsSystemId=1;};
using CShip=CSimple;
struct Watcher {CSimple* value=nullptr;CSimple* get() const{return value;}void watch(CSimple* p){value=p;}};
struct State {
    unsigned owner=1,vehicleArch=10;
    Watcher boarding,carrier;
    ShipCacheRecord vehicle;
    Transform parkedPose;
    bool parkingPending=true;
};
CSimple* boarding(State const& s) {return s.boarding.get();}
CSimple* carrier(State const& s) {return s.carrier.get();}
namespace CargoLoading {
struct Mount {std::string hardpoint;};
struct CarrierSettings {unsigned boardingSolar=20,boardingShip=10,loadout=30,trailer=40;std::vector<Mount> mounts;};
CarrierSettings settings;
CarrierSettings const& Settings(unsigned) {return settings;}
}
bool solarAvailable=true,baseAvailable=true,worldAvailable=true,loadoutAvailable=true;
bool failSolar=false,failWagon=false;
unsigned solarCreates=0,wagonCreates=0,liveSolars=0,liveWagons=0;
namespace Archetype {
struct Ship {unsigned IdsName=1;float HitPts=100;void get_undamaged_collision_group_list(std::vector<unsigned>&) {}} arch;
using Solar=Ship;
Ship* GetShip(unsigned id) {return id?&arch:nullptr;}
Solar* GetSolar(unsigned id) {return id&&solarAvailable?&arch:nullptr;}
}
struct FmtStr {void begin_mad_lib(unsigned){}void end_mad_lib(){}};
struct CSolarCreateInfo {
    unsigned ObjId=0,Field_0xb4=0,Field_0xbc=0,Field_0xac=0,Field_0xad=0;
    unsigned ArchetypeNickname=0,DockingBaseId=0;
    struct {unsigned Id=0;} Field_0xb8;
    V Position;M Orientation;
    float HitPts=0;int VibeGroupId=-1;
    EquipDescVector Equipment;std::vector<unsigned> CollisionGroups;
};
struct SolarWrapper {CSimple object;CSimple* cobj(){return &object;}} solar;
struct StarSystem {
    SolarWrapper* create_solar(CSolarCreateInfo const&) {
        ++solarCreates;if(failSolar)return nullptr;
        ++liveSolars;return &solar;
    }
} testWorld;
StarSystem* SysDB_LookupSystem(unsigned) {return worldAvailable?&testWorld:nullptr;}
namespace Universe {
struct System {char const* GetNickname() const{return "rh_biz";}} system;
System* get_system(unsigned){return &system;}
void* get_base(unsigned){return baseAvailable?&system:nullptr;}
}
struct CFLIDMaker {
    static CFLIDMaker* GetInstance(){static CFLIDMaker maker;return &maker;}
    unsigned AllocateObjectID(){return 100;}
};
unsigned CreateID(char const*) {return 1;}
void Server_MatrixToQuat(M& out,M const& in) {out=in;}
namespace pub {
int GetLoadout(EquipDescVector&,unsigned) {return loadoutAvailable?0:-1;}
namespace Reputation {
int Alloc(int& id,FmtStr const&,FmtStr const&){id=1;return 0;}
void Free(int){}
void SetAttitude(int,int,float){}
}
}
namespace CargoLoadingIds {constexpr unsigned Wagons=238469;}
bool seedDelivery(State&,SubObjectID::EquipIdMaker&) {return true;}
CSimple wagon;
CShip* spawnShip(StarSystem*,CShip*,unsigned,unsigned,T const&,unsigned,unsigned) {
    ++wagonCreates;if(failWagon)return nullptr;
    ++liveWagons;return &wagon;
}
