#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <vector>
#include "solar_nebula_transition.h"
#define FREELANCER_RP9

double now=0;
float length=0,immersion=0,fadeSeconds=3,volumeScale=1,burn=.5f,haloSize=1.5f;
bool blocked=false,replaceOverlay=false,controllerPresent=true,burnEnabled=true;
unsigned samples=0,notes=0;int phase=0;
bool depth=true,cull=true;int depthWrite=1;
constexpr int kWin3DCullFace=1,kWin3DDepthTest=2;
constexpr float kPi=3.14159274f;
void Win3DDisable(int k){if(k==kWin3DDepthTest)depth=false;if(k==kWin3DCullFace)cull=false;}
void Win3DEnable(int k){if(k==kWin3DDepthTest)depth=true;if(k==kWin3DCullFace)cull=true;}
void Win3DSetDepthWrite(int v){depthWrite=v;}
struct Vector {float x=0,y=0,z=100000;};
struct OwnerType {Vector position;Vector const& get_position(){return position;}} owner;
struct ICamera {
 float ZNear=1,ZFar=20000;
 float position[3]={};float orientation[9]={1,0,0,0,1,0,0,0,1};
 float const* GetPosition(){return position;}float const* GetOrientation(){return orientation;}
 float GetZNear(){return ZNear;}float GetZFar(){return ZFar;}
};
struct FSpaceCamera : ICamera {};
ICamera* AsCamera(FSpaceCamera* p){return p;}
void Win3DApplyCamera(ICamera*){}
struct FNebulaEffect {
 float GetFloat294(){return immersion;}float GetFloat2C4(){return burn;}float GetFloat2C8(){return haloSize;}
} controller;
void* GetSpaceFieldController(){return controllerPresent?&controller:nullptr;}
int GetSpaceFieldEnclosure(){return controllerPresent && immersion>0 ? (immersion>=1?2:1):0;}
float NomadConfigFloat(char const*,char const*,float){return fadeSeconds;}
int NomadConfigInt(char const*,char const*,int){return burnEnabled?1:0;}
double GetClientElapsedTime(){return now;}
bool StarSysNebulaSegmentHits(float const*,float const*){return blocked;}
namespace NebulaVolume {
 float SegmentNebulaLength(float const*,float const*,float){++samples;return length;}
 bool ReplacesFogOverlay(FNebulaEffect*){return replaceOverlay;}
 float SunLightScale(float const*){return volumeScale;}
 bool IsFrameActive(){return volumeScale>=0;}
 float SunEdgeHaloStrength(){return 0;}
 void NoteStarGlow(float const*,float,float){++notes;}
}
struct FStarGlowDesc {float Scale=1;unsigned Field48=1;};
FStarGlowDesc glow,disc;
int G_StarBillboardEnabled=1;
float SolarAliveAmount(){return 0;}
float SolarWobble(double,float,float){return 0;}
template<class T>float SolarPhase(T*){return 0;}
struct CObject {bool is_shield_part(int){return false;}};
CObject* SunRayOwnerObject(void*){return nullptr;}
void* GetPlayerObjRW(){return nullptr;}
bool IsFirstPersonCameraCurrent(){return false;}
unsigned StarSysGetActiveSystemId(){return 1;}
bool SolarHitOnSegment(Vector const&,Vector const&,Vector const&){return false;}
namespace PhySys {
 struct RayHit {CObject* Object=nullptr;Vector Point;int PartId=0;};
 int FindRayCollisions(unsigned,Vector const&,Vector const&,RayHit*,int){return 0;}
}
struct Event {bool Disc;int Phase;float Weight,Scale;};
std::vector<Event> events;
void Record(FStarGlowDesc* d,float alpha,float scale){
 assert(!depthWrite);assert(depth==(phase==3));
 events.push_back({d==&disc,phase,alpha,scale});
}
