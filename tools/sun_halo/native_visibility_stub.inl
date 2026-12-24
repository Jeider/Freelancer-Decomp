#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <unordered_map>
#include <vector>
#include "solar_nebula_transition.h"
#define FREELANCER_RP9
#define FDUMP(...) ((void)0)
double now=0;
float length=0,immersion=0,fadeSeconds=3,volumeScale=1,burn=.5f,haloSize=1.5f;
bool blocked=false,replaceOverlay=false,controllerPresent=true,burnEnabled=true,projected=true;
unsigned samples=0,notes=0;int phase=0;
bool depth=true,cull=true;int depthWrite=1,depthFunc=4;
float depthMin=0,depthMax=1;
constexpr int kWin3DCullFace=1,kWin3DDepthTest=2,kWin3DFog=3,kWin3DBlend=4,kWin3DTriangleFan=5;
constexpr float kPi=3.14159274f;
using D3DRENDERSTATETYPE=int;
enum {D3DRS_FOGENABLE=10,D3DRS_FOGTABLEMODE,D3DRS_FOGVERTEXMODE,D3DRS_FOGCOLOR,D3DRS_FOGSTART,
 D3DRS_FOGEND,D3DRS_FOGDENSITY,D3DRS_ZENABLE,D3DRS_ZWRITEENABLE,D3DRS_ZFUNC,D3DCMP_LESSEQUAL};
