"""Run production input handlers against a recording behavior manager, without a game."""
from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get('FL_ROUTE_CONTROLS_OUT', ROOT / 'src/obj/route_autopilot/controls')).resolve()
assert OUT.is_relative_to(ROOT / 'out') or OUT.is_relative_to(ROOT / 'src/obj/route_autopilot')
OUT.mkdir(parents=True, exist_ok=True)
CLIENT = ROOT / 'src/freelancer/Client'


def extract(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end] + '\n'


route = (CLIENT / 'player_route.cpp').read_text()
behavior = (CLIENT / 'player_behavior.cpp').read_text()
actions = (CLIENT / 'player_flight_actions.cpp').read_text()
hud = (CLIENT / 'hud_maneuvers.cpp').read_text()
spawn = (CLIENT / 'player_spawn.cpp').read_text()
space = (CLIENT / 'space_state.cpp').read_text()
face = (ROOT / 'src/Common/common_faceidea.cpp').read_text()
assert 'is_player() ? 0.1f : 1.0f' in face
assert 'NodeVelocity.x * leadSeconds' in face and 'NodeVelocity.z * leadSeconds' in face
assert 'Cancel(true)' not in extract(route, 'void RouteChanged()')
assert 'PlayerRoute::RouteChanged' not in extract(spawn, 'void RemovePlayerWaypointRetail(')
assert 'PlayerRoute::RouteChanged' not in extract(spawn, 'bool AddPlayerWaypointRetail(')
assert 'PlayerRoute::WaypointAdded();' in extract(spawn, 'bool AddPlayerWaypointRetail(')
common = (ROOT / 'src/Common/common_behaviormanager.cpp').read_text()
replay = extract(common, 'if (ObjRwFromWatchable(WatchablePtr)->is_player())')

