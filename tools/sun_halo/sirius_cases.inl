// Feed the production profile loader and both draw callbacks two stars with a shared radius.
#include "native_visibility_stub.inl"
constexpr float kTinyFade=1e-7f;
constexpr int kWin3DBlendSrcAlpha=5, kWin3DBlendOne=2;
float G_SunEffectQuality=1, GSolarGlowFade=1;
int G_StarLensFlareEnabled=1;
bool GSolarPostHalo=false, GbSolarPostBurnthrough=false, GbNebulaSolarBillboardPass=false, GbSolarBasicSpritePass=false;
bool available=true, enabled=true;
int discs=0, halos=0, rays=0, coronas=0, lenses=0;

struct INI_Reader {
    char const* name;
    int position=0;
    bool open(char const* path,bool){name=path;return true;}
    bool read_header(){return !position;}
    bool is_header(char const* key){return !strcmp(key,"star");}
    bool read_value(){return ++position==1;}
    bool is_value(char const* key){return !strcmp(key,"nickname");}
    char const* get_value_string(){return name;}
    float get_value_float(int){return 0;}
};
struct FStarSphere {
    OwnerType* Owner=&owner;
    FStarGlowDesc *StarGlow=&glow, *StarCenter=&disc;
    void *SunBody=nullptr, *LensFlare=nullptr, *Spines=nullptr;
    float Radius=4000, IntensityFadeIn=1, IntensityFadeOut=1, ZoneOcclusionFadeIn=1, ZoneOcclusionFadeOut=1;
    float ScreenX=32, ScreenY=32, PixelScale=64*4000.0f/105100, Intensity=1, ZoneOcclusion=0;
    float WorldPos[3]={0,0,-105100};
    bool bSiriusA=false, bSiriusDisc=false;
    int Load(char const*,char const*);
    void DrawSimple(void*);
    void DrawBillboard(void*,float,float);
    void DrawFlare(void*,float);
};
void InitGlowDescDefaults(FStarGlowDesc*,int){}
int StarGlowLoadFromIni(...){return 0;}
int LensGlowLoadFromIni(...){return 0;}
int LensFlareLoadFromIni(...){return 0;}
int SpinesLoadFromIni(...){return 0;}
void SunBodyBakeCorona(void*){}
float SunBodyComputeCoronaFactor(void*){return 1;}
float SolarSunFade(FStarSphere*,ICamera*){return 1;}
float SolarBasicSunFade(FStarSphere*,ICamera*){return 1;}
float SolarVisualImmersion(){return 0;}
float SolarNebulaImmersion(){return 0;}
bool SolarNebulaBlocked(FStarSphere*,ICamera*){return false;}
bool SolarCoronaEnabled(){return enabled;}
float TradeLaneVisualSunRayScale(){return 1;}
float const* OwnerGetWorldPos(OwnerType* o){return &o->position.x;}
float TexturePanelsRayTransmittance(...){return 1;}
void Win3DSetProjection(...){}
void LensFlareDraw(...){++lenses;}
namespace RenderEx {
    void DrawSolarRays(...){++rays;}
    void DrawSolarCorona(...){++coronas;}
    bool DrawSiriusDisc(float u,float v,float radius,float aspect,float gain){
        assert(u==.5f && v==.5f && aspect==1 && gain==1 && !depthWrite);
        assert(std::fabs(radius-40/105.1f)<.00001f);
        if(available) ++discs;
        return available;
    }
    bool DrawSiriusHalo(float u,float v,float radius,float aspect,float gain,float front,float){
        assert(u==.5f && v==.5f && aspect==1 && gain==1 && front==101100);
        assert(std::fabs(radius-40/105.1f)<.00001f);
        ++halos;
        return true;
    }
}

#include "callbacks.inl"

int main(){
    volumeScale=-1;
    controllerPresent=false;
    glow.Scale=25;
    disc.Scale=20;
    glow.Field48=(unsigned)&glowShape;
    disc.Field48=(unsigned)&discShape;
    FSpaceCamera cam;
    cam.projectedZ=105100;
    FStarSphere a,b;
    assert(a.Load("sirius_A","SIRIUS_a")==0 && a.bSiriusA);
    assert(b.Load("med_blue_sun","med_blue_sun")==0 && !b.bSiriusA);
    a.DrawSimple(&cam);
    b.DrawSimple(&cam);
    a.DrawFlare(&cam,1);
    b.DrawFlare(&cam,1);
    assert(discs==1 && halos==1 && rays==1 && coronas==1 && lenses==2);
    assert(events.size()==2 && !events[0].Disc && events[1].Disc);
    available=false;
    a.DrawSimple(&cam);
    a.DrawFlare(&cam,1);
    assert(!a.bSiriusDisc && discs==1 && halos==1 && rays==2 && coronas==2 && events.size()==4);
    available=true;
    enabled=false;
    a.DrawSimple(&cam);
    a.DrawFlare(&cam,1);
    assert(!a.bSiriusDisc && discs==1 && halos==1 && rays==3 && coronas==2 && events.size()==6);
    assert(a.Load("sirius_Amin","sirius_Amin")==0 && !a.bSiriusA);
    assert(a.Load("sirius_Amin","sirius_A")!=0 && !a.bSiriusA);
    std::puts("PASS Sirius A/B, scale, flare, legacy fallback, disabled corona, exact profile");
}
