// Direct production include; only the engine and game-object services are stubs.
#include <windows.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <vector>
#include <new>
#include "common_server_asteroid.h"

static bool Counting=false;
static size_t Allocations=0,HierarchyReads=0;
void* operator new(size_t size){if(Counting)++Allocations;if(auto* p=malloc(size?size:1))return p;throw std::bad_alloc();}
void* operator new[](size_t size){return ::operator new(size);}
void operator delete(void* p) noexcept {free(p);}
void operator delete[](void* p) noexcept {free(p);}
void operator delete(void* p,size_t) noexcept {free(p);}
void operator delete[](void* p,size_t) noexcept {free(p);}
void* G_InvalidEngineHandle=(void*)-1;
struct Node {unsigned long Joint=0;Node* First=nullptr;Node* Next=nullptr;};
struct IEngine {
    const unsigned long* GetInstanceRelative(void* p){++HierarchyReads;return &static_cast<Node*>(p)->Joint;}
    void* GetRelatedInstance(void* p,int,void* cursor){
        ++HierarchyReads;
        auto* child=cursor==G_InvalidEngineHandle ? static_cast<Node*>(p)->First : static_cast<Node*>(cursor)->Next;
        return child ? child : G_InvalidEngineHandle;
    }
};
namespace DALib {IEngine* Engine;}
struct CSolar {std::vector<int> ContinualAnims;int GateAnimState=4;};
struct FClientGameobj {
    int ManagerKind=2;unsigned Type=0x10;
    CSolar* Object=nullptr;Node* Root=nullptr;
    void get_type(unsigned& type){type=Type;}
    int get_index(){return static_cast<int>(reinterpret_cast<intptr_t>(Root));}
};
#include "space_shadow_solars.inl"

static void Require(bool ok,const char* message){if(!ok){printf("FAIL %s\n",message);exit(1);}}
static volatile unsigned Revision=0;
static void Select(std::vector<FClientGameobj>& objects,bool reverse=false){
    BeginShadowSolarSelection();
    for(size_t i=0;i<objects.size();++i){
        auto& obj=objects[reverse ? objects.size()-1-i : i];
        auto it=G_ShadowSolars.find(&obj);if(it!=G_ShadowSolars.end())it->second.Seen=true;
    }
    FinishShadowSolarSelection();Revision=G_ShadowSceneRevision;
}
int main(){
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    IEngine engine;DALib::Engine=&engine;
    LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);
    for(unsigned count:{8u,64u,256u}){
        Require(G_ShadowSolars.empty(),"previous world not removed");
        std::vector<Node> nodes(count*16);
        std::vector<CSolar> solars(count);
        std::vector<FClientGameobj> objects(count);
        for(unsigned i=0;i<count;++i){
            auto* root=&nodes[i*16];root->First=root+1;
            for(unsigned j=1;j<16;++j)root[j].Next=j<15 ? root+j+1 : nullptr;
            objects[i].Object=&solars[i];objects[i].Root=root;
            RegisterShadowSolar(&objects[i]);
        }
        unsigned prepares=G_ShadowSolarPrepares;
        Select(objects);unsigned revision=Revision;
        Require(G_ShadowFixed.size()==count*16 && G_ShadowLive.empty(),"spawn did not prepare static hierarchy");
        double ms[7]={};size_t allocations=0;
        for(unsigned batch=0;batch<7;++batch){
            LARGE_INTEGER first,last;Allocations=HierarchyReads=0;Counting=true;QueryPerformanceCounter(&first);
            for(unsigned i=0;i<500;++i)Select(objects);
            QueryPerformanceCounter(&last);Counting=false;
            ms[batch]=double(last.QuadPart-first.QuadPart)*1000/hz.QuadPart/500;
            allocations=Allocations/500;
            Require(!Allocations && !HierarchyReads,"stationary frame performed allocations or hierarchy walk");
        }
        Require(Revision==revision && G_ShadowSolarPrepares==prepares,"stationary scene rebuilt");
        std::sort(ms,ms+7);
        printf("solars=%u components=%u prep_ms=%.5f allocations_per_frame=%zu hierarchy_reads=0\n",count,count*16,ms[3],allocations);

        // Camera-only membership changes invalidate once; node ordering does not.
        BeginShadowSolarSelection();FinishShadowSolarSelection();
        Require(G_ShadowFixed.empty() && G_ShadowSceneRevision!=revision,"leaving casters retained");
        Select(objects);revision=Revision;
        Select(objects,true);
        Require(Revision==revision,"selection order affected static revision");

        // Damage event clears borrowed handles before the engine detaches a part.
        ChangeShadowSolar(&objects[0],false);
        Require(G_ShadowFixed.empty() && !G_ShadowSolars.at(&objects[0]).Prepared,"damage retained old handles");
        nodes[0].First=nullptr;Select(objects);
        Require(G_ShadowFixed.size()==count*16-15,"damage did not refresh hierarchy");
        Require(G_ShadowSolarPrepares==prepares+1,"damage refreshed unrelated solars");

        // Script animation permanently enters the live path; no 500 ms polling.
        ChangeShadowSolar(&objects[0],true);Select(objects);
        Require(G_ShadowLive.size()==1,"script animation baked into static cache");
        revision=Revision;Select(objects);Require(Revision==revision,"live animation invalidated fixed map every frame");

        ForgetShadowSolar(&objects[0]);Select(objects);
        Require(G_ShadowLive.empty(),"deleted live root retained");
        RegisterShadowSolar(&objects[0]);Select(objects);
        Require(G_ShadowFixed.size()==count*16-15,"same-address respawn missing");
        auto before=G_ShadowSolarPrepares;RegisterShadowSolar(&objects[0]);
        Require(G_ShadowSolarPrepares==before,"duplicate registration rebuilt");
        ResetShadowSolarSelection();Require(G_ShadowFixed.empty(),"world draw release retained handles");
        Select(objects);Require(G_ShadowFixed.size()==count*16-15,"kept objects lost after queue reset");
        for(auto& object:objects){ForgetShadowSolar(&object);ForgetShadowSolar(&object);}
        Require(G_ShadowFixed.empty() && G_ShadowLive.empty(),"world removal retained handles");
    }
    Node root,slide,turret,child,fixed;
    root.First=&slide;slide.Joint=1;slide.Next=&turret;
    turret.Joint=2;turret.First=&child;turret.Next=&fixed;
    CSolar solar;FClientGameobj object;object.Object=&solar;object.Root=&root;
    RegisterShadowSolar(&object);auto& entry=G_ShadowSolars.at(&object);
    Require(entry.Fixed.size()==2 && entry.Live.size()==3,"joint classification or inheritance");
    ForgetShadowSolar(&object);
    solar.ContinualAnims.push_back(1);RegisterShadowSolar(&object);
    Require(G_ShadowSolars.at(&object).Fixed.empty(),"continual animation cached");ForgetShadowSolar(&object);
    solar.ContinualAnims.clear();solar.GateAnimState=2;RegisterShadowSolar(&object);
    Require(G_ShadowSolars.at(&object).Fixed.empty(),"active gate cached");ForgetShadowSolar(&object);
    for(unsigned type:{1u,2u,4u,SERVER_ASTEROID_TYPE}){
        object.Type=type;RegisterShadowSolar(&object);Require(G_ShadowSolars.empty(),"planet/sun/physical asteroid registered as static");
    }
    puts("PASS system/mission registration, stationary zero allocations/walks, selection, damage, script animation, joints, removal, same-address respawn and world queue reset");
}
