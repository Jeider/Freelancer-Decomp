// Audit the linked production implementations; no synthetic replacement selectors.
#include "RP9Ex.h"
#include "RP9FullHairMaterials.h"
#include "RP9BeamMesh.h"
#include "RP9RoomCpuProfile.h"
#include <d3dx9.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <crtdbg.h>
#include <new>

static thread_local bool CountAllocations=false;
static thread_local size_t AllocationCount=0,AllocationBytes=0;
void* operator new(size_t n) {
    if(CountAllocations){++AllocationCount;AllocationBytes+=n;}
    if(void* p=malloc(n?n:1))return p;
    throw std::bad_alloc();
}
void* operator new[](size_t n){return ::operator new(n);}
void operator delete(void* p) noexcept {free(p);}
void operator delete[](void* p) noexcept {free(p);}
void operator delete(void* p,size_t) noexcept {free(p);}
void operator delete[](void* p,size_t) noexcept {free(p);}
static void __cdecl Quiet(int,const char*,...){}
static void Require(bool ok,const char* text){if(!ok){printf("FAIL %s\n",text);exit(2);}}
static void Hr(HRESULT h){Require(SUCCEEDED(h),"D3D call");}

template<class F> void Bench(const char* name,F f,unsigned n=20000) {
    for(unsigned i=0;i<256;++i)f(i);
    double samples[5];size_t allocations=0,bytes=0;
    for(unsigned round=0;round<5;++round){
        AllocationCount=AllocationBytes=0;
        const auto start=std::chrono::steady_clock::now();
        CountAllocations=true;
        for(unsigned i=0;i<n;++i)f(i);
        CountAllocations=false;
        samples[round]=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count()/n;
        allocations=AllocationCount;bytes=AllocationBytes;
    }
    std::sort(samples,samples+5);
    printf("BENCH %-27s ns/call=%.1f allocs/call=%.2f bytes/call=%.1f n=%u repeats=5\n",
        name,samples[2],double(allocations)/n,double(bytes)/n,n);
}

