#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <map>
#include <vector>
#include "asteroid_avoidance_math.h"
#include "common_server_asteroid.h"
struct Vector {float x=0,y=0,z=0;};
struct Matrix {float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};};
struct Transform {Matrix Rotation;Vector Translation;};
struct Watchable {};
enum StrafeDir {StrafeNone,StrafeLeft,StrafeRight,StrafeUp,StrafeDown};
namespace IObject {enum {ThrustEquipEngine=1,ThrustEquipCruise=4};}
struct CObject {
    enum {ClassShip=1,ClassSolar=2};int ObjectClass=ClassShip;
    unsigned PhysicsSystemId=1;bool collision=true;
    Vector position{},velocity{0,0,-80};float radius=10;
    Matrix rotation;bool hasBounds=false;Vector low{-10,-10,-10},high{10,10,10};
    float get_physical_radius_r(Vector& p) const {p=position;return radius;}
    Vector get_velocity() const {return velocity;}
    Vector get_position() const {return position;}
    Matrix const& get_orientation() const {return rotation;}
    bool get_surface_extents(Vector& a,Vector& b) const {a=low;b=high;return hasBounds;}
};
struct CShip:CObject {
    struct Arch {float StrafeForce=6000,StrafePowerUsage=1;} arch;
    bool lane=false,cruise=false;float ThrustPower=100;
    bool is_using_tradelane() const {return lane;}
    bool is_cruise_active() const {return cruise;}
    float get_linear_drag() const {return 200;}
    Arch const* shiparch() const {return &arch;}
};
struct CSolar:CObject {
    unsigned TypeBits=SERVER_ASTEROID_TYPE;
    CSolar() {ObjectClass=ClassSolar;position={0,0,-180};radius=30;velocity={};}
    unsigned get_id() const {return 77;}
};
struct IObjRW:Watchable {
    CShip body;Matrix rotation;StrafeDir strafe=StrafeNone;
    Transform transform;unsigned type=0x10000;
    bool player=true;
    std::vector<StrafeDir> commands;
    CObject const* cobject() const {return &body;}
    Vector get_position() const {return body.position;}
    Vector get_velocity() const {return body.velocity;}
    Matrix const& get_orientation() const {return rotation;}
    float get_mass() const {return 100;}
    float get_speed(float,int mode) const {return mode==IObject::ThrustEquipCruise ? 300.0f : 80.0f;}
    bool is_player() const {return player;}
    Vector get_center_of_mass() const {return body.position;}
    Transform const& get_transform() const {return transform;}
    void is_cruise_active(bool& active) const {active=body.cruise;}
    void get_type(unsigned& value) const {value=type;}
    float get_initial_speed_to_coast_distance(float,bool) const {return 2;}
    int get_strafe_dir(StrafeDir& out) const {out=strafe;return 0;}
    void set_strafe_dir(StrafeDir dir) {commands.push_back(dir);strafe=dir;}
};
namespace PhySys {
std::vector<CObject*> objects;float queryRadius=0;unsigned queries=0;
int FindSphereCollisions(unsigned,Vector,float radius,CObject** out,int capacity) {
    ++queries;
    queryRadius=radius;int count=(std::min)(capacity,int(objects.size()));
    std::copy_n(objects.begin(),count,out);return count;
}
bool GetCollisionState(CObject const* object) {return object->collision;}
}

// The actual client command and Common dispatcher are inserted by the runner.
// Keep F2 active while holding/releasing A/D, including avoidance's own side.
struct Behavior {
    IObjRW* ship=nullptr;
    void slide_strafe_burst(StrafeDir dir) {ship->set_strafe_dir(dir);}
};
struct SystemManager {
    struct {IObjRW* Iface=nullptr;} SelfTarget;
    struct {Vector direction{};void SetNudgeDirection(Vector p){direction=p;}} Thrust;
};
struct IBehaviorManager {
    void* ObjectDb=nullptr;
    int CurrentBehaviorIndex=2,BehaviorDirty=0;
    Behavior* BehaviorDispatchTable[20]={};
    SystemManager system;
    SystemManager* Sys=&system;
    IObjRW* WatchablePtr=nullptr;
    int* Pathfind=nullptr;
    void update_current_behavior_slide_strafe_burst(StrafeDir Dir);
};
IObjRW* ObjRwFromWatchable(IObjRW* ship){return ship;}
IObjRW* ObjRwFromWatchable(Watchable* ship){return static_cast<IObjRW*>(ship);}
IObjRW* PathfindOwnerObject(IBehaviorManager* owner){return owner->Sys->SelfTarget.Iface;}
double EstimateTurnCircleApproachCost(IObjRW*,Vector,float,float){return .75;}

namespace CargoAvoidance {
bool blocked=false;
bool FindBypass(IObjRW*,void*,unsigned,Vector const&,Vector& point) {
    if (!blocked) return false;
    point={500,0,-700};
    return true;
}
}

