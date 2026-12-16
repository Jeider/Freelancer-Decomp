"""Exercise production registration, permissions and exclusion classification without a GPU."""
import os
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parents[2]
out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'src/obj/nebula_control'
out.mkdir(parents=True,exist_ok=True)
source=(root/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
panels=(root/'src/freelancer/Client/texture_panels.cpp').read_text(encoding='utf-8-sig')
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
#include <cmath>
#include <limits>
#include <string>
struct Vector{float x,y,z;};
struct Zone{Vector Center{0,0,0};float Radius=10;
 double GetImmersion(Vector p)const{float x=p.x-Center.x,y=p.y-Center.y,z=p.z-Center.z;return x*x+y*y+z*z<Radius*Radius?1:0;}};
struct Exclusion{Zone* ZonePtr;struct NebulaExclusionZone{float FogFar;};};
struct FMediumParams{float FogNear,FogDistance;};
struct Manager{std::vector<Exclusion*> Zones;};
struct FNebulaEffect{Manager* ExclusionMgr=nullptr;::Zone* Zone=nullptr;int FlagLoaded=1;};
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
namespace NebulaVolume{void RegisterNebula(FNebulaEffect*,const char*,bool=true);bool ShadowsDisabledAt(float const*);}
namespace NebulaVolume{
 bool ReplacesFillSheets(FNebulaEffect const*);
 float ExteriorOpacity(FNebulaEffect const*,bool);
}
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
 float get_value_float(unsigned i){return IniSections[H].Values[V].second.at(i);}
 bool get_value_bool(unsigned i){return get_value_float(i)!=0;}
};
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
tests=r'''
int main(){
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
 GEntryCount=0;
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
 // Sphere: an exclusion without any mesh covers the entire 40km asteroid field,
 // including the old leaking 35..40km annulus. Outside restores volumetric rendering.
 Zone sphere;sphere.Radius=40000;Exclusion meshless{&sphere};Manager sphereManager;
 sphereManager.Zones.push_back(&meshless);FNebulaEffect sphereNebula;sphereNebula.ExclusionMgr=&sphereManager;
 for(float radius:{0.f,34999.f,35001.f,37500.f,39999.f}){
   float point[3]={radius,0,0};assert(CameraInsideNebulaExclusion(&sphereNebula,point));}
 float sphereOutside[3]={40001,0,0};assert(!CameraInsideNebulaExclusion(&sphereNebula,sphereOutside));
 puts("PASS meshless Sphere exclusion: core and old 35..40km annulus excluded; exterior remains available");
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
 IniSections={{"NebulaLight",{{"shadows",{0}}}}};
 NebulaVolume::RegisterNebula(&a,"shared.ini",false);assert(!GNebulae[0].Shadows);
 assert(!GNebulae[0].ExteriorBits && !GNebulae[0].FillSheets);
 a.Zone=&inside;b.Zone=&outside;
 auto Off=NebulaVolume::ShadowsDisabledAt;
 assert(Off(center));assert(!Off(edge));assert(!Off(far));assert(!Off(nullptr));
 GNebulae[0].CameraExcluded=true;assert(Off(center));
 a.FlagLoaded=0;assert(!Off(center));a.FlagLoaded=1;
 GNebulae[0].RingOwner=&a;assert(!Off(center));GNebulae[0].RingOwner=nullptr;
 float bad[3]={std::numeric_limits<float>::quiet_NaN(),0,0};assert(!Off(bad));
 IniSections={{"NebulaLight",{{"shadows",{1}}}}};NebulaVolume::RegisterNebula(&a,"shared.ini");assert(!Off(center));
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
}
'''
code=prefix+block('struct FRegisteredNebula',True)+'std::vector<FRegisteredNebula> GNebulae;\n'
code+=block('float Clamp(')+block('float ExclusionInsideScale(')
code+=block('void BaseName(')+block('FNebulaOverride const* FindNebulaStyle(')
code+=block('FNebulaVolumeSettings SettingsFor(')+block('void ReadVolumeLook(')
code+=block('void ReadNebulaParameters(')+block('void NebulaVolume::RegisterNebula(')
code+=block('bool CameraInsideNebulaExclusion(')+block('bool NebulaVolume::ShadowsDisabledAt(')
code+=block('float VolumeTargetScale(')+block('float ExteriorStepCount(')+block('float ExteriorVolumeMix(')
code+=block('struct FVolumeEntry',True)+'FVolumeEntry GEntries[1]; int GEntryCount=0;\n'
code+=block('FVolumeEntry* FindEntry(')+block('FVolumeEntry const* FullEntry(')
code+=block('bool NebulaVolume::ReplacesFillSheets(')+block('float NebulaVolume::ExteriorOpacity(')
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
