// Offline analytic sphere using the actual halo shader and captured rh_mnh view.
// The images visualize opacity only, not an in-game screenshot.
#include <windows.h>
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <algorithm>
#include <vector>
#include <string>
#include <fstream>
#include <sstream>
static void R(bool ok,const char* why){if(!ok){printf("FAIL %s\n",why);exit(3);}}
static void Check(HRESULT h,int line){if(FAILED(h)){printf("FAIL HRESULT %08lx at line %d\n",h,line);exit(2);}}
#define C(h) Check((h),__LINE__)
static std::string Text(const char* file){std::ifstream f(file);R(bool(f),file);std::ostringstream s;s<<f.rdbuf();return s.str();}
int main(){
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);setvbuf(stdout,nullptr,_IONBF,0);
 constexpr unsigned W=1366,H=768;
 HWND window=CreateWindowA("STATIC","planet halo offline check",WS_POPUP,0,0,W,H,0,0,GetModuleHandle(0),0);
 R(window!=nullptr,"hidden diagnostic window");
 auto* api=Direct3DCreate9(D3D_SDK_VERSION);R(api!=nullptr,"D3D9");
 D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferWidth=W;pp.BackBufferHeight=H;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
 IDirect3DDevice9* d=nullptr;C(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
 IDirect3DTexture9* glow=nullptr;C(D3DXCreateTextureFromFileA(d,"glow2.tga",&glow));
 for(int s=3;s<=5;++s){C(d->SetTexture(s,glow));C(d->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_LINEAR));C(d->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR));}
 // Both true production shaders must compile, including the immediate and
 // composite atmosphere paths; the helper is shared with the opacity probe.
 for(auto file:{"planet_surface.hlsl","planet_atmosphere.hlsl"}){
  auto code=Text(file);auto tag=code.find("#include \"solar_halo_visibility.hlsli\"");R(tag!=std::string::npos,"shared include");
  code.replace(tag,std::string("#include \"solar_halo_visibility.hlsli\"").size(),Text("after.hlsli"));
  for(auto entry:{"VSMain","PSMain","VSComposite","PSComposite"}){
   if(std::string(file)=="planet_surface.hlsl"&&std::string(entry).find("Composite")!=std::string::npos)continue;
   ID3DXBuffer *bc=nullptr,*msg=nullptr;HRESULT hr=D3DXCompileShader(code.c_str(),unsigned(code.size()),nullptr,nullptr,entry,entry[0]=='V'?"vs_3_0":"ps_3_0",0,&bc,&msg,nullptr);
   if(msg){puts((char*)msg->GetBufferPointer());msg->Release();}C(hr);bc->Release();
  }
 }
 puts("PASS all 6 production planet shader entry points compile");
 IDirect3DPixelShader9* shaders[2]={};
 for(int mode=0;mode<2;++mode){std::string code=Text(mode?"after.hlsli":"before.hlsli");
  code+=R"(
float4 Body:register(c0);float4 Screen:register(c1);
float4 main(float2 Pixel:VPOS):COLOR0{
 float3 Ray=normalize(float3(((Pixel.x+.5)/Screen.x*2-1)/Screen.z,(1-(Pixel.y+.5)/Screen.y*2)/Screen.w,1));
 float Along=dot(Body.xyz,Ray);float Disc=Body.w*Body.w-dot(Body.xyz,Body.xyz)+Along*Along;
 if(Along<=0||Disc<=0) return float4(-1,-1,-1,1);
 float3 P=Ray*(Along-sqrt(Disc));
 float Outer=Body.w*1.06;float3 A=Ray*(Along-sqrt(Outer*Outer-dot(Body.xyz,Body.xyz)+Along*Along));
)";
  code+=mode?"float S=PlanetHaloVisibility(P,Body);float T=PlanetHaloVisibility(A,Body);":"float S=PlanetHaloVisibility(P);float T=PlanetHaloVisibility(A);";
  code+="return float4(S,T,abs(S-T),1);}";
  ID3DXBuffer *bc=nullptr,*msg=nullptr;HRESULT hr=D3DXCompileShader(code.c_str(),unsigned(code.size()),nullptr,nullptr,"main","ps_3_0",0,&bc,&msg,nullptr);
  if(msg){puts((char*)msg->GetBufferPointer());msg->Release();}C(hr);C(d->CreatePixelShader((DWORD*)bc->GetBufferPointer(),&shaders[mode]));bc->Release();
 }
 IDirect3DSurface9 *target=nullptr,*read=nullptr;
 C(d->CreateRenderTarget(W,H,D3DFMT_A32B32G32R32F,D3DMULTISAMPLE_NONE,0,FALSE,&target,nullptr));
 C(d->CreateOffscreenPlainSurface(W,H,D3DFMT_A32B32G32R32F,D3DPOOL_SYSTEMMEM,&read,nullptr));C(d->SetRenderTarget(0,target));
 C(d->SetRenderState(D3DRS_ZENABLE,0));C(d->SetRenderState(D3DRS_ZWRITEENABLE,0));C(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));C(d->SetRenderState(D3DRS_ALPHABLENDENABLE,0));
 float constants[16]={};std::ifstream input("capture.txt");for(float& f:constants)input>>f;R(bool(input),"captured coordinates");
 float* body=constants;float* sun=constants+4;float* screen=constants+8;float weight[4]={constants[12],0,0,0};
 float suns[12]={sun[0],sun[1],sun[2],sun[3]},uvs[12]={0,0,1,1};
 C(d->SetPixelShaderConstantF(60,suns,3));C(d->SetPixelShaderConstantF(63,uvs,3));C(d->SetPixelShaderConstantF(66,weight,1));
 C(d->SetPixelShaderConstantF(1,screen,1));
 struct V{float x,y,z,w;};V quad[]={{-.5f,-.5f,0,1},{W-.5f,-.5f,0,1},{-.5f,H-.5f,0,1},{W-.5f,H-.5f,0,1}};
 auto render=[&](int mode,const float* sphere){
  C(d->SetPixelShader(shaders[mode]));C(d->SetPixelShaderConstantF(0,sphere,1));C(d->SetFVF(D3DFVF_XYZRHW));
  C(d->BeginScene());C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(V)));C(d->EndScene());
  C(d->GetRenderTargetData(target,read));D3DLOCKED_RECT lock;C(read->LockRect(&lock,nullptr,D3DLOCK_READONLY));
  std::vector<float> pixels(W*H*4);for(unsigned y=0;y<H;++y)memcpy(pixels.data()+y*W*4,(char*)lock.pBits+y*lock.Pitch,W*16);C(read->UnlockRect());return pixels;
 };
 float jumps[2]={},layerDelta[2]={};
 for(int mode=0;mode<2;++mode){auto im=render(mode,body);unsigned interior=0;
  for(unsigned y=1;y<H;++y)for(unsigned x=1;x<W;++x){unsigned k=(y*W+x)*4;
   if(im[k]<0)continue;++interior;layerDelta[mode]=(std::max)(layerDelta[mode],std::abs(im[k]-im[k+1]));
   for(unsigned n:{k-4,k-W*4})if(im[n]>=0)jumps[mode]=(std::max)(jumps[mode],std::abs(im[k]-im[n]));
  }
  R(interior>10000,"captured visible planet coverage");
  printf("%s: maximum interior one-pixel opacity jump %.6f; surface/outer atmosphere difference %.6f\n",mode?"after":"before",jumps[mode],layerDelta[mode]);
  // Red channel is the surface opacity; green is atmosphere opacity.
  C(D3DXSaveSurfaceToFileA(mode?"../after_mask.png":"../before_mask.png",D3DXIFF_PNG,read,nullptr,nullptr));
 }
