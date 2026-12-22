"""Production object queue/fog regression, plus the real-asset GPU overlay test."""
import json
from pathlib import Path
import subprocess
import sys
import check_asteroid_mesh as mesh

ROOT=mesh.ROOT
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/fog_coverage/physical_order'
STUB=r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <initializer_list>
#include "common_server_asteroid.h"
struct Vector {float x=0,y=0,z=0;};
namespace Archetype {struct EqObj {bool bNomad=false;};}
struct CObject {unsigned ObjectClass=0x303;Archetype::EqObj* Archetype=nullptr;};
struct CSolar:CObject {unsigned TypeBits=SERVER_ASTEROID_TYPE;};
struct ICamera {float eye[3]={};float nearZ=1,farZ=10000;
 float const* GetPosition(){return eye;}float GetZNear(){return nearZ;}};
using FSpaceCamera=ICamera;
ICamera* AsCamera(FSpaceCamera* p){return p;}
namespace Exclusion {struct NebulaExclusionZone {float FogFar=20000;};}
struct TestPocket {
 Exclusion::NebulaExclusionZone zone;
 bool is_in_exclusion_zone(Vector const& p,Exclusion::NebulaExclusionZone** hit,float* immersion,bool cameraOnly){
  assert(!cameraOnly);
  *immersion=std::fmin(1.f,std::fmax(0.f,(4000.f-std::sqrt(p.x*p.x+p.y*p.y+p.z*p.z))/800.f));
  *hit=*immersion>0?&zone:nullptr;return *hit!=nullptr;
 }
};
struct FNebulaVolumeExclusionAccess {static unsigned Count(TestPocket*){return 1;}};
struct FNebulaEffect {
 TestPocket* ExclusionMgr=nullptr;
 float FogDistance=2500;
 float ZoneExteriorFactor(float const*)const{return 1;}
 float colour[3]={.6f,.35f,.08f};
 float FogFactor(float const* p)const{return p[0]==0?2500.f:20000.f;}
 float GetFloat2AC()const{return 200;}
 unsigned char const* GetAmbientBytes()const{return nullptr;}
 float const* CopyFogRgb(float* p)const{memcpy(p,colour,12);return p;}
};
struct FClientGameobj {int ManagerKind=2;CSolar solar;CObject* Object=&solar;
 unsigned DrawStateA=0,DrawStateB=0,type=SERVER_ASTEROID_TYPE;Vector pos{2700,0,0};
 Vector const& get_position(){return pos;}
 void get_type(unsigned& out){out=type;}
 float Slot178(Vector& centre){centre=pos;return 35;}
 unsigned Slot18c(unsigned* factor){*factor=DrawStateB;return DrawStateA;}
 unsigned* Slot17c(unsigned* lod,void*,void*){*lod=4;return lod;}
};
struct FClientSolarGameobj:FClientGameobj {void* Field_0xe4=nullptr;};
bool ProceduralAsteroidClientOwns(FClientGameobj const*){return false;}
float lastFogEnd=0;unsigned lightingCalls=0;
void FogApplyColorAndRange(float const*,float,float end){lastFogEnd=end;}
struct FEngineLight {};
unsigned char G_AmbientBaseRgb[3],G_AmbientWorkRgb[3],G_AmbientLerpRgb[3];
void EngineLightClearRegisteredList(){}
void EngineLightSetAmbientRgbBytes(unsigned char const*){++lightingCalls;}
int CollectNearbyLights(void**,int,float const*,float,unsigned char){return 0;}
void EngineLightApplyList(FEngineLight* const*,unsigned,ICamera*,float const*){}
double EffectPerfOneMinus(){return 1;}
enum {kGameOptNebula,kGameOptLighting,kGameOptAmbient};bool GetGameOption(int){return true;}
bool trial=true,volume=false,foreground=false;
unsigned NebulaFogShapeScope(FNebulaEffect const* n = nullptr){return trial&&n?512:0;}
enum {kWin3DFog};void Win3DDisable(int cap){assert(cap==kWin3DFog);lastFogEnd=0;}
namespace NebulaVolume {bool UsesForegroundObjectFog(FNebulaEffect const* n){return foreground&&n;}}
namespace NebulaVolume {bool UsesVolumeForObjectSurfaces(FNebulaEffect const* n){return n&&(volume||foreground);}}
namespace NebulaVolume {bool TintObjectAmbient(float const*,unsigned char*){return false;}}
namespace NebulaVolume {bool ReplacesObjectFog(FNebulaEffect*){return volume;}}
namespace NebulaVolume {float SolarMaterialFogEnd(FNebulaEffect*,float const*,float const*);}
FNebulaEffect nebula;FNebulaEffect* G_FieldController=&nebula;int G_FieldEnclosure=1;
float G_SpaceDrawRange=10000,G_DrawCtxZFar=10000,G_FieldRadiusSq=1e10;
const float kDefaultZFar=250000,kNearBucketDistSq=40000;
void CameraSetNearFar(FSpaceCamera* c,float n,float f){c->nearZ=n;c->farZ=f;}
int bucket=-1;void PushNode(unsigned b,FClientGameobj*,float,unsigned){bucket=int(b);}
'''
TEST=r'''
int main(int argc,char**){
 FClientSolarGameobj rock;FSpaceCamera camera;
 // An exterior rock has no local enclosure and stays behind the veil.
 EnqueueObject(&rock,&camera);
 printf("exterior rock: bucket %d\n",bucket);
 if(argc>1){assert(bucket==0);puts("REPRODUCED pre-cover submission");return 0;}
 assert(bucket==0);
 // A rock in the current enclosure, even inside its exclusion, has local depth.
 rock.DrawStateA=unsigned(uintptr_t(&nebula));float immersion=1;memcpy(&rock.DrawStateB,&immersion,4);
 bucket=-1;EnqueueObject(&rock,&camera);assert(bucket==1);
 GameobjUpdateDrawLighting(&rock,&camera);assert(lightingCalls==1&&lastFogEnd==2500);
 // Both foreground and full-volume schedules retain the asteroid after cover.
 volume=true;bucket=-1;EnqueueObject(&rock,&camera);assert(bucket==1);volume=false;
 // A material with no foreground volume retains its own fog range.
 trial=false;
 GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==20000);trial=true;
 // The later solar trial deliberately extends the same handling to stations.
 rock.type=rock.solar.TypeBits=0x100;bucket=-1;EnqueueObject(&rock,&camera);assert(bucket==1);
 GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==2500);
 foreground=true;GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==0);
 rock.type=SERVER_ASTEROID_TYPE;GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==0);
 FClientGameobj ship;ship.ManagerKind=1;ship.type=0x10000;
 ship.DrawStateA=rock.DrawStateA;ship.DrawStateB=rock.DrawStateB;
 bucket=-1;EnqueueObject(&ship,&camera);assert(bucket==1);
 for(bool shape:{false,true}){
  trial=shape;
  foreground=false;GameobjUpdateDrawLighting(&ship,&camera);assert(lastFogEnd==20000);
  foreground=true;GameobjUpdateDrawLighting(&ship,&camera);assert(lastFogEnd==0);
 }
 puts("PASS ship uses foreground depth even without a material mask, fallback restores native range");
 // M06 Dyson sphere. Both Nomad materials need the depth of the solid field
 // before they blend, even when volume fog bypasses the native enclosure test.
 Archetype::EqObj nomad{true};
 FClientSolarGameobj kernel;
 kernel.type=kernel.solar.TypeBits=0x8000;
 FClientGameobj fighter;
 fighter.ManagerKind=1;fighter.type=0x10000;fighter.solar.ObjectClass=0x103;
 FClientGameobj* actors[]={&kernel,&fighter};
 for(auto* actor:actors){
  actor->Object->Archetype=&nomad;
  actor->DrawStateA=ship.DrawStateA;actor->DrawStateB=ship.DrawStateB;
  for(int enclosure:{1,2}){
   G_FieldEnclosure=enclosure;
   for(float metres:{199.f,200.f,201.f,650.f,5231.f}){
    actor->pos.x=metres;
    for(bool replace:{false,true}){
     volume=replace;bucket=-1;EnqueueObject(actor,&camera);assert(bucket==4);
    }
   }
  }
  volume=true;G_FieldEnclosure=0;
  bucket=-1;EnqueueObject(actor,&camera);assert(bucket==3);
  volume=false;actor->DrawStateA=actor->DrawStateB=0;
  G_FieldEnclosure=1;bucket=-1;EnqueueObject(actor,&camera);assert(bucket==3);
  G_FieldEnclosure=2;bucket=-1;EnqueueObject(actor,&camera);assert(bucket==-1);
 }
 volume=true;G_FieldEnclosure=2;
 bucket=-1;EnqueueObject(&ship,&camera);assert(bucket==0);
 volume=false;
 puts("PASS M06 kernel and fighter use the late local pass across 200 m, native culling unchanged");
 rock.type=SERVER_ASTEROID_TYPE;G_FieldEnclosure=0;
 rock.DrawStateA=unsigned(uintptr_t(&nebula));GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==0);
 foreground=false;rock.DrawStateA=rock.DrawStateB=0;
 rock.type=rock.solar.TypeBits=SERVER_ASTEROID_TYPE;G_FieldEnclosure=0;bucket=-1;EnqueueObject(&rock,&camera);assert(bucket==0);
 GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==0);
 G_FieldEnclosure=1;G_FieldController=nullptr;bucket=-1;EnqueueObject(&rock,&camera);assert(bucket==0);
 GameobjUpdateDrawLighting(&rock,&camera);assert(lastFogEnd==0);
 // Keep existing object range/culling rules, including unrelated solar buckets.
 G_FieldController=&nebula;G_FieldEnclosure=2;bucket=-1;EnqueueObject(&rock,&camera);assert(bucket==-1);
 puts("PASS real enqueue/lighting: clear-zone transition, camera fog range, native scopes and existing culling");
 // Bielefeld sphere, radius 4000 with an 800 m edge. Look at its centre
 // from both sides of the boundary, including the case where the eye is outside.
 TestPocket pocket;nebula.ExclusionMgr=&pocket;
 float centre[]={0,0,0}, eye[]={0,0,0};
 float previous=1, largestStep=0;
 for(int metres=1000;metres<=7000;metres+=10){
  eye[0]=float(metres);
  float end=NebulaVolume::SolarMaterialFogEnd(&nebula,eye,centre);
  float transmission=std::fmax(0.f,1-(metres-200)/(end-200));
  if(metres<=3200)assert(std::abs(end-20000)<.1f);
  if(metres==4200)assert(transmission>.55f);
  if(metres==7000)assert(transmission==0);
  if(metres>1000){assert(transmission<=previous+.0001f);largestStep=std::fmax(largestStep,previous-transmission);}
  previous=transmission;
 }
 assert(largestStep<.01f);
 float gas[]={8000,0,0};assert(std::abs(NebulaVolume::SolarMaterialFogEnd(&nebula,eye,gas)-2700)<.01f);
 printf("PASS OM15 station approach, gas and pocket ranges, largest 10 m transmission change %.5f\n",largestStep);
}
'''

def cpu_check(expect_bug=False):
    sys.path.insert(0,str(ROOT/'tools/physics'))
    from check_gravity import function
    folder=OUT/'probe';folder.mkdir(parents=True,exist_ok=True)
    source=folder/'queue.cpp'
    target='src/freelancer/Client/space_scene_obj_draw.cpp'
    policy=function('src/freelancer/Client/nebula_fog_shape.h','inline bool NebulaFogSolarHull(')
    material_range=function('src/freelancer/Client/nebula_volume.cpp','float NebulaVolume::SolarMaterialFogEnd(')
    lighting=function(target,'void StarSysApplyObjectLighting(')
    source.write_text(STUB+policy+material_range+lighting+function(target,'void GameobjUpdateDrawLighting(')+function(target,'void EnqueueObject(')+TEST)
    compiler,env=mesh.compiler_env()
    with (OUT/'queue_build.log').open('w') as log:
        subprocess.run([str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/DFREELANCER_RP9',
            '/Isrc/Include',str(source),'/Fo'+str(folder/'queue.obj'),'/Fe'+str(folder/'queue.exe')],
            env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    result=subprocess.run([str(folder/'queue.exe')]+(['before'] if expect_bug else []),env=env,capture_output=True,text=True)
    (OUT/('queue_before.log' if expect_bug else 'queue_after.log')).write_text(result.stdout+result.stderr)
    print(result.stdout);result.check_returncode()

def main():
    cpu_check('--expect-bug' in sys.argv)
    if '--cpu-only' in sys.argv or '--expect-bug' in sys.argv:return
    import check_asteroid_draw_order as order
    mesh.OUT=OUT;mesh.PROBE=OUT/'probe'
    mesh.EXTRA_DEFINES+=['/DASTEROID_PHYSICAL_ORDER_CHECK']
    mesh.EXTRA_SOURCES+=['tools/nebula_control/check_physical_asteroid_fog.py',
        'tools/nebula_control/install_physical_asteroid_fog.py','src/Include/common_server_asteroid.h',
        'tools/nebula_control/asteroid_physical_order_cases.inl']
    order.main()
    path=OUT/'checks.json';report=json.loads(path.read_text())
    report.update(shader_changes=[],scope='physical Omega-15 asteroids after fog cover, with camera-based range matching distant mesh grid')
    # Guard all shader files as well as the cloud/content inputs used by order.main.
    for root in (ROOT,Path('D:/Games/FL_MOD')):
        for name in ('surface_material.hlsl','far_rocks.hlsl'):
            p=root/'DATA_EXTRA/SHADERS'/name;report['guards'][str(p)]=mesh.digest(p)
    path.write_text(json.dumps(report,indent=2))

if __name__=='__main__':main()
