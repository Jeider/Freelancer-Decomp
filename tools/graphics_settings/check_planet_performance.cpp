#include "RP9Ex.h"
#include "../../src/include/nomad_config_path.h"
#include <d3dx9.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <algorithm>
#include <cmath>
bool Counting=false;size_t Allocations=0;
void* operator new(size_t n){if(Counting)++Allocations;if(void* p=malloc(n?n:1))return p;throw std::bad_alloc();}
void* operator new[](size_t n){return ::operator new(n);}
void operator delete(void* p)noexcept{free(p);}void operator delete[](void* p)noexcept{free(p);}
void operator delete(void* p,size_t)noexcept{free(p);}void operator delete[](void* p,size_t)noexcept{free(p);}
void R(bool ok,const char* text){if(!ok){printf("FAIL %s\n",text);exit(3);}}
void C(HRESULT hr){R(SUCCEEDED(hr),"D3D call");}
void __cdecl Quiet(int,const char*,...){}
template<class F>void Bench(const char* name,F fn,unsigned count=10000){
 for(unsigned i=0;i<100;++i)fn(i);
 double times[5];size_t allocations=0;
 for(int round=0;round<5;++round){Allocations=0;Counting=true;auto begin=std::chrono::steady_clock::now();
  for(unsigned i=0;i<count;++i)fn(i);
  times[round]=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-begin).count()/count;
  Counting=false;allocations=Allocations;
 }
 std::sort(times,times+5);printf("BENCH %s %.1f ns/call, %.2f allocations/call\n",name,times[2],double(allocations)/count);
#ifdef PLANET_OPTIMIZED
 R(allocations==0,"warmed planet path has no allocations");
