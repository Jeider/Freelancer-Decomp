#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>

float Clamp(float x,float a,float b){return std::max(a,std::min(b,x));}
bool available=true,GbProgramFailed=false;
struct Settings {float Enabled=1,SunShaftStrength=.45f,SunHaloOpacity=.6f;} GSettings;
struct FVolumeEntry {Settings Settings;float Strength=1;bool bInside=true;} GEntries[2];
int GFrameLightingCount=1;
namespace NebulaVolume {float SunShaftStrength();float SunHaloOpacity();}
namespace RenderEx {bool IsAvailable(){return available;}
void PrepareNebulaSunRays();
void DrawNebulaSunRays(float,float,float,float,const float*,float,float,float);}
#include "shaft_selection.inl"

const int GR_OK=0,RPExFilterPoint=0,RPExFilterLinear=1,RPExMipNone=0,RPExAddressClamp=1,RPExFormatA8R8G8B8=1;
const int D3DRS_ALPHABLENDENABLE=1,D3DRS_SRCBLEND=2,D3DRS_DESTBLEND=3,D3DRS_BLENDOP=4,D3DBLEND_ONE=1,D3DBLENDOP_ADD=1;
namespace GraphicsSettings {const int Nebulae=0;int quality=3;int Get(int){return quality;}}
struct FRPExTexture{} depth,target;
bool GObjectFadeActive=false;
float GObjectProjection[4]={1.0001f,-3.0003f,0,1};
FRPExTexture* GObjectVisibility=&target;
namespace NebulaVolume {FRPExTexture* ObjectFadeVisibility(float*);}
#include "object_visibility.inl"
struct FRPExProgram{} march,composite;
struct FRPExRenderTargetDesc{unsigned long w,h;float BackBufferScale;int format;};
struct FRPExSamplerState{int filter,mip,u,v,w;};
struct FRPExPassDesc{FRPExTexture* ColorTarget;unsigned long flags,clear;};
void* GExtraData=nullptr;
FRPExProgram *GNebulaRaysProgram=nullptr,*GNebulaRaysComposite=nullptr,*GNebulaRaysMaskProgram=nullptr;
FRPExTexture *GNebulaRaysTarget=nullptr,*GNebulaRaysMask=nullptr;
bool GbNebulaRaysTried=false;
float GNebulaRaysScale=0;
struct Pipeline {
    int allocations=0,programs=0,passes=0,draws=0,releases=0,open=0;
    bool noDepth=false,allocationFail=false,bindFail=false,beginFail=false;
    FRPExTexture* visibility=nullptr;float projection[4]={};
    int GetSceneDepth(FRPExTexture** out){*out=&depth;return noDepth?-1:0;}
    int GetExTextureSize(FRPExTexture*,unsigned long* w,unsigned long* h){*w=1360;*h=768;return 0;}
    int CreateExProgram(void*,const char*,const char*,const char*,FRPExProgram** out){*out=programs++?&composite:&march;return 0;}
    int CreateExRenderTarget(const FRPExRenderTargetDesc*,FRPExTexture** out){++allocations;*out=allocationFail?nullptr:&target;return allocationFail?-1:0;}
    int DestroyExTexture(FRPExTexture*){++releases;return 0;}
    int BeginExPass(const FRPExPassDesc*){assert(!open);if(beginFail)return -1;++open;++passes;return 0;}
    int EndExPass(){assert(open==1);--open;return 0;}
    int BindExProgram(FRPExProgram*){assert(open);return bindFail?-1:0;}
    int BindExTexture(int sampler,FRPExTexture* texture,const FRPExSamplerState*){assert(open);if(sampler==2)visibility=texture;return 0;}
    int SetExPixelConstants(int first,const float* data,int){assert(open);if(first==4)std::memcpy(projection,data,16);return 0;}
    int SetRenderState(int,int){assert(open);return 0;}
    int DrawFullscreenQuad(){assert(open);++draws;return 0;}
} pipeline;
Pipeline *GPipelineEx=&pipeline,*GDrawEx=&pipeline;
namespace DALib {::Pipeline* Pipeline=&pipeline;}
#include "nebula_sun_rays.inl"

int main(){
    assert(std::abs(NebulaVolume::SunShaftStrength()-.45f)<1e-6f);
    assert(std::abs(NebulaVolume::SunHaloOpacity()-.6f)<1e-6f);
    GEntries[0].Strength=.5f;assert(std::abs(NebulaVolume::SunHaloOpacity()-.8f)<1e-6f);
    for(int mode=0;mode<5;++mode){
        available=mode!=0;GbProgramFailed=mode==1;GSettings.Enabled=mode==2?0.f:1.f;
        GFrameLightingCount=mode==3?0:1;GEntries[0].bInside=mode!=4;
        assert(NebulaVolume::SunShaftStrength()==0&&NebulaVolume::SunHaloOpacity()==1);
    }
    available=true;GbProgramFailed=false;GSettings.Enabled=1;GFrameLightingCount=1;GEntries[0].bInside=true;
    GEntries[0].Settings.SunShaftStrength=0;GEntries[0].Settings.SunHaloOpacity=1;
    assert(NebulaVolume::SunShaftStrength()==0&&NebulaVolume::SunHaloOpacity()==1);
    float rgb[3]={1,.8f,.3f};
    auto draw=[&](){RenderEx::DrawNebulaSunRays(.5f,.5f,.04f,.3f,rgb,1.77f,.8f,.9f);};
    for(int q=0;q<2;++q){GraphicsSettings::quality=q;draw();assert(!pipeline.allocations&&!pipeline.programs);}
    GraphicsSettings::quality=3;pipeline.noDepth=true;draw();assert(!pipeline.allocations);pipeline.noDepth=false;
    RenderEx::PrepareNebulaSunRays();
    assert(pipeline.allocations==2&&pipeline.programs==3&&!pipeline.draws&&!pipeline.open);
    draw();assert(pipeline.allocations==2&&pipeline.programs==3&&pipeline.draws==3&&!pipeline.open);
    assert(!pipeline.visibility&&pipeline.projection[2]==0);
    GObjectFadeActive=true;draw();
    assert(pipeline.visibility==GObjectVisibility&&pipeline.projection[2]==1);
    assert(pipeline.projection[0]==GObjectProjection[0]&&pipeline.projection[1]==GObjectProjection[1]);
    GObjectFadeActive=false;draw();assert(!pipeline.visibility&&pipeline.projection[2]==0);
    for(int i=0;i<120;++i)draw();assert(pipeline.allocations==2&&pipeline.programs==3&&!pipeline.open);
    GraphicsSettings::quality=2;draw();assert(pipeline.allocations==4&&pipeline.releases==2&&GNebulaRaysScale==.25f);
    pipeline.bindFail=true;int draws=pipeline.draws;draw();assert(draws==pipeline.draws&&!pipeline.open);pipeline.bindFail=false;
    pipeline.beginFail=true;draw();assert(!pipeline.open);pipeline.beginFail=false;
    GraphicsSettings::quality=3;pipeline.allocationFail=true;draw();int allocations=pipeline.allocations;
    for(int i=0;i<120;++i)draw();assert(pipeline.allocations==allocations&&!pipeline.open);
    puts("PASS actual selection and renderer: no work on Low/off/outside, native halo fade, reusable targets, quality resize, failures latched, passes balanced");
}