// Exercise the real priority dispatcher. Native obstacle detectors supply
// their existing point/nudge results; the asteroid controller runs in full.
struct PathfindManager {
    IBehaviorManager* Owner=nullptr;
    unsigned OwnerType=0x10000;
    bool Flag245=true;int Field_254=1,Field_064=0,Field_25C=0;
    int Field_214=0,Field_238=0,Field_240=0;bool Field_244=false;
    float Field_23C=1;Vector Field_22C{},Field_220{},CachedTargetPosition{0,0,-3000};
    struct {
        Watchable const* value=nullptr;
        void set(Watchable const* p){value=p;}
        Watchable const* target(){return value;}
    } Watcher218;
    struct {
        unsigned PhysSystemId=1,object=991;int HasContact=0;
        bool available=false;Vector point{400,0,-600};float scale=.4f;
        bool GetAvoidPoint(Vector* p,unsigned* id){*p=point;*id=object;return available;}
        float GetCloseRateScale(){return scale;}
    } Avoidance;
    struct {int State=3;bool bCloseEncounter=false;Vector Heading{1,0,0};} Reaction;
    bool exit=false;IObjRW* nudge=nullptr;unsigned nudgeQueries=0;
    int GetUserZoneApproachDirection(Vector* p){*p={0,1,0};return exit?0:2;}
    int SelectObstacleDirection(Vector* p,IObjRW** object,unsigned) {
        ++nudgeQueries;*p={1,0,0};*object=nudge;return nudge?0:2;
    }
    static constexpr int ServerAsteroidManeuver=5,ServerAsteroidStrafe=6;
    static constexpr int CargoManeuver=7;
    int SelectAvoidancePoint(Vector*,float*,int*);
    void RefreshAvoidance();
};
IBehaviorManager* playerManager=nullptr;
IBehaviorManager* PlayerBehaviorManager(){return playerManager;}
namespace PlayerTrain {void CancelApproach(){}}
namespace PlayerRoute {bool active=true;void Cancel(bool){active=false;}}
namespace PlayerFlightActions {bool unlocked=true;bool RequestCancel(){return unlocked;}}
namespace FlightTelemetry {void Command(char const*,float){}}
void SetPlayerStrafeBurst(int Dir);

