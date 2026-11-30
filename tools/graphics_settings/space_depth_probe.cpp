#include "RP9Ex.h"
#include "RP9DeviceCallCache.h"
#include "dacom_iids.h"
#include "graphics_policy.h"
#include "../src/freelancer/Client/tradelane_exit_light.h"
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
static void R(bool Ok,const char* Text){if(!Ok){printf("FAIL %s\n",Text);exit(3);}}
static void C(HRESULT Hr){if(FAILED(Hr)){printf("FAIL HRESULT %08lx\n",Hr);exit(2);}}
int main()
{
 setvbuf(stdout,nullptr,_IONBF,0);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
 int Values[GraphicsSettings::Count];for(int I=0;I<GraphicsSettings::Count;++I)Values[I]=GraphicsSettings::Default(I);
 for(int Q=1;Q<=3;++Q){Values[GraphicsSettings::Shadows]=Q;
  R(GraphicsSettings::RenderValue(Values,"shadow_near_resolution",8192)==(Q==1?1024:Q==2?4096:8192),"near quality 1K/4K/8K");
  R(GraphicsSettings::RenderValue(Values,"shadow_far_resolution",4096)==(Q==1?1024:Q==2?2048:4096),"far quality unchanged 1K/2K/4K");
  R(GraphicsSettings::RenderValue(Values,"shadow_close_hulls",1)==(Q>=2?1:0),"low leaves ship routing unchanged");
 }
 R(TradeLaneExitRayScale(1.15f)==0 && TradeLaneExitRayScale(.5f)==0 && TradeLaneExitRayScale(0)==1,"exit hold and recovery endpoints");
 float Previous=0;for(int I=50;I>=0;--I){float V=TradeLaneExitRayScale(I*.01f);R(V>=Previous && V<=1,"smooth ray recovery");Previous=V;}
 puts("PASS quality policy and exit-ray recovery");
 auto* Api=Direct3DCreate9(D3D_SDK_VERSION);R(Api!=nullptr,"D3D9");
 HWND Window=CreateWindowA("STATIC","atmosphere depth check",WS_POPUP,0,0,96,96,0,0,GetModuleHandle(nullptr),nullptr);
 D3DPRESENT_PARAMETERS Pp={};Pp.Windowed=1;Pp.SwapEffect=D3DSWAPEFFECT_DISCARD;Pp.BackBufferWidth=Pp.BackBufferHeight=96;Pp.BackBufferFormat=D3DFMT_A8R8G8B8;
 IDirect3DDevice9* D=nullptr;C(Api->CreateDevice(0,D3DDEVTYPE_HAL,Window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&Pp,&D));
 auto* P=new FDirectX9();P->Outer_=&P->Inner_;P->Device_=D;P->DeviceReady_=1;auto* E=P->Ex_;
 E->BackBufferWidth=E->BackBufferHeight=96;
 IDirect3DTexture9* Depth=nullptr;
 C(D->CreateTexture(96,96,1,D3DUSAGE_DEPTHSTENCIL,D3DFORMAT(MAKEFOURCC('I','N','T','Z')),D3DPOOL_DEFAULT,&Depth,nullptr));
 E->SceneDepth.Kind=Rp9ExTextureSceneDepth;E->SceneDepth.Texture=Depth;E->SceneDepth.Width=E->SceneDepth.Height=96;
 C(Depth->GetSurfaceLevel(0,&E->SceneDepth.Surface));C(D->SetDepthStencilSurface(E->SceneDepth.Surface));
 E->bAtmosphereConfigRead=true;E->AtmosphereThickness=.2f;E->AtmosphereBrightness=.3f;
 E->AtmosphereHaze=.12f;E->AtmosphereVeil=.5f;E->AtmosphereForward=0;
 D3DXMATRIX Id,World,Projection;D3DXMatrixIdentity(&Id);World=Id;World._43=8;
 D3DXMatrixPerspectiveFovLH(&Projection,D3DX_PI/2,1,1,100);
 memcpy(P->Transforms_.World.Values,&World,64);memcpy(P->Transforms_.View.Values,&Id,64);memcpy(P->Transforms_.Projection.Values,&Projection,64);
 auto State=[&](unsigned Id,unsigned Value){P->RenderStates_.MarkDirty(Id,Value);C(D->SetRenderState(D3DRENDERSTATETYPE(Id),Value));};
 State(D3DRS_CULLMODE,D3DCULL_NONE);State(D3DRS_ZENABLE,1);State(D3DRS_ZWRITEENABLE,1);State(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
 State(D3DRS_ALPHABLENDENABLE,0);State(D3DRS_ALPHATESTENABLE,0);State(D3DRS_SCISSORTESTENABLE,0);State(D3DRS_COLORWRITEENABLE,15);
 P->ViewportCache_={0,0,96,96,0,1};P->bViewportRectValid_=P->bDepthRangeValid_=1;C(D->SetViewport(&P->ViewportCache_));
 P->StreamCache_.Fvf=D3DFVF_XYZ;C(D->SetFVF(D3DFVF_XYZ));
 FRPPlanetAtmosphere A={"depth_probe",2,1,{.5f,.7f,1},.6f};
 IDirect3DSurface9 *Target=nullptr,*Read=nullptr;C(D->GetRenderTarget(0,&Target));
 C(D->CreateOffscreenPlainSurface(96,96,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&Read,nullptr));
 auto Sample=[&](unsigned X,unsigned Y){C(D->GetRenderTargetData(Target,Read));D3DLOCKED_RECT L;C(Read->LockRect(&L,0,D3DLOCK_READONLY));
  DWORD V=((DWORD*)((char*)L.pBits+Y*L.Pitch))[X];C(Read->UnlockRect());return V;};
 unsigned ShellChunks=1,CollectedShells=0;
 bool ReverseChunks=false;
 auto Render=[&](float Z,bool Occluder=false,float Min=0,float Span=1){
  C(D->SetDepthStencilSurface(E->SceneDepth.Surface));State(D3DRS_SCISSORTESTENABLE,0);State(D3DRS_ZENABLE,1);State(D3DRS_ZWRITEENABLE,1);
  P->ViewportCache_={0,0,96,96,Min,Min+Span};C(D->SetViewport(&P->ViewportCache_));
  float Value=Z>100?1:Projection._33+Projection._43/Z;
  C(D->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff303030,Min+Span*Value,0));
  C(D->BeginScene());C(P->BeginPlanetAtmosphereScene(1,100));
  if(Occluder){float Sphere[]={0,0,3,1};C(P->AddPlanetAtmosphereOccluder(Sphere));}
  C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;
  R(P->ExAtmosphereBegin() && E->bAtmosphereQueued,"shell deferred before opaque pass");
  R(P->ExAtmosphereBegin() && E->AtmosphereDraws.size()==1,"compound shell groups deduplicated");
  // The native SPH renderer submits separate sphere patches. Their first
  // vertex radii differ by float rounding even for the same material/body.
  for(unsigned I=1;I<ShellChunks;++I){
   FRPPlanetAtmosphere Patch=A;unsigned Steps=ReverseChunks?ShellChunks-I:I;
   for(unsigned J=0;J<Steps;++J)Patch.MeshRadius=std::nextafter(Patch.MeshRadius,3.f);
   C(P->SetPlanetAtmosphere(&Patch));R(P->ExAtmosphereBegin(),"rounded shell patch accepted");
  }
  CollectedShells=unsigned(E->AtmosphereDraws.size());
  C(P->SetPlanetAtmosphere(nullptr));
  C(P->CompositePlanetAtmospheres());R(E->AtmosphereDraws.empty()&&!E->bAtmosphereCollecting,"one-shot frame queue");
#ifdef PLANET_OPTIMIZED
  R(E->AtmosphereCompositeDraws.empty()&&E->AtmosphereCompositeDraws.capacity()>0,"composite storage retained without stale draws");
  R(!E->AtmosphereVs&&!E->AtmospherePs,"queued pass does not initialize legacy shaders");
#endif
  R(!P->RenderStates_.GetPending(D3DRS_SCISSORTESTENABLE),"scissor state restored in lazy cache");
  IDirect3DSurface9* Restored=nullptr;C(D->GetDepthStencilSurface(&Restored));R(Restored==E->SceneDepth.Surface,"depth surface restored");Restored->Release();
  D3DVIEWPORT9 V;C(D->GetViewport(&V));R(V.MinZ==Min && V.MaxZ==Min+Span,"depth range restored");
  C(D->EndScene());return Sample(60,48);
 };
 DWORD Front=Render(4),Inside=Render(7.4f),Back=Render(12),Empty=Render(1000);
 printf("Limb front/inside/back/sky: %08lx %08lx %08lx %08lx\n",Front,Inside,Back,Empty);
 R(Front==0xff303030,"foreground outside atmosphere untouched");
 R((Inside&255)>(Front&255) && (Inside&255)<(Back&255),"partial depth receives partial atmosphere");
 R(Back==Empty,"background objects receive full atmosphere");
#ifdef ATMOSPHERE_STABILITY_CHECK
 unsigned UnstableFrames=0,MinBlue=255,MaxBlue=0;
 for(unsigned Frame=0;Frame<60;++Frame){
  ShellChunks=1+Frame%6;ReverseChunks=(Frame&1)!=0;DWORD Pixel=Render(12);
  MinBlue=(std::min)(MinBlue,unsigned(Pixel&255));MaxBlue=(std::max)(MaxBlue,unsigned(Pixel&255));
  if(Pixel!=Empty || CollectedShells!=1)++UnstableFrames;
 }
 printf("Shell patch jitter: %u/60 unstable frames, blue %u..%u\n",UnstableFrames,MinBlue,MaxBlue);
 ShellChunks=1;
#ifdef ATMOSPHERE_EXPECT_BUG
 R(UnstableFrames>0 && MaxBlue>MinBlue,"installed bug reproduced: repeated full-planet overlays");
#else
 R(UnstableFrames==0 && MinBlue==MaxBlue,"single stable atmosphere across rounded patch submissions");
 // Bodies sharing a material, and deliberately different atmospheric layers,
 // must not collapse into one entry.
 C(P->BeginPlanetAtmosphereScene(1,100));C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;
 R(P->ExAtmosphereBegin(),"first planet");
 P->Transforms_.World.Values[12]=4;R(P->ExAtmosphereBegin(),"second planet with shared material");
 R(E->AtmosphereDraws.size()==2,"separate planet centres retained");P->Transforms_.World.Values[12]=0;
 FRPPlanetAtmosphere Other=A;Other.Name="other_authored_layer";C(P->SetPlanetAtmosphere(&Other));R(P->ExAtmosphereBegin(),"another layer");
 R(E->AtmosphereDraws.size()==3,"distinct material layer retained");
 Other=A;Other.MeshRadius=2.1f;C(P->SetPlanetAtmosphere(&Other));R(P->ExAtmosphereBegin(),"another radius");
 R(E->AtmosphereDraws.size()==4,"distinct shell radius retained");
 C(P->SetPlanetAtmosphere(nullptr));C(P->BeginPlanetAtmosphereScene(1,100));
#endif
#endif
 unsigned PreviousBlue=Front&255;
 for(int I=0;I<=50;++I){unsigned Blue=Render(6+I*.06f)&255;R(Blue>=PreviousBlue,"continuous depth fade, no appearing step");PreviousBlue=Blue;}
 R(Render(7.4f,false,.1f,.8f)==Inside,"nondefault viewport depth range");
 Render(12,true);R(Sample(48,48)==0xff303030,"near airless planet hides distant atmosphere");
 Render(5.8f);DWORD PartialDisc=Sample(48,48);Render(12);DWORD FullDisc=Sample(48,48);
 R(PartialDisc!=0xff303030 && PartialDisc!=FullDisc,"object inside atmosphere over the disc");
 C(D3DXSaveSurfaceToFileA("atmosphere.png",D3DXIFF_PNG,Read,nullptr,nullptr));
 E->SceneDepth.Texture=nullptr;R(P->BeginPlanetAtmosphereScene(1,100)<0&&!E->bAtmosphereCollecting,"missing depth keeps immediate fallback");
 C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;R(P->ExAtmosphereBegin()&&!E->bAtmosphereQueued,"fallback shader remains available");P->ExAtmosphereEnd();
 E->SceneDepth.Texture=Depth;
 puts("PASS production RP9 atmosphere: foreground/interior/background, continuous depth, occlusion, dedup, states, fallback");
 // Actual receiver constants: marked large NPCs use the local maps with the
 // world budget, and clearing the scope must remove that permission.
 C(P->SetLocalShadowReceiver(3|8192));R(E->bShadowReceiverCloseHull&&!E->bShadowReceiverIsPlayer,"large dynamic receiver has its own flag");
 C(P->SetLocalShadowReceiver(0));R(!E->bShadowReceiverCloseHull,"receiver flag reset");
 Read->Release();Target->Release();P->ExReleaseAllGpu();P->Device_=nullptr;P->DeviceReady_=0;delete P;
 D->Release();Api->Release();DestroyWindow(Window);return 0;
}
