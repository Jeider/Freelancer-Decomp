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
struct FContentPlayerState {
    unsigned PlayerId=1;BaseRecord base;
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
TestPath* GetDataPath(){return dataAvailable?&testPath:nullptr;}
namespace Player {
int GetBase(unsigned id,unsigned& base){assert(id==player.PlayerId);base=player.base.BaseId;return 0;}
}
}
struct RouteRuntime {
    CargoRoute::Config config;
    CargoRoute::State saved;
    bool configured=false,attempted=false,restoreControl=false;
    unsigned owner=0;
} runtime;
RouteRuntime& routeRuntime(){return runtime;}
void routeReset(){runtime=RouteRuntime();}
void clearYard(){}
struct T {Vector p;};
bool routeFrame(CargoRoute::Port const&,T&){return false;}
Vector routeVector(std::array<float,3> const& p){return {p[0],p[1],p[2]};}
Vector native(Vector p){return p;}
std::string rejectedSave;
int routeDispatch(CargoRoute::Packet& p);
bool request(CargoRoute::Packet& p){return bridgeAvailable && routeDispatch(p);}
#include "vendor_route.inc"

struct FMissionScript {
    unsigned ControllerId,PlayerId;
    bool bPendingDestroy=false;
    FMissionScript(unsigned const* id,FStoryMissionCreateParms const* params):ControllerId(*id),PlayerId(params->PlayerId){}
    struct Title {
        unsigned id=0;
        void begin_mad_lib(unsigned value){id=value;}
        void end_mad_lib(){}
    } Field_0x50;
    int Reward=0;
};
unsigned routePlayer=0;
bool restoring=false;
struct RouteMission* mission=nullptr;
struct RouteMission:FMissionScript {
    unsigned title=0;
    bool ready=false;
    void detach(){ready=false;bPendingDestroy=true;}
    #include "vendor_constructor.inc"
};
#include "vendor_cancel.inc"
std::unique_ptr<RouteMission> issued;
namespace pub {namespace Controller {
enum {ABOVE_NORMAL};enum class EMessage {MissionStart};
unsigned Create(char const*,char const* kind,FStoryMissionCreateParms* params,int){
    ++creates;
    picked=G_PendingCourierWagons;
    createdKind=kind;
    if(createFails)return 0;
    unsigned id=777;
    if(createdKind=="CargoRoute"){
        issued=std::make_unique<RouteMission>(&id,params);
        assert(issued->ready && routePlayer==player.PlayerId && mission==issued.get());
        assert(issued->Field_0x50.id==runtime.config.title);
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
void _SendMessage(unsigned,EMessage,void const*){
    ++messages;if(startFails)controller=0;if(endConversation)G_Spoken.clear();
}
}}
