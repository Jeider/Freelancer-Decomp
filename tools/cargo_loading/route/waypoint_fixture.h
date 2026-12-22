// Only the space database, ship and HUD commands are synthetic.
struct Vector {float x,y,z;};
struct FSystemInfo {unsigned SystemId;};
struct Ship {
    Ship* ShipObject=this;
    void GetPosition(Vector* p){*p={10,0,20};}
} ship;
Ship* PlayerState=&ship;
Ship* FindContentPlayerState(unsigned){return PlayerState;}
struct MissionInfo {unsigned PlayerId=1;} mission;
struct FMissionObjective {
    int Ids=0;
    MissionInfo* Mission=&mission;
    Ship* PlayerState=&ship;
    struct {unsigned Type; FmtStr Description;} Objective;
    int GetType(){return 5;}
};
struct FNNObjectiveType5:FMissionObjective {
    int RepInstance=-1;
    unsigned SystemId=0;
    FmtStr::NavMarker Marker;
};
struct FNNObjectiveNavMarker:FMissionObjective {
    FmtStr::NavMarker Marker;
    bool BuildDescription();
};
struct FMissionObjectiveList {
    std::list<FMissionObjective*> Objectives;
    void EraseRange(decltype(Objectives)::iterator first,decltype(Objectives)::iterator last) {
        while(first!=last) {
            delete static_cast<FNNObjectiveType5*>(*first);
            first=Objectives.erase(first);
        }
    }
    void Clear(){EraseRange(Objectives.begin(),Objectives.end());}
};
struct {
    unsigned SystemId=1;
    Vector Position={11,0,22};
    FMissionObjectiveList Objectives;
} NnPath;
bool CreateMissionObjective(int type,void*,FMissionObjective** result) {
    assert(type==5);*result=new FNNObjectiveType5;return true;
}
int GetConnectionGotoSystem(unsigned,unsigned,unsigned*){return -1;}
namespace pub::SpaceObj {
unsigned liveSystem=0;
bool hasRep=false;
int GetSystem(unsigned,unsigned& system){system=liveSystem;return system?0:-1;}
int GetRep(unsigned id,int& rep) {
    if(!hasRep)return -1;
    rep=int(id)+1000;return 0;
}
}

struct IObjRW {
    unsigned id;
    Vector pos;
    IObjRW* target=nullptr;
    unsigned get_id(){return id;}
    Vector get_position(){return pos;}
    void get_target(IObjRW*& obj){obj=target;}
} terminal{47,NnPath.Position}, marker{99}, player{1};
bool streamed=false;
IObjRW* ClientObjDb_FindEqObjByVibeId(unsigned rep,int) {
    return streamed && rep==terminal.id+1000 ? &terminal : nullptr;
}
IObjRW* ResolveBaseObject(unsigned){return nullptr;}
unsigned GetPlayerStarSystemIdRetail(){return 1;}
IObjRW *Player=&player, *Waypoint=nullptr;
IObjRW* WatchedObjRw(IObjRW* obj){return obj;}
void ReleaseWaypointObject(IObjRW*& obj){obj=nullptr;}
unsigned selected=0;
void SendTargetCommand(unsigned id){selected=id;}
int bActive=0,bUser=0,Index=0,Id=0;
constexpr float kBestPathMatchSq=16;
struct PlayerMarker {int AutoId=0;} manual;
int GetPlayerWaypointCountRetail(){return 1;}
PlayerMarker* GetPlayerWaypointRetail(int){return &manual;}
struct Hud {
    void SetWaypoint(Vector* pos,bool user,int index,int id) {
        bActive=1;bUser=user;Index=index;Id=id;
        marker.pos=*pos;Waypoint=Player->target=&marker;
    }
} hud;
Hud* G_HudWaypoint=&hud;
