// Engine-boundary adapters. Decisions/parsers are extracted from production.
#define NOMINMAX
#include <windows.h>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cctype>
#include <memory>
#include <set>
#include <map>
#include <unordered_map>
#include <limits>
#include "common_archetype.h"
#include "common_misc.h"
#include "cargo_route_config.h"
#include "cargo_route_history.h"
#include "cargo_route_bridge.h"
#include "cargo_route_ids.h"
#include "train_courier_state.h"
#include "ship_parking.h"
#include "rpg_fragment_rotation.h"
using namespace TrainCourier;
struct BeamFixture:Archetype::Munition {static void DisableMesh(){BEAM_ARCH_INDEX=0;}};
void __cdecl Dump(int,char const*,...) {}
std::string dataRoot, missingFile, unknownBase;
std::map<std::string, std::string> overrides;
std::set<std::string> bases, systems, factions;
std::string lower(std::string s) { for(char& c:s)c=char(tolower((unsigned char)c));return s; }
bool OpenContentDataIni(char const* path,INI_Reader* r){
    std::string name=lower(path);std::replace(name.begin(),name.end(),'\\','/');
    r->close();if(name==missingFile)return false;
    auto it=overrides.find(name);
    if(it!=overrides.end())return r->open_memory(it->second.data(),unsigned(it->second.size()));
    return r->open((dataRoot+"/"+name).c_str(),false);
}
char const* NomadLegacyVoice(){return "ru";}
float attitude=.9f;int repError=0, attitudeError=0;unsigned queriedFaction=0;
namespace pub {
int GetBaseID(unsigned& id,char const* s){id=bases.count(lower(s)) && lower(s)!=unknownBase?CreateID(s):0;return id?0:-4;}
int GetSystemID(unsigned& id,char const* s){id=systems.count(lower(s))?CreateID(s):0;return id?0:-2;}
namespace Reputation {
int GetReputationGroup(unsigned& id,char const* s){id=factions.count(lower(s))?CreateID(s):0;return id?0:-2;}
int GetReputation(int,unsigned faction,float& out){queriedFaction=faction;out=attitude;return attitudeError;}
}
namespace Player {int GetRep(unsigned,int& out){out=10;return repError;}}
}
struct BaseRecord {unsigned BaseId=0;};
struct FStoryMissionCreateParms {unsigned PlayerId=0;void* StoryEvents=nullptr;};
unsigned controller=0, creates=0, picked=0, messages=0;
bool hasPlayer=true, hasBase=true, createFails=false, joinFails=false, startFails=false, endConversation=false;
std::string createdKind;
struct FSystemInfo {unsigned SystemId=0;};
struct FContentPlayerState {
    unsigned PlayerId=1;BaseRecord base;
    void* ShipObject=nullptr;
    FSystemInfo system;
    FSystemInfo* GetSystemRecord(){return &system;}
    unsigned GetGroupLiveMission(){return controller;}
    BaseRecord* GetBaseRecord(){return hasBase?&base:nullptr;}
    void JoinMissionAsGroup(unsigned id,unsigned,ID_String*,bool,unsigned){if(!joinFails)controller=id;}
} player;
FContentPlayerState* FindContentPlayerState(unsigned){return hasPlayer?&player:nullptr;}
char G_PendingScript[260]{};unsigned G_PendingCourierWagons=0;
// Only engine boundaries are supplied here. Route selection, configuration,
// the mission constructor and both commands run the production implementations.
struct TestPath {
    void GetFileSysPath(char* path,unsigned size){strcpy_s(path,size,dataRoot.c_str());}
} testPath;
bool dataAvailable=true,bridgeAvailable=true;
namespace pub {
namespace Controller {enum class EMessage {MissionStart,Heartbeat,PlayerSave,PlayerLoad,AbortMission,SpaceEnter};}
TestPath* GetDataPath(){return dataAvailable?&testPath:nullptr;}
namespace Player {
int GetShip(unsigned,unsigned& id){id=0;return 0;}
int GetBase(unsigned id,unsigned& base){assert(id==player.PlayerId);base=player.base.BaseId;return 0;}
}
}
struct RouteRuntime {
    CargoRoute::Config config;
    CargoRoute::State saved;
    CargoRoute::History history;
    CargoRoute::Port issuingPoint;
    std::string snapshot;
    std::vector<unsigned> boxes,preparedSources,alternatives;
    bool configured=false,restoreControl=false;
    unsigned owner=0;
} runtime;
RouteRuntime& routeRuntime(){return runtime;}
void routeReset(){runtime=RouteRuntime();}
void clearYard(){}
void routeRestoreOriginals(){}
struct T {Vector p;};
bool routeFrame(CargoRoute::Port const&,T&){return false;}
Vector routeVector(std::array<float,3> const& p){return {p[0],p[1],p[2]};}
Vector native(Vector p){return p;}
std::string rejectedSave;
int routeDispatch(CargoRoute::Packet& p);
bool request(CargoRoute::Packet& p);
#include "vendor_route.inc"
bool request(CargoRoute::Packet& p){
    if(!bridgeAvailable)return false;
    if(p.command==CargoRoute::Command::Query && runtime.owner==p.player){
        routeDescribe(p);
        return true;
    }
    return routeDispatch(p);
}

