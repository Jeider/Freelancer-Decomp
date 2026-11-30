// Production LOD grouping, indexed instance draw and shader on a hidden D3D9 device.
#include <windows.h>
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <algorithm>
#include <vector>
#include <set>
#include <string>
#include <chrono>
#include "RP9MeshInstances.h"
#include "RP9ShaderManifest.h"
#include "../../src/freelancer/Client/asteroid_decor_data.h"
#include "../../src/freelancer/Client/asteroid_lod_policy.h"
#include "../../src/freelancer/Client/asteroid_indexed_geometry.h"
#include "../../src/include/procedural_asteroids.h"
void R(bool v,char const* m){if(!v){printf("FAIL %s\n",m);exit(3);}}
void C(HRESULT h){if(FAILED(h)){printf("HRESULT %08lx\n",h);exit(2);}}
struct FRPExBuffer {IDirect3DVertexBuffer9* vb=nullptr;IDirect3DIndexBuffer9* ib=nullptr;};
using FMeshVertex=AsteroidDecorData::Vertex;
struct FMeshInstance {float CentreRadius[4],Rotation[4];unsigned Colour;};
struct FMeshLod {std::vector<FMeshVertex> Vertices;std::vector<unsigned long> Indices;
 std::vector<FMeshInstance> Instances,Scratch;FRPExBuffer *Geometry=nullptr,*Placement=nullptr,*IndexBuffer=nullptr;
 size_t Capacity=0;float Pixels=0;};
struct FMeshBatch {std::vector<FMeshVertex> Vertices;std::vector<unsigned long> Indices;
 std::vector<FMeshInstance> Instances;std::vector<int> RockIndices;std::vector<unsigned char> LastLod;
 std::vector<FMeshInstance> DrawInstances;std::vector<size_t> DrawIndices,DrawSlots,DirtySlots,DirtyDraws;
 size_t PlacementCapacity=0;
 FRPExBuffer *Geometry=nullptr,*Placement=nullptr,*IndexBuffer=nullptr;FMeshLod Lods[7];unsigned LodCount=1,LodCellRevision=0;
 float SourceRadius=0;FRPExBuffer* Expanded=nullptr;unsigned ExpandedCount=0;};
struct FFarField {FMeshBatch Meshes[3];int TexCount=3;unsigned LodRevision=~0u,LocalMeshRevision=1,LocalCellRevision=1,LodInclude=~0u;
 double LodPixels=0,LodCamera[3]={},Anchor[3]={};float FarDist=6000;};
constexpr HRESULT GR_OK=S_OK;
struct Pipeline {IDirect3DDevice9* d=nullptr;unsigned creates=0,updates=0;
 HRESULT CreateExVertexBuffer(unsigned bytes,void const* data,FRPExBuffer** out){++creates;auto* b=new FRPExBuffer();*out=b;
  auto h=d->CreateVertexBuffer(bytes,0,0,D3DPOOL_MANAGED,&b->vb,nullptr);if(FAILED(h))return h;
  void* p=nullptr;C(b->vb->Lock(0,bytes,&p,0));memcpy(p,data,bytes);return b->vb->Unlock();}
 HRESULT CreateExIndexBuffer(unsigned n,unsigned long const* data,FRPExBuffer** out){auto* b=new FRPExBuffer();*out=b;
  auto h=d->CreateIndexBuffer(n*4,0,D3DFMT_INDEX32,D3DPOOL_MANAGED,&b->ib,nullptr);if(FAILED(h))return h;
  void* p=nullptr;C(b->ib->Lock(0,n*4,&p,0));memcpy(p,data,n*4);return b->ib->Unlock();}
 HRESULT UpdateExVertexBuffer(FRPExBuffer* b,unsigned offset,unsigned bytes,void const* data){++updates;void* p=nullptr;
  auto h=b->vb->Lock(offset,bytes,&p,0);if(FAILED(h))return h;memcpy(p,data,bytes);return b->vb->Unlock();}
 void DestroyExVertexBuffer(FRPExBuffer* b){if(b->vb)b->vb->Release();if(b->ib)b->ib->Release();delete b;}
}pipeline;
namespace RenderEx {Pipeline* GetPipelineEx(){return &pipeline;}}
#include "../../src/freelancer/Client/asteroid_lod_batches.inl"
#include "../../src/freelancer/Client/asteroid_placement_updates.inl"
#ifdef BAND_LOD_CHECK
#include "band_production.inl"
#endif
void query(IDirect3DQuery9* q,void* data,unsigned size){auto t=GetTickCount();HRESULT h;
 while((h=q->GetData(data,size,D3DGETDATA_FLUSH))==S_FALSE){R(GetTickCount()-t<10000,"GPU timeout");Sleep(0);}C(h);}
