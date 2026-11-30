// Compare real renderer selections across the installed profile corpus, without launching the game.
#include "RP9Ex.h"
#include "RP9FullHairMaterials.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <crtdbg.h>
#include <new>
#include "../../src/freelancer/Client/room_draw_layers.h"

static bool Counting=false;
static size_t Allocations=0;
void* operator new(size_t n) { if(Counting)++Allocations; if(void* p=malloc(n?n:1))return p;throw std::bad_alloc(); }
void* operator new[](size_t n){return ::operator new(n);}
void operator delete(void* p) noexcept {free(p);}
void operator delete[](void* p) noexcept {free(p);}
void operator delete(void* p,size_t) noexcept {free(p);}
void operator delete[](void* p,size_t) noexcept {free(p);}
static void __cdecl Quiet(int,const char*,...){}
static void Require(bool ok,const char* text){if(!ok){printf("FAIL %s\n",text);exit(2);}}

template<class F> void Bench(const char* name,F f) {
    for(unsigned i=0;i<256;++i)f();
    double samples[5];size_t allocations=0;
    for(unsigned round=0;round<5;++round){
        Allocations=0;auto start=std::chrono::steady_clock::now();Counting=true;
        for(unsigned i=0;i<20000;++i)f();
        Counting=false;samples[round]=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count()/20000;
        allocations=Allocations;
    }
    std::sort(samples,samples+5);
    printf("BENCH %s ns=%.1f allocs=%.2f\n",name,samples[2],double(allocations)/20000);
}
static unsigned long long Hash=14695981039346656037ull;
static void Bytes(const void* data,size_t n){auto* p=(const unsigned char*)data;for(size_t i=0;i<n;++i){Hash^=p[i];Hash*=1099511628211ull;}}
template<class T> static void Value(T v){Bytes(&v,sizeof(v));}
static void Text(const std::string& s){Bytes(s.c_str(),s.size()+1);}
static void Snapshot(FRp9ExState* e){
    Value(e->RoomFinish);Value(e->bRoomBrick);Value(e->bRoomBrickDraw);Value(e->bRoomMasonry);Value(e->bRoomBretonRelief);
    Value(e->RoomCurrent!=nullptr);
    if(auto* p=e->RoomCurrent){Text(p->Map);Value(p->Normal);Value(p->Roughness);Value(p->Specular);Value(p->Skin);}
}
int main(){
    setvbuf(stdout,nullptr,_IONBF,0);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    FDUMP=&Quiet;_set_abort_behavior(0,_WRITE_ABORT_MSG|_CALL_REPORTFAULT);
    for(int k:{_CRT_WARN,_CRT_ERROR,_CRT_ASSERT}){_CrtSetReportMode(k,_CRTDBG_MODE_FILE);_CrtSetReportFile(k,_CRTDBG_FILE_STDERR);}
    auto* p=new FDirectX9();p->Outer_=&p->Inner_;auto* e=p->Ex_;
    p->ExRoomMaterialRead();e->bRoomFrame=e->bRoomEnabled=true;
    std::vector<std::pair<std::string,std::string>> materials;
    for(const auto& item:e->RoomProfiles){auto sep=item.first.find('|');if(sep!=std::string::npos)materials.emplace_back(item.first.substr(0,sep),item.first.substr(sep+1));}
    for(const auto& h:kFullHairMaterials)materials.emplace_back(h.Name,h.Texture);
    for(const char* s:{"hispahic_m_05","hispahic_m_08","ispahic_m_17","hispahic_m_26","n_city2","the_n_city","alien_nomad_body","unknown","eye","wood",""})materials.emplace_back(s,std::string(s)+".tga");
    for(const char* s:{"bret_bar#2_11.tga030103145139","bret_bar#2_01.tga030103145139","bsbar-8.tga021219125156","wall-1.tga021211150031","bret_bar#3-02.tga021124165307"})materials.emplace_back(s,s);
    const auto original=materials;
    for(auto item:original){for(char& c:item.first)c=(char)toupper((unsigned char)c);for(char& c:item.second)c=(char)toupper((unsigned char)c);materials.push_back(item);}
    for(auto item:original){item.first+=".export";item.second+="021211150031";materials.push_back(item);}
    size_t cases=0;
    for(const char* base:{"rh_biz_03_base","co_cad_01_base","co_och_01_base","br01_01_base","li01_01_base",""}){
        p->SetRoomBase(base);Hash=14695981039346656037ull;
        for(unsigned pass=0;pass<2;++pass)for(bool prop:{false,true})for(bool brick:{false,true})for(const auto& item:materials){
            e->PropFallback=FRp9ExState::RoomProfile{};e->RoomFinish=0;e->bRoomProp=prop;e->bRoomBrick=brick;
            p->SetRoomMaterial(item.first.c_str(),item.second.c_str());Snapshot(e);++cases;
        }
        printf("STATE %s %016llx count=%zu\n",base,Hash,materials.size()*8);
    }
    printf("PASS corpus %zu material pairs, %zu selections, cold/warm, case/export suffix, base/prop/brick contexts\n",materials.size(),cases);
    e->RoomBase="rh_biz_03_base";e->bRoomProp=e->bRoomBrick=false;
    Bench("RH_deck",[&]{p->SetRoomMaterial("r_bs_01","r_bs_01.tga");});
    Bench("RH_export",[&]{p->SetRoomMaterial("r_bar_03.tga021211150031","r_bar_03.tga021211150031");});
    Bench("Havana_wall",[&]{p->SetRoomMaterial("hispahic_m_05","hispahic_m_05.tga");});
    Bench("Havana_wood",[&]{p->SetRoomMaterial("hispahic_m_08","hispahic_m_08.tga");});
    Bench("Breton_bar",[&]{p->SetRoomMaterial("bret_bar#2_11.tga030103145139","bret_bar#2_11.tga030103145139");});
    Bench("head",[&]{p->SetRoomMaterial("pi_pirate1_head","pi_pirate1_head.tga");});
    const auto& h=kFullHairMaterials[sizeof(kFullHairMaterials)/sizeof(kFullHairMaterials[0])-1];
    Bench("hair",[&]{p->SetRoomMaterial(h.Name,h.Texture);});
    Bench("nomad_city",[&]{e->RoomBase="co_och_01_base";p->SetRoomMaterial("the_n_city","the_n_city.tga");});
    Bench("detail",[&]{p->SetRoomDetail("detail_wood_grain.tga");});
    Bench("reset",[&]{p->SetRoomMaterial(nullptr,nullptr);p->SetRoomDetail(nullptr);});
    Bench("same_base",[&]{p->SetRoomBase("rh_biz_03_base");});
    e->bRoomFrame=false;e->bShipNormalScope=true;
    Bench("ship_in_deck_scope",[&]{p->SetRoomMaterial("rh_pir_panel01_256D","rh_pir_panel01_256.tga");});
#ifdef INTERIOR_OPTIMIZED
    e->bRoomFrame=true;e->bShipNormalScope=false;
    p->SetRoomMaterial(h.Name,h.Texture);p->SetRoomMaterial("test_eye","test_eye.tga");
    Require(!e->RoomCurrent && e->RoomFinish==0,"native face cannot inherit the preceding hair finish");
    p->SetRoomMaterial(h.Name,h.Texture);p->SetRoomMaterial(nullptr,nullptr);
    Require(!e->RoomCurrent && e->RoomFinish==0,"scope reset clears finish");
    // Caller storage may be changed/reused: caching addresses would fail this.
    char texture[64]="hispahic_m_05.tga";
    p->SetRoomMaterial("hispahic_fixture",texture);Require(e->bRoomMasonry,"masonry");
    strcpy_s(texture,"hispahic_m_08.tga");
    p->SetRoomMaterial("hispahic_fixture",texture);Require(!e->bRoomMasonry,"reused address selects wood");
    for(const char* tex:{(const char*)nullptr,"",(const char*)nullptr}) {
        p->SetRoomMaterial("hispahic_fixture_null",tex);
        Require(e->bRoomMasonry==(tex!=nullptr),"null/empty diffuse retain their distinct relief guard");
    }
    p->SetRoomMaterial("r_bs_01","r_bs_01.tga");p->SetRoomDetail("detail_wood_grain.tga");
    Counting=true;Allocations=0;
    for(unsigned i=0;i<10000;++i){p->SetRoomMaterial("r_bs_01","r_bs_01.tga");p->SetRoomDetail("detail_wood_grain.tga");p->SetRoomMaterial(nullptr,nullptr);p->SetRoomDetail(nullptr);}
    Counting=false;Require(Allocations==0,"warmed room draw/reset must allocate nothing");
    // The texture fallback index belongs to its renderer, not a global pointer map.
    auto* other=new FDirectX9();other->Outer_=&other->Inner_;other->ExRoomMaterialRead();
    const auto key=e->RoomProfiles.begin()->first;
    const auto diffuse=key.substr(key.find('|')+1);
    auto* wanted=e->RoomByTexture.at(diffuse);wanted->Skin=-1;
    p->SetRoomMaterial("hispahic_owner_test",diffuse.c_str());
    Require(e->RoomCurrent==wanted,"second renderer cannot redirect texture fallback");
    delete other;
    p->SetRoomMaterial("hispahic_owner_test",diffuse.c_str());Require(e->RoomCurrent==wanted,"other renderer destruction preserves owner pointers");
    int owner=0;p->BeginRoomMaterialCache(&owner,"rh_biz_03_base");p->EndRoomMaterialCache(&owner);
    Require(e->RoomSelections.empty() && e->RoomLoadedMaps.empty(),"visit releases lookup caches");
    puts("PASS material hot-path allocations, reset, reused input storage, null texture, renderer ownership and visit lifetime");
#endif
    unsigned seed=1;
    for(unsigned trial=0;trial<128;++trial){
        RoomDrawLayers layers;std::set<signed char> original;
        for(unsigned i=0;i<2048;++i){seed=seed*1664525u+1013904223u;auto value=(signed char)(seed>>24);layers.insert(value);original.insert(value);}
        Require(size_t(layers.end()-layers.begin())==original.size() && std::equal(layers.begin(),layers.end(),original.begin()),"signed layer order/duplicates/full range");
    }
    puts("PASS allocation-free room layer list agrees with signed retail ordering");
    delete p;
}