stub = r'''
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <deque>
#include <vector>
#include <limits>
using namespace FlightActionMath;
using RouteGeometry::passed;
using Vector=V;
struct POINT { int x=0,y=0; };
POINT cursor;
void GetCursorPos(POINT* p){*p=cursor;}
bool G_MouseFlightLocked=false,headLook=false,rearView=false,turretView=false;
bool HudStatusIsRearView(){return rearView;}
bool HudStatusIsTurretView(){return turretView;}
unsigned mouseButtons=0;
bool hover=false;
bool IsMouseFlightLocked(){return G_MouseFlightLocked&&!headLook;}
unsigned GetClientMouseButtons(){return mouseButtons;}
void* Win3DGetHover(){return hover?&hover:nullptr;}
bool letterbox=false;
bool IsLetterboxVisible(){return letterbox;}
void NnVoiceEnqueueByName(char const*){}
void PlayOrRewindUiSoundSlot(int){}
namespace CockpitFreeLook { bool BlocksMouseFlight(){return headLook;} }
namespace FlightTelemetry { void Command(char const*,float,float=0,float=0){} }
void FDUMP(int,char const*,...) {}
namespace PlayerTrain { void CancelApproach() {} }
namespace NavigationSettings { enum Setting {Generator,Autopilot,AutoDock}; int values[3]={1,1,1};int Get(Setting s){return values[s];} }
namespace pub::AI {
struct DirectiveGotoOp { int Field_0C=0,Field_1C=0,Field_58=0; V Destination; float Field_50=0,Field_54=0; };
struct DirectiveDockOp { unsigned DockObjectId=0;int Field_10=0,DockPortIndex=-1;unsigned char Field_14=0; };
struct DirectiveCallback { virtual void OnDirectiveComplete(int,int)=0; };
}
constexpr int EvalSkip=2,SUBOBJ_ID_NONE=-1;
struct GotoBehavior {
    unsigned char Flag364=0,Flag365=1,Flag2ea=0;
    V destination;
    int targetMode=1,targetId=0;float stopRange=0,speed=0;
    unsigned destinationUpdates=0;
    bool Slot10(void* value){auto* op=static_cast<pub::AI::DirectiveGotoOp*>(value);++destinationUpdates;Flag2ea=0;
        destination=op->Destination;targetMode=op->Field_0C;targetId=op->Field_1C;stopRange=op->Field_50;speed=op->Field_54;return true;}
} nativeGoto;
struct PlayerOwner { bool is_player(){return true;} } playerOwner;
PlayerOwner* ObjRwFromWatchable(void*){return &playerOwner;}
struct IObjRW;
struct IBehaviorManager {
    int CurrentBehaviorIndex=2;
    GotoBehavior* BehaviorDispatchTable[3]={nullptr,nullptr,&nativeGoto};
    bool cruise=true;
    bool LockManeuversByte=false;
    unsigned char Opaque168[1]={1};
    Vector direction;
    Vector LastCommandedDirection;
    unsigned char UserTurningInputState=0;
    void* WatchablePtr=nullptr;
    unsigned directionWrites=0;
    float throttle=1;
    unsigned cruiseOff=0,directiveChanges=0;
    unsigned dockRequests=0;
    int dockPort=-1;bool dockAuthorized=false,acceptDock=true;
    bool dockPortReady=false;
    unsigned dockPortQueries=0;
    IObjRW const* dockingTarget=nullptr;
    bool get_docking_port(IObjRW const*& port,int& index){
        ++dockPortQueries;port=dockingTarget;index=dockPort;
        return CurrentBehaviorIndex==7&&dockPortReady;
    }
    pub::AI::DirectiveCallback* DirectiveCallbacks[5]{};
    void set_directive_callback(pub::AI::DirectiveCallback* value) {
        for(auto*& slot:DirectiveCallbacks)if(!slot || slot==value){slot=value;return;}
    }
    void finishDock(int result) {
        CurrentBehaviorIndex=0x13;LockManeuversByte=false;
        for(auto* callback:DirectiveCallbacks)if(callback)callback->OnDirectiveComplete(7,result);
    }
    int external_player_evaluate(int){return 0;}
    void update_current_behavior_cruise(bool on){cruise=on;if(!on)++cruiseOff;}
    void update_current_behavior_throttle(float value){throttle=value;}
    void update_current_behavior_direction(Vector value){
        direction=LastCommandedDirection=value;++directionWrites;
        UserTurningInputState=length(value)!=0;
        // Point-target Go To sets the manual override even for a zero vector.
        nativeGoto.Flag2ea=1;
    }
    void replayPlayerDirection(){ REPLAY_PLAYER_DIRECTION }
    bool set_current_directive(int id,void* op){
        if(LockManeuversByte)return false;
        if(id==7&&!acceptDock)return false;
        ++directiveChanges;CurrentBehaviorIndex=id;
        if(id==2)nativeGoto.Slot10(op);
        if(id==7){++dockRequests;auto* dock=static_cast<pub::AI::DirectiveDockOp*>(op);
            dockPort=dock->DockPortIndex;dockAuthorized=dock->Field_14!=0;}
        return true;
    }
    bool lock_maneuvers(bool lock){LockManeuversByte=lock;return true;}
} pilot;
IBehaviorManager* PlayerBehaviorManager(){return &pilot;}
bool GetPlayerEngineCruiseActive(){return pilot.cruise;}
bool G_MouseFlightEngaged=false,G_MouseFlightButtonTrigger=false;
float G_MouseFlightHoldTimer=0,G_MouseFlightOriginX=0,G_MouseFlightOriginY=0;
void ClearMouseFlightSteering();
void ResetPlayerBehaviorDirection(){pilot.update_current_behavior_direction({});}
struct Watchable {};
struct CObject { static constexpr int ClassSolar=1;int ObjectClass=ClassSolar; };
struct CSolar:CObject {unsigned DestSystem=66;struct Gate{unsigned Id=999;} DestGate;};
struct IObjRW:Watchable {
    unsigned id=999,type=0x200;
    V position;
    CSolar solar;
    IObjRW* selectedTarget=nullptr;
    IObjRW* get_target(){return selectedTarget;}
    void get_type(unsigned& out) const {out=type;}
    int Field_0x158=0;
    void set_target(IObjRW* target,int,unsigned){selectedTarget=target;}
    CObject* cobject(){return &solar;}
    V get_position(){return position;}
    unsigned get_id(){return id;}
    bool is_dying(){return false;}
    void get_physical_radius(float& radius,V& center){radius=10;center=position;}
};
struct CSimple {unsigned Id=111;};
struct CShip:CSimple {
    IObjRW* target=nullptr;
    bool inLane=false;
    IObjRW* get_target(){return target;}
    bool is_using_tradelane(){return inLane;}
    bool is_launching(){return false;}
    unsigned controls=0;
    bool is_control_excluded(unsigned mask){return (controls&mask)!=0;}
    void set_control_exclusion(unsigned mask){controls=mask;}
    IBehaviorManager* get_behavior_interface(){return &pilot;}
} hull;
IObjRW playerObject;
using CEqObj=CShip;
using FClientShipGameobj=IObjRW;
CEqObj* PlayerShipEqObj(){return &hull;}
void* GetPlayerObjRW(){return &playerObject;}
struct CameraWatcher {Watchable const* target() const {
    return reinterpret_cast<Watchable const*>(reinterpret_cast<char const*>(&playerObject)+8);
}};
struct FGameCamera {CameraWatcher Watched;} camera;
void* GetActiveSpaceCamera(){return &camera;}
struct SpaceApp {unsigned char bSpaceReady=0,bScriptCameraLatch=0,bDockingPending=0,bDockingActive=0;};
constexpr int INVINCIBILITY_REASON_2=2;
unsigned invincibilityRequests=0,cameraChanges=0;
struct IServer {void SPRequestInvincibility(unsigned,bool,int,unsigned){++invincibilityRequests;}} server;
void* GetLocalServerInterface(){return &server;}
void SwitchSpaceCameraMode(char const*,void*){++cameraChanges;}
bool GetDockCameraCsys(IObjRW const*,int,float*){return true;}
void SetDockingCameraTransform(float*){++cameraChanges;}
struct HUD_Status {int bRearView=0,bTurretView=0;} hudStatus;
HUD_Status* GetHudStatus(){return &hudStatus;}
void HudPostCommand(unsigned,int){}
void SetLetterboxTarget(float value,float){letterbox=value!=0;}
void SetClientMouseCursorDrawFlag(int){}
bool IsClientServerTickPaused(){return false;}
std::vector<IObjRW*> objects;
struct HUD_Maneuvers { bool RequestManeuver(int,bool); } maneuvers;
HUD_Maneuvers* GetHudManeuvers(){return &maneuvers;}
void PointAlongShipZ(IObjRW*,float distance,float* point){point[0]=point[1]=0;point[2]=distance;}
struct HUD_Waypoint {
    unsigned char bUser=1;
    int Id=0,Index=0;
    IObjRW* object=nullptr;
    IObjRW* GetWaypointObject(){return object;}
} hudWaypoint;
HUD_Waypoint* GetHudWaypoint(){return &hudWaypoint;}
struct FPlayerWaypointRecord { V Pos; unsigned SystemId=55,ObjectId=0; int AutoId=0; };
std::vector<FPlayerWaypointRecord> waypoints;
int GetPlayerWaypointCountRetail(){return static_cast<int>(waypoints.size());}
FPlayerWaypointRecord* GetPlayerWaypointRetail(int i){return &waypoints[static_cast<size_t>(i)];}
struct FBestPathWaypoint {
    unsigned Field_0x18=10;
    V position;
    unsigned system=55;
    IObjRW* object=nullptr;
    bool resolved=true;
};
std::vector<FBestPathWaypoint> missionPoints;
int BestPathGetWaypointCount(){return int(missionPoints.size());}
FBestPathWaypoint* BestPathGetWaypoint(int i){return &missionPoints[size_t(i)];}
bool BestPathWaypointResolvePosition(FBestPathWaypoint const* p,V* pos,unsigned* sys){
    *pos=p->position;*sys=p->system;return p->resolved;
}
IObjRW* BestPathWaypointResolveObject(FBestPathWaypoint const* p){return p->object;}
unsigned login=1;
unsigned currentSystem=55;
unsigned GetPlayerConnectionId(){return login;}
unsigned GetPlayerStarSystemIdRetail(){return currentSystem;}
int NomadConfigInt(char const*,char const*,int fallback){return fallback;}
struct Request {V from,to;unsigned object,system;};
std::vector<Request> requests;
void RequestBestPathRetail(Vector const&,Vector const&,unsigned,unsigned);
void RemovePlayerWaypointRetail(int);
namespace RoutePlanner {
bool available=true;
void Invalidate(){}
bool PlanDock(V from,V,unsigned,float,std::vector<V>& plan){plan={from};return available;}
}
namespace PlayerFlightActions {
enum Kind { SpiralClockwise,ReverseTurn,ReverseStrafe,GotoWeave,Count,None };
Kind active=None;
POINT mouseStart;
struct Camera { bool holding(){return false;} } turnCamera;
void finish(bool){active=None;}
}
namespace PlayerRoute {
enum class State { Off,Flying,Docking,Lane,Jump };
State state=State::Flying;
bool internal=false,refining=false,cruiseRequested=true,issued=true,reissueAfterRemoval=false;
bool mouseOverride=false,replanAfterMouse=false;
bool haveGoal=false,rebuildOnStart=false,pendingStart=false,receivingPath=false;
FPlayerWaypointRecord savedGoal{};
unsigned goalConnection=0,connection=0,system=0,jumpSystem=0,exitGate=0;
struct Owner { Watchable* p=nullptr; void set(Watchable* value){p=value;} Watchable* target(){return p;} } owner;
V previous;
float bestDistance=0,stalled=0,elapsed=0;
struct Node { FPlayerWaypointRecord point; bool user=false,dock=false,laneExit=false; };
std::deque<Node> route(1);
std::deque<Node> missionSnapshot;
bool missionRoute=false;
std::deque<V> leg;
IObjRW* player(){return &playerObject;}
CShip* ship(){return &hull;}
IBehaviorManager* manager(){return &pilot;}
IObjRW* object(unsigned id){for(auto* obj:objects)if(obj->id==id)return obj;return nullptr;}
unsigned typeOf(IObjRW* p){return p?p->type:0;}
V v(V p){return p;} V vec(V p){return p;}
int directive(int id){return id;}
void notify(unsigned,int){}
struct Guard { bool old=internal; Guard(){internal=true;} ~Guard(){internal=old;} };
bool Active();
void Cancel(bool stop=false);
bool Start(HUD_Maneuvers*,bool rebuilt=false);
void PathRequested();
void RouteChanged();
void WaypointRemoved();
void WaypointAdded();
bool prepared=false,refineOK=true;
bool gotoPoint(V,bool);
// Geometry is tested separately. Exercise the real Go To directive update at
// the planner boundary, including its interaction with Common's input replay.
bool prepare(){prepared=true;if(route.empty())return false;leg={route.front().point.Pos};return gotoPoint(leg.front(),route.size()>1);}
bool dock();
bool refineWaypoints(){return refineOK;}
void fail(bool=false){Cancel(true);}
}
void RequestBestPathRetail(Vector const& a,Vector const& b,unsigned id,unsigned sys){
    PlayerRoute::PathRequested();requests.push_back({a,b,id,sys});
}
void RemovePlayerWaypointRetail(int i){waypoints.erase(waypoints.begin()+i);PlayerRoute::WaypointRemoved();}
void AddPlayerWaypointRetail(V p,unsigned sys,unsigned id){waypoints.push_back({p,sys,id,int(waypoints.size()+1)});PlayerRoute::WaypointAdded();}
'''.replace('REPLAY_PLAYER_DIRECTION', replay)