int main(){
    setvbuf(stdout,nullptr,_IONBF,0);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    FDUMP=&Quiet;_set_abort_behavior(0,_WRITE_ABORT_MSG|_CALL_REPORTFAULT);
    for(int kind:{_CRT_WARN,_CRT_ERROR,_CRT_ASSERT}){_CrtSetReportMode(kind,_CRTDBG_MODE_FILE);_CrtSetReportFile(kind,_CRTDBG_FILE_STDERR);}
    HWND w=CreateWindowA("STATIC","offline renderer audit",WS_POPUP,0,0,64,64,0,0,GetModuleHandle(nullptr),0);
    auto* d3d=Direct3DCreate9(D3D_SDK_VERSION);Require(d3d!=nullptr,"D3D9 available");
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    IDirect3DDevice9* device=nullptr;
    Hr(d3d->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device));
    auto* p=new FDirectX9();p->Outer_=&p->Inner_;p->Device_=device;p->DeviceReady_=1;
    auto* e=p->Ex_;
    p->ExRoomMaterialRead();e->bRoomFrame=true;e->bRoomEnabled=true;e->RoomBase="rh_biz_03_base";
    printf("SETUP room profiles=%zu; Release x86 /O2 /MD _ITERATOR_DEBUG_LEVEL=1; linked RP9 sources\n",e->RoomProfiles.size());
    Bench("room_RH_deck",[&](unsigned){p->SetRoomMaterial("r_bs_01","r_bs_01.tga");});
    Bench("room_RH_export_stamp",[&](unsigned){p->SetRoomMaterial("r_bar_03.tga021211150031","r_bar_03.tga021211150031");});
    G_RoomCpuProfile.Frame(true);
    Bench("room_RH_profile_active",[&](unsigned){p->SetRoomMaterial("r_bs_01","r_bs_01.tga");});
    Bench("cpu_timer_scope",[&](unsigned){FRoomCpuScope scope(ERoomCpuSection::Draw);});
    G_RoomCpuProfile.Frame(false);
    e->RoomBase="co_cad_01_base";
    Bench("room_Havana_wall",[&](unsigned){p->SetRoomMaterial("hispahic_m_05","hispahic_m_05.tga");});
    Bench("room_Havana_wood",[&](unsigned){p->SetRoomMaterial("hispahic_m_08","hispahic_m_08.tga");});
    Bench("room_Breton_relief",[&](unsigned){p->SetRoomMaterial("bret_bar#2_11.tga030103145139","bret_bar#2_11.tga030103145139");});
    Bench("character_head",[&](unsigned){p->SetRoomMaterial("pi_pirate1_head","pi_pirate1_head.tga");});
    const auto& hair=kFullHairMaterials[sizeof(kFullHairMaterials)/sizeof(kFullHairMaterials[0])-1];
    Bench("character_hair_last_entry",[&](unsigned){p->SetRoomMaterial(hair.Name,hair.Texture);});
    Bench("room_scope_reset",[&](unsigned){p->SetRoomMaterial(nullptr,nullptr);p->SetRoomDetail(nullptr);});
    e->bRoomFrame=false;e->bShipNormalScope=true;e->bSolarNormalScope=false;
    Bench("ship_material_miss",[&](unsigned){p->SetRoomMaterial("rh_pir_panel01_256D","rh_pir_panel01_256.tga");});
    auto& entry=e->ShipNormalMaps["audit"];
    e->ShipNormalProfiles["rh_pir_panel01_256d|rh_pir_panel01_256.tga"]=&entry;
    Bench("ship_material_hit",[&](unsigned){p->SetRoomMaterial("rh_pir_panel01_256D","rh_pir_panel01_256.tga");});
    Bench("detail_even_outside_room",[&](unsigned){p->SetRoomDetail("detail_wood_grain.tga");});
    e->bShipNormalScope=false;
    Bench("space_unscoped_material",[&](unsigned){p->SetRoomMaterial("mat_o15_a","mat_o15_a.tga");});
    e->bAtmosphereConfigRead=true;e->AtmosphereExclude="sw_center,bh_,blackhole";
    FRPPlanetAtmosphere atmosphere={};atmosphere.Name="planet_watblucld_atmosphere";atmosphere.MeshRadius=1000;atmosphere.Scale=1;
    Bench("atmosphere_selector",[&](unsigned){p->SetPlanetAtmosphere(&atmosphere);});
    // Real selector, valid trivial GPU programs: no shader compilation or pixel drawing in this CPU benchmark.
    ID3DXBuffer* code=nullptr;
    const char* vs="float4 main(float4 p:POSITION):POSITION{return p;}";
    Hr(D3DXCompileShader(vs,(UINT)strlen(vs),nullptr,nullptr,"main","vs_3_0",0,&code,nullptr,nullptr));
    Hr(device->CreateVertexShader((DWORD*)code->GetBufferPointer(),&e->PlanetVs));code->Release();code=nullptr;
    const char* ps="float4 main():COLOR{return float4(1,1,1,1);}";
    Hr(D3DXCompileShader(ps,(UINT)strlen(ps),nullptr,nullptr,"main","ps_3_0",0,&code,nullptr,nullptr));
    Hr(device->CreatePixelShader((DWORD*)code->GetBufferPointer(),&e->PlanetPs));code->Release();
    e->bPlanetConfigRead=true;e->PlanetExclude="sw_center,bh_,blackhole,neutron";
    e->PlanetSwirlList="gasyelcld";
    FRPPlanetSurface planet={};planet.Name="planet_watblucld";planet.Mode=1;
    planet.Detail0="planet_ocean_detail.tga";planet.Detail1="planet_rock_detail.tga";
    Bench("planet_surface_selector",[&](unsigned){p->SetPlanetSurface(&planet);});
    planet.Name="planet_gasyelcld";
    Bench("gas_planet_selector",[&](unsigned){p->SetPlanetSurface(&planet);});
    e->AtmosphereCompositeVs=e->PlanetVs;e->PlanetVs->AddRef();
    e->AtmosphereCompositePs=e->PlanetPs;e->PlanetPs->AddRef();
    IDirect3DTexture9* depthStub=nullptr;
    Hr(device->CreateTexture(4,4,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&depthStub,nullptr));
    e->SceneDepth.Texture=depthStub;
    Bench("atmosphere_frame_ini_check",[&](unsigned){p->BeginPlanetAtmosphereScene(1,100000);});
    // CPU mesh generation is opt-in and currently disabled by empty beam_volume_nodes.
    for(unsigned count:{16u,64u}){
        std::vector<Rp9BeamMesh::Point> points;
        for(unsigned i=0;i<count;++i)points.push_back({D3DXVECTOR3(float(i),sinf(i*.4f)*3,20),1,D3DXVECTOR4(1,1,1,1)});
        char name[48];sprintf_s(name,"volume_beam_curve_%u",count);
        Bench(name,[&](unsigned){bool inside=false;auto mesh=Rp9BeamMesh::Build(points,.5,.5,inside);Require(!mesh.empty(),"beam mesh");},100);
    }
    // Handle owners must return to baseline after repeated create/destroy pairs.
    const auto textures=e->Textures.size(),buffers=e->Buffers.size();
    FRPExRenderTargetDesc rt={};rt.Width=rt.Height=32;rt.Format=RPExFormatA8R8G8B8;
    unsigned char data[256]={};unsigned long indices[]={0,1,2};
    for(unsigned i=0;i<128;++i){
        FRPExTexture *target=nullptr,*volume=nullptr;FRPExBuffer *vb=nullptr,*ib=nullptr;
        Require(p->CreateExRenderTarget(&rt,&target)==GR_OK,"create target");
        Require(p->CreateExVolumeTexture(4,4,4,RPExFormatA8R8G8B8,data,&volume)==GR_OK,"create volume");
        Require(p->CreateExVertexBuffer(sizeof(data),data,&vb)==GR_OK,"create VB");
        Require(p->CreateExIndexBuffer(3,indices,&ib)==GR_OK,"create IB");
        Require(p->DestroyExTexture(target)==GR_OK && p->DestroyExTexture(volume)==GR_OK,"destroy textures");
        Require(p->DestroyExVertexBuffer(vb)==GR_OK && p->DestroyExVertexBuffer(ib)==GR_OK,"destroy buffers");
        Require(e->Textures.size()==textures && e->Buffers.size()==buffers,"handle baseline");
    }
    printf("PASS 128 RT/volume/VB/IB create-destroy cycles return handles to baseline\n");
    // Ring profile caches are keyed by GPU pointer, not texture resource identity/generation.
    std::vector<IDirect3DTexture9*> rings;
    FRPPlanetRing ring={};ring.Shape[1]=ring.Shape[2]=1;
    for(unsigned i=0;i<64;++i){
        IDirect3DTexture9* t=nullptr;Hr(device->CreateTexture(4,4,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&t,nullptr));
        D3DLOCKED_RECT lock;Hr(t->LockRect(0,&lock,nullptr,0));
        for(unsigned y=0;y<4;++y)memset((char*)lock.pBits+y*lock.Pitch,255,16);Hr(t->UnlockRect(0));
        Require(p->ExRingProfile(t,ring)!=nullptr,"ring profile available");rings.push_back(t);
    }
    Bench("ring_profile_cached",[&](unsigned){p->ExRingProfile(rings[0],ring);});
    const auto ringEntries=e->RingProfiles.size();
    for(auto* t:rings)t->Release();
    printf("OBSERVE ring entries after releasing 64 input textures: %zu (before %zu)\n",e->RingProfiles.size(),ringEntries);
    bool reused=false;
    for(unsigned i=0;i<128 && !reused;++i){
        IDirect3DTexture9* t=nullptr;Hr(device->CreateTexture(4,4,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&t,nullptr));
        if(std::find(rings.begin(),rings.end(),t)!=rings.end()){
            D3DLOCKED_RECT lock;Hr(t->LockRect(0,&lock,nullptr,0));
            for(unsigned y=0;y<4;++y)memset((char*)lock.pBits+y*lock.Pitch,0,16);Hr(t->UnlockRect(0));
            auto* profile=p->ExRingProfile(t,ring);
            printf("OBSERVE recycled ring texture address: actual alpha=0 cached alpha=%.3f\n",profile?profile->front():-1.f);
            reused=true;
        }
        t->Release();
    }
    if(!reused)printf("OBSERVE driver did not recycle an old address in this run; stale-key risk remains static\n");
    p->ExReleaseAllGpu();
    printf("OBSERVE ring entries after ExReleaseAllGpu: %zu; minimum profile payload %zu bytes\n",e->RingProfiles.size(),e->RingProfiles.size()*256*sizeof(float));
    // FDirectX9 owns the supplied device and releases it on shutdown.
    delete p;d3d->Release();DestroyWindow(w);
    printf("PASS audit complete; selector times include allocation counter; not frame/GPU timings\n");
}
