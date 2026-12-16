// Common.dll builds the actual FmtStr tree. Capture only the outgoing communications.
#include "cargo_route_dispatch.h"
#include "cargo_route_ids.h"
#include "common_text.h"
#include "common_tstring.h"
#include <cstring>

struct FBestPathWaypoint {FmtStr Marker; unsigned Field_0x18=0;};
struct FBestPath {std::vector<FBestPathWaypoint> Waypoints; FmtStr Text;};
std::map<unsigned,FBestPath> G_BestPaths;
int G_bNavMapRouteChanged=0,G_bHudContactListRefreshRequested=0;
int clears=0,stars=0;
void ResetPlayerWaypointsRetail(){++clears;}
int BestPathGetWaypointCount(){return int(G_BestPaths.begin()->second.Waypoints.size());}
FBestPathWaypoint* BestPathGetWaypoint(int i){return &G_BestPaths.begin()->second.Waypoints[i];}
void StoryStarReset(){++stars;}
void StoryStarAddHistory(FmtStr*){++stars;}
void StoryStarPushPending(FmtStr*){++stars;}

struct Costume {unsigned PartIds[13];};
enum class MissionMessageType {};
char const* language="ru";
char const* NomadLegacyVoice() {return language;}
unsigned silent=0, speaker=0;
std::vector<unsigned> clips;
float FindVoiceLineDuration(unsigned*,unsigned* clip) {return *clip==silent?-1.f:1.f;}
FmtStr caption;
namespace pub {
int TranslateGoodToMsgIdPrefix(unsigned id,TString<64>& result) {
    if(id==Archetype::ore.id)strcpy_s(result.Data,"gcs_gen_commodity_comm_roid_niobium");
    else if(id==Archetype::consumer.id)strcpy_s(result.Data,"gcs_gen_commodity_comm_basic_consumer");
    else return -1;
    return 0;
}
namespace Player {
void DisplayMissionMessage(unsigned,FmtStr const& text,MissionMessageType,bool) {
    caption=text;
    clips.clear();
}
}
namespace SpaceObj {
int SendComm(unsigned,unsigned ship,unsigned voice,Costume*,unsigned,unsigned* ids,unsigned count,int,float,bool broadcast) {
    assert(ship && !broadcast);
    clips.assign(ids,ids+count);
    speaker=voice;
    return 0;
}
}
}
