// Standalone D3D9 asset review and timestamp fixture; never starts the game.
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <d3dx9.h>
#include <fstream>
#include <string>
#include <vector>
#include <map>
#include <cstdio>
#include <cmath>
#include <stdexcept>
#define CHECK(x) do { HRESULT check_result_=(x); if(FAILED(check_result_)){printf("FAILED %s %08lx\n",#x,check_result_);throw std::runtime_error(#x);} }while(0)
struct V {float p[3],n[3],uv[2];};
struct Group {unsigned count;IDirect3DVertexBuffer9* vb;IDirect3DTexture9* tex;float dc[4];unsigned two;};
template<class T> T read(std::ifstream& f){T v{};f.read((char*)&v,sizeof(v));if(!f)throw std::runtime_error("truncated input");return v;}
std::string str(std::ifstream& f){auto n=read<unsigned>(f);std::string s(n,0);f.read(s.data(),n);return s;}
const char* shader=R"(
float4 xaxis:register(c0),yaxis:register(c1),zaxis:register(c2),placement:register(c3),dc:register(c4);
struct In {float3 p:POSITION;float3 n:NORMAL;float2 uv:TEXCOORD0;};
struct Out {float4 p:POSITION;float3 n:TEXCOORD1;float2 uv:TEXCOORD0;};
Out vs(In i){Out o;float3 p=float3(dot(i.p,xaxis.xyz),dot(i.p,yaxis.xyz),dot(i.p,zaxis.xyz));
o.p=float4(p.xy*placement.z+placement.xy,.5-p.z*.2,1);o.n=i.n;o.uv=i.uv;return o;}
sampler2D tex:register(s0);
float4 ps(Out i):COLOR {float4 t=tex2D(tex,i.uv);clip(t.a-.5);
float l=.27+.73*saturate(dot(normalize(i.n),normalize(float3(.4,.65,1))));return float4(t.rgb*dc.rgb*l,1);}
)";
int main(int argc,char** argv){try{
 if(argc!=2)return 2;std::ifstream list(argv[1]);
 HWND hwnd=CreateWindowA("STATIC","asteroid offline GPU",WS_POPUP,0,0,32,32,0,0,GetModuleHandle(0),0);
 auto api=Direct3DCreate9(D3D_SDK_VERSION);if(!api)throw std::runtime_error("D3D9 unavailable");
 D3DADAPTER_IDENTIFIER9 adapter{};CHECK(api->GetAdapterIdentifier(0,0,&adapter));printf("GPU: %s\n",adapter.Description);
 D3DPRESENT_PARAMETERS pp{};pp.Windowed=TRUE;pp.hDeviceWindow=hwnd;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferFormat=D3DFMT_X8R8G8B8;pp.BackBufferWidth=32;pp.BackBufferHeight=32;
 IDirect3DDevice9* d=nullptr;CHECK(api->CreateDevice(0,D3DDEVTYPE_HAL,hwnd,D3DCREATE_HARDWARE_VERTEXPROCESSING|D3DCREATE_FPU_PRESERVE,&pp,&d));
 ID3DXBuffer *code=nullptr,*err=nullptr;IDirect3DVertexShader9* vs;IDirect3DPixelShader9* ps;
 CHECK(D3DXCompileShader(shader,(UINT)strlen(shader),0,0,"vs","vs_3_0",0,&code,&err,0));CHECK(d->CreateVertexShader((DWORD*)code->GetBufferPointer(),&vs));code->Release();
 CHECK(D3DXCompileShader(shader,(UINT)strlen(shader),0,0,"ps","ps_3_0",0,&code,&err,0));CHECK(d->CreatePixelShader((DWORD*)code->GetBufferPointer(),&ps));code->Release();
 CHECK(d->SetVertexShader(vs));CHECK(d->SetPixelShader(ps));CHECK(d->SetFVF(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1));
 d->SetRenderState(D3DRS_ZENABLE,TRUE);d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE);d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE);
 for(auto s:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER,D3DSAMP_MIPFILTER})d->SetSamplerState(0,s,D3DTEXF_LINEAR);
 std::map<std::string,IDirect3DTexture9*> textures;
 std::string filename;
 while(std::getline(list,filename)){if(filename.empty())continue;
  std::ifstream f(filename,std::ios::binary);unsigned levels=read<unsigned>(f),views=read<unsigned>(f),benchmark=read<unsigned>(f);
  if(levels>7||!levels||views!=12)throw std::runtime_error("bad levels");
  std::vector<std::vector<Group>> models(levels);for(auto& level:models){auto ng=read<unsigned>(f);
   for(unsigned j=0;j<ng;++j){Group g{};g.count=read<unsigned>(f);std::string tex=str(f);g.two=read<unsigned>(f);f.read((char*)g.dc,12);g.dc[3]=1;
    if(!textures.count(tex)){IDirect3DTexture9* t;CHECK(D3DXCreateTextureFromFileA(d,tex.c_str(),&t));textures[tex]=t;}g.tex=textures[tex];
    CHECK(d->CreateVertexBuffer(g.count*sizeof(V),D3DUSAGE_WRITEONLY,0,D3DPOOL_MANAGED,&g.vb,0));void* data;CHECK(g.vb->Lock(0,0,&data,0));f.read((char*)data,g.count*sizeof(V));g.vb->Unlock();if(!f)throw std::runtime_error("mesh truncated");level.push_back(g);
   }
  }
  IDirect3DSurface9 *target,*depth;const unsigned tile=160,w=tile*levels,h=tile*views;
  CHECK(d->CreateRenderTarget(w,h,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&target,0));CHECK(d->CreateDepthStencilSurface(w,h,D3DFMT_D24S8,D3DMULTISAMPLE_NONE,0,TRUE,&depth,0));
  CHECK(d->SetRenderTarget(0,target));CHECK(d->SetDepthStencilSurface(depth));CHECK(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff182029,1,0));
  auto draw=[&](unsigned l){for(auto&g:models[l]){CHECK(d->SetStreamSource(0,g.vb,0,sizeof(V)));CHECK(d->SetTexture(0,g.tex));
   CHECK(d->SetPixelShaderConstantF(4,g.dc,1));d->SetRenderState(D3DRS_CULLMODE,g.two?D3DCULL_NONE:D3DCULL_CCW);CHECK(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,g.count/3));}};
  CHECK(d->BeginScene());for(unsigned v=0;v<views;++v){double az=(v%6)*3.141592653589793/3,el=v<6?.35:-.35;
   float axes[12]={(float)cos(az),0,(float)-sin(az),0,(float)(-sin(az)*sin(el)),(float)cos(el),(float)(-cos(az)*sin(el)),0,(float)(sin(az)*cos(el)),(float)sin(el),(float)(cos(az)*cos(el)),0};
   CHECK(d->SetVertexShaderConstantF(0,axes,3));float placement[4]={0,0,.85,0};CHECK(d->SetVertexShaderConstantF(3,placement,1));
   for(unsigned l=0;l<levels;++l){D3DVIEWPORT9 vp{l*tile,v*tile,tile,tile,0,1};CHECK(d->SetViewport(&vp));draw(l);}
  }CHECK(d->EndScene());CHECK(D3DXSaveSurfaceToFileA((filename+".png").c_str(),D3DXIFF_PNG,target,0,0));
  if(benchmark){std::ofstream timing(filename+".csv");timing<<"level,repeat,triangles,draws,gpu_ms\n";
   IDirect3DQuery9 *q0,*q1,*qf,*qd;CHECK(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&q0));CHECK(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&q1));CHECK(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&qf));CHECK(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&qd));
   D3DVIEWPORT9 vp{0,0,w,h,0,1};d->SetViewport(&vp);
   for(unsigned repeat=0;repeat<6;++repeat)for(unsigned l=0;l<levels;++l){unsigned tris=0;for(auto&g:models[l])tris+=g.count/3;
    d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff182029,1,0);CHECK(d->BeginScene());qd->Issue(D3DISSUE_BEGIN);q0->Issue(D3DISSUE_END);
    for(int y=0;y<16;++y)for(int x=0;x<16;++x){float p[4]={-0.94f+x*.125f,-0.94f+y*.125f,.05f,0};d->SetVertexShaderConstantF(3,p,1);draw(l);}
    q1->Issue(D3DISSUE_END);qf->Issue(D3DISSUE_END);qd->Issue(D3DISSUE_END);CHECK(d->EndScene());
    UINT64 a=0,b=0,hz=0;BOOL disjoint=TRUE;while(q1->GetData(&b,sizeof(b),D3DGETDATA_FLUSH)==S_FALSE)Sleep(1);
    CHECK(q0->GetData(&a,sizeof(a),D3DGETDATA_FLUSH));CHECK(qf->GetData(&hz,sizeof(hz),D3DGETDATA_FLUSH));CHECK(qd->GetData(&disjoint,sizeof(disjoint),D3DGETDATA_FLUSH));
    if(disjoint||!hz)throw std::runtime_error("GPU timestamp disjoint");timing<<l<<','<<repeat<<','<<tris*256<<','<<models[l].size()*256<<','<<(b-a)*1000./hz<<'\n';
   }q0->Release();q1->Release();qf->Release();qd->Release();
  }
  for(auto& l:models)for(auto&g:l)g.vb->Release();target->Release();depth->Release();printf("PASS %s\n",filename.c_str());fflush(stdout);
 }
 for(auto&t:textures)t.second->Release();vs->Release();ps->Release();d->Release();api->Release();DestroyWindow(hwnd);return 0;
}catch(std::exception const&e){printf("ERROR %s\n",e.what());return 1;}}
