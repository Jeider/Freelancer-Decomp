"""Extract the production CPU transmission body and exercise it with geometric zones."""
from pathlib import Path

s = Path('src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
body = s[s.index('float NebulaVolume::EffectVisibility('):s.index('float NebulaVolume::SegmentNebulaLength(')]
prefix = r'''
#include <cmath>
#include <vector>
#include <cassert>
#include <cstdio>
#include <limits>
struct Vector { float x=0,y=0,z=0; };
struct Zone {
 Vector Centre; float Radius=1000,EdgeFraction=0;
 Vector const& GetPos() const {return Centre;}
 float GetRadius() const {return Radius;}
 double GetImmersion(Vector p) const {
  double x=p.x-Centre.x,y=p.y-Centre.y,z=p.z-Centre.z;
  double r=sqrt(x*x+y*y+z*z)/Radius;
  if(r>=1)return 0;
  return EdgeFraction>0 && r>1-EdgeFraction ? (1-r)/EdgeFraction : 1;
 }
};
float Clamp(float x,float a,float b){return x<a?a:x>b?b:x;}
struct Exclusion { Zone* ZonePtr=nullptr;float FogFar=10000;};
struct Manager {std::vector<Exclusion*> Items;};
struct FNebulaVolumeSettings {float Enabled=1,ExclusionDensityScale=1,ExclusionDensity=-1,Coverage=.4f;};
struct FMediumParams {float FogNear,FogDistance,HazeSigma,CloudSigma;};
struct FNebulaEffect { ::Zone* Zone=nullptr;int FlagLoaded=1;Manager* ExclusionMgr=nullptr;
 float Near=0,Distance=1000,Sigma=.001f,Cloud=0;FNebulaVolumeSettings Settings;};
struct Entry {FNebulaEffect* Nebula;void* RingOwner=nullptr;};
std::vector<Entry> GNebulae;bool GbProgramFailed=false;
namespace RenderEx {bool IsAvailable(){return true;}}
FNebulaVolumeSettings SettingsFor(FNebulaEffect const* n){return n->Settings;}
void ComputeMedium(FNebulaEffect const*n,FNebulaVolumeSettings const&,FMediumParams*m){*m={n->Near,n->Distance,n->Sigma,n->Cloud};}
float ExclusionInsideScale(Exclusion const* e,FMediumParams const&m,FNebulaVolumeSettings const&s){
 if(s.ExclusionDensity>=0)return s.ExclusionDensity;
 return Clamp((e->FogFar>m.FogNear?Clamp(m.FogDistance/(e->FogFar-m.FogNear),0,1):1)*s.ExclusionDensityScale,0,1);
}
struct FNebulaVolumeExclusionAccess{
 static int Count(Manager const*m){return (int)m->Items.size();}
 static Exclusion const* At(Manager const*m,int i){return m->Items[i];}
};
namespace NebulaVolume {float EffectVisibility(float const*,float const*,float CloudWeight=0);}
'''
tests = r'''
int main(){
 Zone z;FNebulaEffect n;n.Zone=&z;GNebulae={{&n}};
 float a[3]={-2000,0,0},b[3]={0,0,0},c[3]={2000,0,0},front[3]={-1500,0,0};
 auto V=[](float const* from,float const* to){return NebulaVolume::EffectVisibility(from,to);};
 assert(V(a,front)==1);assert(fabs(V(a,b)-exp(-1.))<.0001);
 assert(fabs(V(a,c)-exp(-2.))<.0001);assert(fabs(V(b,a)-exp(-1.))<.0001);
 assert(V(a,a)==1);assert(V(nullptr,b)==0);
 float bad[3]={std::numeric_limits<float>::quiet_NaN(),0,0};assert(V(a,bad)==0);
 puts("PASS segment clipping: outside-inside, through-zone, reverse, foreground, zero length, invalid");
 n.Near=1000;assert(fabs(V(b,c)-exp(-.5))<.0001);n.Near=0;
 Zone e;e.Radius=2000;Exclusion ex{&e,10000};Manager mgr;mgr.Items={&ex};n.ExclusionMgr=&mgr;
 assert(fabs(V(a,c)-exp(-.2))<.0001);n.ExclusionMgr=nullptr;
 puts("PASS fog near ramp and exclusion fog distance thinning");
 FNebulaEffect other=n;GNebulae.push_back({&other});assert(fabs(V(a,b)-exp(-2.))<.0001);
 GNebulae[1].RingOwner=&other;assert(fabs(V(a,b)-exp(-1.))<.0001);
 GNebulae[1].RingOwner=nullptr;other.FlagLoaded=0;assert(fabs(V(a,b)-exp(-1.))<.0001);
 puts("PASS overlapping optical depths; unloaded and ring companions excluded");
 GNebulae.resize(1);n.Sigma=0;n.Cloud=.001f;assert(V(a,b)==0);
 n.Cloud=0;assert(V(a,b)==1);n.Settings.Enabled=0;assert(V(a,b)==0);
 n.Settings.Enabled=1;n.Sigma=.004f;float faded=V(a,b);assert(faded>0&&faded<exp(-4.));
 n.Sigma=.005f;assert(V(a,b)==0);
 puts("PASS cloud-only/legacy fallback, deliberately zero density, soft visibility cutoff");
 // Sigma-8, Edge around the Forbes jump hole. Keep the ordinary FX path intact.
 z.Radius=15000;e.Radius=2500;e.EdgeFraction=.2f;n.ExclusionMgr=&mgr;
 n.Settings.ExclusionDensity=.25f;n.Settings.Coverage=.39f;
 n.Near=200;n.Distance=2500;n.Sigma=-logf(.68f)*.8f/n.Distance;n.Cloud=8*.8f/n.Distance;
 float last=1;
 for(int d=0;d<=14000;d+=10) {
   float eye[3]={float(d),0,0};
   float glow=NebulaVolume::EffectVisibility(eye,b,.30f);
   float dense=NebulaVolume::EffectVisibility(eye,b,1);
   assert(glow>=dense);
   assert(glow<=V(eye,b)+.0001f);
   assert(glow<=last+.0001f && last-glow<.006f);
   if(d==530)assert(glow>.94f);
   if(d==3500)assert(glow>.45f&&glow<.52f);
   if(d==5000)assert(glow>.22f&&glow<.28f&&dense<.04f);
   if(d==6500)assert(glow>.10f&&glow<.16f);
   if(d==14000)assert(glow==0);
   if(d==530||d==2500||d==3500||d==5000||d==6500||d==12000)
     printf("Edge %d m: haze %.4f, full clouds %.4f, exterior %.4f\n",d,V(eye,b),dense,glow);
   last=glow;
 }
 n.Settings.ExclusionDensity=0;assert(NebulaVolume::EffectVisibility(a,b,.30f)==1);
 n.ExclusionMgr=nullptr;n.Settings.Coverage=0;
 assert(NebulaVolume::EffectVisibility(a,c,.30f)==V(a,c));
 puts("PASS jump hole attenuation, exclusion, coverage and unchanged late effects");
}
'''
Path('src/obj/nebula_effect_check.cpp').write_text(prefix+body+tests, encoding='utf-8')
print('Generated src/obj/nebula_effect_check.cpp from production EffectVisibility body')
