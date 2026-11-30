// Isolated GPU replay of colours emitted by the extracted production sprite.
// Synthetic scene: far planet, sorted solar glow, near opaque object, native veil.
// Not a game capture or a full volumetric rendering test.
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
void Check(HRESULT h){if(FAILED(h)){printf("D3D9 error %08lx\n",h);exit(2);}}
struct Vertex{float x,y,z;DWORD colour;};
DWORD Colour(float rgb,float alpha=1){unsigned c=unsigned(std::lround(std::clamp(rgb,0.f,1.f)*255));return DWORD(std::lround(std::clamp(alpha,0.f,1.f)*255))<<24|c<<16|c<<8|c;}
int main(){
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);setvbuf(stdout,nullptr,_IONBF,0);
 HWND w=CreateWindowA("STATIC","solar sprite blending check",WS_POPUP,0,0,64,64,0,0,GetModuleHandle(0),0);
 auto*api=Direct3DCreate9(D3D_SDK_VERSION);assert(api);
 D3DPRESENT_PARAMETERS pp={};pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
 pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
 pp.EnableAutoDepthStencil=TRUE;pp.AutoDepthStencilFormat=D3DFMT_D24S8;
 IDirect3DDevice9*d=nullptr;Check(api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
 D3DMATRIX m={};m._11=m._22=m._33=m._44=1;
 for(auto t:{D3DTS_WORLD,D3DTS_VIEW,D3DTS_PROJECTION})Check(d->SetTransform(t,&m));
 Check(d->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE));Check(d->SetRenderState(D3DRS_LIGHTING,FALSE));
 Check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));Check(d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
 for(auto op:{D3DTSS_COLOROP,D3DTSS_ALPHAOP})Check(d->SetTextureStageState(0,op,D3DTOP_SELECTARG1));
 for(auto arg:{D3DTSS_COLORARG1,D3DTSS_ALPHAARG1})Check(d->SetTextureStageState(0,arg,D3DTA_DIFFUSE));
 auto quad=[&](float left,float right,float z,DWORD c){Vertex q[]={{left,-1,z,c},{left,1,z,c},{right,-1,z,c},{right,1,z,c}};Check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,q,sizeof(Vertex)));};
 auto blend=[&](DWORD src,DWORD dst){Check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE));Check(d->SetRenderState(D3DRS_SRCBLEND,src));Check(d->SetRenderState(D3DRS_DESTBLEND,dst));};
 IDirect3DSurface9*rt=nullptr,*read=nullptr;Check(d->GetRenderTarget(0,&rt));Check(d->CreateOffscreenPlainSurface(64,64,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
 auto sample=[&](int x){Check(d->GetRenderTargetData(rt,read));D3DLOCKED_RECT l;Check(read->LockRect(&l,nullptr,D3DLOCK_READONLY));DWORD c=((DWORD*)((char*)l.pBits+32*l.Pitch))[x];read->UnlockRect();return c&255;};
 FILE*f=fopen("blend_inputs.csv","r");assert(f);char line[512];assert(fgets(line,sizeof(line),f));
 float immersion,oldGlow,newGlow,oldHalo,oldAlpha,newHalo,newAlpha;unsigned rows=0;
 while(fscanf(f,"%f,%f,%f,%f,%f,%f,%f",&immersion,&oldGlow,&newGlow,&oldHalo,&oldAlpha,&newHalo,&newAlpha)==7){
  unsigned nearPixels[2]={},farPixels[2]={};
  for(int mode=0;mode<2;++mode){
   Check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff202020,1,0));Check(d->BeginScene());
   Check(d->SetRenderState(D3DRS_ZENABLE,FALSE));Check(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE));
   // Distant planet drawn first. Ordinary sun glow must be able to brighten it.
   blend(D3DBLEND_ONE,D3DBLEND_INVSRCCOLOR);quad(-1,1,.8f,Colour(mode?newGlow:oldGlow));
   Check(d->SetRenderState(D3DRS_ZENABLE,TRUE));Check(d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE));
   Check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE));quad(-1,0,.2f,0xff204080);
   Check(d->SetRenderState(D3DRS_ZENABLE,FALSE));Check(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE));
   blend(D3DBLEND_SRCALPHA,D3DBLEND_INVSRCALPHA);quad(-1,1,.5f,Colour(0,immersion));
   // The same fixed transmittance for both paths stands in for the visible volume.
   quad(-1,1,.5f,Colour(0,.3f));Check(d->EndScene());
   nearPixels[mode]=sample(16);farPixels[mode]=sample(48);
  }
  assert(nearPixels[0]==nearPixels[1]);
  if(immersion<.99f)assert(farPixels[1]>farPixels[0]);
  // Late halo uses unchanged clear-depth protection. Replay actual emitted RGBA.
  unsigned haloPixels[2]={};
  for(int mode=0;mode<2;++mode){
   Check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff000000,1,0));Check(d->BeginScene());
   Check(d->SetRenderState(D3DRS_ZENABLE,TRUE));Check(d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE));
   Check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE));quad(-1,0,.2f,0xff204080);
   D3DVIEWPORT9 vp={0,0,64,64,1,1};Check(d->SetViewport(&vp));
   Check(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE));blend(D3DBLEND_ONE,D3DBLEND_INVSRCCOLOR);
   quad(-1,1,.8f,Colour(mode?newHalo:oldHalo,mode?newAlpha:oldAlpha));Check(d->EndScene());
   assert(sample(16)==128);haloPixels[mode]=sample(48);
   vp.MinZ=0;Check(d->SetViewport(&vp));
  }
  assert(haloPixels[0]==255);assert(std::abs(int(haloPixels[1])-int(std::lround(immersion*255)))<=1);
  printf("immersion %.2f: distant planet/sun region %u -> %u; late halo %u -> %u; foreground preserved\n",immersion,farPixels[0],farPixels[1],haloPixels[0],haloPixels[1]);++rows;
 }
 assert(rows==6);fclose(f);
 puts("PASS D3D9 HAL: production RGB reaches far background; visible fog still attenuates it; screen halo fades continuously; foreground depth preserved");
 read->Release();rt->Release();d->Release();api->Release();DestroyWindow(w);
}