int main(int argc,char**argv){
 R(argc==5,"shader folder, cache folder, texture, output prefix");setvbuf(stdout,nullptr,_IONBF,0);
 for(auto const& model:AsteroidDecorData::Models)for(unsigned l=0;l<model.count;++l){auto const& level=model.levels[l];
  std::vector<FMeshVertex> corners;for(unsigned i=0;i<level.indicesCount;++i)corners.push_back(level.vertices[level.indices[i]]);
  auto compact=corners;std::vector<unsigned short> indices(corners.size());
  unsigned count=AsteroidDecorIndices::Compact((unsigned char*)compact.data(),32,unsigned(compact.size()),indices.data());
  R(count<=corners.size(),"bounded compaction");for(unsigned i=0;i<corners.size();++i)
   R(indices[i]<count&&!memcmp(&corners[i],&compact[indices[i]],32),"sprite compaction preserves every attribute");
 }
 auto* api=Direct3DCreate9(D3D_SDK_VERSION);R(api!=nullptr,"D3D9");IDirect3DDevice9* d=nullptr;
 HWND w=CreateWindowA("STATIC","indexed asteroid probe",WS_POPUP,0,0,1280,720,0,0,GetModuleHandle(0),0);
 D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferWidth=1280;pp.BackBufferHeight=720;
 pp.BackBufferFormat=D3DFMT_A8R8G8B8;pp.EnableAutoDepthStencil=1;pp.AutoDepthStencilFormat=D3DFMT_D24S8;
 C(api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));pipeline.d=d;
 D3DADAPTER_IDENTIFIER9 adapter={};C(api->GetAdapterIdentifier(0,0,&adapter));printf("GPU %s\n",adapter.Description);
 SetEnvironmentVariableA("FREELANCER_SHADER_CACHE_DIR",argv[2]);std::vector<Rp9Startup::FJob> jobs;std::string error;
 R(Rp9Startup::Build(argv[1],jobs,error),error.c_str());IDirect3DVertexShader9* vs=nullptr;IDirect3DPixelShader9* ps=nullptr;
 IDirect3DVertexShader9* meshVs=nullptr;IDirect3DPixelShader9* meshPs=nullptr;
 unsigned compiled=0;
 for(auto const& job:jobs)if(job.Name=="asteroid_simple.hlsl"||job.Name=="far_rocks.hlsl"){
  std::vector<unsigned char> code;std::string msg;bool hit=false;auto h=Rp9Startup::Compile(job,argv[1],code,msg,hit);
  if(FAILED(h))puts(msg.c_str());C(h);++compiled;
  if(job.Name=="asteroid_simple.hlsl"){
   if(job.Profile[0]=='v')C(d->CreateVertexShader((DWORD*)code.data(),&vs));else C(d->CreatePixelShader((DWORD*)code.data(),&ps));}
  if(job.Name=="far_rocks.hlsl" && !strcmp(job.Entry,"VSMesh"))C(d->CreateVertexShader((DWORD*)code.data(),&meshVs));
  if(job.Name=="far_rocks.hlsl" && !strcmp(job.Entry,"PSMesh"))C(d->CreatePixelShader((DWORD*)code.data(),&meshPs));
 }
 R(compiled==6&&vs&&ps,"all production asteroid shaders compile");
 IDirect3DTexture9* tex=nullptr;C(D3DXCreateTextureFromFileA(d,argv[3],&tex));C(d->SetTexture(0,tex));
 for(auto s:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER,D3DSAMP_MIPFILTER})C(d->SetSamplerState(0,s,D3DTEXF_LINEAR));
 FFarField f;unsigned nativeV=0,nativeI=0;unsigned long long keys[]={0x24b27b272c6068bbull,0x9fa36ca6356ca1d2ull,0x9e5047683f71f574ull};
 for(int i=0;i<3;++i){auto& m=f.Meshes[i];auto* model=&AsteroidDecorData::Models[0];
  for(auto const& x:AsteroidDecorData::Models)if(x.hash==keys[i])model=&x;R(model->hash==keys[i],"OM15 native fingerprints");
  m.LodCount=model->count;auto const& l0=model->levels[0];m.Vertices.assign(l0.vertices,l0.vertices+l0.verticesCount);
  m.Indices.assign(l0.indices,l0.indices+l0.indicesCount);
  for(auto const& v:m.Vertices){float r=0;for(float x:v.pos)r+=x*x;m.SourceRadius=(std::max)(m.SourceRadius,sqrtf(r));}
  for(unsigned l=0;l<m.LodCount;++l){auto const& s=model->levels[l];auto& target=m.Lods[l];
   auto& v=l?target.Vertices:m.Vertices;auto& idx=l?target.Indices:m.Indices;
   v.assign(s.vertices,s.vertices+s.verticesCount);idx.assign(s.indices,s.indices+s.indicesCount);target.Pixels=s.pixels;
   for(auto& x:v)for(float& p:x.pos)p/=m.SourceRadius;
   C(pipeline.CreateExVertexBuffer(unsigned(v.size()*32),v.data(),l?&target.Geometry:&m.Geometry));
   C(pipeline.CreateExIndexBuffer(unsigned(idx.size()),idx.data(),l?&target.IndexBuffer:&m.IndexBuffer));
  }
  std::vector<FMeshVertex> expanded;for(auto j:m.Indices)expanded.push_back(m.Vertices[j]);m.ExpandedCount=unsigned(expanded.size());
  C(pipeline.CreateExVertexBuffer(unsigned(expanded.size()*32),expanded.data(),&m.Expanded));
  nativeV+=unsigned(m.Vertices.size());nativeI+=unsigned(expanded.size());
 }
 unsigned population=0;float cell[3]={500,500,500};double eye[3]={};
 ProceduralAsteroids::Around(cell,6867,802,3,[&](auto const& rock){auto& m=f.Meshes[rock.model];FMeshInstance r={};
  memcpy(r.CentreRadius,rock.position,12);r.CentreRadius[3]=m.SourceRadius;memcpy(r.Rotation,rock.rotation,16);
  r.Colour=rock.colour|0xffff;m.Instances.push_back(r);m.RockIndices.push_back(population++);});
 auto validate=[&](unsigned limit){unsigned total=0;for(auto const& m:f.Meshes){std::multiset<std::string> want,got;
  for(size_t j=0;j<m.Instances.size();++j){auto const& r=m.Instances[j];double d2=0;for(int k=0;k<3;++k)d2+=pow(r.CentreRadius[k]-eye[k],2);
   if(r.CentreRadius[3]>0&&d2<=f.FarDist*f.FarDist&&unsigned(m.RockIndices[j])<limit)want.emplace((char const*)&r,sizeof(r));}
  for(auto const& l:m.Lods)for(auto const& r:l.Instances){got.emplace((char const*)&r,sizeof(r));++total;}
  R(want==got,"eligible instances exactly once with identical pose, scale and colour");}return total;};
 R(PrepareLocalLods(f,eye,624,population),"production grouping");unsigned visible=validate(population),created=pipeline.creates,updated=pipeline.updates;
 for(int i=0;i<10000;++i)R(PrepareLocalLods(f,eye,624,population),"stationary grouping");
 R(created==pipeline.creates&&updated==pipeline.updates,"no stationary GPU allocation/upload");
 for(int step=0;step<30;++step){eye[0]+=17;R(PrepareLocalLods(f,eye,624,population/2),"movement/budget");validate(population/2);}
 eye[0]=0;R(PrepareLocalLods(f,eye,624,population),"restore population");validate(population);
 unsigned lodV=0,lodI=0;
 for(auto const& m:f.Meshes)for(unsigned l=0;l<m.LodCount;++l){unsigned n=unsigned(m.Lods[l].Instances.size());
  lodV+=n*unsigned(l?m.Lods[l].Vertices.size():m.Vertices.size());lodI+=n*unsigned(l?m.Lods[l].Indices.size():m.Indices.size());}
 printf("PASS %u residents, %u visible; unique native vertices %u vs %u triangle corners; LOD submission %u vertices / %u indices\n",population,visible,nativeV,nativeI,lodV,lodI);
 float v[60]={},p[4]={1,1,1,1};auto set=[&](int n,float a,float b,float c,float e){float* q=v+n*4;q[0]=a;q[1]=b;q[2]=c;q[3]=e;};
 set(1,1,0,0,0);set(2,0,1,0,0);set(3,0,0,1,0);set(4,.975f,1.732f,1.00001f,-1);
 set(5,1,1,0,0);set(6,100000,624,2,1-1.f/4194304);set(7,0,1,4500,1.f/1500);set(10,0,1,0,0);
 set(11,.25f,.15f,.06f,0);set(12,.9f,.7f,.3f,0);set(13,.5f,.2f,.84f,0);set(14,4500,1.f/1500,1,0);
 C(d->SetVertexShader(vs));C(d->SetPixelShader(ps));C(d->SetPixelShaderConstantF(0,p,1));
 C(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));C(d->SetRenderState(D3DRS_ZENABLE,1));C(d->SetRenderState(D3DRS_ZWRITEENABLE,1));
 C(d->SetRenderState(D3DRS_ALPHABLENDENABLE,0));C(d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
 FRp9MeshInstances renderer;IDirect3DSurface9 *surface=nullptr,*read=nullptr;C(d->GetRenderTarget(0,&surface));
 C(d->CreateOffscreenPlainSurface(1280,720,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
 auto snapshot=[&](){C(d->GetRenderTargetData(surface,read));D3DLOCKED_RECT lock;C(read->LockRect(&lock,0,D3DLOCK_READONLY));std::vector<DWORD> out(1280*720);
  for(int y=0;y<720;++y)memcpy(out.data()+y*1280,(char*)lock.pBits+y*lock.Pitch,1280*4);C(read->UnlockRect());return out;};
 auto draw=[&](int mode){C(d->SetVertexShaderConstantF(0,v,15));for(auto& m:f.Meshes)for(unsigned l=0;l<m.LodCount;++l){auto& L=m.Lods[l];if(L.Instances.empty())continue;
  if(mode==0)C(renderer.Draw(d,m.Expanded->vb,L.Placement->vb,m.ExpandedCount,0,unsigned(L.Instances.size())));
  else {unsigned used=mode==1?0:l;auto& t=m.Lods[used];C(renderer.Draw(d,(used?t.Geometry:m.Geometry)->vb,L.Placement->vb,
    unsigned(used?t.Vertices.size():m.Vertices.size()),0,unsigned(L.Instances.size()),(used?t.IndexBuffer:m.IndexBuffer)->ib,
    unsigned(used?t.Indices.size():m.Indices.size())));}}};
 auto render=[&](int mode){C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());draw(mode);C(d->EndScene());return snapshot();};
 R(render(0)==render(1),"indexed native geometry pixel-identical to expanded triangles");
 auto frame=render(2);R(frame==render(2),"stationary coverage is deterministic");
 C(D3DXSaveSurfaceToFileA((std::string(argv[4])+"_field.png").c_str(),D3DXIFF_PNG,surface,0,0));
 IDirect3DQuery9 *start=nullptr,*end=nullptr,*freq=nullptr;C(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&start));C(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));C(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&freq));
 std::vector<double> times[3];
 for(int round=0;round<48;++round)for(int step=0;step<3;++step){int mode=(round+step)%3;C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));
  C(d->BeginScene());C(start->Issue(D3DISSUE_END));draw(mode);C(end->Issue(D3DISSUE_END));C(freq->Issue(D3DISSUE_END));C(d->EndScene());
  UINT64 a=0,b=0,hz=0;query(end,&b,8);query(start,&a,8);query(freq,&hz,8);if(round>8&&hz)times[mode].push_back(double(b-a)*1000/hz);}
 for(int mode=0;mode<3;++mode){auto& t=times[mode];std::sort(t.begin(),t.end());printf("GPU mode %d median %.4f ms\n",mode,t[t.size()/2]);}
 // Same silhouette on both sides isolates the complementary transition from placement.
 for(auto& m:f.Meshes)for(auto& l:m.Lods)l.Instances.clear();auto& m=f.Meshes[0];auto& L=m.Lods[0];
 FMeshInstance r={};r.Rotation[3]=1;r.Colour=0xff80ff00;
 unsigned previousNear=1280*720,previousFar=0;
 for(int step=0;step<=10;++step){float dist=4500+150*step;r.CentreRadius[2]=-dist;r.CentreRadius[3]=dist*.15f;
  C(pipeline.UpdateExVertexBuffer(L.Placement,0,36,&r));L.Instances={r};set(7,0,1,90000,1.f/10000);
  set(14,4500,1.f/1500,1,0);auto local=render(2);
  set(14,4500,1.f/1500,2,0);auto distant=render(2);
  set(14,4500,1.f/1500,3,0);auto full=render(2);
  unsigned n=0,z=0;for(size_t i=0;i<full.size();++i){bool a=local[i]!=0xff45250c,b=distant[i]!=0xff45250c,c=full[i]!=0xff45250c;
   R((a||b)==c && !(a&&b),"complementary coverage: no empty/double samples");n+=a;z+=b;}
  R(n<=previousNear+50&&z+50>=previousFar,"monotonic transition");previousNear=n;previousFar=z;
  if(step==5){set(14,4500,1.f/1500,1,0);render(2);C(D3DXSaveSurfaceToFileA((std::string(argv[4])+"_half.png").c_str(),D3DXIFF_PNG,surface,0,0));}
 }
 puts("PASS indexed equivalence, LOD grouping, idle buffers, movement, budgets, stable complementary transitions; no game launch");
#ifdef BAND_LOD_CHECK
#include "band_lod_cases.inl"
#include "near_fixed_lod_cases.inl"
#include "open_asteroid_fade_cases.inl"
#endif
 return 0;
}
