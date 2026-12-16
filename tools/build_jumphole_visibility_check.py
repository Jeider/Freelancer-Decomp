"""Compile production visibility helpers and extracted lifecycle code against engine mocks.

No duplicate implementation of Track/Claim/Event/Forget/BindTransit is maintained here.
The shader/GPU checker separately validates depth fades and constant uploads.
"""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src/obj/jumphole_visibility_check"
SOURCE = ROOT / "src/freelancer/Client/jumphole_visual.cpp"


def extract(text, signature):
    start = text.index(signature)
    brace = text.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = SOURCE.read_text(encoding="utf-8-sig")
    prelude = r'''
#define FREELANCER_RP9
#define FDUMP(...) ((void)0)
#include <algorithm>
#include <map>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <limits>
#include "jumphole_visibility.h"
#include "jumphole_visual_state.h"
struct Vec { float x=0,y=0,z=0; };
struct FVector { float X=0,Y=0,Z=0; };
struct Transform { struct { float E[3][3]={{1,0,0},{0,1,0},{0,0,1}}; } Rotation; Vec Translation; };
struct FTransform { struct { float D[3][3]; } Rotation; FVector Translation; };
using Vector=Vec;
struct IObjRW {
    Vec Position;
    Transform Pose;
    unsigned get_id()const{return 0;}
    Vec const& get_position(){return Position;}
    auto const& get_orientation(){return Pose.Rotation;}
    int get_physical_radius(float& radius,Vec& centre){radius=20;centre=Position;return 0;}
};
struct IBehaviorManager { bool get_docking_port(IObjRW const*&,int&){return false;} };
IBehaviorManager* GetBehaviorManager(IObjRW*){return nullptr;}
struct MockShip : IObjRW { int Field_0x158=0; };
struct FJumpShipEffect { MockShip* Ship=nullptr; float Field_0x70=0; };
struct FJumpGateEffect { float Clock=0; bool bFire=false; };
struct MockArch { void* Companion=nullptr; };
struct CObject { enum { ClassEqObj=1 }; unsigned ObjectClass=1; MockArch* Archetype=nullptr; };
struct CEqObj:CObject { float CloakPercent=0; };
float LodDistance=1000,Perf=0,FogVisibility=1;bool LodVisible=true;
namespace Archetype { float CliObjLodDistance(void*){return LodDistance;} }
struct FSpaceCamera {
    float Pos[3]={};
    int Viewport[4]={0,0,1365,767};
    float const* GetPosition(){return Pos;}
    int const* GetViewport(){return Viewport;}
    float GetHalfFovXDeg(){return 35;}
    float GetFovYDeg(){return 27.69f;}
    float GetZNear(){return 1;}
    float GetZFar(){return 20000;}
    int ProjectVec(float* p,const float* xyz){
        if(xyz[2]>=-1)return 0;
        p[0]=683-730*xyz[0]/xyz[2];
        p[1]=384+730*xyz[1]/xyz[2];
        p[2]=-xyz[2];
        return 1;
    }
};
FSpaceCamera cockpit;
FSpaceCamera* GetFirstPersonSpaceCamera(){return &cockpit;}
constexpr int GR_OK=0;
struct FRPExTexture {};
struct MockPipeline {
    FRPExTexture Depth;
    int GetSceneDepth(FRPExTexture** Out){*Out=&Depth;return GR_OK;}
    int GetExTextureSize(FRPExTexture*,unsigned long* W,unsigned long* H){*W=1366;*H=768;return GR_OK;}
    void GetDepthRange(float*,float*){}
    int GetProjection(float* p){p[0]=1.1f;p[5]=1.9f;return GR_OK;}
} Mock;
namespace RenderEx {MockPipeline* GetPipelineEx(){return &Mock;}}
namespace DALib {MockPipeline* Pipeline=&Mock;}
FSpaceCamera* AsCamera(FSpaceCamera* C){return C;}
void Win3DApplyCamera(FSpaceCamera*){}
enum { kGameOptAlchemyLod,kGameOptNebula,kGameOptObjectsGroup,kGameOptShips,kGameOptEffectsGroup,kGameOptParticles };
bool GetGameOption(int){return true;}
constexpr int kEffectTypeCount=16;
struct FEffectTypeInfo { float Priority=1,PbubbleNear=100,PbubbleFar=1000,Radius=0; } Info;
int EffectTypeIndexFromName(char const*){return 7;}
FEffectTypeInfo const* EffectTypeInfoByIndex(int){return &Info;}
float GetPerfGenericEffectPerf(){return Perf;}
bool EffectTypeLodBlend(int,FSpaceCamera*,float,float*){return LodVisible;}
struct FNebulaEffect {
    float Immersion=1;
    float ZoneExteriorFactor(float const*){return Immersion;}
} Field;
unsigned Enclosure=0;
float FieldRadius=3600;
void* GetSpaceFieldController(){return Enclosure ? &Field : nullptr;}
unsigned GetSpaceFieldEnclosure(){return Enclosure;}
float GetSpaceFieldRadiusSq(){return FieldRadius*FieldRadius;}
bool Registered=false;
namespace NebulaVolume {
    bool UsesMaterialFog(FNebulaEffect const* N){return Registered && N==&Field;}
    float LastCloudWeight=0;
    float EffectVisibility(float const*,float const*,float CloudWeight=0){
        LastCloudWeight=CloudWeight;
        return FogVisibility;
    }
}
struct FClientGameobj {
    int ManagerKind=2; unsigned Type=0x800,Id=1; int TypeStatus=0;
    int get_type(unsigned& T){T=Type;return TypeStatus;}
    unsigned get_id(){return Id;}
};
struct FClientSolarGameobj : FClientGameobj {
    void* Field_0x204=nullptr; Transform World;
    CEqObj Object;CObject const* cobject()const{return &Object;}
    unsigned HostField=0;
    unsigned Slot18c(unsigned*){return HostField;}
    Transform const& get_transform(){return World;}
};
unsigned CreateID(char const* s){unsigned h=2166136261u;while(*s)h=(h^unsigned(*s++))*16777619u;return h;}
struct INI_Reader {
    char const* Key;
    char const* Text=nullptr;
    unsigned Count=1;
    float Values[3]={};
    char const* get_name_ptr(){return Key;}
    char const* get_value_string(unsigned){return Text;}
    unsigned get_num_parameters(){return Count;}
    bool is_value_empty(unsigned i){return i>=Count;}
    float get_value_float(unsigned i){return Values[i];}
};
bool Enabled=true,ResourcesReady=true;int ReadyCalls=0;
int CloudPercent=-1;
int NomadConfigInt(char const*,char const* key,int fallback){
    if(!strcmp(key,"jumphole_visual")) return Enabled;
    if(!strcmp(key,"jumphole_cloud_percent") && CloudPercent!=-1) return CloudPercent;
    return fallback;
}
bool Ready(){++ReadyCalls;return ResourcesReady;}
struct FEffectArch { int EffectType=7; };
FEffectArch const* FindEffectArch(unsigned const*){static FEffectArch A;return &A;}
void* Player=nullptr;void* GetPlayerObjRW(){return Player;}
void Check(bool Good,char const* Message){printf("%s: %s\n",Good?"PASS":"FAIL",Message);if(!Good)std::exit(2);}
bool Near(float A,float B){return std::fabs(A-B)<.0001f;}
'''
    state = extract(source, "struct FExteriorPalette") + ";\n"
    state += extract(source, "struct FState") + ";\n"
    globals_ = r'''
std::map<FClientSolarGameobj*,FState> G_States;
std::map<unsigned,FExteriorPalette> G_ExteriorPalettes;
std::map<unsigned,FExteriorPalette> G_ExteriorStyles;
FJumpShipEffect const* G_Transit=nullptr;float G_TransitTime=0;
float G_TransitPull=0,LastHull[48]={};
int HullDraws=0,G_OpticsShip=1;
bool DrawOptics(FSpaceCamera*,int program,float const* p){
    if(program!=G_OpticsShip)return false;
    ++HullDraws;std::copy(p,p+48,LastHull);return true;
}
void LogTransitFailure(char const*){std::exit(3);}
float G_TransitPalette[4]={1,1,1,0};bool G_TransitLogged=false;
void ResolvePalette(FState& S){S.PaletteReady=true;} // palette resolution is separately tested below
'''
    signatures = ["bool ReadExteriorValue(", "FExteriorPalette ExteriorPalette(", "bool Eligible(", "FState& Track(", "bool Claim(", "float WorldVisibility(", "bool OpticsConstants(",
                  "void JumpHoleVisualReadValue(",
                  "float PlayerHullPull(", "void PlayerHullConstants(",
                  "bool JumpHoleVisualReplaceAttached(", "bool JumpHoleVisualReplaceActivation(",
                  "void JumpHoleVisualTick(", "void JumpHoleVisualEvent(", "void JumpHoleVisualForget(",
                  "void JumpHoleVisualBindTransit(", "void JumpHoleVisualForgetTransit(",
                  "void JumpHoleVisualDrawHull("]
    tests = r'''
int main(){
    Check(JumpHoleRangeVisibility(900,1000)==1 && Near(JumpHoleRangeVisibility(950,1000),.5f) && JumpHoleRangeVisibility(1000,1000)==0 && JumpHoleRangeVisibility(1100,1000)==0,"authored range fades only in last tenth and never extends limit");
    Check(JumpHoleRangeVisibility(1,0)==0 && JumpHoleRangeVisibility(NAN,1000)==0 && JumpHoleRangeVisibility(1,INFINITY)==0,"invalid visibility input is culled");
    Check(JumpHolePbubbleLimit(100,1000,0)==1000 && JumpHolePbubbleLimit(100,1000,1)==100 && JumpHolePbubbleLimit(100,1000,2)==100 && JumpHolePbubbleLimit(100,1000,-1)==1000,"pbubble follows performance and clamps its endpoints");
    Check(JumpHoleRangeVisibility(100,JumpHolePbubbleLimit(100,1000,1))==0,"pbubble endpoint contributes exactly zero visibility");
    float hue[3]={.2f,.8f,.4f},out[4]={};Check(JumpHolePaletteMultiplier(hue,out),"finite authored palette accepted");
    Check(out[1]>out[0] && out[1]>out[2] && out[3]==0,"green authored hue stays dominant with finite shadow floor");
    float scaled[3]={2,8,4},other[4];JumpHolePaletteMultiplier(scaled,other);Check(Near(out[0],other[0])&&Near(out[1],other[1])&&Near(out[2],other[2]),"palette is exposure-scale invariant");
    float black[3]={},bad[3]={NAN,1,1};Check(!JumpHolePaletteMultiplier(black,out)&&!JumpHolePaletteMultiplier(bad,out),"black and nonfinite palettes reject without poisoning output");
    FClientSolarGameobj A,B;A.Id=11;B.Id=22;A.World.Translation.x=100;B.World.Translation.x=-200;
    Check(Claim(&A)&&Claim(&B)&&G_States.size()==2,"two different real holes can independently claim shared GPU resources");
    unsigned green=CreateID("gf_wormhole_green"),red=CreateID("gf_wormhole_red");
    G_ExteriorPalettes[green]={{.2f,.78f,.1f},{.97f,.4f,.3f}};
    Check(JumpHoleVisualReplaceAttached(&A,green)&&JumpHoleVisualReplaceAttached(&B,red),"independent idle effects");
    for(auto effect:{"gf_wormsparks","hole_center","gf_hole_01","gf_hole_active_01"})
        JumpHoleVisualReplaceAttached(&A,CreateID(effect));
    auto palette=ExteriorPalette(G_States[&A]);
    Check(palette.Base[1]==.78f&&palette.Vortex[0]==.97f&&G_States[&B].ExteriorEffect==red,"companions preserve each hole's two colours");
    Check(ExteriorPalette(G_States[&B]).Base[2]==1,"missing palette uses built-in colours");
    G_ExteriorPalettes[CreateID("gf_wormhole_01")]={{.2f,.4f,.84f}};
    Check(ExteriorPalette(G_States[&B]).Base[2]==.84f,"missing variant uses configured standard colours");
    FClientSolarGameobj styled;
    auto& style=G_ExteriorStyles[CreateID("edge")];
    INI_Reader tint={"vortex_color",nullptr,3,{36,235,222}};
    Check(ReadExteriorValue(tint,tint.Key,style),"style reads RGB from the hand-authored palette");
    style.Dust=.7f;
    style.Refraction=.4f;
    INI_Reader name={"jumphole_style","edge"};
    INI_Reader blackBase={"jumphole_base_color",nullptr,3,{0,0,0}};
    JumpHoleVisualReadValue(&styled,blackBase);
    JumpHoleVisualReadValue(&styled,name);
    auto& settings=G_States.at(&styled);
    Check(settings.HasIdle && settings.Claimed,"explicit object style works without an FX attachment");
    JumpHoleVisualReplaceAttached(&styled,green);
    auto selected=ExteriorPalette(settings);
    Check(selected.Base[1]==0 && Near(selected.Vortex[1],235/255.f) && selected.Dust==.7f &&
          selected.Refraction==.4f,"per-field priority survives a later FX attachment");
    Check(ExteriorPalette(G_States[&A]).Dust==1 && ExteriorPalette(G_States[&A]).Base[1]==.78f,
          "holes sharing a loadout keep separate overrides");
    INI_Reader off={"jumphole_refraction",nullptr,1,{0}};
    INI_Reader dust={"jumphole_dust",nullptr,1,{0}};
    INI_Reader custom={"jumphole_vortex_color",nullptr,3,{8,16,24}};
    JumpHoleVisualReadValue(&styled,off);
    JumpHoleVisualReadValue(&styled,dust);
    JumpHoleVisualReadValue(&styled,custom);
    Check(PlayerHullPull({0,0,0},settings)==0 && ExteriorPalette(settings).Dust==0 &&
          Near(ExteriorPalette(settings).Vortex[2],24/255.f),"explicit zero disables pull and dust");
    custom.Count=2;
    custom.Values[0]=255;
    JumpHoleVisualReadValue(&styled,custom);
    Check(Near(ExteriorPalette(settings).Vortex[0],8/255.f),"incomplete colour leaves the previous RGB intact");
    JumpHoleVisualForget(&styled);
    name.Text="not_registered";
    JumpHoleVisualReplaceAttached(&styled,green);
    JumpHoleVisualReadValue(&styled,name);
    Check(ExteriorPalette(G_States.at(&styled)).Base[1]==.78f,"unrecognised style falls back to FX");
    JumpHoleVisualForget(&styled);
    styled.Type=0x40;
    JumpHoleVisualReadValue(&styled,name);
    Check(!G_States.count(&styled),"jump gate ignores jumphole object keys");
    int calls=ReadyCalls;Check(Claim(&A)&&ReadyCalls==calls,"duplicate claim does not restart state or resource readiness");
    JumpHoleVisualEvent(&A,0);G_States[&A].Phase.Tick(.4f);
    Check(G_States[&A].Phase.Opening>0&&G_States[&B].Phase.Opening==0&&G_States[&B].Phase.Time==0,"opening and clocks do not leak between holes");
    A.World.Translation.x=333;A.World.Rotation.E[0][0]=0;A.World.Rotation.E[0][1]=-1;JumpHoleVisualTick(&A,.1f);
    Check(G_States[&A].World.Translation.X==333&&G_States[&A].World.Rotation.D[0][1]==-1&&G_States[&B].World.Translation.X==-200&&G_States[&B].World.Rotation.D[0][0]==1,"live spinning transform updates only the ticked host");
    B.World.Translation.x=-444;JumpHoleVisualTick(&B,.1f);Check(G_States[&B].World.Translation.X==-444&&G_States[&A].World.Translation.X==333,"second host updates independently");A.World.Translation.x=100;
    JumpHoleVisualEvent(&B,0);JumpHoleVisualEvent(&A,2);Check(G_States[&A].Phase.Target==0&&G_States[&B].Phase.Target==1,"closing one hole leaves another opening");
    G_States[&A].Palette[0]=.3f;G_States[&A].Phase.Time=17;
    MockShip ship;Player=static_cast<IObjRW*>(&ship);FJumpShipEffect transit;transit.Ship=&ship;
    FSpaceCamera camera;
    ship.Position={0,0,-90};
    G_States[&A].World.Translation={200,0,-90};
    JumpHoleVisualDrawHull(&camera,nullptr);
    float entry=JumpHoleHullStrength(200);
    Check(HullDraws==1 && Near(-LastHull[43],entry) && LastHull[0]==17,"last exterior frame captures strength and phase");
    JumpHoleVisualBindTransit(&transit,&A);G_States[&A].Palette[0]=2;
    JumpHoleVisualForget(&A);Check(G_States.size()==1&&G_States.count(&B)&&G_States[&B].Phase.Target==1,"deleting one hole preserves the other instance");
    Check(G_Transit==&transit&&G_TransitPalette[0]==.3f&&G_TransitTime==17,"transit palette and clock snapshot survive source mutation and deletion");
    ship.Field_0x158=1;
    ship.Position={0,0,-90};
    JumpHoleVisualDrawHull(&camera,nullptr);
    Check(HullDraws==2 && Near(-LastHull[43],entry) && LastHull[0]==17,"zero-duration launch keeps the last bend");
    ship.Field_0x158=2;
    JumpHoleVisualDrawHull(&camera,&transit);
    Check(HullDraws==3 && Near(-LastHull[43],entry) && LastHull[0]==17,"first tunnel frame matches the exterior");
    transit.Field_0x70=.8f;
    JumpHoleVisualDrawHull(&camera,&transit);
    Check(HullDraws==4 && LastHull[43]<0 && -LastHull[43]<entry && Near(LastHull[0],17.8f),"the bend continues and releases in flight");
    transit.Field_0x70=JumpHoleIngressDuration;
    JumpHoleVisualDrawHull(&camera,&transit);
    transit.Field_0x70=0;
    JumpHoleVisualDrawHull(&cockpit,&transit);
    FJumpShipEffect gate;gate.Ship=&ship;
    JumpHoleVisualDrawHull(&camera,&gate);
    ship.Field_0x158=3;
    JumpHoleVisualDrawHull(&camera,&transit);
    Check(HullDraws==4,"no late pulse, cockpit, jump gate or arrival warp");
    ship.Field_0x158=0;
    FJumpShipEffect different;JumpHoleVisualForgetTransit(&different);Check(G_Transit==&transit,"unrelated transit deletion preserves active snapshot");JumpHoleVisualForgetTransit(&transit);Check(!G_Transit,"matching transit deletion clears pointer");
    Check(Track(&A).Phase.Time==0&&Track(&A).World.Translation.X==100,"pointer reuse after Forget starts fresh state");
    float view[3]={0,0,-50};auto& visible=Track(&A);
    Check(WorldVisibility(visible,&camera,view,50)==1,"visible host passes production visibility composition");
    float projection[16]={},optics[48]={};
    FState idle;
    idle.World.Translation={145,0,-90};
    ship.Position={0,0,-90};
    Check(PlayerHullPull(ship.Position,idle)==1,"side entry at an idle hole needs no docking signal");
    JumpHoleVisualDrawHull(&cockpit,nullptr);
    Check(HullDraws==4,"cockpit is exempt from hull distortion");
    idle.World.Translation={0,0,110};
    Check(PlayerHullPull(ship.Position,idle)>.8f,"the hole can be behind the player camera");
    idle.World.Translation={350,0,-90};
    Check(PlayerHullPull(ship.Position,idle)==0,"outside the field the hull stays unchanged");
    ship.Pose.Rotation.E[0][2]=-1;
    ship.Pose.Rotation.E[2][2]=0;
    Check(OpticsConstants(&camera,optics,0,0,0,0,1),"side projection prepared");
    PlayerHullConstants(&camera,1,optics);
    Check(optics[40]==90 && optics[41]>20 && Near(optics[42],1) && Near(optics[43],0),
          "the pull follows a sideways bow even when the mirror is behind the camera");
    for(float width:{1024.f,1366.f,1920.f,2560.f}){
        float height=width<1400?768.f:1080.f;
        projection[5]=1.9f;
        projection[0]=projection[5]*height/width;
        Check(OpticsConstants(&camera,optics,0,0,0,0,1,projection),"valid world optics projection");
        for(float ndc:{-.85f,-.52f,0.f,.63f,.85f}){
            float x=ndc*optics[20]*projection[0];
            float y=ndc*optics[21]*projection[5];
            Check(std::fabs(x-ndc)*width<.01f && std::fabs(y-ndc)*height<.01f,
                  "world mirror and volume use identical horizontal and vertical scales");
        }
    }
    projection[0]=0;
    Check(!OpticsConstants(&camera,optics,0,0,0,0,1,projection),"invalid projection skips mirror");
    Info.PbubbleFar=10000;
    Enclosure=2;
    A.HostField=static_cast<unsigned>(reinterpret_cast<uintptr_t>(&Field));
    Check(WorldVisibility(visible,&camera,view,3600)==0,"fog limit remains closed");
    Check(Near(WorldVisibility(visible,&camera,view,2970),.5f),"halfway through fog fade");
    Check(Near(WorldVisibility(visible,&camera,view,2340),1),"full strength before exclusion");
    float last=0;
    for(int d=3620;d>=2200;d-=5){
        float gain=WorldVisibility(visible,&camera,view,float(d));
        Check(gain>=last && gain-last<.0061f,"continuous approach across field cutoff");
        last=gain;
    }
    FieldRadius=15000;
    Check(Near(WorldVisibility(visible,&camera,view,3600),1),"exclusion uses its own fog range");
    Registered=true;
    FogVisibility=.42f;
    view[2]=-5500;
    Check(Near(WorldVisibility(visible,&camera,view,5500),.42f),"registered fog lets glow through beyond the camera fog radius");
    Check(Near(NebulaVolume::LastCloudWeight,.3f),"soft cloud absorption by default");
    CloudPercent=0;
    Check(Near(WorldVisibility(visible,&camera,view,5500),.42f) && NebulaVolume::LastCloudWeight==0,"zero cloud weight still applies haze");
    CloudPercent=140;
    WorldVisibility(visible,&camera,view,5500);
    Check(NebulaVolume::LastCloudWeight==1,"cloud weight is bounded");
    CloudPercent=-1;
    FieldRadius=15000;
    Check(Near(WorldVisibility(visible,&camera,view,5500),.42f),"changing camera exclusion alone cannot pop the glow");
    FogVisibility=0;
    Check(WorldVisibility(visible,&camera,view,5500)==0,"dense path blocks distant glow");
    FogVisibility=1;
    view[2]=-8750;
    Check(Near(WorldVisibility(visible,&camera,view,8750),.5f),"registered fog keeps pbubble taper");
    view[2]=-10000;
    Check(WorldVisibility(visible,&camera,view,10000)==0,"registered fog keeps pbubble limit");
    view[2]=-50;
    Registered=false;

    auto nearLod=JumpHoleVisualLod(1600);
    auto middle=JumpHoleVisualLod(3200);
    auto farLod=JumpHoleVisualLod(6400);
    Check(nearLod.Optics==1&&nearLod.Funnel==1,"full mouth on close approach");
    Check(middle.Optics==0&&middle.Funnel==1,"middle funnel without scene copies");
    Check(farLod.Optics==0&&farLod.Funnel==0,"distant cloud only");
    Check(Near(JumpHoleVisualLod(4800).Funnel,.5f)&&Near(JumpHoleVisualLod(2400).Optics,.5f),"smooth LOD midpoints");
    bool continuous=true;
    auto prev=JumpHoleVisualLod(11000);
    for(int d=10999;d>=0;--d) {
        auto lod=JumpHoleVisualLod(float(d));
        continuous=continuous&&lod.Optics<=lod.Funnel&&lod.Funnel<=1;
        continuous=continuous&&lod.Funnel>=prev.Funnel&&lod.Funnel-prev.Funnel<.0005f;
        continuous=continuous&&lod.Optics>=prev.Optics&&lod.Optics-prev.Optics<.001f;
        prev=lod;
    }
    Check(continuous,"monotone camera-distance LOD weights at every metre");
    A.HostField=0;
    Check(WorldVisibility(visible,&camera,view,3000)==0,"external hole hidden in core");
    Enclosure=1;Field.Immersion=.5f;
    Check(Near(WorldVisibility(visible,&camera,view,3000),.5f),"external hole fades with camera immersion");
    Enclosure=0;Info.PbubbleFar=1000;
    FogVisibility=0;Check(WorldVisibility(visible,&camera,view,50)==0,"zero fog transmittance produces exactly zero draw gain");FogVisibility=.25f;Check(Near(WorldVisibility(visible,&camera,view,50),.25f),"fractional fog transmittance scales the draw gain");FogVisibility=1;
    A.Object.CloakPercent=1;Check(WorldVisibility(visible,&camera,view,50)==0,"fully cloaked host has zero draw gain");A.Object.CloakPercent=0;
    MockArch arch;A.Object.Archetype=&arch;Check(WorldVisibility(visible,&camera,view,1000)==0,"authored archetype LOD distance culls host");A.Object.Archetype=nullptr;
    view[2]=-1000;Check(WorldVisibility(visible,&camera,view,1000)==0,"production pbubble endpoint culls host");view[2]=-50;
    LodVisible=false;Check(WorldVisibility(visible,&camera,view,50)==0,"Alchemy LOD cull is respected");LodVisible=true;
    Info.Priority=.1f;Perf=.5f;Check(WorldVisibility(visible,&camera,view,50)==0,"effect performance priority culls host");Info.Priority=1;Perf=0;
    FClientSolarGameobj fallback;ResourcesReady=false;Check(!JumpHoleVisualReplaceAttached(&fallback,CreateID("gf_wormhole_light")),"unavailable resources admit original ALE");ResourcesReady=true;Check(!JumpHoleVisualReplaceActivation(&fallback,CreateID("gf_hole_01"))&&Claim(&B),"fallback latch prevents mixed ALE/shader on one host without blocking others");
    char const* aliases[]={"gf_wormhole_01","gf_wormhole_light","gf_wormhole_green","gf_wormhole_orange","gf_wormhole_red","gf_hole_01","gf_hole_active_01","hole_center"};
    for(auto alias:aliases){FClientSolarGameobj h;h.Id=999;Check(JumpHoleVisualReplaceAttached(&h,CreateID(alias)),alias);JumpHoleVisualForget(&h);}
    FClientSolarGameobj scope;scope.Type=0x40;Check(!JumpHoleVisualReplaceAttached(&scope,CreateID(aliases[0])),"jump gates are excluded despite recognized effect name");scope.Type=0x800;scope.ManagerKind=1;Check(!Claim(&scope),"non-solar objects excluded");scope.ManagerKind=2;Enabled=false;Check(!Claim(&scope),"disabled option excludes claims");Enabled=true;Check(!JumpHoleVisualReplaceAttached(&scope,CreateID("mission_custom_effect")),"unrecognized attached effect is never globally suppressed");
    Check(JumpHoleVisualReplaceAttached(&scope,CreateID("gf_wormsparks")),"sparks companion is scoped to eligible hole");JumpHoleVisualForget(&scope);
    FJumpGateEffect arriving;arriving.Clock=.5f;scope.Field_0x204=&arriving;Check(Track(&scope).Phase.Opening==1&&Track(&scope).Phase.ActivationAge==.5f,"arrival with existing activation initializes its current phase");
    Check(JumpHoleExteriorVisibility(false,0)==0&&JumpHoleExteriorVisibility(false,.5f)==.5f&&JumpHoleExteriorVisibility(false,1)==1,"activation-only hosts never retain idle anomaly after closing");
    Check(JumpHoleExteriorVisibility(true,0)==1,"authored idle remains visible when not activated");
    puts("PASS all production visibility and extracted lifecycle checks");
}
'''
    cpp = OUT / "check.cpp"
    cpp.write_text(prelude + state + globals_ + "\n".join(extract(source, sig) for sig in signatures) + tests)
    vcvars = Path("C:/Program Files/Microsoft Visual Studio/18/Community/VC/Auxiliary/Build/vcvars32.bat")
    command = f'call "{vcvars}" > nul && cl /nologo /EHsc /O2 /std:c++17 /I src\\freelancer\\Client "{cpp}" /Fo"{OUT / "check.obj"}" /Fe"{OUT / "check.exe"}"'
    build = OUT / "build.cmd"
    build.write_text("@echo off\n" + command + "\n")
    subprocess.run(["cmd.exe", "/d", "/c", str(build)], cwd=ROOT, check=True)
    result = subprocess.run([str(OUT / "check.exe")], cwd=ROOT, capture_output=True, text=True)
    (OUT / "results.txt").write_text(result.stdout + result.stderr)
    print(result.stdout, end="")
    result.check_returncode()


if __name__ == "__main__":
    main()