production = '\nnamespace PlayerFlightActions {\n' + ''.join(
    extract(actions, sig) for sig in ('bool locksInput(', 'void Cancel()', 'bool RequestCancel()', 'bool IsGotoWeaving()', 'bool BlockMouse()')) + '}\n'
production += '\nnamespace PlayerRoute {\n' + ''.join(
    extract(route, sig) for sig in ('bool Active()', 'int selectedRouteIndex(', 'bool cacheMissionRoute(', 'bool rebuildRoute(',
                                    'void Cancel(', 'bool dock()', 'void consume()', 'bool BlockMouse()', 'bool MouseSteering(',
                                    'bool ReleaseMouseSteering()',
                                    'bool Keyboard(', 'void SetCruiseRequested(', 'void RouteChanged()', 'void WaypointRemoved()', 'void WaypointAdded()',
                                    'void PathRequested()', 'void BeginPathResponse()', 'bool gotoPoint(',
                                    'bool Start(', 'void Tick(', 'bool RefineWaypoints()')) + '}\n'
production += extract(behavior, 'void ClearMouseFlightSteering()')
production += extract(behavior, 'void ToggleMouseFlightLock()')
production += extract(behavior, 'void SetPlayerCruise(')
production += extract(space, 'void UpdateSpaceDocking(')
goto_start = hud.index('    case 2:', hud.index('bool HUD_Maneuvers::RequestManeuver('))
goto_case = hud[goto_start:hud.index('    case 0xa:', goto_start)]
production += '''bool HUD_Maneuvers::RequestManeuver(int id,bool){
    assert(id==2);PlayerRoute::Cancel();PlayerFlightActions::Cancel();
    auto* Ship=&playerObject;auto* Behavior=&pilot;int Info=id;bool bResult=false;
    switch(id){\n''' + goto_case + '''default:return false;}return bResult;}\n'''
