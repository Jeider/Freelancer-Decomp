// Exercise the real frame entry point without a renderer or a game process.
namespace NebulaVolume {void BeginObjectFade(ICamera*,float,bool);}
struct FRPExTexture {} sky,background,visibility;
FRPExTexture *GObjectSky=&sky,*GObjectBackground=&background,*GObjectVisibility=&visibility;
bool GObjectFadeActive=false,prepareOk=true,drawOk=true;
int captures=0,draws=0,halos=0,restores=0,bindings=0;
float GObjectProjection[4]={};
FNebulaEffect* GController=nullptr;
struct FrameEntry {FNebulaEffect* Nebula;bool bInside,bDrawn;};
FrameEntry GEntries[2]={};int GEntryCount=0;
FrameEntry* FindEntry(FNebulaEffect* nebula){
 for(int i=0;i<GEntryCount;++i)if(GEntries[i].Nebula==nebula)return GEntries+i;
 return nullptr;
}
int rangeSource=0;
void SetObjectFadeRange(){rangeSource=draws;}
const int GR_OK=0,RPExPassClearColor=1;
struct FRPExPassDesc {FRPExTexture* Target;int Flags;unsigned Color;};
struct Pipeline {
 int BeginExPass(FRPExPassDesc const* p){assert(p->Target==&visibility);return GR_OK;}
 int EndExPass(){return GR_OK;}
} pipeline;
namespace RenderEx {Pipeline* GetPipelineEx(){return &pipeline;}}
struct Capture {
 int CaptureSceneColor(FRPExTexture*){++captures;return GR_OK;}
} capture;
struct Fade {
 int SetObjectFadeTarget(FRPExTexture* p){assert(p==&visibility);++bindings;return GR_OK;}
} fade;
Capture* GObjectCapture=&capture;Fade* GObjectFade=&fade;
bool PrepareObjectFade(){return prepareOk;}
bool DrawEntry(FrameEntry const&,ICamera*,float,float,bool,bool captureSky){assert(captureSky);++draws;return drawOk;}
void StarSphereDrawNebulaHalo(ICamera*,float){assert(GEntryCount==0);++halos;}
bool DrawObjectFade(FRPExTexture* p,bool composite){assert(p==&sky&&!composite);++restores;return true;}
void Set4(float* p,float x,float y,float z,float w){p[0]=x;p[1]=y;p[2]=z;p[3]=w;}

// PRODUCTION_BEGIN_OBJECT_FADE
void CheckObjectFade(FNebulaEffect* generated,FNebulaEffect* other,FNebulaEffect* ring,ICamera* camera)
{
 foreground=true;
 for(auto* source:{generated,other}) {
  GController=source;
  GEntries[0]={source,true,false};GEntryCount=1;
  for(quality=0;quality<=3;++quality) {
   captures=draws=halos=restores=bindings=0;
   NebulaVolume::BeginObjectFade(camera,10000,true);
   assert(GObjectFadeActive);
   assert(captures==2&&draws==1&&rangeSource==1);
   assert(halos==1&&restores==1&&bindings==1);
   assert(GEntryCount==1&&!GEntries[0].bDrawn);
   assert(GObjectProjection[0]>1&&GObjectProjection[1]<0&&GObjectProjection[2]==1);
  }
  quality=3;
  GEntries[1]=GEntries[0];GEntries[0]={source==generated?other:generated,false,false};
  GEntryCount=2;draws=rangeSource=0;
  NebulaVolume::BeginObjectFade(camera,10000,false);
  assert(GObjectFadeActive&&draws==2&&rangeSource==1);
  GEntries[0]=GEntries[1];
  // Unsupported/disabled volume or an exterior entry keeps the existing fallback.
  GEntryCount=0;NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);
  GEntryCount=1;GEntries[0].bInside=false;
  NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);
  GEntries[0].bInside=true;GEntries[0].bDrawn=true;
  NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);
  GEntries[0].bDrawn=false;prepareOk=false;
  NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);prepareOk=true;
  drawOk=false;captures=restores=bindings=0;
  NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);
  assert(captures==1&&restores==1&&bindings==0);drawOk=true;
 }
 foreground=false;
 GController=ring;GEntries[0]={ring,true,false};
 NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);
 GController=nullptr;NebulaVolume::BeginObjectFade(camera,10000,true);assert(!GObjectFadeActive);
 GController=generated;NebulaVolume::BeginObjectFade(nullptr,10000,true);assert(!GObjectFadeActive);
 puts("PASS whole-silhouette frame route, both source families, quality/off, ring, exterior and resource-failure fallback");
}
