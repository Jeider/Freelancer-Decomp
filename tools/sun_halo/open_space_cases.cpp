// Standalone client submission test. Production functions are extracted by open_space.py.
#include <cmath>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <vector>

struct Vector {float x,y,z;};
struct FTexShape {float U0=0,V0=0,U1=1,V1=1;} shape;
struct Glow {float Scale=4; FTexShape* Field48=&shape; bool Field4C=true;} glow;
struct OwnerObject {Vector position{}; Vector const& get_position(){return position;}} owner;
struct Star {
    OwnerObject* Owner=&owner;
    Glow* StarGlow=&glow;
    bool SunBody=true;
    float Radius=3000;
} star;
struct Node {Star* Sphere;Node* Next;};
Node head{}, entry{&star,&head};
struct List {Node* Sentinel=&head;} stars;
List* StarSphereList(){return &stars;}
void* ResolveShapeTextureHandle(FTexShape const* s){return s==&shape ? &shape : nullptr;}
struct ICamera {
    float Eye[3],View[12]{};
    float* GetPosition(){return Eye;}
    float* GetViewTransform(){return View;}
    bool Project(float*,float*,float*,float*){return true;}
};
struct FNebulaEffect {
    float GetFloat2C4(){return .4f;}
    float GetFloat2C8(){return 2.f;}
} field;
float depth=0;
float SolarNebulaImmersion(){return depth;}
bool G_StarBillboardEnabled=true;
FNebulaEffect* GetSpaceFieldController(){return depth>0 ? &field : nullptr;}
namespace NebulaVolume {
    bool IsFrameActive(){return depth>0;}
    bool ReplacesFogOverlay(FNebulaEffect*){return false;}
}
float NomadConfigFloat(const char*,const char*,float value){return value;}
#include "halo_types.inl"
FRPPlanetSunHalos submitted;
struct IRPPlanetSurface {
    void SetPlanetSunHalos(FRPPlanetSunHalos* h){submitted=*h;}
    void Release(){}
} surface;
namespace Iids {int RPPlanetSurface;}
struct PipelineStub {int QueryInterface(int,void** out){*out=&surface;return 0;}} pipeline;
namespace DALib {PipelineStub* Pipeline=&pipeline;}
std::vector<FPlanetHaloBody> G_PlanetHaloBodies;
#include "halo_client.inl"

void require(bool ok,const char* message)
{
    if(!ok){printf("FAIL %s\n",message);std::exit(2);}
}
int main()
{
    head.Next=&entry;
    ICamera cam{};
    Vector centre{};
    FILE* input=fopen("view.txt","r");
    require(input && fscanf(input,"%f%f%f%f%f%f",&cam.Eye[0],&cam.Eye[1],&cam.Eye[2],
        &centre.x,&centre.y,&centre.z)==6,"captured camera and planet");
    fclose(input);
    G_PlanetHaloBodies.push_back({centre,3000});
    StarSpherePreparePlanetHalos(&cam,true);
    auto const& h=submitted.Suns[0];
    require(submitted.Count==1 && h.Radius==12000 && h.Opacity==1 && h.Texture==&shape,
            "clear sky with no controller uses authored glow");
    FILE* output=fopen("mask.txt","w");
    require(output!=nullptr,"open GPU inputs");
    fprintf(output,"%f %f",h.Radius,h.Opacity);
    fclose(output);
    for(int i=0;i<=1000;++i){
        depth=i/1000.f;
        StarSpherePreparePlanetHalos(&cam,true);
        require(submitted.Count==1 && std::abs(h.Opacity-(1-.2f*depth))<.00001f,
                "continuous handoff to fog");
        require(std::abs(h.Radius-12000*(1+1.6f*depth/h.Opacity))<.02f,"smooth halo radius");
    }
    depth=0;
    StarSpherePreparePlanetHalos(&cam,false);
    require(!submitted.Count,"disabled layer clears previous mask");
    glow.Field4C=false;
    StarSpherePreparePlanetHalos(&cam,true);
    require(h.Opacity==-1,"RGB halo uses luminance path");
    G_PlanetHaloBodies[0]={{2000,0,5000},1200};
    StarSpherePreparePlanetHalos(&cam,true);
    require(!submitted.Count,"foreground planet cannot hide itself");
    G_PlanetHaloBodies[0]={{50000,0,-25000},3000};
    StarSpherePreparePlanetHalos(&cam,true);
    require(!submitted.Count,"disjoint planet avoids halo bindings");
    puts("PASS captured om15, outside, 1001 fog depths, clear/reset, RGB, foreground and off-axis");
}