cruise_case = hud[hud.index('    case 0x45:'):hud.index('    case 0x0f:')]
production += 'bool cruiseCommand(){switch(0x45){\n' + cruise_case + 'default:return false;}}\n'

checks = r'''
void CheckMapRestart(){
    using namespace PlayerRoute;
    // A prior generated route primes savedGoal. Manual map additions do not
    // issue another best-path request and must invalidate that old destination.
    Cancel();missionPoints.clear();hull.target=nullptr;hudWaypoint.bUser=1;
    NavigationSettings::values[NavigationSettings::Autopilot]=1;hull.inLane=false;
    haveGoal=rebuildOnStart=pendingStart=receivingPath=false;
    playerObject.position={};currentSystem=55;pilot.CurrentBehaviorIndex=2;
    waypoints={{{10000,0,0},55,0,1}};
    BeginPathResponse();assert(RefineWaypoints() && haveGoal);
    IObjRW marker;marker.position={10000,0,0};marker.id=777;
    hull.target=&marker;hudWaypoint.object=&marker;hudWaypoint.Id=1;
    assert(Start(nullptr) && Active() && route.size()==1);
    AddPlayerWaypointRetail({20000,0,10000},55,0);
    AddPlayerWaypointRetail({30000,0,0},55,0);
    unsigned sent=unsigned(requests.size());
    assert(Start(nullptr));
    assert(requests.size()==sent && !pendingStart && route.size()==3 && waypoints.size()==3);
    assert(route[1].point.Pos.x==20000 && route[2].point.Pos.x==30000);
    // Cover removal of a single point and clearing all, with a stale saved
    // goal primed in each case. Reused AutoId=1 must not resurrect old coords.
    for(bool clearAll:{false,true}){
        haveGoal=true;rebuildOnStart=false;savedGoal=waypoints.front();goalConnection=login;
        V old=nativeGoto.destination;
        if(clearAll){RouteChanged();waypoints.clear();}
        else while(!waypoints.empty())RemovePlayerWaypointRetail(0);
        AddPlayerWaypointRetail({-40000,0,20000},55,0);
        assert(Active() && length(nativeGoto.destination-old)==0);
        marker.position=waypoints.front().Pos;hudWaypoint.Id=waypoints.front().AutoId;
        assert(Start(nullptr) && Active() && !pendingStart && requests.size()==sent);
        assert(route.size()==1 && length(nativeGoto.destination-marker.position)==0);
        assert(length(waypoints.front().Pos-marker.position)==0);
    }
    Cancel();hull.target=nullptr;hudWaypoint.object=nullptr;waypoints.clear();
    haveGoal=rebuildOnStart=false;
    puts("PASS map restart: three manual points survive F2; remove/reset and reused AutoId use new coordinates, without requesting the old goal");
}
int main(){
    using namespace PlayerRoute;
    // Space/LMB allow real manual steering inside F2, except in camera look or
    // a transition. Merely preserving Active() while swallowing input is wrong.
    for(bool look:{false,true}) for(State mode:{State::Flying,State::Docking,State::Lane,State::Jump}) {
        headLook=look;state=mode;
        for(int i=0;i<20;++i){
            ToggleMouseFlightLock();
            mouseButtons=unsigned(i%2);cursor={i*37,i*-23};
            bool allowed=!look && mode==State::Flying && (G_MouseFlightLocked || mouseButtons!=0);
            assert(BlockMouse()==!allowed && Active());
            unsigned before=pilot.directionWrites;
            if(allowed){
                assert(MouseSteering(.6f,-.3f,0));
                assert(mouseOverride && nativeGoto.Flag2ea && pilot.directionWrites==before+1);
                assert(pilot.direction.x==.6f && pilot.direction.y==-.3f);
                G_MouseFlightEngaged=true;
            }
            assert(!Keyboard(0,0,0));
            assert(pilot.cruise && pilot.throttle==1 && pilot.CurrentBehaviorIndex==2);
        }
    }
    state=State::Flying;headLook=true;
    assert(BlockMouse() && !mouseOverride && replanAfterMouse && !nativeGoto.Flag2ea);
    assert(!G_MouseFlightEngaged && pilot.cruise);
    // Common replays the last nonzero player direction on every simulation
    // update. Releasing just Go To's flag (or reissuing F2) cannot stop that.
    assert(length(pilot.LastCommandedDirection)==0 && !pilot.UserTurningInputState);
    for(int frame=0;frame<120;++frame){
        pilot.replayPlayerDirection();
        assert(!nativeGoto.Flag2ea && !mouseOverride && Active());
        assert(pilot.cruise && pilot.throttle==1 && pilot.CurrentBehaviorIndex==2);
    }
    // Simulation must release the override without relying on a render/input
    // callback. Cover Space, held LMB, cockpit head look and entering the HUD.
    for(float hz:{30.f,60.f,144.f}) for(int release=0;release<4;++release){
        headLook=hover=false;G_MouseFlightLocked=release!=1;mouseButtons=release==1?1u:0u;
        route={{{{10000,0,0},55,0,0}}};leg.clear();
        connection=login;PlayerRoute::system=55;owner.set(&playerObject);previous=playerObject.position;
        state=State::Flying;replanAfterMouse=false;prepared=false;
        assert(MouseSteering(.6f,-.3f,0));G_MouseFlightEngaged=true;
        for(int frame=0;frame<10;++frame){
            Tick(1/hz,false);pilot.replayPlayerDirection();
            assert(mouseOverride && nativeGoto.Flag2ea && !prepared);
        }
        if(release==0)ToggleMouseFlightLock();
        if(release==1)mouseButtons=0;
        if(release==2){
            headLook=true;
            // A cleared client latch must not hide Common's cached input.
            G_MouseFlightEngaged=false;ClearMouseFlightSteering();
        }
        if(release==3)hover=true;
        for(int frame=0;frame<120;++frame){
            Tick(1/hz,false);pilot.replayPlayerDirection();
            assert(!mouseOverride && !nativeGoto.Flag2ea && Active());
            assert(length(pilot.LastCommandedDirection)==0 && !pilot.UserTurningInputState);
            assert(prepared && nativeGoto.destination.x==10000);
            assert(pilot.cruise && pilot.throttle==1 && pilot.CurrentBehaviorIndex==2);
        }
    }
    hover=false;
    state=State::Off;assert(!BlockMouse() && !MouseSteering(1,0,0));
    PlayerFlightActions::active=PlayerFlightActions::GotoWeave;
    headLook=false;G_MouseFlightLocked=true;mouseButtons=1;cursor={1000,500};
    assert(!PlayerFlightActions::BlockMouse() && PlayerFlightActions::IsGotoWeaving());

    // Cruise while weaving: remove only the weave, retaining F2, throttle and an
    // already-running cruise. Also engage it when the engine was not cruising.
    for(bool initialCruise:{false,true}){
        state=State::Flying;pilot.cruise=initialCruise;pilot.cruiseOff=0;
        PlayerFlightActions::active=PlayerFlightActions::GotoWeave;
        assert(cruiseCommand());
        assert(!PlayerFlightActions::IsGotoWeaving());
        assert(Active() && pilot.cruise && pilot.throttle==1 && pilot.cruiseOff==0);
        assert(pilot.CurrentBehaviorIndex==2);
        // A normal subsequent click can turn cruise off without stopping F2/thrust.
        assert(cruiseCommand() && !pilot.cruise && !cruiseRequested);
        assert(Active() && pilot.throttle==1);
        for(int i=0;i<3;++i) {
            assert(gotoPoint({float(i*1000),0,0},true));
            assert(Active() && !pilot.cruise && pilot.throttle==1);
        }
        assert(cruiseCommand() && pilot.cruise && cruiseRequested);
        assert(gotoPoint({5000,0,0},true) && pilot.cruise);
        assert(pilot.directiveChanges==0); // No exit/re-enter of Go To.
    }
    assert(Keyboard(1,0,0) && !Active());

    // Selected free-space waypoint 2 has no ObjectId. Its HUD solar id is
    // unrelated, and its cached Index may be stale after removing earlier points.
    pilot.cruise=true;pilot.throttle=1;pilot.CurrentBehaviorIndex=2;
    waypoints={{{1000,0,0},55,0,21},{{9000,0,0},55,0,22},{{30000,0,0},55,321,23}};
    IObjRW marker;marker.id=777;marker.position={9000,0,0};
    hull.target=&marker;hudWaypoint.object=&marker;hudWaypoint.bUser=1;hudWaypoint.Id=22;hudWaypoint.Index=0;
    assert(selectedRouteIndex(&marker)==1);
    pilot.update_current_behavior_direction({-.7f,.2f,0});G_MouseFlightEngaged=false;
    assert(Start(nullptr) && route.front().point.AutoId==22);
    pilot.replayPlayerDirection();
    assert(length(pilot.LastCommandedDirection)==0 && !pilot.UserTurningInputState && !nativeGoto.Flag2ea);
    // Deleting the selected map marker leaves the active copied route and native
    // Go To directive untouched. A later F2 reads the updated waypoint list.
    RemovePlayerWaypointRetail(1);
    assert(Active() && route.front().point.AutoId==22 && pilot.CurrentBehaviorIndex==2);
    assert(reissueAfterRemoval);
    V removedTarget=leg.front();prepared=false;
    hull.target=nullptr;pilot.CurrentBehaviorIndex=0x13; // Native Go To loses its selected target.
    Tick(1/60.f,false);
    assert(Active() && route.front().point.AutoId==22 && pilot.CurrentBehaviorIndex==2);
    assert(!reissueAfterRemoval && !prepared && leg.front().x==removedTarget.x);
    assert(nativeGoto.destination.x==removedTarget.x && pilot.cruise && pilot.throttle==1);
    // Internal route refinement/removal must not schedule a redundant reissue.
    internal=true;WaypointRemoved();internal=false;
    refining=true;WaypointRemoved();refining=false;
    receivingPath=true;WaypointRemoved();receivingPath=false;
    assert(!reissueAfterRemoval && Active() && pilot.CurrentBehaviorIndex==2);

    // Building a different waypoint route must not cancel or brake the route
    // already flying. Cover map reset, request and server response separately.
    unsigned mapEditCruiseOff=pilot.cruiseOff;
    RouteChanged();
    assert(Active() && route.front().point.AutoId==22 && reissueAfterRemoval);
    assert(pilot.cruise && pilot.throttle==1 && pilot.cruiseOff==mapEditCruiseOff);
    pilot.CurrentBehaviorIndex=0x13;Tick(1/60.f,false);
    assert(Active() && pilot.CurrentBehaviorIndex==2 && !prepared && leg.front().x==removedTarget.x);
    PathRequested();
    assert(Active() && route.front().point.AutoId==22 && pilot.CurrentBehaviorIndex==2);
    BeginPathResponse();
    assert(Active() && receivingPath && reissueAfterRemoval && pilot.CurrentBehaviorIndex==2);
    RouteChanged(); // The response's map replacement must not cancel the flight.
    assert(RefineWaypoints() && Active() && !receivingPath && !prepared);
    assert(route.front().point.AutoId==22 && leg.front().x==removedTarget.x);
    pilot.CurrentBehaviorIndex=0x13;Tick(1/60.f,false);
    assert(Active() && pilot.CurrentBehaviorIndex==2 && !prepared && leg.front().x==removedTarget.x);
    assert(pilot.cruise && pilot.throttle==1 && pilot.cruiseOff==mapEditCruiseOff);

    hull.target=nullptr; // Resume the saved route independently of the deleted marker.
    haveGoal=true;savedGoal=waypoints.back();goalConnection=login;
    internal=true;AddPlayerWaypointRetail({45000,0,0},55,0);internal=false;
    assert(Active() && route.front().point.AutoId==22 && pilot.CurrentBehaviorIndex==2);
    internal=true;RemovePlayerWaypointRetail(int(waypoints.size()-1));internal=false;
    assert(!reissueAfterRemoval && Active() && pilot.CurrentBehaviorIndex==2);
    Cancel(); // Freeflight switches directive separately, keeping cruise/throttle.
    pilot.CurrentBehaviorIndex=0x13;
    assert(rebuildOnStart && !Active() && pilot.cruise && pilot.throttle==1);
    playerObject.position={12000,300,2000};prepared=false;
    assert(Start(nullptr) && pendingStart && !prepared && requests.size()==1);
    assert(length(requests.back().from-playerObject.position)==0);
    assert(length(requests.back().to-V{30000,0,0})==0 && requests.back().object==321);
    assert(route.empty() && pilot.cruise && pilot.throttle==1);
    assert(Start(nullptr) && requests.size()==1); // Held F2 cannot queue duplicate requests.
    BeginPathResponse();RouteChanged();assert(pendingStart);
    waypoints={{{15000,500,3000},55,0,1},savedGoal};
    assert(RefineWaypoints() && Active() && prepared && !pendingStart);
    assert(route.front().point.Pos.x==15000 && route.front().point.AutoId==1);
    assert(pilot.cruise && pilot.throttle==1); // No return to old waypoint 1 or 2.

    // Cancel during the request: its eventual reply may update the map but
    // must not take flight control back. A new user map request also invalidates it.
    Cancel();hull.target=nullptr;assert(Start(nullptr) && pendingStart);
    Cancel();assert(!pendingStart);prepared=false;
    BeginPathResponse();assert(RefineWaypoints() && !Active() && !prepared);
    pendingStart=true;PathRequested();assert(!pendingStart && !haveGoal && !rebuildOnStart);
    BeginPathResponse();assert(RefineWaypoints() && !Active());
    goalConnection=login;rebuildOnStart=true;++login;
    assert(!rebuildRoute(true));

    // A marker with no current NNPath still falls back to native F2.
    haveGoal=rebuildOnStart=false;hudWaypoint.bUser=0;hull.target=&marker;
    assert(selectedRouteIndex(&marker)==-1);
    prepared=false;assert(!Start(nullptr) && !Active() && !prepared && route.empty());
    // F2 snapshots the ordered NNPath, including real object identities. No
    // mission marker pointers or user waypoint IDs belong to that copy.
    IObjRW missionGate;missionGate.id=456;missionGate.type=0x40;
    missionGate.position={30000,0,0};objects={&missionGate};
    playerObject.position={0,0,0};marker.position={1000,0,0};
    hudWaypoint.object=&marker;hudWaypoint.Index=99;hudWaypoint.bUser=0;
    missionPoints={{0x3a,{1000,0,0}},{9,{9000,0,0}},{9,missionGate.position,55,&missionGate}};
    waypoints.clear();requests.clear();
    haveGoal=rebuildOnStart=true;goalConnection=login; // Old map goal must not win.
    assert(Start(nullptr)&&Active()&&route.size()==3&&requests.empty());
    assert(!haveGoal&&!rebuildOnStart);
    for(auto const& node:route)assert(!node.user&&node.point.AutoId==0);
    assert(route.back().point.ObjectId==456);
    // Heartbeats replace/delete the source vector. They cannot reissue Go To,
    // change the cache or act like another player F2. Point Go To does not own
    // the mission HUD solar, so deleting that solar cannot invalidate its op.
    missionPoints={{0x1a,{80000,0,0}}};missionPoints.clear();RouteChanged();
    auto unchangedUpdates=nativeGoto.destinationUpdates;
    assert(!reissueAfterRemoval);
    Tick(1/60.f,false);
    assert(Active()&&pilot.CurrentBehaviorIndex==2&&nativeGoto.destination.x==1000);
    assert(nativeGoto.destinationUpdates==unchangedUpdates&&missionSnapshot.size()==3);
    playerObject.position={1000,0,0};Tick(1/60.f,false);
    assert(route.size()==2&&route.front().point.Pos.x==9000&&nativeGoto.destination.x==9000);
    assert(waypoints.empty()&&missionPoints.empty()&&pilot.cruise);
    assert(missionSnapshot.size()==3&&missionSnapshot.front().point.Pos.x==1000);
    // Repeated F2 takes the current NNPath; a stale HUD index/position cannot
    // accidentally skip the new route. No implicit refresh occurred before F2.
    missionPoints={{10,{15000,0,0}},{9,{25000,0,0}}};
    assert(route.front().point.Pos.x==9000);
    assert(Start(nullptr)&&route.size()==2&&nativeGoto.destination.x==15000);
    // A selected later NNPath marker starts at that point, not at an old index.
    marker.position={25000,0,0};
    assert(Start(nullptr)&&route.size()==1&&route.front().point.Pos.x==25000);
    // No target uses the first NNPath stop when there is no map route.
    hull.target=nullptr;
    assert(Start(nullptr)&&route.size()==2&&route.front().point.Pos.x==15000);
    // Explicit map waypoints and unrelated targets keep their existing behavior.
    waypoints={{{40000,0,0},55,0,77}};hudWaypoint.bUser=1;hudWaypoint.Id=77;
    hull.target=&marker;
    assert(Start(nullptr)&&route.size()==1&&route.front().user&&route.front().point.AutoId==77);
    waypoints.clear();hull.target=&missionGate;
    assert(!Start(nullptr)&&!Active());
    // Invalid or non-route objectives cannot produce a partial snapshot.
    hull.target=&marker;hudWaypoint.bUser=0;
    missionPoints[1].resolved=false;
    assert(!Start(nullptr)&&route.empty());
    missionPoints[1].resolved=true;missionPoints[0].Field_0x18=0x10;
    assert(!Start(nullptr)&&route.empty());
    missionPoints={{10,{NAN,0,0}}};
    assert(!Start(nullptr)&&route.empty());
    missionPoints.clear();
    // Lane entry/exit IDs survive NNPath deletion during the ride. The second
    // endpoint is consumed on exit; it must not send us back into the lane.
    IObjRW laneIn,laneOut;laneIn.id=601;laneOut.id=602;
    laneIn.type=laneOut.type=0x80;
    laneIn.position={10000,0,0};laneOut.position={20000,0,0};
    objects={&laneIn,&laneOut};hull.target=&laneIn;playerObject.position={0,0,0};
    missionPoints={{10,laneIn.position,55,&laneIn},{9,laneOut.position,55,&laneOut},{9,{30000,0,0}}};
    assert(Start(nullptr)&&route.size()==3);
    route.front().dock=true;assert(dock());
    // NNPath advances while the native Dock is still approaching the ring.
    // Its updates must not rewrite/complete the cached F3 or replace Dock by Go To.
    missionPoints={{10,{99000,0,0}}};RouteChanged();WaypointRemoved();BeginPathResponse();
    receivingPath=false;
    auto unchangedDirectives=pilot.directiveChanges;
    auto unchangedDockRequests=pilot.dockRequests;
    Tick(3.f,false);
    assert(state==State::Docking&&route.front().point.ObjectId==601);
    assert(pilot.directiveChanges==unchangedDirectives&&pilot.dockRequests==unchangedDockRequests);
    assert(!reissueAfterRemoval&&missionSnapshot.size()==3);
    hull.inLane=true;Tick(1/60.f,true);
    assert(state==State::Lane);
    missionPoints.clear();RouteChanged();hull.inLane=false;playerObject.position=laneOut.position;
    Tick(1/60.f,false);
    assert(state==State::Flying&&route.size()==1&&nativeGoto.destination.x==30000);
    // Regression: a brief lane flag followed by exit at the entrance is NOT a
    // completed ride. Nor is interruption halfway to the cached exit. Stop,
    // retain the immutable snapshot, and never fly to the next task automatically.
    for(float stoppedAt:{10000.f,15000.f}) {
        playerObject.position={0,0,0};hull.target=&laneIn;
        missionPoints={{10,laneIn.position,55,&laneIn},{9,laneOut.position,55,&laneOut},{9,{30000,0,0}}};
        assert(Start(nullptr)&&route.size()==3);
        route.front().dock=true;assert(dock());
        hull.inLane=true;Tick(1/60.f,false);
        missionPoints={{10,{90000,0,0}}};RouteChanged();
        playerObject.position={stoppedAt,0,0};hull.inLane=false;pilot.CurrentBehaviorIndex=0x13;
        auto updatesBeforeExit=nativeGoto.destinationUpdates;
        Tick(1/60.f,false);
        assert(!Active()&&pilot.throttle==0&&!pilot.cruise);
        assert(nativeGoto.destinationUpdates==updatesBeforeExit);
        assert(missionSnapshot.size()==3&&missionSnapshot.front().point.ObjectId==601);
        missionPoints.clear();RouteChanged();WaypointRemoved();
        assert(missionSnapshot.size()==3);
    }
    // A dock rejection before the lane flag also cannot consume its cached F3.
    playerObject.position={0,0,0};hull.target=&laneIn;
    missionPoints={{10,laneIn.position,55,&laneIn},{9,laneOut.position,55,&laneOut}};
    assert(Start(nullptr));route.front().dock=true;assert(dock());
    missionPoints.clear();RouteChanged();pilot.CurrentBehaviorIndex=0x13;Tick(3.f,false);
    assert(!Active()&&missionSnapshot.front().point.ObjectId==601&&pilot.throttle==0);
    // NNPath's current-system snapshot ends at the jump gate. After the jump
    // finish that snapshot, rather than docking back or inventing further legs.
    objects={&missionGate};hull.target=&missionGate;
    missionPoints={{10,missionGate.position,55,&missionGate}};
    assert(Start(nullptr)&&route.front().point.ObjectId==456);
    route.front().dock=true;assert(dock());
    missionPoints.clear();currentSystem=66;Tick(1/60.f,false);
    assert(!Active()&&route.empty());currentSystem=55;
    // Without base-docking permission, the final checked approach must hand off
    // to the native F2 object command, never stop at the preceding waypoint.
    Cancel();headLook=false;G_MouseFlightLocked=false;mouseButtons=0;
    for(unsigned type:{0x100u,0x20u,0x40u,0x800u,0x80u}) for(int autoDock:{0,1}){
        IObjRW destination;destination.id=321;destination.type=type;
        objects={&destination};hull.target=&destination;playerObject.selectedTarget=&destination;
        waypoints={{{30000,0,0},55,321,1}};
        route={{waypoints.front(),true,true}};leg={playerObject.position};
        state=State::Flying;issued=true;mouseOverride=replanAfterMouse=false;
        haveGoal=true;savedGoal=waypoints.front();goalConnection=connection=login;PlayerRoute::system=55;
        owner.set(&playerObject);previous=playerObject.position;
        pilot.CurrentBehaviorIndex=2;pilot.cruise=true;pilot.throttle=1;
        NavigationSettings::values[NavigationSettings::AutoDock]=autoDock;
        auto before=pilot.dockRequests;
        auto cruiseOffBefore=pilot.cruiseOff;
        Tick(1/60.f,false);
        assert(waypoints.size()==1&&waypoints.front().ObjectId==321&&playerObject.selectedTarget==&destination);
        bool const travel=type==0x40u || type==0x800u || type==0x80u;
        if(autoDock || travel){
            assert(Active()&&state==State::Docking&&pilot.CurrentBehaviorIndex==7&&pilot.dockRequests==before+1);
        }else{
            assert(!Active()&&pilot.dockRequests==before&&pilot.CurrentBehaviorIndex==2);
            assert(nativeGoto.targetMode==0&&nativeGoto.targetId==321&&nativeGoto.stopRange==100);
            assert(pilot.cruise&&pilot.throttle==1&&rebuildOnStart&&pilot.cruiseOff==cruiseOffBefore);
        }
        Cancel();
    }
    objects.clear();hull.target=nullptr;haveGoal=rebuildOnStart=false;
    NavigationSettings::values[NavigationSettings::Autopilot]=0;
    assert(!Start(nullptr)&&!Active()); // Native F2 gets control back.
    NavigationSettings::values[NavigationSettings::Autopilot]=1;
    assert(Start(nullptr)&&Active());
    pilot.cruise=true;pilot.throttle=1;
    NavigationSettings::values[NavigationSettings::Autopilot]=0;
    Tick(1/60.f,false);
    assert(!Active()&&pilot.cruise&&pilot.throttle==1); // Applying settings does not brake.
    CheckMapRestart();
    puts("PASS: NNPath snapshot/replacement/lane/jump; native single-object F2; waypoint edits, docking, mouse resume, cruise, replans and stale-response cancellation.");
}
'''
(OUT / 'check.cpp').write_text('#include "' + (CLIENT / 'route_geometry.h').as_posix() + '"\n'
                               + stub + production + checks)
vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.51.36231')
sdk = Path('C:/Program Files (x86)/Windows Kits/10')
version = '10.0.26100.0'
env = dict(os.environ)
env['INCLUDE'] = ';'.join(map(str, [vc / 'include'] + [sdk / 'Include' / version / x for x in ('ucrt', 'shared', 'um')]))
env['LIB'] = ';'.join(map(str, [vc / 'lib/x86'] + [sdk / 'Lib' / version / x / 'x86' for x in ('ucrt', 'um')]))
subprocess.run([str(vc / 'bin/Hostx64/x86/cl.exe'), '/nologo', '/std:c++17', '/W4', '/WX',
                '/EHsc', '/MT', 'check.cpp', '/Fecheck.exe'], cwd=OUT, env=env, check=True)
subprocess.run([str(OUT / 'check.exe')], cwd=OUT, check=True)
