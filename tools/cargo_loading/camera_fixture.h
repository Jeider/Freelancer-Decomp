#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>
struct Vector {float x=0,y=0,z=0;};
struct Matrix {};
struct Transform {Matrix Rotation;Vector Translation;};
namespace Archetype {
struct Root {unsigned id=1;virtual ~Root()=default;unsigned get_id()const{return id;}};
struct EqObj:Root {struct Sphere {std::string HardpointName;};std::vector<Sphere> DockingSpheres;};
}
struct CObject {Archetype::Root* arch=nullptr;bool locomotive=false;Archetype::Root* get_archetype(){return arch;}};
struct IObjRW {
    unsigned id=1;
    std::map<std::string,float> hardpoints;
    unsigned get_id()const{return id;}
    int get_hardpoint(char const* name,Vector* position,Matrix*)const{
        for(auto const& entry:hardpoints)if(_stricmp(entry.first.c_str(),name)==0){position->x=entry.second;return 0;}
        return -1;
    }
};
struct FClientGameobj {CObject* Object=nullptr;};
inline IObjRW* watchedPlayer=nullptr;
inline std::map<unsigned,FClientGameobj> objects;
inline IObjRW* GetPlayerObjRW(){return watchedPlayer;}
inline FClientGameobj* ClientObjDb_FindObject(unsigned id,int){auto p=objects.find(id);return p==objects.end()?nullptr:&p->second;}
namespace CmnTrain {inline bool IsLocomotive(CObject* object){return object->locomotive;}}
namespace CargoLoading {
struct CarrierSettings {unsigned boardingSolar=0,boardingShip=0;};
inline std::map<unsigned,CarrierSettings> settings;
inline CarrierSettings const& Settings(unsigned id){return settings[id];}
}
