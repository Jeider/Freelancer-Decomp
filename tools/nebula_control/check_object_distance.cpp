// Standalone D3D9 test. object_range.inl contains SetObjectFadeRange from the client.
#include "RP9ShaderManifest.h"
#include <cassert>
#include <cmath>
#include <cstring>
#include <cstdio>

float GCompositeConstants[30*4]={}, GObjectFadeRange[16]={};
void Set4(float* p,float x,float y,float z,float w){p[0]=x;p[1]=y;p[2]=z;p[3]=w;}
#include "object_range.inl"

void check(HRESULT hr) {
    if(FAILED(hr)) {printf("HRESULT %08lx\n",hr);exit(2);}
}

int main(int argc,char** argv)
{
    assert(argc==3);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    SetEnvironmentVariableA("FREELANCER_SHADER_CACHE_DIR",argv[2]);
    const unsigned W=512,H=32;
    HWND window=CreateWindowA("STATIC","Object distance probe",WS_POPUP,0,0,W,H,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3D9* api=Direct3DCreate9(D3D_SDK_VERSION);assert(api);
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=W;pp.BackBufferHeight=H;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    IDirect3DDevice9* d=nullptr;
    check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    std::vector<Rp9Startup::FJob> jobs;
    std::string err;
    assert(Rp9Startup::Build(argv[1],jobs,err));
    unsigned stages=0;
    for(auto const& job:jobs) {
        if(job.Name!="nebula_object_fade.hlsl")continue;
        std::vector<unsigned char> code;
        bool hit=false;
        HRESULT result=Rp9Startup::Compile(job,argv[1],code,err,hit);
        if(FAILED(result))puts(err.c_str());
        check(result);
        if(job.Profile[0]=='v'){
            IDirect3DVertexShader9* vs=nullptr;
            check(d->CreateVertexShader((DWORD*)code.data(),&vs));
            check(d->SetVertexShader(vs));vs->Release();stages|=1;
        }else{
            IDirect3DPixelShader9* ps=nullptr;
            check(d->CreatePixelShader((DWORD*)code.data(),&ps));
            if(!strcmp(job.Entry,"PSMain")){check(d->SetPixelShader(ps));stages|=2;}
            ps->Release();
        }
    }
    assert(stages==3);
    IDirect3DSurface9 *target=nullptr,*read=nullptr;
    check(d->GetRenderTarget(0,&target));
    check(d->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
    IDirect3DTexture9* textures[3]={};
    D3DFORMAT formats[]={D3DFMT_A8R8G8B8,D3DFMT_G16R16F,D3DFMT_R32F};
    for(int i=0;i<3;++i){
        check(d->CreateTexture(W,H,1,0,formats[i],D3DPOOL_MANAGED,textures+i,nullptr));
        check(d->SetTexture(i,textures[i]));
        for(auto state:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER})check(d->SetSamplerState(i,state,D3DTEXF_POINT));
    }
    check(d->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
    check(d->SetRenderState(D3DRS_ZENABLE,0));check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE));
    check(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));
    check(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));
    float quad[4][5]={{-1,1,0,0,0},{1,1,0,1,0},{-1,-1,0,0,1},{1,-1,0,1,1}};
    for(auto& v:quad){v[0]-=1.f/W;v[1]+=1.f/H;}
    float projection[]={15500.f/15497,-46500.f/15497,1,1};
    Set4(GCompositeConstants+16,0,0,1,1);
    Set4(GCompositeConstants+20,.93361f,.52516f,0,0);
    // Each column lies on a sphere about the camera. Rows 0-3 test no mask,
    // a nearer hull over a stale mask, a valid spawn transition and clear sky.
    D3DLOCKED_RECT locks[3];
    for(int i=0;i<3;++i)check(textures[i]->LockRect(0,locks+i,nullptr,0));
    for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
        float u=((x+.5f)*2/W-1)*.93361f,v=((y+.5f)*2/H-1)*.52516f;
        float z=(1000.f+y*250.f)/sqrtf(1+u*u+v*v);
        float mask[]={y==1?0.f:y==2?.5f:1.f,y==1?9000.f:y==2?z:0.f};
        auto pixel=[&](int i){return (char*)locks[i].pBits+y*locks[i].Pitch+x*4;};
        *(DWORD*)pixel(0)=0xffffffff;
        D3DXFloat32To16Array((D3DXFLOAT16*)pixel(1),mask,2);
        *(float*)pixel(2)=y==3?1.f:projection[0]+projection[1]/z;
    }
    for(auto t:textures)check(t->UnlockRect(0));
    for(float density:{.25f,1.f,0.f}){
        Set4(GCompositeConstants+112,200,1.f/2500,density,density);
        SetObjectFadeRange();
        check(d->SetPixelShaderConstantF(0,projection,1));
        check(d->SetPixelShaderConstantF(1,GObjectFadeRange,4));
        check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff000000,1,0));
        check(d->BeginScene());check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(quad[0])));check(d->EndScene());
        check(d->GetRenderTargetData(target,read));
        D3DLOCKED_RECT l;check(read->LockRect(&l,nullptr,D3DLOCK_READONLY));
        int previous=0;
        for(unsigned y=0;y<H;++y){
            DWORD* row=(DWORD*)((char*)l.pBits+y*l.Pitch);
            int alpha=row[W/2]&255;
            for(unsigned x=0;x<W;++x)assert(abs(int(row[x]&255)-alpha)<=1);
            if(y==1 || y==3 || (density==0 && y!=2))assert(alpha==0);
            if(y==2 && density==.25f)assert(abs(alpha-128)<=1);
            if(y>=4){
                assert(alpha>=previous);
                if(density==.25f)assert(alpha-previous<=25);
                if(y>=20 && density>0)assert(alpha==255);
                previous=alpha;
            }
            if(density==.25f && y%2==0 && y<=20 && y!=2)
                printf("%u m: background %.1f%%\n",1000+y*250,100.f*alpha/255);
        }
        check(read->UnlockRect());
    }
    puts("PASS monotone radial fade, full coverage, stale mask, spawn, sky and empty pocket");

    // Look across the wall. The same range sphere is in clear space on the
    // right and behind several kilometres of foreground gas on the left.
    Set4(GCompositeConstants+112,0,1.f/3000,1,1);
    Set4(GCompositeConstants+29*4,9000,2500,0,11400.f*11400.f);
    SetObjectFadeRange();
    check(d->SetPixelShaderConstantF(1,GObjectFadeRange,4));
    check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff000000,1,0));
    check(d->BeginScene());check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(quad[0])));check(d->EndScene());
    check(d->GetRenderTargetData(target,read));
    D3DLOCKED_RECT wall;
    check(read->LockRect(&wall,nullptr,D3DLOCK_READONLY));
    int clear=0,covered=0,partial=0;
    for(unsigned y=0;y<H;++y){
        auto row=(DWORD*)((char*)wall.pBits+y*wall.Pitch);
        for(unsigned x=0;x<W;++x){
            float u=((x+.5f)*2/W-1)*.93361f,v=(1-(y+.5f)*2/H)*.52516f;
            float b=(9000*u+2500*v)/sqrtf(1+u*u+v*v);
            float exit=b+sqrtf(b*b+11400.f*11400.f-9000.f*9000.f-2500.f*2500.f);
            float gas=1000+y*250.f-exit;
            float t=fminf(1,fmaxf(0,(gas-1350)/3900));
            float expected=y==2?.5f:t*t*(3-2*t);
            assert(fabsf(float(row[x]&255)-255*expected)<2);
            if(t==0)++clear;else if(t==1)++covered;else ++partial;
        }
    }
    check(read->UnlockRect());
    assert(clear && covered && partial);
    Set4(GCompositeConstants+29*4,0,0,0,0);
    puts("PASS oblique wall exit, partial gas and unchanged spawn mask on the same frame");

    // Lair and Sphere: a dark wall cuts the noise ray short even when it contributes
    // no surface colour. Beyond fog_far every pixel must match the varying
    // sky capture exactly, both on axis and near the screen edges.
    for(float fogFar:{1000.f,8000.f,9000.f,10000.f}){
        Set4(GCompositeConstants+18*4,0,0,1,1);
        Set4(GCompositeConstants+28*4,0,1/fogFar,0,.8f);
        SetObjectFadeRange();
        check(d->SetPixelShaderConstantF(1,GObjectFadeRange,4));
        for(int i=0;i<3;++i)check(textures[i]->LockRect(0,locks+i,nullptr,0));
        for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
            float z=fogFar*(.5f+y/32.f);
            float mask[]={1.f,0.f};
            auto pixel=[&](int i){return (char*)locks[i].pBits+y*locks[i].Pitch+x*4;};
            *(DWORD*)pixel(0)=0xff1e3700u|(x%256);
            D3DXFloat32To16Array((D3DXFLOAT16*)pixel(1),mask,2);
            *(float*)pixel(2)=projection[0]+projection[1]/z;
        }
        for(auto t:textures)check(t->UnlockRect(0));
        check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff000000,1,0));
        check(d->BeginScene());check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(quad[0])));check(d->EndScene());
        check(d->GetRenderTargetData(target,read));
        D3DLOCKED_RECT l;check(read->LockRect(&l,nullptr,D3DLOCK_READONLY));
        for(unsigned y=0;y<H;++y){
            auto row=(DWORD*)((char*)l.pBits+y*l.Pitch);
            for(unsigned x=0;x<W;++x){
                if(y<=8) assert((row[x]&0xffffffu)==0);
                if(y==12) assert(abs(int(row[x]&255)-int(x%256)/2)<=1);
                if(y>=16) assert((row[x]&0xffffffu)==(0x1e3700u|(x%256)));
            }
        }
        check(read->UnlockRect());
    }
    puts("PASS Lair and Sphere fog_far 1/8/9/10 km with exact sky behind opaque walls, midpoint and near detail");
}
