#pragma once
#include "tractor_magnet.h"
#include "tractor_magnet_math.h"
#include "solar_animation.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <string>
#include <vector>

struct Vector {float x=0,y=0,z=0;};
class Matrix {public:float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};};
class Transform {public:Matrix Rotation;Vector Translation;};
class INI_Reader {
public:
    std::string key;
    std::vector<std::string> values;
    bool is_value(char const* name){return key==name;}
    double get_value_float(unsigned i){return i<values.size()?std::strtod(values[i].c_str(),nullptr):0;}
    char const* get_value_string(unsigned i){return i<values.size()?values[i].c_str():"";}
};
namespace Archetype {
struct Root {virtual ~Root()=default;};
struct Equipment:Root {int get_class_type()const{return 0x16;}};
struct Tractor:Equipment {void* Companion=nullptr;};
}
bool singlePlayer=true;
bool SinglePlayer(){return singlePlayer;}
unsigned CreateID(char const* s){unsigned h=0;while(*s)h=h*33+unsigned(*s++);return h;}
struct IVP_U_Point {double k[3]={};};
struct IVP_U_Matrix {IVP_U_Point rows[3],vv;};
struct IVP_Core {
    int* Environment=nullptr;
    unsigned Flags=0;
    float InvMass=.01f;
    Vector RotInertia{1000,1000,1000},InvRotInertia{.001f,.001f,.001f};
    IVP_U_Matrix MWorldFCore;
    Vector Speed,SpeedChange,RotSpeed,RotSpeedChange;
};
struct IVP_Real_Object {
    IVP_Core* core=nullptr;
    void get_m_world_f_object_AT(IVP_U_Matrix* pose){*pose=core->MWorldFCore;}
};
class IVP_Event_Sim {public:float delta_time=.025f;int* environment=nullptr;};
template<class T> struct IVP_U_Vector {unsigned n_elems=0;T** elems=nullptr;};
enum IVP_CONTROLLER_PRIORITY {IVP_CP_MOTION=1500};
struct IVP_SurfaceManager {
    Vector center;
    float* get_mass_center(float* out){out[0]=center.x;out[1]=center.y;out[2]=center.z;return out;}
};
struct CObject {
    enum {ClassSimple=3,ClassShip=0x503,ClassLoot=0x803};
    unsigned ObjectClass=ClassSimple,PhysicsSystemId=1;
    IVP_Real_Object* BodyPtr=nullptr;
    IVP_SurfaceManager* SurfaceManager=nullptr;
    void* GolemController=nullptr;
};
class FSimpleWatcher;
struct CSimple:CObject {
    void* ObjectDb=this;
    unsigned Id=1;
    Vector WorldPosition;
    Matrix Orientation;
    float hp=100;
    bool hasBounds=false;
    Vector minimum{-10,-10,-10}, maximum{10,10,10};
    std::vector<FSimpleWatcher*> watchers;
    virtual ~CSimple();
    float get_hit_pts()const{return hp;}
    bool get_surface_extents(Vector& lo, Vector& hi) const {
        lo=minimum;hi=maximum;return hasBounds;
    }
};
class FSimpleWatcher {
    CSimple* object=nullptr;
public:
    explicit FSimpleWatcher(CSimple* o=nullptr){watch(o);}
    ~FSimpleWatcher(){watch(nullptr);}
    CSimple* get()const{return object;}
    void watch(CSimple* o){
        if(object){auto& w=object->watchers;w.erase(std::remove(w.begin(),w.end(),this),w.end());}
        object=o;if(o)o->watchers.push_back(this);
    }
};
inline CSimple::~CSimple(){while(!watchers.empty())watchers.back()->watch(nullptr);}
class CETractor;
constexpr unsigned EquipTypeTractor=1;
struct CEquipTraverser {size_t index=0;explicit CEquipTraverser(unsigned){}};
struct CEqObj:CSimple {
    int EngineInstanceId=0;
    struct Manager {
        std::vector<CETractor*> items;
        CETractor* FindByID(unsigned short) {return items.empty() ? nullptr : items.front();}
        CETractor* Traverse(CEquipTraverser& walk) {return walk.index<items.size() ? items[walk.index++] : nullptr;}
    } EquipManager;
    float power=100;float get_power()const{return power;}void set_power(float p){power=p;}
};
struct CShip:CEqObj {
    bool launch=false,lane=false,cruise=false;
    Vector angular;
    CShip(){ObjectClass=ClassShip;}
    bool is_launching()const{return launch;}bool is_using_tradelane()const{return lane;}bool is_cruise_active()const{return cruise;}
};
namespace PhySys {
struct Controller;
inline std::vector<Controller*> controllers;
struct Controller {
    IVP_U_Vector<IVP_Core> Cores;
    IVP_Core* controlled=nullptr;
    virtual ~Controller(){UnRegister(this);}
    static void Register(Controller* c,CObject* o){c->controlled=o->BodyPtr->core;c->Cores={1,&c->controlled};controllers.push_back(c);}
    static void UnRegister(Controller* c){controllers.erase(std::remove(controllers.begin(),controllers.end(),c),controllers.end());c->Cores={};}
    virtual void core_is_going_to_be_deleted_event(IVP_Core*){UnRegister(this);}
    virtual IVP_CONTROLLER_PRIORITY get_controller_priority(){return IVP_CP_MOTION;}
    virtual void do_simulation_controller(IVP_Event_Sim*,IVP_U_Vector<IVP_Core>*)=0;
    void wakeup(){}
};
Vector GetAngularVelocityOS(CShip* s){return s->angular;}
}
class CETractor {
public:
    static CETractor* cast(CETractor* item){return item;}
    unsigned short GetID()const{return 1;}
    CShip* owner=nullptr;
    Archetype::Tractor arch;
    Transform local,world;
    bool destroyed=false,disabled=false;
    float hp=100,range=1500;
    CEqObj* GetOwner()const{return owner;}
    Archetype::Tractor const* TractorArch()const{return &arch;}
    Transform GetSourceTransform(bool w)const{return w?world:local;}
    bool IsDestroyed()const{return destroyed;}bool IsDisabled()const{return disabled;}
    float GetHitPoints()const{return hp;}float GetRange()const{return range;}
};
namespace CargoLoading {
inline CSimple const* installing=nullptr;
inline bool Installing(CSimple const* object) {return object&&object==installing;}
inline Archetype::Root* SourceArchetype(CSimple const*) {return nullptr;}
}
bool SolarAnimation::GetStarterConfig(Archetype::Root const*,StarterConfig&) {return false;}