struct FMissionScript;
struct FMissionNnPath {
    FMissionScript* Mission=nullptr;
    unsigned SystemId=0,TravelIds=0,TargetIds=0,State=0,bActive=0;
    Vector Position{};
    std::string Label;
    void Reset(){bActive=State=0;}
};
struct FNNObjectiveNavMarker {
    int Ids=0;
    int bHidden=1;
    struct {unsigned Type=1;} Objective;
    struct {unsigned Data[5]{};} Marker;
};
struct FMissionScript {
    unsigned ControllerId,PlayerId;
    bool bPendingDestroy=false;
    FMissionScript(unsigned const* id,FStoryMissionCreateParms const* params):ControllerId(*id),PlayerId(params->PlayerId){}
    struct Title {
        unsigned MadLibId=0;
        void begin_mad_lib(unsigned value){MadLibId=value;}
        void end_mad_lib(){}
    } Field_0x50,Field_0x68;
    int Reward=0;
    FContentPlayerState* PlayerState=&player;
    FMissionNnPath NnPath;
    unsigned notifications=0,spacePaths=0;
    struct {
        FNNObjectiveNavMarker goal;
        bool present=false;
        FNNObjectiveNavMarker* GetFront(){return present?&goal:nullptr;}
        FNNObjectiveNavMarker* Add(unsigned type,FMissionScript*){
            assert(type==2 && !present);
            present=true;goal={};return &goal;
        }
    } Objectives;
    void RenumberObjectives(unsigned id){assert(id==PlayerId && Objectives.present);++notifications;}
    void ClearObjectives(){Objectives.present=false;}
    FMissionScript* GetOrCreatePlayer(unsigned id){assert(id==PlayerId);return this;}
    virtual void HandleMissionMessage(pub::Controller::EMessage message,void const* data){
        if(message==pub::Controller::EMessage::SpaceEnter && static_cast<unsigned const*>(data)[1]==PlayerId){
            assert(NnPath.bActive && !Objectives.present);
            ++spacePaths;
        }
    }
};
constexpr unsigned GNagIdMask=0x3fffffff;
struct ActNnPath {
    FMissionScript* Mission;
    unsigned SystemId=0,TravelIds=0,TargetIds=0;
    Vector Position{};
    struct {int Length=0;char Data[1]{};} Label;
    explicit ActNnPath(FMissionScript* m):Mission(m){}
    bool Execute();
};
#include "vendor_nnpath.inc"
unsigned routePlayer=0;
bool restoring=false;
struct RouteMission* mission=nullptr;
struct RouteMission:FMissionScript {
    unsigned lastStage=unsigned(-1),objectiveObject=0;
    void OnMissionFail(){assert(false);}
    bool ready=false;
    void detach(){ready=false;bPendingDestroy=true;}
    #include "vendor_constructor.inc"
};
#include "vendor_cancel.inc"
std::unique_ptr<RouteMission> issued;
namespace pub {namespace Controller {
enum {ABOVE_NORMAL};
unsigned Create(char const*,char const* kind,FStoryMissionCreateParms* params,int){
    ++creates;
    picked=G_PendingCourierWagons;
    createdKind=kind;
    if(createFails)return 0;
    unsigned id=777;
    if(createdKind=="CargoRoute"){
        issued=std::make_unique<RouteMission>(&id,params);
        assert(issued->ready && routePlayer==player.PlayerId && mission==issued.get());
        assert(issued->Field_0x50.MadLibId==CargoRouteIds::Contract);
        assert(issued->Field_0x68.MadLibId==CargoRouteIds::ChooseContract);
    }
    return id;
}
void _SendMessage(unsigned,EMessage,void const*);
}}
// BEGIN DIALOG BOUNDARIES
std::unordered_map<unsigned,Dialog> G_Dialogs;
std::unordered_map<unsigned,SpokenConversation> G_Spoken;
std::unordered_map<std::string,RpgFragmentRotation> G_Rotation;
std::unordered_map<unsigned,ParkingConversation> G_ParkingConversations;
void RpgDialogEndSession(unsigned id){G_Spoken.erase(id);}
int ParkingStatus(unsigned,Dialog const&,ShipParkingStatus&){assert(false);return ParkingInvalid;}
unsigned ParkingResultNode(int){assert(false);return 0;}
namespace pub {namespace Controller {
void _SendMessage(unsigned id,EMessage message,void const* data){
    ++messages;
    if(startFails)controller=0;
    else if(issued){
        assert(id==controller && message==EMessage::MissionStart && !G_Spoken.empty());
        issued->HandleMissionMessage(message,data);
    }
    if(endConversation)G_Spoken.clear();
}
}}
