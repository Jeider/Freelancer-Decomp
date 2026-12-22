"""Exercise production registration, permissions and exclusion classification without a GPU."""
import os
from pathlib import Path
import re
import subprocess
import sys

root=Path(__file__).resolve().parents[2]
out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'src/obj/nebula_control'
out.mkdir(parents=True,exist_ok=True)
source=(root/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
header=(root/'src/freelancer/Client/nebula_volume.h').read_text(encoding='utf-8-sig')
lights=(root/'src/freelancer/Client/engine_light.cpp').read_text(encoding='utf-8-sig')
panels=(root/'src/freelancer/Client/texture_panels.cpp').read_text(encoding='utf-8-sig')
fog=(root/'src/freelancer/Client/nebula_fog_shape.h').read_text(encoding='utf-8-sig')
volume=(root/'DATA_EXTRA/VOLUMETRIC/volumetric.ini').read_text(encoding='utf-8-sig')
sphere_profiles=[m[0] for m in re.finditer(r'(?ims)^\[NebulaOverride\].*?(?=^\[|\Z)',volume)
                 if re.search(r'(?im)^file\s*=\s*sphere_nebula\s*$',m[0])]
assert len(sphere_profiles)==1
sphere_switch=re.findall(r'(?im)^render_in_exclusion\s*=\s*([01])\s*$',sphere_profiles[0])
assert sphere_switch==['1'], 'Sphere mist must run in the main exclusion'
for key in ('replace_fog_overlay','replace_object_fog','replace_fill_sheets'):
    assert re.findall(r'(?im)^'+key+r'\s*=\s*([01])\s*$',sphere_profiles[0])==['1'],key
assert not re.search(r'(?im)^(real_background|retail_fog_mix)\s*=',sphere_profiles[0])
sphere_fade=re.findall(r'(?im)^exclusion_fade_distance\s*=\s*([0-9.]+)\s*$',sphere_profiles[0])
sphere_inset=re.findall(r'(?im)^exclusion_fade_inset\s*=\s*([0-9.]+)\s*$',sphere_profiles[0])
assert len(sphere_inset)==1 and float(sphere_inset[0])==8000
sphere_mix=re.findall(r'(?im)^exclusion_mist\s*=\s*([0-9.]+)\s*$',sphere_profiles[0])
assert len(sphere_fade)==len(sphere_mix)==1 and float(sphere_fade[0])>0 and 0<float(sphere_mix[0])<1
def block(start,struct=False,source=source):
    a=source.index(start);b=source.index('{',a);depth=1;i=b+1
    while depth:
        depth+=(source[i]=='{')-(source[i]=='}');i+=1
    return source[a:i]+(';' if struct else '')+'\n'

prefix=r'''
#include "nebula_visibility.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <vector>
#include <map>
#include <string>
#include <cmath>
#include <limits>
#include <string>
struct Vector{float x,y,z;};
struct Zone{Vector Center{0,0,0};float Radius=10;
 Vector const& GetPos() const {return Center;}
 float GetRadiusAlong(Vector const&) const {return Radius;}
 double GetImmersion(Vector p)const{float x=p.x-Center.x,y=p.y-Center.y,z=p.z-Center.z;return x*x+y*y+z*z<Radius*Radius?1:0;}};
namespace Universe{using IZone=::Zone;}
struct Exclusion{Zone* ZonePtr;struct NebulaExclusionZone{float FogFar;};};
struct FMediumParams{float FogNear,FogDistance;};
struct Manager{std::vector<Exclusion*> Zones;};
struct FNebulaEffect{
 Manager* ExclusionMgr=nullptr;::Zone* Zone=nullptr;int FlagLoaded=1;
 Exclusion::NebulaExclusionZone* CurrentExclusion=nullptr;
 float ExclusionImmersion=0;
 float GetFloat294()const{return 1;}
 float GetFloat2B0()const{return 3000+(CurrentExclusion?ExclusionImmersion*(CurrentExclusion->FogFar-3000):0);}
};
struct FNebulaVolumeExclusionAccess{
 static int Count(Manager const* m){return (int)m->Zones.size();}
 static Exclusion const* At(Manager const* m,int i){return m->Zones[i];}};
#define FDUMP(...) ((void)0)
'''+block('struct FNebulaVolumeSettings',True)+block('FNebulaVolumeSettings DefaultSettings(')+r'''
// Current production SettingsFor applies the user's graphics quality last.
// It must never re-enable an explicitly disabled/excluded instance.
void ApplyUserQuality(FNebulaVolumeSettings& s){s.Enabled=1;}
struct FNebulaOverride{char File[64]={},Style[32]={};FNebulaVolumeSettings Settings=DefaultSettings();};
FNebulaVolumeSettings GSettings=DefaultSettings();
std::vector<FNebulaOverride> GOverrides,GStyles;
void ApplyPatch(FNebulaVolumeSettings* s,FNebulaOverride const& p){*s=p.Settings;}
namespace NebulaVolume{
 '''+block('struct FLocalShadows',True,header)+r'''
 '''+block('struct FExteriorSource',True,header)+r'''
 bool ExteriorSource(FNebulaEffect const*,FExteriorSource&);
 void RegisterNebula(FNebulaEffect*,const char*,bool=true);
 FLocalShadows LocalShadowsAt(float const*);
}
namespace NebulaVolume{
 bool UsesMaterialFog(FNebulaEffect const*);
 bool UsesObjectFogShape(FNebulaEffect const*);
 bool UsesPaintedAsteroidFog(FNebulaEffect const*);
 bool ReplacesFillSheets(FNebulaEffect const*);
 bool ReplacesFogOverlay(FNebulaEffect const*);
 bool ReplacesObjectFog(FNebulaEffect const*);
 bool UsesVolumeForObjectSurfaces(FNebulaEffect const*);
 bool UsesForegroundObjectFog(FNebulaEffect const*);
 float ExteriorOpacity(FNebulaEffect const*,bool);
 float ExteriorFillDetail(FNebulaEffect const*);
}
int NomadConfigInt(char const*,char const*,int fallback){return fallback;}
namespace GraphicsSettings{enum {Nebulae};int quality=3;int Get(int){return quality;}}
// Minimal INI adapter. The section, RGB and density handling comes from the client.
const int MAX_PATH=260;
namespace DALib{const int Data=0;}
void GetFileSysPath(char* out,const char* file,int){strcpy_s(out,MAX_PATH,file);}
struct IniSection{const char* Header;std::vector<std::pair<const char*,std::vector<float>>> Values;const char* Text="";};
std::vector<IniSection> IniSections;
struct INI_Reader{
 int H=-1,V=-1;
 bool open(const char*,bool){return true;}
 bool read_header(){V=-1;return ++H<(int)IniSections.size();}
 bool read_value(){return ++V<(int)IniSections[H].Values.size();}
 bool is_header(const char* s){return !_stricmp(s,IniSections[H].Header);}
 bool is_value(const char* s){return !_stricmp(s,IniSections[H].Values[V].first);}
 unsigned get_num_parameters(){return IniSections[H].Values[V].second.size();}
 const char* get_value_string(unsigned){return IniSections[H].Text;}
 const char* get_value_string(){return IniSections[H].Text;}
 const char* get_name_ptr(){return IniSections[H].Values[V].first;}
 float get_value_float(unsigned i){return IniSections[H].Values[V].second.at(i);}
 bool get_value_bool(unsigned i){return get_value_float(i)!=0;}
};
#define FREELANCER_RP9
struct FEngineLight { int Type=3; unsigned Flags=2; };
struct FGameLight : FEngineLight {void Enable(){}};
std::map<FEngineLight*,std::string> G_SystemDirectionalLights;
void EngineLightReadValue(FEngineLight*,char const*,char const*){}
'''
puff_probe=r'''
struct FTexturePanels {
 bool bLoaded, bLightCloud;
 int Draws=0;
 float Alpha=0;
 void DrawPuffs(void*,float opacity){++Draws;Alpha=opacity;}
};
struct FTexturePanelsGlobalNode {FTexturePanelsGlobalNode* Next;FTexturePanels* Panels;};
FTexturePanelsGlobalNode G_PanelsListSentinel;
'''
fade_source=(root/'src/freelancer/Client/nebula_object_fade.inl').read_text(encoding='utf-8-sig')
object_fade=r'''
float GCompositeConstants[30*4]={},GObjectFadeRange[16]={};
'''+block('void Set4(')+block('void SetObjectFadeRange(',source=fade_source)+r'''
float StationVeil(float distance,bool followPocket){
 FNebulaEffect owner;
 auto* Nebula=&owner;
 Exclusion::NebulaExclusionZone pocket{17000};
 owner.ExclusionImmersion=Clamp((9000-distance)/1800,0,1);
 if(distance<9000)owner.CurrentExclusion=&pocket;
 FVolumeEntry Entry{};Entry.VolumeMix=1;Entry.bInside=true;
 auto S=DefaultSettings();
 assert(S.ExclusionObjectFog==0);
 S.ExclusionObjectFog=followPocket?1.f:0.f;
 FMediumParams Medium{0,3000};
 float FogNear=0;
 bool bIgnoreDepth=false,bShaderView=false,InWall=false;
 Set4(GCompositeConstants+16,0,0,1,1);
'''+block('if (Entry.bInside && !bIgnoreDepth && !bShaderView)')+r'''
 SetObjectFadeRange();
 float t=Clamp((distance-GObjectFadeRange[4])*GObjectFadeRange[5],0,1);
 return GObjectFadeRange[6]*t*t*(3-2*t);
}
'''
tests=r'''
int main(){
 assert(StationVeil(8000,false)>.999f && StationVeil(8000,true)<.1f);
 float veil=0;
 for(int d=7000;d<=9100;++d){
     float next=StationVeil(float(d),true);
     assert(next>=veil && next-veil<.005f);
     veil=next;
 }
 assert(veil==1 && StationVeil(9000,true)==StationVeil(9000,false));
 printf("PASS ordinary exclusion without a volume boundary, object fade at 8km %.3f -> %.3f\n",
        StationVeil(8000,false),StationVeil(8000,true));
 assert(IsLightCloudFile("solar\\nebula_mod\\om15_light_cloud.ini"));
 assert(IsLightCloudFile("SOLAR/NEBULA_MOD/LI_CAL_LIGHT_CLOUD.INI"));
 assert(!IsLightCloudFile("") && !IsLightCloudFile("solar/rings/ku_hkd.ini"));
 assert(!IsLightCloudFile("solar/blackhole/om13_bh.ini") && !IsLightCloudFile("li_cal_light_cloud_volume.ini"));
 FTexturePanels sun{true,true}, ring{true,false}, unloaded{false,true};
 FTexturePanelsGlobalNode third{&G_PanelsListSentinel,&unloaded}, second{&third,&ring}, first{&second,&sun};
 G_PanelsListSentinel.Next=&first;
 for(int distance:{2500,3000}) {
   float previous=0;
   for(int d=distance;d>=0;--d) {
     float opacity=NebulaVisibility::OpacityAtDepth(float(d)/distance);
     sun.Draws=0;
     TexturePanelsDrawLightClouds(nullptr,opacity);
     assert(!ring.Draws && !unloaded.Draws);
     assert(sun.Draws==(opacity>=1.f/255.f ? 1:0));
     if(sun.Draws) assert(sun.Alpha==opacity);
     assert(opacity>=previous && opacity-previous<.001f);
     if(d==distance) assert(opacity==0);
     if(d==distance/2) assert(opacity==.5f);
     if(d==0) assert(sun.Alpha==1);
     previous=opacity;
   }
 }
 puts("PASS light_cloud selection and fade, om15 and li_cal boundary, ring isolation and unloaded layers");
 assert(VolumeTargetScale(.5f,0,2160)==.5f);
 assert(VolumeTargetScale(.5f,432,0)==.5f);
 assert(VolumeTargetScale(.5f,432,768)==.5f);
 assert(VolumeTargetScale(.25f,432,1440)==.25f);
 assert(VolumeTargetScale(.5f,432,1440)==.3f);
 assert(VolumeTargetScale(.5f,432,2160)==.2f);
 assert(ExteriorStepCount(128,.005f,1)==128);
 assert(ExteriorStepCount(4,.005f,.125f)==4);
 assert(ExteriorStepCount(32,0,.125f)==8);
 assert(ExteriorStepCount(96,0,.125f)==12);
 assert(ExteriorStepCount(96,1,.125f)==96);
 // Walk the five li_cal fields along a principal axis through the noisy halo.
 const float span=3200;
 const float atBoundary=ExteriorVolumeMix(1,0,0,span,1);
 assert(std::fabs(atBoundary-.352f)<1e-6f);
 assert(ExteriorVolumeMix(.7f,75,0,span,0)==.7f && ExteriorVolumeMix(.6f,0,0,0,1)==.6f);
 assert(ExteriorVolumeMix(1,0,.5f,span,.5f)==1.f);
 assert(ExteriorVolumeMix(1,0,1,span,1)==1.f);
 assert(std::fabs(ExteriorVolumeMix(1,1,0,span,1)+ExteriorVolumeMix(1,0,1/span,span,1)-2*atBoundary)<1.e-6f);
 for (float radius:{12000.f,12000.f,8000.f,7000.f,10000.f}) {
   float previous=0;
   for (int d=4000;d>=-3500;--d) {
     const float gap=std::fmax(0.f,float(d));
     const float immersion=Clamp(-d/span,0.f,1.f);
     float reach=Clamp(1.f-std::fmax(0.f,gap-radius*.05f)/(radius*.1f),0.f,1.f);
     reach=reach*reach*(3-2*reach);
     const float weight=ExteriorVolumeMix(reach,gap,immersion,span,1);
     assert(weight>=previous && weight<=1 && weight-previous<.001f);
     if(d>=0) assert(weight<=atBoundary && weight<=reach);
     if(d==-1600) assert(std::fabs(weight-.784f)<1.e-6f);
     if(d<=-3200) assert(weight==1);
     previous=weight;
   }
 }
 puts("PASS continuous exterior fade, li_cal radii, edge slope, full immersion and legacy setting");
 // SIG22 and LI_COL: a 3000 m enclosure and a 3200 m billboard transition.
 // The fog overlay covers the native fill before the controller drops it.
 FNebulaEffect field;
 GEntries[0].Nebula=&field;
 GEntries[0].Settings=DefaultSettings();
 GEntries[0].Settings.ReplaceFillSheets=0;
 GEntryCount=1;
 for(int direction:{1,-1}){
   float previous=direction>0 ? 1.f : 0.f;
   for(int step=0;step<=3200;++step){
     const int depth=direction>0 ? step : 3200-step;
     auto& entry=GEntries[0];
     entry.VolumeMix=ExteriorVolumeMix(1,0,depth/span,span,1);
     entry.ExteriorAlpha=1-entry.VolumeMix;
     assert(NebulaVolume::ExteriorOpacity(&field,false)==entry.ExteriorAlpha);
     assert(!NebulaVolume::ReplacesFillSheets(&field));
     assert(NebulaVolume::ExteriorOpacity(&field,true)==1);
     assert(NebulaVolume::ExteriorFillDetail(&field)==entry.ExteriorAlpha);
     const float visible=NebulaVisibility::OpacityAtDepth(depth/3000.f,0,.8f);
     assert(visible==previous || (previous-visible)*direction>0);
     assert(std::fabs(previous-visible)<.001f);
     if(depth==0) assert(visible==1);
     if(depth==1200) assert(std::fabs(visible-.5f)<1e-6f);
     if(depth>=2400) assert(visible==0);
     previous=visible;
   }
 }
 GEntries[0].Settings.ReplaceFillSheets=1;
 assert(NebulaVolume::ExteriorOpacity(&field,true)==GEntries[0].ExteriorAlpha);
 assert(NebulaVolume::ExteriorFillDetail(&field)==1);
 GEntries[0].Settings.ReplaceFillSheets=0;
 GEntries[0].Settings.ReplaceExteriorBits=0;
 assert(NebulaVolume::ExteriorFillDetail(&field)==1);
 GEntryCount=0;
 assert(NebulaVolume::ExteriorFillDetail(&field)==1);
 assert(NebulaVolume::ExteriorOpacity(&field,true)==1);
 puts("PASS SIG22 and LI_COL fill behind the veil, entry, exit and volume-only fallback");
 float lastSteps=12;
 for(int i=1;i<=1000;++i){
   const float steps=ExteriorStepCount(96,i*.001f,.125f);
   assert(steps>=lastSteps && steps<=96 && steps-lastSteps<.17f);
   lastSteps=steps;
 }
 float skip[4]={0,0,0,6400.f*6400.f};
 assert(std::fabs(ExclusionMarchScale(13200,6000,skip)-6000.f/13200.f)<0.00001f);
 assert(ExclusionMarchScale(13200,0,skip)==1);
 assert(ExclusionMarchScale(4000,6000,skip)==1);
 float previous=0;
 for(int d=0;d<=6500;d+=10){
   skip[0]=(float)d;float s=ExclusionMarchScale(13200,6000,skip);
   assert(s>=previous && s<=1 && s>=6000.f/13200.f-0.00001f);previous=s;
 }
 skip[0]=6400;assert(ExclusionMarchScale(13200,6000,skip)==1);
 skip[0]=6399;assert(ExclusionMarchScale(13200,6000,skip)>0.9999f);
 skip[3]=0;assert(ExclusionMarchScale(13200,6000,skip)==1);
 puts("PASS exclusion march budget: capped core, smooth monotonic restoration, boundary, disabled and smaller normal cap");
 skip[0]=6000;skip[3]=6400.f*6400.f;
 assert(ExclusionSkipWeight(skip,0)==1);
 const float weight=ExclusionSkipWeight(skip,0.2f);
 assert(weight>0 && weight<1);
 // Intersect both near and far wall rays before and after scaling about camera.
 for(float dx:{-1.f,0.f,1.f}){
   const float b=dx*skip[0];
   const float before=b+std::sqrt(b*b-(skip[0]*skip[0]-skip[3]));
   float faded[4]={skip[0],skip[1],skip[2],skip[3]};FadeExclusionSkip(faded,weight);
   const float fb=dx*faded[0];
   const float after=fb+std::sqrt(fb*fb-(faded[0]*faded[0]-faded[3]));
   assert(std::fabs(after-before*weight)<0.01f);
 }
 skip[0]=6400;assert(ExclusionSkipWeight(skip,0.2f)==0);
 FadeExclusionSkip(skip,0);assert(skip[0]==0 && skip[3]==0);
 puts("PASS continuous skip exit distance on inward, outward and tangent rays; no skip at core boundary");
 FNebulaEffect a,b;NebulaVolume::RegisterNebula(&a,"shared.ini",false);NebulaVolume::RegisterNebula(&b,"shared.ini");
 FNebulaOverride forced;strcpy_s(forced.File,"shared");forced.Settings.RenderInExclusion=0;GOverrides.push_back(forced);
 FNebulaOverride style;strcpy_s(style.File,"edge");style.Settings.Enabled=1;GStyles.push_back(style);
 assert(SettingsFor(&a).Enabled==0 && SettingsFor(&b).Enabled==1);
 puts("PASS per-instance false cannot be re-enabled by style or existing override; omitted flag defaults true");
 Zone inside,outside;outside.Center.x=100;Exclusion e{&inside},away{&outside};Manager manager;
 manager.Zones.assign(8,&away);manager.Zones.push_back(nullptr);Exclusion invalid{nullptr};manager.Zones.push_back(&invalid);manager.Zones.push_back(&e);
 a.ExclusionMgr=&manager;float center[3]={0,0,0},edge[3]={10,0,0},far[3]={200,0,0};
 assert(CameraInsideNebulaExclusion(&a,center));assert(!CameraInsideNebulaExclusion(&a,edge));assert(!CameraInsideNebulaExclusion(&a,far));
 assert(!CameraInsideNebulaExclusion(nullptr,center));assert(!CameraInsideNebulaExclusion(&a,nullptr));assert(!CameraInsideNebulaExclusion(&b,center));
 puts("PASS full exclusion list beyond GPU limit, boundaries, outside, absent manager and null entries");
 // Sphere uses the inner 35 km exclusion. The asteroid field extends to 40 km.
 Zone sphere;sphere.Radius=35000;Exclusion meshless{&sphere};Manager sphereManager;
 sphereManager.Zones.push_back(&meshless);FNebulaEffect sphereNebula;sphereNebula.ExclusionMgr=&sphereManager;
 for(float radius:{0.f,32000.f,34999.f}){
   float point[3]={radius,0,0};assert(CameraInsideNebulaExclusion(&sphereNebula,point));}
 for(float radius:{35001.f,37500.f,39999.f,40001.f}){
   float point[3]={radius,0,0};assert(!CameraInsideNebulaExclusion(&sphereNebula,point));}
 puts("PASS meshless Sphere exclusion ends at 35 km, before the edge of the asteroid field");
 sphere.Radius=28000;
 for(float radius:{0.f,14999.f,15001.f,22000.f,27999.f}){
   float point[3]={radius,0,0};assert(CameraInsideNebulaExclusion(&sphereNebula,point));}
 float sphere2Outside[3]={28001,0,0};assert(!CameraInsideNebulaExclusion(&sphereNebula,sphere2Outside));
 puts("PASS meshless Sphere2 exclusion: full 28km field, including old 15..28km leaking annulus");
 NebulaVolume::RegisterNebula(&a,"shared.ini");assert(GNebulae.size()==2);
 GNebulae[0].CameraExcluded=CameraInsideNebulaExclusion(&a,center);assert(SettingsFor(&a).Enabled==0 && SettingsFor(&b).Enabled==1);
 GNebulae[0].CameraExcluded=CameraInsideNebulaExclusion(&a,far);assert(SettingsFor(&a).Enabled==1);
 NebulaVolume::RegisterNebula(&a,"shared.ini",false);assert(SettingsFor(&a).Enabled==0);
 puts("PASS entering/leaving exclusion, independent overlapping nebula and instance reload/reset");
 GOverrides[0].Settings.RenderInExclusion=1;
 NebulaVolume::RegisterNebula(&a,"shared.ini");
 for(bool excluded:{true,false,true,false}){
   GNebulae[0].CameraExcluded=excluded;assert(SettingsFor(&a).Enabled==1);
 }
 NebulaVolume::RegisterNebula(&a,"shared.ini",false);assert(SettingsFor(&a).Enabled==0);
 GOverrides[0].Settings.RenderInExclusion=0;
 NebulaVolume::RegisterNebula(&a,"shared.ini");GNebulae[0].CameraExcluded=true;
 assert(SettingsFor(&a).Enabled==0);
 puts("PASS opted-in volume stays active across exclusion; explicit permission and default exclusion remain enforced");
 assert(GNebulae[0].Shadows);
 IniSections={{"Fog",{{"shadows",{0}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");assert(GNebulae[0].Shadows);
 IniSections={{"Exterior",{{"shape",{}},{"fill_shape",{}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");
 assert(GNebulae[0].ExteriorBits && GNebulae[0].FillSheets);
 NebulaVolume::FExteriorSource exterior;
 assert(NebulaVolume::ExteriorSource(&a,exterior) && exterior.HasClouds && exterior.RefractionPx==0);
 for(float amount:{1.5f,-1.f,12.f,0.f}){
   IniSections={{"Exterior",{{"refraction_px",{amount}}}}};
   NebulaVolume::RegisterNebula(&a,"gen_hidden.ini",false);
   assert(NebulaVolume::ExteriorSource(&a,exterior) && !exterior.HasClouds);
   assert(exterior.RefractionPx==Clamp(amount,0,8));
 }
 IniSections={{"Exterior",{{"plane_slices",{0}},{"bit_radius",{0}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");
 assert(NebulaVolume::ExteriorSource(&a,exterior) && exterior.RefractionPx==0);
 puts("PASS explicit exterior refraction independent of volume and cloud geometry, default off and bounded");
 IniSections={{"NebulaLight",{{"shadows",{0}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini",false);assert(!GNebulae[0].Shadows);
 assert(!GNebulae[0].ExteriorBits && !GNebulae[0].FillSheets);
 a.Zone=&inside;b.Zone=&outside;
 auto Shadows=NebulaVolume::LocalShadowsAt;
 auto Off=[&](float const* p){return !Shadows(p).Enabled;};
 assert(Off(center));assert(!Off(edge));assert(!Off(far));assert(!Off(nullptr));
 GNebulae[0].CameraExcluded=true;assert(Off(center));
 a.FlagLoaded=0;assert(!Off(center));a.FlagLoaded=1;
 GNebulae[0].RingOwner=&a;assert(!Off(center));GNebulae[0].RingOwner=nullptr;
 float bad[3]={std::numeric_limits<float>::quiet_NaN(),0,0};assert(!Off(bad));
 IniSections={{"NebulaLight",{{"shadows",{1}}}}};NebulaVolume::RegisterNebula(&a,"shared.ini");assert(!Off(center));
 assert(Shadows(center).Asteroids && !Shadows(center).Light);
 IniSections={{"NebulaLight",{{"shadows",{1}},{"asteroid_shadows",{0}},{"shadow_light",{1}}},"sphere_system_light"}};
 NebulaVolume::RegisterNebula(&a,"shared.ini",false);
 assert(!Off(center) && !Shadows(center).Asteroids);
 assert(!strcmp(Shadows(center).Light,"sphere_system_light"));
 IniSections={{"LightSource",{{"nickname",{1}}},"Sphere_System_Light"}};
 INI_Reader reader;assert(reader.read_header());
 FGameLight directional,point,constant;
 point.Type=1;constant.Flags=0;
 for(auto* light:{&point,&constant,&directional}) {
   reader.V=-1;
   GameLightLoad(light,&reader);
 }
 assert(G_SystemDirectionalLights.size()==1);
 assert(GameLightFindDirectional(Shadows(center).Light)==&directional);
 assert(!GameLightFindDirectional("missing"));
 IniSections={{"NebulaLight",{{"shadows",{1}},{"asteroid_shadows",{0}},{"shadow_light",{1}}},"sphere_system_light"}};
 GNebulae[0].CameraExcluded=true;assert(!Off(center) && !Shadows(center).Asteroids);
 assert(!Off(edge) && Shadows(edge).Asteroids && !Shadows(edge).Light);
 assert(!Off(far) && Shadows(far).Asteroids);
 GNebulae[0].RingOwner=&a;assert(!Off(center) && Shadows(center).Asteroids);
 NebulaVolume::RegisterNebula(&a,"shared.ini");assert(!Off(center) && !Shadows(center).Asteroids);
 puts("PASS Sphere local object shadows without asteroid casters, including exclusion");
 IniSections={{"Volumetric",{{"cloud_colour_a",{211,196,138}},{"cloud_colour_b",{50,47,37}},{"exclusion_density",{.25f}},{"saturation",{.55f}}}},
              {"Clouds",{{"puff_colora",{255,0,0}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");
 auto v=SettingsFor(&a);
 assert(v.CloudColourA[0]==211.f/255 && v.CloudColourB[2]==37.f/255 && v.ExclusionDensity==.25f);
 assert(v.VolumeSaturation==.55f);
 FMediumParams medium{200,2500};
 Exclusion::NebulaExclusionZone zone{20000};
 assert(ExclusionInsideScale(&zone,medium,v)==.25f);
 IniSections={{"Volumetric",{{"cloud_colour_a",{1,2}},{"exclusion_density",{0}},{"saturation",{-1}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");
 v=SettingsFor(&a);
 assert(v.CloudColourA[0]<0 && v.CloudColourB[0]<0 && ExclusionInsideScale(&zone,medium,v)==0);
 assert(v.VolumeSaturation==0);
 IniSections.clear();NebulaVolume::RegisterNebula(&a,"shared.ini");
 v=SettingsFor(&a);assert(v.ExclusionDensity<0 && v.VolumeSaturation==1);
 assert(std::fabs(ExclusionInsideScale(&zone,medium,v)-2500.f/19800*.15f)<1e-6f);
 puts("PASS independent RGB, explicit quarter/zero density, manual fog_far fallback and reload");
 auto& profile=GStyles[0].Settings;
 profile.Exposure=.6f;profile.DensityScale=.8f;profile.CloudSoftness=.72f;
 profile.CloudScaleM=100;profile.CloudScaleFogDistances=.85f;profile.DetailScale=4.2f;
 profile.FibreClouds=1;profile.WarpScale=1.88f;profile.VeinEmission=19.2f;
 GOverrides[0].Settings.FogColour[0]=.9f;
 IniSections={{"TexturePanels",{{"file",{0}}},"solar\\nebula\\generic_shapes.ini"},
              {"Clouds",{{"puff_shape",{0}}},"walker_cloud1"},
              {"Volumetric",{{"style",{0}},{"brightness",{.5f}},{"contrast",{2}},
                 {"density_scale",{.25f}},{"cloud_scale",{2}},{"detail_scale",{.5f}},
                 {"vein_intensity",{2}},{"vein_frequency",{2}},{"object_fog_scale",{1.25f}},
                 {"step_count",{1}}},"EdGe"}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");
 v=SettingsFor(&a);
 assert(v.FogColour[0]<0 && v.Exposure==.3f && v.DensityScale==.2f && v.CloudSoftness==.36f);
 assert(v.CloudScaleM==200 && v.CloudScaleFogDistances==1.7f && v.DetailScale==2.1f);
 assert(v.VeinEmission==38.4f && v.WarpScale==.94f && v.ObjectFogScale==1.25f && v.StepCount==96);
 profile.Exposure=1;assert(SettingsFor(&a).Exposure==.5f);
 assert(SettingsFor(&b).FogColour[0]==.9f);
 IniSections.back().Text="missing";NebulaVolume::RegisterNebula(&a,"shared.ini");
 assert(SettingsFor(&a).FogColour[0]==.9f);
 IniSections.pop_back();NebulaVolume::RegisterNebula(&a,"manual.ini");
 assert(!strcmp(GNebulae[0].DetectedStyle,"walker"));
 IniSections.pop_back();NebulaVolume::RegisterNebula(&a,"manual.ini");
 assert(!strcmp(GNebulae[0].DetectedStyle,"generic"));
 strcpy_s(GStyles[0].File,"crow_exclusion");
 IniSections={{"Volumetric",{{"style",{0}},{"fog_colour",{36.975f,61.2f,135.15f}},{"vein_emission",{11}}},"crow_exclusion"}};
 NebulaVolume::RegisterNebula(&a,"shared.ini");v=SettingsFor(&a);
 assert(std::fabs(v.FogColour[0]-.145f)<1e-7f && std::fabs(v.FogColour[1]-.24f)<1e-7f);
 assert(std::fabs(v.FogColour[2]-.53f)<1e-7f && v.VeinEmission==11 && v.ObjectFogScale==1);
 IniSections.clear();
 puts("PASS local styles, neutral scales, hot reload, old overrides, puff/panel fallback and Sigma-13");
 strcpy_s(GStyles[0].File,"edge");
 profile.ReplaceObjectFog=profile.ReplaceFogOverlay=profile.ReplaceFillSheets=0;
 IniSections={{"Volumetric",{{"style",{0}},{"interior_mist",{.12f}}},"edge"}};
 NebulaVolume::RegisterNebula(&b,"m8_lair_enter_nebula.ini");
 v=SettingsFor(&b);
 assert(!b.ExclusionMgr && v.InteriorMist==.12f && v.ExclusionMist==0);
 assert(v.ReplaceObjectFog==1 && v.ReplaceFogOverlay==1 && v.ReplaceFillSheets==1);
 double lairEye[3]={10,20,30};
 for(float immersion:{0.f,.5f,1.f})
   assert(InteriorMistWeight(&b,v,lairEye,immersion)==immersion);
 assert(SettingsFor(&a).InteriorMist==0 && profile.ReplaceObjectFog==0);
 NebulaVolume::RegisterNebula(&b,"m8_lair_enter_nebula.ini",false);
 assert(SettingsFor(&b).Enabled==0);
 IniSections={{"Volumetric",{{"style",{0}},{"interior_mist",{0}}},"edge"}};
 NebulaVolume::RegisterNebula(&b,"m8_lair_enter_nebula.ini");
 v=SettingsFor(&b);
 assert(InteriorMistWeight(&b,v,lairEye,1)==0);
 assert(v.ReplaceObjectFog==0 && v.ReplaceFogOverlay==0 && v.ReplaceFillSheets==0);
 IniSections.clear();
 puts("PASS Lair local interior mist without exclusions, boundary, opt-out and reset");
 puts("PASS nebula.ini shadow permission, defaults, entry/exit, volume-off and exclusion independence, reload and invalid positions");
 GOverrides.clear();GStyles.clear();GSettings.RenderInExclusion=1;
 for(auto* nebula:{&a,&b}){
   NebulaVolume::RegisterNebula(nebula,"global.ini");
 }
 for(auto& registered:GNebulae)registered.CameraExcluded=true;
 assert(SettingsFor(&a).Enabled==1 && SettingsFor(&b).Enabled==1);
 NebulaVolume::RegisterNebula(&a,"global.ini",false);assert(SettingsFor(&a).Enabled==0);
 FNebulaOverride legacy;strcpy_s(legacy.File,"global");legacy.Settings.RenderInExclusion=0;
 GOverrides.push_back(legacy);assert(SettingsFor(&b).Enabled==0);
 puts("PASS global continuous exclusions inherited by independent instances; explicit opt-out still works");
 // Use Sphere's file override with user quality forcing the volume on.
 GNebulae.clear();
 GOverrides.clear();
 sphere.Radius=35000;
 FNebulaOverride local;strcpy_s(local.File,"sphere_nebula");
 local.Settings.RenderInExclusion='''+sphere_switch[0]+r''';
 local.Settings.ExclusionFadeDistance='''+sphere_fade[0]+r''';
 local.Settings.ExclusionFadeInset='''+sphere_inset[0]+r''';
 local.Settings.ExclusionMist='''+sphere_mix[0]+r''';
 local.Settings.ReplaceObjectFog=1;
 local.Settings.ReplaceFogOverlay=1;
 local.Settings.ReplaceFillSheets=1;
 GOverrides.push_back(local);
 NebulaVolume::RegisterNebula(&sphereNebula,"solar\\nebula_mod\\sphere_nebula.ini");
 NebulaVolume::RegisterNebula(&b,"sphere2_nebula.ini");
 GNebulae[1].CameraExcluded=true;
 for(float radius:{40001.f,37500.f,35001.f,35000.f,34999.f,0.f,34999.f,35001.f}){
   float point[3]={radius,0,0};
   GNebulae[0].CameraExcluded=CameraInsideNebulaExclusion(&sphereNebula,point);
   auto settings=SettingsFor(&sphereNebula,&GNebulae[0].RetailObjectFog);
   assert(settings.Enabled>.5f && settings.RealBackground==1 && settings.ExclusionMist>0);
   assert(!GNebulae[0].RetailObjectFog);
   GEntryCount=settings.Enabled>.5f ? 1 : 0;
   GEntries[0].Nebula=&sphereNebula;
   GEntries[0].Settings=settings;
   assert(NebulaVolume::ReplacesFogOverlay(&sphereNebula));
   assert(NebulaVolume::UsesVolumeForObjectSurfaces(&sphereNebula));
   assert(NebulaVolume::UsesForegroundObjectFog(&sphereNebula));
   assert(NebulaFogSolarHull(2,0x4000)); // NON_TARGETABLE Dyson blocks and generators
   for(int quality:{1,2,3}){
     GraphicsSettings::quality=quality;
     assert(NebulaFogShapeScope(&sphereNebula)==(quality>=2 ? 512u : 0u));
     assert(NebulaFogShapeScope(&b)==(quality>=2 ? 512u : 0u));
   }
   assert(NebulaVolume::UsesMaterialFog(&sphereNebula)); // visibility still uses the registry
   assert(NebulaVolume::UsesPaintedAsteroidFog(&sphereNebula));
   assert(SettingsFor(&b).Enabled==1);
 }
 puts("PASS continuous Sphere volume and object shaders inside and outside, independent Sphere2");
 const auto settings=SettingsFor(&sphereNebula);
 const double start=sphere.Radius-settings.ExclusionFadeInset;
 const double width=settings.ExclusionFadeInset+settings.ExclusionFadeDistance;
 assert(start==27000 && width==8600);
 for(int direction:{1,-1}){
   float previous=direction>0?1:0;
   for(int step=0;step<=2500;++step){
     const double gap=width*(direction>0?step:2500-step)/2500;
     double eye[3]={0,0,-start-gap};
     float weight=InteriorMistWeight(&sphereNebula,settings,eye,1);
     assert((previous-weight)*direction>=-1.e-6f && std::abs(previous-weight)<.001f);
     if(gap==0) assert(weight==1);
     if(gap==width/2) assert(weight==.5f);
     if(gap==width) assert(weight==0);
     assert(InteriorMistWeight(&sphereNebula,DefaultSettings(),eye,1)==0);
     assert(InteriorMistWeight(&sphereNebula,settings,eye,0)==0);
     previous=weight;
   }
 }
 double side[3]={31300,0,0};
 assert(InteriorMistWeight(&sphereNebula,settings,side,1)==.5f);
 auto disabled=settings;disabled.RenderInExclusion=0;
 assert(InteriorMistWeight(&sphereNebula,disabled,side,1)==0);
 assert(InteriorMistWeight(&b,settings,side,1)==0);
 auto outsideOnly=settings;outsideOnly.ExclusionFadeInset=0;
 for(double r:{0.,25500.,27000.,30000.,31300.,33000.,34000.,35000.,35300.,35600.,36000.,37500.,39999.,40000.,49845.,50000.,50155.}) {
   double eye[3]={0,0,r};
   const float weight=InteriorMistWeight(&sphereNebula,settings,eye,1);
   assert(InteriorMistWeight(&sphereNebula,outsideOnly,eye,1)==(r<=35000?1.f:r==35300?.5f:0.f));
   if(r<=27000) assert(weight==1);
   if(r==30000) assert(weight>.71f && weight<.73f);
   if(r==31300) assert(weight==.5f);
   if(r==33000) assert(weight>.21f && weight<.23f);
   if(r==35000) assert(weight>.013f && weight<.015f);
   if(r>=35600) assert(weight==0);
   if(r>=27000 && r<=35600) printf("Sphere at %.0fm: %.2f%% exterior\n",r,100*(1-weight));
 }
 assert(SettingsFor(&b).ExclusionMist==0);
 printf("PASS Sphere mist %.2f, handoff %.0fm both ways, original exterior at station and prisons\n",settings.ExclusionMist,width);
}
'''
code=prefix+block('struct FRegisteredNebula',True)+'std::vector<FRegisteredNebula> GNebulae;\n'
code+=block('void GameLightLoad(',source=lights)+block('FEngineLight const* GameLightFindDirectional(',source=lights)
code+=block('float Clamp(')+block('float ExclusionInsideScale(')
code+=block('double SurfaceDistance(')+block('float InteriorMistWeight(')
code+=block('void BaseName(')+block('FNebulaOverride const* FindNebulaStyle(')
code+=block('FNebulaVolumeSettings SettingsFor(')+block('void ReadVolumeLook(')
code+=block('void ReadNebulaParameters(')+block('void NebulaVolume::RegisterNebula(')
code+=block('bool NebulaVolume::ExteriorSource(')
code+=block('bool NebulaVolume::UsesMaterialFog(')
code+=block('bool NebulaVolume::UsesObjectFogShape(')+block('bool NebulaVolume::UsesPaintedAsteroidFog(')
code+=block('inline unsigned NebulaFogShapeScope(',source=fog)+block('inline bool NebulaFogSolarHull(',source=fog)
code+=block('bool CameraInsideNebulaExclusion(')+block('NebulaVolume::FLocalShadows NebulaVolume::LocalShadowsAt(')
code+=block('float VolumeTargetScale(')+block('float ExteriorStepCount(')+block('float ExteriorVolumeMix(')
code+=block('struct FVolumeEntry',True)+'FVolumeEntry GEntries[1]; int GEntryCount=0;\n'
code+=block('float CameraGasDensity(')+object_fade
code+=block('FVolumeEntry* FindEntry(')+block('FVolumeEntry const* FullEntry(')
code+=block('bool NebulaVolume::ReplacesObjectFog(')+block('bool NebulaVolume::ReplacesFogOverlay(')
code+=block('bool NebulaVolume::UsesForegroundObjectFog(')+block('bool NebulaVolume::UsesVolumeForObjectSurfaces(')
code+=block('bool NebulaVolume::ReplacesFillSheets(')+block('float NebulaVolume::ExteriorOpacity(')
code+=block('float NebulaVolume::ExteriorFillDetail(')
code+=block('float ExclusionSkipWeight(')+block('float ExclusionMarchScale(')
code+=block('void FadeExclusionSkip(')+puff_probe
code+=block('static bool IsLightCloudFile(',source=panels)
code+=block('void TexturePanelsDrawLightClouds(',source=panels)+tests
cpp=out/'check.cpp';cpp.write_text(code)
vc=sorted(Path('C:/Program Files/Microsoft Visual Studio').glob('*/Community/VC/Tools/MSVC/*'))[-1]
sdk=Path('C:/Program Files (x86)/Windows Kits/10');version=sorted(p.name for p in (sdk/'Include').iterdir() if (p/'um/Windows.h').exists())[-1]
env=dict(os.environ)
env['INCLUDE']=';'.join(map(str,[vc/'include',sdk/f'Include/{version}/ucrt',sdk/f'Include/{version}/shared',sdk/f'Include/{version}/um']))
env['LIB']=';'.join(map(str,[vc/'lib/x86',sdk/f'Lib/{version}/ucrt/x86',sdk/f'Lib/{version}/um/x86']))
subprocess.run([str(vc/'bin/Hostx64/x86/cl.exe'),'/nologo','/O2','/std:c++17','/EHsc','/MT',f'/I{root/"src/include"}',str(cpp),f'/Fe{out/"check.exe"}'],cwd=out,env=env,check=True)
subprocess.run([str(out/'check.exe')],cwd=root,check=True)
