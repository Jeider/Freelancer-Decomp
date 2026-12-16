#pragma once
#define FDUMP(...) ((void)0)
#include <cassert>
#include <cmath>
#include <cstring>
#include <limits>
#include <initializer_list>
#include "../../src/Common/train_joint_math.h"
#include "../../src/IVP/ivp_collision/ivp_compact_surface.h"
using TrainJoint::V;
struct Vector {float x=0,y=0,z=0;};
struct Matrix {float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};};
struct CObject {
    enum {ClassShip=1,ClassSolar=2};
    unsigned ObjectClass=ClassShip,PhysicsSystemId=1;
    Vector WorldPosition;float radius=80;
    Matrix Orientation;
    unsigned moves=0;
    bool get_surface_extents(Vector& low,Vector& high) const {
        low={-25,-12,-50};high={25,16,50};return true;
    }
    void beam_object(Vector const& position,Matrix const& rotation,bool) {
        ++moves;WorldPosition=position;Orientation=rotation;
    }
    bool locomotive=false;
    struct Archetype {unsigned get_id()const{return 99;}} arch;
    Archetype const* get_archetype()const{return &arch;}
    float get_radius()const{return radius;}
};
using CShip=CObject;
CObject* GetRoot(CObject* hit){return hit;}
namespace PhySys {
    CObject station;
    bool blocked=false;
    float ceiling=1000;
    int FindSphereCollisions(unsigned,Vector const& pos,float radius,CObject** hits,int) {
        if(!blocked && pos.y+radius<ceiling)return 0;
        hits[0]=&station;return 1;
    }
}
struct GameObject {CObject* Object=nullptr;} boardingObject;
GameObject* Server_LookupLiveObject(unsigned id){return id==3?&boardingObject:nullptr;}
namespace CmnTrain {bool IsLocomotive(CObject const* o){return o->locomotive;}}
namespace CargoLoading {
IVP_Compact_Ledgetree_Node* stationHull=nullptr;
bool BlocksExit(CObject const*,Vector const&,float);
struct SettingsData {unsigned boardingSolar=0;} settings;
SettingsData const& Settings(unsigned){return settings;}
bool IsTransport(CObject const*);
}
struct IObjRW {
    bool player=true;CObject hull;
    IObjRW* target=nullptr;
    unsigned type=0;
    int get_target(IObjRW*& out)const{out=target;return 0;}
    int get_type(unsigned& out)const{out=type;return 0;}
    bool is_player()const{return player;}
    CObject* cobject(){return &hull;}
};
enum EvaluateResult {EvalOk,EvalSkip};
struct Behavior {int calls=0,cancels=0;EvaluateResult evaluate(unsigned){++calls;return EvalOk;}
    void cancel_notify(){++cancels;}};
struct SystemManager {
    struct {IObjRW* Iface=nullptr;} SelfTarget;
    struct {
        IObjRW* ring=nullptr;
        IObjRW* station=nullptr;
        IObjRW* FindVerifiedObject(unsigned const* id)const{
            if(*id==101)return ring;
            if(*id==102)return station;
            return nullptr;
        }
    } Timers;
    struct {void SetFollowLeader(void*){}} GunConvergenceStateBytes;
};
namespace pub {namespace AI {
struct BaseOp{};
struct DirectiveDockOp:BaseOp{unsigned DockObjectId=0;};
}}
struct IDirectiveInfo {int type=1,mode=1,index=7;};
struct IBehaviorManager {
    SystemManager* Sys=nullptr;int LockManeuversByte=0,CurrentBehaviorIndex=2;
    unsigned ManeuverMask=0,Field120=2;float BehaviorTimerC=0;
    int DirectiveStorage[3]={};Behavior* BehaviorDispatchTable[21]={};
    int changes=0,last=-1;
    bool SetCurrentBehavior(int index,bool,pub::AI::BaseOp*){++changes;last=index;return true;}
    EvaluateResult external_player_evaluate(int);
    bool set_current_directive(IDirectiveInfo const&,pub::AI::BaseOp const*);
};
