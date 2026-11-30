// Exercise the actual RP9 object code, including index storage and draw state.
#include "RP9Ex.h"
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
void R(bool b,char const* m){if(!b){printf("FAIL %s\n",m);exit(3);}}
void C(HRESULT h){if(FAILED(h)){printf("HRESULT %08lx\n",h);exit(2);}}
void __cdecl Dump(int,char const* f,...){va_list a;va_start(a,f);vprintf(f,a);va_end(a);puts("");}
int main(){
 setvbuf(stdout,nullptr,_IONBF,0);FDUMP=&Dump;auto* api=Direct3DCreate9(D3D_SDK_VERSION);R(api!=nullptr,"D3D9");
 HWND w=CreateWindowA("STATIC","index buffer probe",WS_POPUP,0,0,64,64,0,0,GetModuleHandle(0),0);
 D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
 IDirect3DDevice9* d=nullptr;C(api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
 auto* p=new FDirectX9();p->Outer_=&p->Inner_;p->Device_=d;p->DeviceReady_=1;auto* e=p->Ex_;
 unsigned long indices[]={0,1,2,2,3,0};FRPExBuffer *ib=nullptr,*vb=nullptr,*instances=nullptr;
 C(p->CreateExIndexBuffer(6,indices,&ib));R(ib->IsIndex&&ib->Ib&&!ib->Vb&&ib->MaxIndex==3,"index buffer kind and range");
 R(ib->Data.size()==24&&!memcmp(ib->Data.data(),indices,24),"CPU backing");
 auto verify=[&](){void* data=nullptr;C(ib->Ib->Lock(0,24,&data,0));R(!memcmp(data,indices,24),"GPU index bytes");C(ib->Ib->Unlock());};verify();
 R(p->UpdateExVertexBuffer(ib,0,4,indices)==GR_INVALID_PARMS,"index buffers immutable");
 FRPExBuffer* rejected=nullptr;R(p->CreateExIndexBuffer(0,indices,&rejected)==GR_INVALID_PARMS&&!rejected,"empty rejected");
 R(p->CreateExIndexBuffer(0xffffffff,indices,&rejected)==GR_INVALID_PARMS,"overflow rejected");
 struct Vertex{float x,y,z,nx,ny,nz,u,v;};Vertex quad[]={{-.7f,-.7f,.5f,0,0,1,0,0},{.7f,-.7f,.5f,0,0,1,1,0},{.7f,.7f,.5f,0,0,1,1,1},{-.7f,.7f,.5f,0,0,1,0,1}};
 struct Instance{float centre[4],rotation[4];unsigned colour;};Instance pose={{0,0,0,1},{0,0,0,1},0xffffffff};
 C(p->CreateExVertexBuffer(sizeof(quad),quad,&vb));C(p->CreateExVertexBuffer(sizeof(pose),&pose,&instances));
 char const* shader="float4 V(float3 p:POSITION):POSITION{return float4(p,1);} float4 P():COLOR{return float4(1,.5,0,1);}";
 ID3DXBuffer *vsCode=nullptr,*psCode=nullptr;C(D3DXCompileShader(shader,UINT(strlen(shader)),0,0,"V","vs_3_0",0,&vsCode,0,0));
 C(D3DXCompileShader(shader,UINT(strlen(shader)),0,0,"P","ps_3_0",0,&psCode,0,0));FRPExProgram program={};
 C(d->CreateVertexShader((DWORD*)vsCode->GetBufferPointer(),&program.Vs));C(d->CreatePixelShader((DWORD*)psCode->GetBufferPointer(),&program.Ps));
 C(d->SetVertexShader(program.Vs));C(d->SetPixelShader(program.Ps));e->bInPass=true;e->BoundProgram=&program;
 auto state=[&](unsigned k,unsigned v){p->RenderStates_.MarkDirty(k,v);C(d->SetRenderState(D3DRENDERSTATETYPE(k),v));};
 state(D3DRS_CULLMODE,D3DCULL_NONE);state(D3DRS_ZENABLE,0);state(D3DRS_ALPHABLENDENABLE,0);state(D3DRS_ALPHATESTENABLE,0);state(D3DRS_COLORWRITEENABLE,15);
 C(d->Clear(0,0,D3DCLEAR_TARGET,0xff000000,1,0));C(d->BeginScene());
 C(p->DrawExIndexedMeshInstances(vb,ib,instances,4,6,0,1));
 UINT freq=0;C(d->GetStreamSourceFreq(0,&freq));R(freq==1,"stream 0 frequency restored");C(d->GetStreamSourceFreq(1,&freq));R(freq==1,"stream 1 frequency restored");
 IDirect3DIndexBuffer9* bound=nullptr;C(d->GetIndices(&bound));R(!bound,"index binding cleared");
 R(p->DrawExIndexedMeshInstances(vb,ib,instances,3,6,0,1)==GR_INVALID_PARMS,"vertex bounds rejected");
 R(p->DrawExIndexedMeshInstances(vb,ib,instances,4,9,0,1)==GR_INVALID_PARMS,"index bounds rejected");
 R(p->DrawExIndexedMeshInstances(vb,ib,instances,4,6,1,1)==GR_INVALID_PARMS,"instance bounds rejected");
 C(p->DrawExIndexedVertexBuffer(vb,ib,D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1,32,4,0,6));C(d->EndScene());
 IDirect3DSurface9 *target=nullptr,*read=nullptr;C(d->GetRenderTarget(0,&target));C(d->CreateOffscreenPlainSurface(64,64,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,0));
 C(d->GetRenderTargetData(target,read));D3DLOCKED_RECT lock;C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 DWORD colour=((DWORD*)((char*)lock.pBits+32*lock.Pitch))[32];R((colour&0xffffff)!=0,"real RP9 draws visible geometry");C(read->UnlockRect());target->Release();read->Release();
 e->bInPass=false;e->BoundProgram=nullptr;C(d->Reset(&pp));verify();
 C(p->DestroyExVertexBuffer(vb));C(p->DestroyExVertexBuffer(instances));C(p->DestroyExVertexBuffer(ib));
 p->Device_=nullptr;C(p->CreateExIndexBuffer(6,indices,&ib));R(!ib->Ib&&ib->Data.size()==24,"device-loss backing retained");C(p->DestroyExVertexBuffer(ib));p->Device_=d;
 puts("PASS actual RP9 indexed draws, range/overflow rejection, state cleanup, Reset and device-loss backing");return 0;
}