inline void CheckRuntime() {
    IObjRW ship;CSolar rock;
    PhySys::objects={&rock};int owner=0;Vector point{},goal{0,0,-3000};float scale=0;bool brake=false;
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    double angle=std::acos(-point.z/std::sqrt(double(point.x)*point.x+double(point.y)*point.y+double(point.z)*point.z));
    assert(angle>0 && angle<=AsteroidAvoidance::MaxTurn+1e-6);
    assert(ship.strafe!=StrafeNone && scale==1 && PhySys::queryRadius>=350);
    assert(!brake);
    // A tall narrow collider beside the hull must not trigger its bounding sphere.
    ship.body.hasBounds=true;rock.hasBounds=true;
    rock.low={-8,-180,-8};rock.high={8,180,8};rock.radius=181;rock.position={45,0,-100};
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    ship.player=false;rock.position={0,0,-100};
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    ship.player=true;ship.body.hasBounds=false;rock.hasBounds=false;rock.radius=30;rock.position={0,0,-180};
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    StrafeDir held=ship.strafe;
    // Replacing our own command must not form a JFLP diagonal.
    AsteroidAvoidance::Strafe perpendicular=held==StrafeUp || held==StrafeDown ? AsteroidAvoidance::Left : AsteroidAvoidance::Up;
    ship.commands.clear();UpdateStrafe(&owner,&ship,perpendicular);
    assert(ship.commands.size()==2 && ship.commands[0]==StrafeNone);
    // A held manual key owns even the SAME direction as the prior avoidance.
    StrafeDir manual=ship.strafe;
    SetServerAsteroidManualStrafe(&owner,&ship,true);
    ship.set_strafe_dir(manual);ship.commands.clear();
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    ResetServerAsteroidAvoidance(&owner,&ship);
    assert(ship.commands.empty() && ship.strafe==manual);
    SetServerAsteroidManualStrafe(&owner,&ship,false);
    ship.set_strafe_dir(StrafeNone);
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    UpdateStrafe(&owner,&ship,AsteroidAvoidance::Up);
    // A later manual strafe is preserved, including when avoidance resets.
    ship.strafe=StrafeRight;ship.commands.clear();
    rock.position={0,0,-65};
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    assert(scale==0 && ship.commands.empty() && ship.strafe==StrafeRight);
    ResetServerAsteroidAvoidance(&owner,&ship);
    assert(ship.strafe==StrafeRight && avoidanceEntries.empty());
    ship.strafe=StrafeNone;rock.position={0,0,-180};
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    rock.collision=false;
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    assert(ship.strafe==StrafeNone && avoidanceEntries.empty());
    rock.collision=true;rock.TypeBits=0x10;
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    rock.TypeBits=SERVER_ASTEROID_TYPE;ship.body.lane=true;
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    ship.body.lane=false;ship.body.ThrustPower=0;rock.position={0,0,-65};
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    assert(scale==0 && ship.strafe==StrafeNone);
    ResetServerAsteroidAvoidance(&owner,&ship);
    ship.body.ThrustPower=100;rock.position={0,0,-180};
    IBehaviorManager manager;Behavior go;go.ship=&ship;
    manager.BehaviorDispatchTable[2]=&go;manager.Sys->SelfTarget.Iface=&ship;manager.Pathfind=&owner;manager.WatchablePtr=&ship;
    playerManager=&manager;
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    SetPlayerStrafeBurst(StrafeLeft);
    assert(PlayerRoute::active && manager.CurrentBehaviorIndex==2 && ship.strafe==StrafeLeft);
    assert(!FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    SetPlayerStrafeBurst(StrafeRight);
    assert(PlayerRoute::active && ship.strafe==StrafeRight);
    SetPlayerStrafeBurst(StrafeNone);
    assert(PlayerRoute::active && ship.strafe==StrafeNone);
    assert(FindServerAsteroidAvoidance(&owner,&ship,1,goal,point,scale,brake));
    assert(ship.strafe!=StrafeNone);
    PlayerFlightActions::unlocked=false;
    auto before=ship.strafe;SetPlayerStrafeBurst(StrafeRight);
    assert(ship.strafe==before);
    ResetServerAsteroidAvoidance(&owner,&ship);
    puts("PASS production A/D dispatch: F2 retained, held manual input respected, automatic strafe resumes on release");
    puts("PASS native wrapper: route/throttle, query, strafe ownership, JFLP reset, no power, collision/type/lane filters");
}

inline void CheckNativePriority() {
    IObjRW ship,gate;CSolar rock;IBehaviorManager manager;
    manager.Sys->SelfTarget.Iface=&ship;gate.type=0x40;
    PathfindManager path;path.Owner=&manager;
    PhySys::objects={&rock};
    path.RefreshAvoidance();
    assert(path.Field_240==PathfindManager::ServerAsteroidStrafe && ship.strafe!=StrafeNone);
    // A gate's native point must win even while an asteroid maneuver is held.
    unsigned queries=PhySys::queries;
    path.Avoidance.available=true;path.RefreshAvoidance();
    assert(path.Field_214==2 && path.Field_240==1);
    assert(path.Field_22C.x==path.Avoidance.point.x && path.Field_23C==path.Avoidance.scale);
    assert(ship.strafe==StrafeNone && PhySys::queries==queries);
    // The second native route (nudge) must not be skipped by an asteroid result.
    path.Avoidance.available=false;path.RefreshAvoidance();
    assert(ship.strafe!=StrafeNone);
    queries=PhySys::queries;path.nudge=&gate;path.RefreshAvoidance();
    assert(path.Field_214==1 && path.Field_240==4 && path.Watcher218.target()==&gate);
    assert(path.Field_220.x==1 && ship.strafe==StrafeNone && PhySys::queries==queries);
    // With no rocks, the exact same native results remain in force.
    PhySys::objects.clear();path.RefreshAvoidance();
    assert(path.Field_240==4 && path.Watcher218.target()==&gate);
    path.Avoidance.available=true;path.RefreshAvoidance();assert(path.Field_240==1);
    path.Avoidance.available=false;path.nudge=nullptr;path.RefreshAvoidance();
    assert(path.Field_214==0 && ship.strafe==StrafeNone);
    // Dock targets retain the native point exclusion; zone/reaction priority
    // and disabled steering must not be overridden by the asteroid fallback.
    PhySys::objects={&rock};path.Avoidance.available=true;path.Field_064=991;
    path.RefreshAvoidance();assert(path.Field_240==PathfindManager::ServerAsteroidStrafe);
    path.exit=true;path.RefreshAvoidance();assert(path.Field_240==2 && ship.strafe==StrafeNone);
    path.exit=false;path.Reaction.State=1;path.RefreshAvoidance();assert(path.Field_240==3);
    path.Reaction.State=3;path.Flag245=false;path.RefreshAvoidance();assert(path.Field_214==0);
    path.Flag245=true;ship.player=false;path.RefreshAvoidance();assert(path.Field_214==0);
    CargoAvoidance::blocked=true;
    path.RefreshAvoidance();
    assert(path.Field_214==2 && path.Field_240==PathfindManager::CargoManeuver);
    assert(path.Field_22C.x==500 && path.Field_23C<1);
    path.nudge=&gate;path.RefreshAvoidance();assert(path.Field_240==4);
    path.nudge=nullptr;path.Field_064=0;path.RefreshAvoidance();assert(path.Field_240==1);
    path.Avoidance.available=false;path.Field_254=0;path.RefreshAvoidance();assert(path.Field_214==0);
    path.Field_254=1;ship.player=true;PhySys::objects.clear();path.RefreshAvoidance();
    assert(path.Field_214==0);
    CargoAvoidance::blocked=false;
    ResetServerAsteroidAvoidance(&path,&ship);PhySys::objects.clear();
    puts("PASS native priority: gate point and nudge override active asteroid strafe; empty fields, dock exclusion, reaction, zone, NPC and disabled steering retained");
}