int fogStates[7]={1,3,0,0x123456,0x3f800000,0x40000000,0x3f800000};
void Win3DDisable(int k){if(k==kWin3DDepthTest)depth=false;if(k==kWin3DCullFace)cull=false;if(k==kWin3DFog)std::fill(fogStates,fogStates+7,0);}
void Win3DEnable(int k){if(k==kWin3DDepthTest)depth=true;if(k==kWin3DCullFace)cull=true;}
void Win3DSetDepthWrite(int v){depthWrite=v;}
struct Pipe {
 void GetRenderState(int s,int* v){*v=s==D3DRS_ZENABLE?depth:s==D3DRS_ZWRITEENABLE?depthWrite:s==D3DRS_ZFUNC?depthFunc:fogStates[s-D3DRS_FOGENABLE];}
 void SetRenderState(int s,int v){if(s==D3DRS_ZFUNC)depthFunc=v;else fogStates[s-D3DRS_FOGENABLE]=v;}
 void GetDepthRange(float*a,float*b){*a=depthMin;*b=depthMax;}
 void SetDepthRange(float a,float b){depthMin=a;depthMax=b;}
} pipe;
struct Batcher {void FlushAll(unsigned){}} batcher;
namespace DALib {Pipe* Pipeline=&pipe;Batcher* MaterialBatcher=&batcher;}
struct Vector {float x=0,y=0,z=100000;};
struct OwnerType {Vector position;Vector const& get_position(){return position;}} owner;
struct ICamera {
 float ZNear=1,ZFar=20000;float position[3]={};float orientation[9]={1,0,0,0,1,0,0,0,1};
 float const* GetPosition(){return position;}float const* GetOrientation(){return orientation;}
 float GetZNear(){return ZNear;}float GetZFar(){return ZFar;}
 int viewport[4]={0,0,63,63};
 int const* GetViewport(){return viewport;}
 float GetXScaleOverNear(){return 64.0f/ZNear;}
 float projectedZ=.9f;
 unsigned char Project(float*x,float*y,float*z,float const*){*x=32;*y=32;*z=projectedZ;return projected;}
};
struct FSpaceCamera:ICamera{};
ICamera* AsCamera(FSpaceCamera*p){return p;}void Win3DApplyCamera(ICamera*){}
struct FNebulaEffect {float GetFloat294(){return immersion;}float GetFloat2C4(){return burn;}float GetFloat2C8(){return haloSize;}} controller;
void* GetSpaceFieldController(){return controllerPresent?&controller:nullptr;}
int GetSpaceFieldEnclosure(){return controllerPresent&&immersion>0?(immersion>=1?2:1):0;}
float NomadConfigFloat(char const*,char const*key,float fallback){return !strcmp(key,"sun_nebula_fade_seconds")?fadeSeconds:fallback;}
int NomadConfigInt(char const*,char const*key,int fallback){return !strcmp(key,"sun_nebula_burnthrough")?int(burnEnabled):fallback;}
double GetClientElapsedTime(){return now;}bool StarSysNebulaSegmentHits(float const*,float const*){return blocked;}
struct LightNote{float radius,alpha;};std::vector<LightNote> lightNotes;
namespace NebulaVolume {
 float SegmentNebulaLength(float const*,float const*,float){++samples;return length;}
 bool ReplacesFogOverlay(FNebulaEffect*){return replaceOverlay;}
 float SunLightScale(float const*){return volumeScale;}
 bool IsFrameActive(){return volumeScale>=0;}float SunEdgeHaloStrength(){return 0;}
 float SunNebulaHalo(float x){return x;}
 void NoteStarGlow(float const*,float r,float a){if(volumeScale<0||!(r>0)||!(a>0))return;++notes;lightNotes.push_back({r,a});}
}
struct FTexShape{float U0=0,V0=0,U1=1,V1=1;} glowShape,discShape,haloShape;
struct ShapeDB {FTexShape* Find(char const*){return &haloShape;}} G_StarSphereShapeDB;
struct FStarGlowDesc {
 unsigned ShapeLen=0;char ShapeName[32]={};float Scale=1;
 float InnerColor[3]={1,1,1},OuterColor[3]={1,1,1};float Alpha=1;
 unsigned Field44=0,Field48=0;unsigned char Field4C=0,Pad4D[3]={};
};
FStarGlowDesc glow,disc;
int G_StarBillboardEnabled=1;
float SolarAliveAmount(){return 0;}float SolarWobble(double,float,float){return 0;}
template<class T>float SolarPhase(T*){return 0;}
struct CObject {bool is_shield_part(int){return false;}};
CObject* SunRayOwnerObject(void*){return nullptr;}void* GetPlayerObjRW(){return nullptr;}
bool IsFirstPersonCameraCurrent(){return false;}unsigned StarSysGetActiveSystemId(){return 1;}
bool SolarHitOnSegment(Vector const&,Vector const&,Vector const&){return false;}
namespace PhySys {struct RayHit{CObject* Object=nullptr;Vector Point;int PartId=0;};int FindRayCollisions(unsigned,Vector const&,Vector const&,RayHit*,int){return 0;}}
void AddVec3Local(float*out,float const*a,float const*b){for(int i=0;i<3;++i)out[i]=a[i]+b[i];}
void SubVec3Local(float*out,float const*a,float const*b){for(int i=0;i<3;++i)out[i]=a[i]-b[i];}
void ScaleVec3(float*out,float const*a,float s){for(int i=0;i<3;++i)out[i]=a[i]*s;}
void* ResolveShapeTextureHandle(FTexShape const*s){return (void*)s;}
struct Event {bool Disc,Halo;int Phase,Src,Dst;float RGB[3],Alpha,Scale;bool ObjectFog;};
std::vector<Event> events;
void* texture=nullptr;int src=2,dst=4;float rgba[4]={};bool firstVertex=true;float centre[3]={};
void Win3DSetBlendFunc(int s,int d){src=s;dst=d;}
void Win3DBindTexture(void*t){texture=t;}
void Win3DBegin(int){firstVertex=true;assert(!depthWrite);assert(depth==(phase==3));}
void Win3DColor4f(float r,float g,float b,float a){rgba[0]=r;rgba[1]=g;rgba[2]=b;rgba[3]=a;}
void Win3DTexCoord2f(float,float){}
void Win3DVertex3f(float x,float y,float z){
 if(firstVertex){firstVertex=false;centre[0]=x;centre[1]=y;centre[2]=z;
  events.push_back({texture==&discShape,texture==&haloShape,phase,src,dst,{rgba[0],rgba[1],rgba[2]},rgba[3],0,fogStates[0]!=0});}
 else {float d[3]={x-centre[0],y-centre[1],z-centre[2]};events.back().Scale=std::max(events.back().Scale,std::sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]));}
}
void Win3DEnd(){}
