// Engine-boundary adapters. Decisions/parsers are extracted from production.
#define NOMINMAX
#include <windows.h>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cctype>
#include <fstream>
#include <sstream>
#include <set>
#include <map>
#include <unordered_map>
#include <limits>
#include "train_courier_state.h"
#include "ship_parking.h"
using namespace TrainCourier;
#define FDUMP(...) ((void)0)
std::string dataRoot, missingFile, unknownBase;
std::map<std::string, std::string> overrides;
std::set<std::string> bases, systems, factions;
std::string lower(std::string s) { for(char& c:s)c=char(tolower((unsigned char)c));return s; }
std::string trim(std::string s) {
    auto a=s.find_first_not_of(" \t\r\n"), b=s.find_last_not_of(" \t\r\n");
    return a==s.npos ? "" : s.substr(a,b-a+1);
}
unsigned CreateID(char const* s) {
    unsigned n=2166136261;while(*s)n=(n^tolower((unsigned char)*s++))*16777619;return n;
}
struct INI_Reader {
    std::vector<std::string> lines, values;std::string header,key,raw;size_t next=0;
    void close(){lines.clear();values.clear();next=0;}
    bool read_header(){
        while(next<lines.size()) {auto s=lines[next++];if(s[0]=='['){header=lower(s.substr(1,s.find(']')-1));return true;}}
        return false;
    }
    bool read_value(){
        while(next<lines.size()) {
            auto s=lines[next];if(s[0]=='[')return false;++next;
            auto eq=s.find('=');if(eq==s.npos)continue;
            key=lower(trim(s.substr(0,eq)));values.clear();
            raw=trim(s.substr(eq+1));std::istringstream parts(raw);std::string value;
            while(std::getline(parts,value,','))values.push_back(trim(value));
            return true;
        }return false;
    }
    bool is_header(char const* s){return header==lower(s);}
    bool is_value(char const* s){return key==lower(s);}
    char const* get_value_string(){return raw.c_str();}
    char const* get_value_string(int i){return i<int(values.size())?values[i].c_str():"";}
    bool is_value_empty(int i){return !*get_value_string(i);}
    int get_value_int(int i){return atoi(get_value_string(i));}
    float get_value_float(int i){return float(atof(get_value_string(i)));}
    bool get_value_bool(int i){return lower(get_value_string(i))=="true" || get_value_int(i)==1;}
};
bool OpenContentDataIni(char const* path,INI_Reader* r){
    std::string name=lower(path);std::replace(name.begin(),name.end(),'\\','/');
    r->close();if(name==missingFile)return false;
    std::string content;
    if(overrides.count(name))content=overrides.at(name);
    else {std::ifstream in(dataRoot+"/"+name,std::ios::binary);if(!in)return false;
          content.assign(std::istreambuf_iterator<char>(in),{});}
    std::istringstream in(content);std::string line;
    while(std::getline(in,line)) {line=trim(line.substr(0,line.find(';')));if(!line.empty())r->lines.push_back(line);}
    return true;
}
char const* PortVoice(){return "ru";}
struct Vector {float x=0,y=0,z=0;};
struct Matrix {float e[9];Matrix(float a,float b,float c,float d,float f,float g,float h,float i,float j):e{a,b,c,d,f,g,h,i,j}{}};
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
struct ID_String {void clear(){}};
struct FStoryMissionCreateParms {unsigned PlayerId=0;void* StoryEvents=nullptr;};
unsigned controller=0, creates=0, picked=0, messages=0;
bool hasPlayer=true, hasBase=true, createFails=false, joinFails=false, startFails=false, endConversation=false;
bool routeAvailable=false;
bool CargoRouteCanStart(unsigned base){return routeAvailable && base==CreateID("rh_biz_01_base");}
struct FContentPlayerState {
    unsigned PlayerId=1;BaseRecord base;
    unsigned GetGroupLiveMission(){return controller;}
    BaseRecord* GetBaseRecord(){return hasBase?&base:nullptr;}
    void JoinMissionAsGroup(unsigned id,unsigned,ID_String*,bool,unsigned){if(!joinFails)controller=id;}
} player;
FContentPlayerState* FindContentPlayerState(unsigned){return hasPlayer?&player:nullptr;}
char G_PendingScript[260]{};unsigned G_PendingCourierWagons=0;
namespace pub {namespace Controller {
enum {ABOVE_NORMAL};enum class EMessage {MissionStart};
unsigned Create(char const*,char const* kind,FStoryMissionCreateParms*,int){
    assert(!strcmp(kind,routeAvailable?"CargoRoute":"TrainCourier"));++creates;picked=G_PendingCourierWagons;return createFails?0:777;
}
void _SendMessage(unsigned,EMessage,void const*);
}}
// BEGIN DIALOG BOUNDARIES
std::unordered_map<unsigned,Dialog> G_Dialogs;
std::unordered_map<unsigned,SpokenConversation> G_Spoken;
std::unordered_map<unsigned,ParkingConversation> G_ParkingConversations;
void RpgDialogEndSession(unsigned id){G_Spoken.erase(id);}
int ParkingStatus(unsigned,Dialog const&,ShipParkingStatus&){assert(false);return ParkingInvalid;}
unsigned ParkingResultNode(int){assert(false);return 0;}
namespace pub {namespace Controller {
void _SendMessage(unsigned,EMessage,void const*){
    ++messages;if(startFails)controller=0;if(endConversation)G_Spoken.clear();
}
}}
