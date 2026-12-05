#pragma once
#include <cassert>
#include <cmath>
#include <cstring>
#include <limits>
#include <initializer_list>
struct Vector {float x=0,y=0,z=0;};
struct CObject {
    enum {ClassShip=1,ClassSolar=2};
    unsigned ObjectClass=ClassShip,PhysicsSystemId=1;
    Vector WorldPosition;float radius=80;
    bool locomotive=false;
    struct Archetype {unsigned get_id()const{return 99;}} arch;
    Archetype const* get_archetype()const{return &arch;}
    float get_radius()const{return radius;}
};
using CShip=CObject;
struct GameObject {CObject* Object=nullptr;} boardingObject;
GameObject* Server_LookupLiveObject(unsigned id){return id==3?&boardingObject:nullptr;}
namespace CmnTrain {bool IsLocomotive(CObject const* o){return o->locomotive;}}
namespace CargoLoading {
struct SettingsData {unsigned boardingSolar=0;} settings;
SettingsData const& Settings(unsigned){return settings;}
bool IsTransport(CObject const*);
}
struct IObjRW {
    bool player=true;CObject hull;
    bool is_player()const{return player;}
    CObject* cobject(){return &hull;}
};
enum EvaluateResult {EvalOk,EvalSkip};
struct Behavior {int calls=0,cancels=0;EvaluateResult evaluate(unsigned){++calls;return EvalOk;}
    void cancel_notify(){++cancels;}};
struct System {
    struct {IObjRW* Iface=nullptr;} SelfTarget;
    struct {void SetFollowLeader(void*){}} GunConvergenceStateBytes;
};
namespace pub {namespace AI {struct BaseOp{};}}
struct IDirectiveInfo {int type=1,mode=1,index=7;};
struct IBehaviorManager {
    System* Sys=nullptr;int LockManeuversByte=0,CurrentBehaviorIndex=2;
    unsigned ManeuverMask=0,Field120=2;float BehaviorTimerC=0;
    int DirectiveStorage[3]={};Behavior* BehaviorDispatchTable[21]={};
    int changes=0,last=-1;
    bool SetCurrentBehavior(int index,bool,pub::AI::BaseOp*){++changes;last=index;return true;}
    EvaluateResult external_player_evaluate(int);
    bool set_current_directive(IDirectiveInfo const&,pub::AI::BaseOp const*);
};
