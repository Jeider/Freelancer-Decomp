// Extract actual production preparation code at run time; no renderer modification.
#include <windows.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <unordered_set>
#include <vector>
#include <new>

static bool Counting=false;
static size_t Allocations=0;
void* operator new(size_t size) {if(Counting) ++Allocations; if(auto* p=malloc(size?size:1))return p;throw std::bad_alloc();}
void* operator new[](size_t size) {return ::operator new(size);}
void operator delete(void* p) noexcept {free(p);}
void operator delete[](void* p) noexcept {free(p);}
void operator delete(void* p,size_t) noexcept {free(p);}
void operator delete[](void* p,size_t) noexcept {free(p);}
void* G_InvalidEngineHandle=(void*)-1;
struct Node {
    float M[12]={1,0,0,0,1,0,0,0,1,0,0,0};
    void* Archetype=(void*)100;
    Node* First=nullptr;
    Node* Next=nullptr;
};
struct IEngine {
    float* GetInstanceTransform(void* p){return static_cast<Node*>(p)->M;}
    void* GetInstanceArchetype(void* p){return static_cast<Node*>(p)->Archetype;}
    void ReleaseHandle(void*){}
    void* GetRelatedInstance(void* p,int,void* cursor) {
        Node* child=cursor==G_InvalidEngineHandle ? static_cast<Node*>(p)->First : static_cast<Node*>(cursor)->Next;
        return child ? child : G_InvalidEngineHandle;
    }
};
namespace DALib {IEngine* Engine;}
struct CSolar {std::vector<int> ContinualAnims;int GateAnimState=4;};
struct FClientGameobj {
    int ManagerKind=2;
    CSolar* Object=nullptr;
    Node* Root=nullptr;
    int get_index(){return static_cast<int>(reinterpret_cast<intptr_t>(Root));}
};
struct Caster {FClientGameobj* Go;};
int NomadConfigInt(const char*,const char*,int value){return value;}
unsigned StarSysGetActiveSystemId(){return 1;}
// EXTRACT_COMPONENTS

static volatile std::uint64_t LastKey=0;
static void Prepare(std::vector<Caster> const& Casters) {
// EXTRACT_PREPARE
    LastKey=Key;
}
static void Require(bool ok,const char* message){if(!ok){printf("FAIL %s\n",message);exit(1);}}
int main() {
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);
    IEngine engine;DALib::Engine=&engine;
    for(unsigned count:{8u,64u,256u}) {
        G_ShadowComponentMotion.clear();G_ShadowSolarCasters.clear();
        std::vector<Node> nodes(count*16);
        std::vector<CSolar> solars(count);
        std::vector<FClientGameobj> objects(count);
        std::vector<Caster> casters(count);
        for(unsigned i=0;i<count;++i) {
            auto* root=&nodes[i*16];root->First=root+1;
            for(unsigned j=1;j<16;++j) {
                root[j].M[9]=float(i*100+j);
                root[j].Next=j<15 ? root+j+1 : nullptr;
            }
            objects[i].Object=&solars[i];objects[i].Root=root;casters[i].Go=&objects[i];
        }
        Prepare(casters);
        // Seed an already stable scene instead of waiting 500 ms in the test.
        for(auto& row:G_ShadowComponentMotion)row.second.ChangedAt=GetTickCount()-1000;
        Prepare(casters);auto key=LastKey;
        double ms[7]={};size_t allocations=0;
        for(unsigned batch=0;batch<7;++batch) {
            LARGE_INTEGER first,last;Allocations=0;Counting=true;QueryPerformanceCounter(&first);
            for(unsigned i=0;i<500;++i)Prepare(casters);
            QueryPerformanceCounter(&last);Counting=false;
            ms[batch]=double(last.QuadPart-first.QuadPart)*1000/hz.QuadPart/500;
            allocations=Allocations/500;
        }
        std::sort(ms,ms+7);Require(LastKey==key,"stable key changed");
        printf("solars=%u components=%u prep_ms=%.5f allocations_per_frame=%zu stable_key=%llu\n",
               count,count*16,ms[3],allocations,static_cast<unsigned long long>(LastKey));
        nodes[1].M[9]+=1;Prepare(casters);Require(LastKey!=key,"moving component retained in fixed cache");
        auto changed=LastKey;Prepare(casters);Require(LastKey==changed,"live component changed stable key");
        solars[0].ContinualAnims.push_back(1);Prepare(casters);
        Require(G_ShadowComponentMotion.size()==(count-1)*16,"animated hierarchy must remain live");
        casters.clear();Prepare(casters);
        Require(G_ShadowComponentMotion.empty() && G_ShadowSolarCasters.empty(),"removed scene not pruned");
    }
    puts("PASS actual collection/prune/sort/hash: stationary key, motion, animation, removal. No world scan/draw cost included.");
}