#ifdef OPEN_SPACE
 auto checkDisc=[&](const float* sphere){
  auto im=render(1,sphere);
  unsigned covered=0;float maxVisible=0;
  for(unsigned k=0;k<im.size();k+=4) if(im[k]>=0){
   ++covered;maxVisible=std::max(maxVisible,std::max(im[k],im[k+1]));
  }
  printf("Om15 radius %.1f, %u pixels, max visible fraction %.8f\n",sphere[3],covered,maxVisible);
  R(covered>10000 && maxVisible<.5f/255.f,"entire rear planet beneath half an 8-bit step");
 };
 checkDisc(body);
 float outer[4]={body[0],body[1],body[2],body[3]*1.06f};
 checkDisc(outer);
 R(layerDelta[1]<.0001f,"paired layers in open space");
 float side[4]={body[0]+body[2]*.5f,body[1],body[2],body[3]};
 auto partial=render(1,side);
 float lo=1,hi=0;
 for(unsigned k=0;k<partial.size();k+=4)if(partial[k]>=0){
  lo=std::min(lo,partial[k]);hi=std::max(hi,partial[k]);
 }
 R(0<lo&&lo<hi&&hi<1,"partial attenuation in the outer glow");
 printf("PASS om15 centre, atmosphere and partial glow %.4f..%.4f\n",lo,hi);
#else
 R(jumps[0]>.3f,"old hard circular cut reproduced");R(jumps[1]<.03f,"hard internal opacity edge removed");
 R(layerDelta[0]>.3f&&layerDelta[1]<.0001f,"surface and atmosphere now agree on halo ordering");
#endif
 float axis[3]={sun[0],sun[1],sun[2]};float length=std::sqrt(axis[0]*axis[0]+axis[1]*axis[1]+axis[2]*axis[2]);for(auto& f:axis)f/=length;
 float signedDistance=(body[0]-sun[0])*axis[0]+(body[1]-sun[1])*axis[1]+(body[2]-sun[2])*axis[2];
 printf("Captured sun-plane / planet: %.3f m vs radius %.3f m\n",signedDistance,body[3]);
 // Entirely foreground bodies remain unchanged, without a bisecting cutoff.
 float front[4]={body[0]-axis[0]*(signedDistance+body[3]*1.5f),body[1]-axis[1]*(signedDistance+body[3]*1.5f),body[2]-axis[2]*(signedDistance+body[3]*1.5f),body[3]};
 auto foreground=render(1,front);for(unsigned k=0;k<foreground.size();k+=4)if(foreground[k]>=0)R(foreground[k]==1&&foreground[k+1]==1,"foreground body preserved");
 weight[0]=0;C(d->SetPixelShaderConstantF(66,weight,1));auto clear=render(1,body);
 for(unsigned k=0;k<clear.size();k+=4)if(clear[k]>=0)R(clear[k]==1&&clear[k+1]==1,"zero halo restores surface/atmosphere");
 puts("PASS actual helper on captured off-axis sphere, paired layers, foreground and clear sky");
 for(auto* s:shaders)s->Release();read->Release();target->Release();glow->Release();d->Release();api->Release();DestroyWindow(window);
}