#endif
}
int main(){
 setvbuf(stdout,nullptr,_IONBF,0);FDUMP=&Quiet;
 auto* api=Direct3DCreate9(D3D_SDK_VERSION);R(api!=nullptr,"D3D9");
 HWND w=CreateWindowA("STATIC","planet initialization probe",WS_POPUP,0,0,64,64,0,0,GetModuleHandle(nullptr),0);
 D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
 IDirect3DDevice9* d=nullptr;C(api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
 auto* p=new FDirectX9();p->Outer_=&p->Inner_;p->Device_=d;p->DeviceReady_=1;auto* e=p->Ex_;
#ifdef PLANET_OPTIMIZED
 C(p->SetPlanetSurface(nullptr));C(p->SetPlanetAtmosphere(nullptr));
 R(!e->bPlanetConfigRead&&!e->bAtmosphereConfigRead,"scope resets do not initialize unused features");
#endif
 // Use the real shader pair and selector. Compilation is outside measured loops.
 FRPPlanetSurface a={"planet_watblucld",1,"planet_ocean_detail.tga","planet_rock_detail.tga",2,3,1000};
 C(p->SetPlanetSurface(&a));
 auto state=[&](unsigned& hash){auto add=[&](void const* data,size_t size){auto* b=(unsigned char const*)data;while(size--)hash=(hash^*b++)*16777619u;};
  add(&e->bPlanetRequested,sizeof(bool));add(&e->PlanetMode,4);add(&e->PlanetWater,4);
  for(float x:{e->PlanetTile0,e->PlanetTile1,e->PlanetMeshRadius,e->PlanetReliefNow,e->PlanetGlintNow})add(&x,4);
  add(e->PlanetLayers,sizeof(e->PlanetLayers));add(e->PlanetElevation,sizeof(e->PlanetElevation));add(e->PlanetGlow,sizeof(e->PlanetGlow));
  add(e->PlanetSurface,sizeof(e->PlanetSurface));add(e->PlanetStorms,sizeof(e->PlanetStorms));add(&e->bPlanetGas,sizeof(bool));add(&e->bPlanetSwirl,sizeof(bool));};
 const char* families[]={"planet_watblucld","planet_gasyelcld_side1","planet_gasyelcld_cap","PLANET_GASBLU_SIDE1","planet_desert_side1","planet_moon","planet_mercury","planet_crater","custom_planet","planet_neutron"};
 const char* details[]={"planet_ocean_detail.tga","gas.tga","cloud.tga","crater.tga","rock.tga","ice.tga","grass.tga","city_glow.tga","lava.tga","",nullptr};
 unsigned hash=2166136261u,cases=0;
 for(auto name:families)for(unsigned mode=0;mode<4;++mode)for(auto detail0:details)for(auto detail1:details){
  a.Name=name;a.Mode=mode;a.Detail0=detail0;a.Detail1=detail1;a.MeshRadius=1000+float(cases%7);a.TileRate0=1+float(cases%3);
  auto result=p->SetPlanetSurface(&a);hash=(hash^unsigned(result))*16777619u;state(hash);++cases;
 }
 printf("STATE surface cases=%u hash=%08x\n",cases,hash);
 a={"planet_watblucld",1,"planet_ocean_detail.tga","planet_rock_detail.tga",2,3,1000};
 Bench("surface reset",[&](unsigned){p->SetPlanetSurface(nullptr);});
 Bench("surface terrestrial",[&](unsigned){C(p->SetPlanetSurface(&a));});
 a.Name="planet_gasyelcld_side1";a.Mode=3;
 Bench("surface gas storms",[&](unsigned){C(p->SetPlanetSurface(&a));});
 FRPPlanetAtmosphere at={"planet_watblucld_atmosphere",1000,1,{.5f,.7f,1},.6f};
 Bench("atmosphere selector",[&](unsigned){C(p->SetPlanetAtmosphere(&at));});
 Bench("atmosphere reset",[&](unsigned){C(p->SetPlanetAtmosphere(nullptr));});
 D3DXMATRIX id,projection;D3DXMatrixIdentity(&id);D3DXMatrixPerspectiveFovLH(&projection,1,1,1,100000);
 memcpy(p->Transforms_.World.Values,&id,64);memcpy(p->Transforms_.View.Values,&id,64);memcpy(p->Transforms_.Projection.Values,&projection,64);
 p->Transforms_.World.Values[14]=5000;p->ViewportCache_={0,0,64,64,0,1};p->StreamCache_.Fvf=D3DFVF_XYZ;
 IDirect3DTexture9* depth=nullptr;C(d->CreateTexture(4,4,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&depth,nullptr));
 e->SceneDepth.Texture=depth;
 Bench("atmosphere begin frame",[&](unsigned){C(p->BeginPlanetAtmosphereScene(1,100000));});
#ifdef PLANET_OPTIMIZED
 R(!e->AtmosphereCompositeVs&&!e->AtmosphereVs,"empty frame does not create atmosphere shaders");
#endif
 Bench("atmosphere six patches",[&](unsigned){C(p->BeginPlanetAtmosphereScene(1,100000));
  for(int patch=0;patch<6;++patch){at.MeshRadius=std::nextafter(1000.f,1001.f);C(p->SetPlanetAtmosphere(&at));R(p->ExAtmosphereBegin(),"queued shell");}
  R(e->AtmosphereDraws.size()==1,"deduplicated shell");},2000);
 puts("PASS native selectors, modes, detail names and queued shells");
#ifdef PLANET_OPTIMIZED
 R(e->AtmosphereCompositeVs&&e->AtmosphereCompositePs&&!e->AtmosphereVs,"queued route creates only the needed shader pair");
 // Material numeric inputs and frame inputs are not part of the cached classifier.
 a={"planet_watblucld",1,"planet_ocean_detail.tga","planet_rock_detail.tga",7.5f,8.5f,1234};
 C(p->SetPlanetSurface(&a));R(e->PlanetTile0==7.5f&&e->PlanetTile1==8.5f&&e->PlanetMeshRadius==1234,"live numeric material inputs");
 auto materials=e->PlanetMaterials.size();C(p->SetPlanetSurface(&a));R(e->PlanetMaterials.size()==materials,"reuse existing selection");
 C(p->BeginPlanetAtmosphereScene(1,100000));at.Tint[0]=.25f;at.Tint[1]=.5f;at.Tint[2]=.75f;at.Alpha=.3f;
 C(p->SetPlanetOpacity(.37f));C(p->SetPlanetAtmosphere(&at));R(p->ExAtmosphereBegin(),"modified atmosphere");
 R(e->AtmosphereDraws[0].Opacity==.37f&&e->AtmosphereDraws[0].Pixel[12]==at.Tint[0]/at.Tint[2],"live opacity and changed tint");
 R(e->AtmosphereDraws[0].Pixel[11]==e->AtmosphereBrightness*.5f,"changed density");
 float prior=e->AtmosphereDraws[0].InverseProjection[0];
 C(p->BeginPlanetAtmosphereScene(1,100000));D3DXMatrixPerspectiveFovLH(&projection,.7f,1,1,100000);
 memcpy(p->Transforms_.Projection.Values,&projection,64);C(p->SetPlanetAtmosphere(&at));R(p->ExAtmosphereBegin(),"new projection");
 R(e->AtmosphereDraws[0].InverseProjection[0]!=prior,"projection updates when FOV changes");
 auto clock=e->PlanetClockStart.QuadPart;
 p->ExPlanetResetMaterials();R(e->PlanetMaterials.empty()&&e->AtmosphereMaterials.empty()&&e->AtmosphereDraws.empty()&&!e->AtmosphereMaterialName,"world reset releases material identities");
 C(p->SetPlanetSurface(&a));R(e->PlanetClockStart.QuadPart==clock,"initialization does not restart gas animation");
 char path[MAX_PATH];R(NomadConfigPath(path),"resolve engine configuration");
 R(WritePrivateProfileStringA("Render","planet_relief","11",path)!=0,"write fixture setting");
 R(WritePrivateProfileStringA("Render","atmosphere_exclude","watblu",path)!=0,"write fixture exclusions");
 C(p->ReloadExPrograms());C(p->SetPlanetSurface(&a));C(p->SetPlanetAtmosphere(&at));
 R(e->PlanetReliefNow==11&&!e->bAtmosphereRequested,"reload rebuilds classification and config");
 WritePrivateProfileStringA("Render","planet_relief",nullptr,path);WritePrivateProfileStringA("Render","atmosphere_exclude",nullptr,path);
 C(p->ReloadExPrograms());C(p->SetPlanetSurface(&a));C(p->SetPlanetAtmosphere(&at));
 R(e->PlanetReliefNow==6&&e->bAtmosphereRequested,"settings restored after reload");
 // Own all names; the caller can overwrite and reuse the same address.
 char name[80]="planet_wat_dynamic";a.Name=name;a.Mode=3;a.Detail0="ocean";C(p->SetPlanetSurface(&a));R(e->PlanetWater==3,"water family");
 strcpy(name,"planet_desert_dynamic");C(p->SetPlanetSurface(&a));R(e->PlanetWater==0,"same address different identity");
 strcpy(name,"planet_wat_dynamic");C(p->SetPlanetSurface(&a));R(e->PlanetWater==3,"owned identity survives caller mutation");
 puts("PASS lazy shaders/config, live parameters, FOV, world reset, reload, gas clock and reused string addresses");
#endif
 p->ExReleaseAllGpu();p->Device_=nullptr;p->DeviceReady_=0;delete p;d->Release();api->Release();DestroyWindow(w);
}
