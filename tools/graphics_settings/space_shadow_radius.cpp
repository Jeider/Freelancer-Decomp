// Actual BuildLocalShadows selection block, with controlled object/camera I/O.
#include <windows.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <vector>
#include "common_server_asteroid.h"
struct Vector {float x=0,y=0,z=0;};
struct Node {unsigned long Joint=0;};
void* G_InvalidEngineHandle=(void*)-1;
struct IEngine {
    const unsigned long* GetInstanceRelative(void* p){return &static_cast<Node*>(p)->Joint;}
    void* GetRelatedInstance(void*,int,void*){return G_InvalidEngineHandle;}
};
namespace DALib {IEngine* Engine;}
namespace Archetype {struct Solar {float SolarRadius=10;};}
struct CSolar {
    std::vector<int> ContinualAnims;int GateAnimState=4;
    Archetype::Solar arch;
    void* get_archetype(){return &arch;}
};
struct FClientGameobj {
    int ManagerKind=2;unsigned Type=0x10;
    CSolar* Object=nullptr;Node* Root=nullptr;FClientGameobj* ListNext=nullptr;
    Vector Position;float Radius=20;
    void get_type(unsigned& type){type=Type;}
    int get_index(){return static_cast<int>(reinterpret_cast<intptr_t>(Root));}
    Vector get_position(){return Position;}
    float Slot178(Vector& center){center=Position;return Radius;}
};
struct FCliDynamicAsteroidGameobj:FClientGameobj {bool bActive=true;float Alpha=1;};
struct ICamera {
    float Position[3]={},View[12]={1,0,0,0,1,0,0,0,1,0,0,0};unsigned CullCalls=0;
    float const* GetPosition(){return Position;}
    float const* GetViewTransform(){return View;}
    int ClassifySphere(float const* p,float r){
        ++CullCalls;return p[2]+r<=0 || std::fabs(p[0])>p[2]+r || std::fabs(p[1])>p[2]+r ? 1 : 4;
    }
    void Yaw(float a){View[0]=View[8]=std::cos(a);View[2]=std::sin(a);View[6]=-View[2];}
};
struct ShadowStub {void AddLocalShadowEclipse(float*,float,float,float){} void AddLocalShadowPlanet(float*,float){}};
bool NativeNebulaObject(FClientGameobj*,ICamera*){return false;}
bool LocalShadowEligible(FClientGameobj*){return true;}
bool IsNpcShip(FClientGameobj*){return false;}
int NpcShipShadowTier(float){return 0;}
bool PlanetEclipseShipShadow(FClientGameobj*,float*){return false;}
float SolarRingShadowReach(float*,float){return 0;}
bool FindSystemSunSphere(float*){return false;}
int NomadConfigInt(char const*,char const*,int fallback){return fallback;}
constexpr int kGameOptDynAsteroids=1;
int GetGameOption(int){return 1;}
FClientGameobj* Head[10]={};
FClientGameobj* ClientObjDb_GetKindHead(int const* kind){return Head[*kind];}
#include "space_shadow_solars.inl"
static void Require(bool ok,char const* text){if(!ok){printf("FAIL %s\n",text);exit(1);}}

std::vector<FClientGameobj*> Select(ICamera* Camera){
    float const* Eye=Camera->GetPosition();float Ray[3]={0,0,1};ShadowStub shadow;auto* Shadows=&shadow;
    // EXTRACT_SELECTION
    std::vector<FClientGameobj*> result;
    for(auto const& c:Casters)result.push_back(c.Go);
    return result;
}

int main(){
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    IEngine engine;DALib::Engine=&engine;ICamera camera;
    std::vector<Node> nodes(300);std::vector<CSolar> solars(300);std::vector<FClientGameobj> objects(300);
    for(unsigned i=0;i<objects.size();++i){
        auto& object=objects[i];object.Object=&solars[i];object.Root=&nodes[i];
        float angle=i*6.283185307f/40.f;
        object.Position={std::sin(angle)*(1000+i),float((int(i)%3-1)*600),std::cos(angle)*(1000+i)};
        object.ListNext=i+1<objects.size()?&objects[i+1]:nullptr;RegisterShadowSolar(&object);
    }
    Head[2]=objects.data();objects[39].ListNext=nullptr;
    auto initial=Select(&camera);Require(initial.size()==40,"off-screen casters missing from bounded selection");
    auto revision=G_ShadowSceneRevision;
    for(int angle=0;angle<360;angle+=5){
        camera.Yaw(angle*3.141592654f/180);auto rotated=Select(&camera);
        Require(rotated==initial,"camera rotation changed shadow casters");
        Require(G_ShadowSceneRevision==revision,"camera rotation invalidated static scene key");
    }
    Require(camera.CullCalls==0,"main-view culling used for shadow casters");
    // A large receiver/caster can intersect the range even if its center is outside.
    objects[40].Position={7000,0,0};objects[39].ListNext=&objects[40];objects[40].ListNext=nullptr;
    Require(Select(&camera).size()==40,"distant system object admitted");
    objects[40].Radius=150;objects[40].Position={5100,0,0};
    Require(Select(&camera).size()==41,"boundary-intersecting hull excluded");
    objects[40].Position={5600,0,0};Require(Select(&camera).size()==41,"existing radial hysteresis lost");
    objects[40].Position={5700,0,0};Require(Select(&camera).size()==40,"hysteresis exceeds bounded reach");
    objects[40].Position={5200,0,0};Require(Select(&camera).size()==40,"unselected object used exit radius");
    objects[40].Position={5100,0,0};Require(Select(&camera).size()==41,"reentry did not restore caster");
    camera.Position[0]=-600;Require(Select(&camera).size()==40,"camera translation did not enforce radius");
    camera.Position[0]=0;
    // Dense systems still obey the existing object budget, regardless of direction.
    for(unsigned i=0;i<objects.size();++i){
        objects[i].ListNext=i+1<objects.size()?&objects[i+1]:nullptr;
        objects[i].Position={float(i),50,1000};
    }
    Require(Select(&camera).size()==256,"solar budget exceeded");
    camera.Position[0]=20000;
    Require(Select(&camera).empty()&&G_ShadowFixed.empty(),"out-of-range system retained shadows");
    puts("PASS actual caster selection: 360-degree invariance, bounded radius, hull extent, hysteresis, translation, 256-solar cap, empty-scene removal");
}
