// Cost floor for current shadow passes: R32F targets, shared D24X8 depth,
// full state capture/restore and clears. No caster meshes or receiver shader.
#include <windows.h>
#include <d3d9.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <vector>
static void CheckAt(HRESULT hr,int line){if(FAILED(hr)){printf("HRESULT %08lx line %d\n",hr,line);exit(2);}}
#define Check(value) CheckAt(value,__LINE__)
static void Query(IDirect3DQuery9* q,void* data,DWORD size){
    DWORD start=GetTickCount();HRESULT hr;
    while((hr=q->GetData(data,size,D3DGETDATA_FLUSH))==S_FALSE){if(GetTickCount()-start>10000)exit(3);Sleep(0);}
    Check(hr);
}
int main(){
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    HWND window=CreateWindowA("STATIC","shadow audit",WS_POPUP,0,0,64,64,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);if(!api)return 2;
    D3DADAPTER_IDENTIFIER9 adapter={};Check(api->GetAdapterIdentifier(0,0,&adapter));
    printf("GPU: %s\n",adapter.Description);
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    IDirect3DDevice9* d=nullptr;Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    IDirect3DQuery9 *begin=nullptr,*end=nullptr,*frequency=nullptr,*disjoint=nullptr;
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&begin));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&frequency));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&disjoint));
    LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);
    for(unsigned quality=0;quality<3;++quality){
        unsigned nearSize=quality==0?1024:quality==1?4096:8192;
        unsigned farSize=quality==0?1024:quality==1?2048:4096;
        IDirect3DTexture9* maps[4]={};IDirect3DSurface9* surfaces[4]={};
        unsigned sizes[]={nearSize,nearSize,farSize,farSize};
        for(unsigned i=0;i<4;++i){
            Check(d->CreateTexture(sizes[i],sizes[i],1,D3DUSAGE_RENDERTARGET,D3DFMT_R32F,D3DPOOL_DEFAULT,&maps[i],nullptr));
            Check(maps[i]->GetSurfaceLevel(0,&surfaces[i]));
        }
        IDirect3DSurface9 *depth=nullptr,*back=nullptr;
        Check(d->CreateDepthStencilSurface(nearSize,nearSize,D3DFMT_D24X8,D3DMULTISAMPLE_NONE,0,TRUE,&depth,nullptr));
        Check(d->GetRenderTarget(0,&back));
        IDirect3DStateBlock9* state=nullptr;Check(d->CreateStateBlock(D3DSBT_ALL,&state));
        std::vector<double> gpu[2],cpu[2];
        for(unsigned frame=0;frame<64;++frame)for(unsigned mode=0;mode<2;++mode){
            unsigned passes=mode==0?3:4; // regular cache hit / cache rebuild
            Check(d->BeginScene());Check(disjoint->Issue(D3DISSUE_BEGIN));Check(begin->Issue(D3DISSUE_END));
            LARGE_INTEGER first,last;QueryPerformanceCounter(&first);
            for(unsigned pass=0;pass<passes;++pass){
                Check(state->Capture());D3DVIEWPORT9 old;Check(d->GetViewport(&old));
                Check(d->SetDepthStencilSurface(nullptr));Check(d->SetRenderTarget(0,surfaces[pass]));
                Check(d->SetDepthStencilSurface(depth));D3DVIEWPORT9 vp={0,0,sizes[pass],sizes[pass],0,1};
                Check(d->SetViewport(&vp));Check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xffffffff,1,0));
                Check(d->SetDepthStencilSurface(nullptr));Check(d->SetRenderTarget(0,back));
                Check(d->SetViewport(&old));Check(state->Apply());
            }
            QueryPerformanceCounter(&last);Check(end->Issue(D3DISSUE_END));Check(disjoint->Issue(D3DISSUE_END));
            Check(frequency->Issue(D3DISSUE_END));Check(d->EndScene());
            UINT64 a,b,f;BOOL bad;Query(end,&b,8);Query(begin,&a,8);Query(frequency,&f,8);Query(disjoint,&bad,4);
            if(frame>=12&&!bad&&f){gpu[mode].push_back(double(b-a)*1000/f);cpu[mode].push_back(double(last.QuadPart-first.QuadPart)*1000/hz.QuadPart);}
        }
        unsigned mib=(3ull*nearSize*nearSize+2ull*farSize*farSize)*4/(1024*1024);
        for(unsigned mode=0;mode<2;++mode){
            if(gpu[mode].empty())return 4;
            std::sort(gpu[mode].begin(),gpu[mode].end());std::sort(cpu[mode].begin(),cpu[mode].end());
            printf("near=%u far=%u maps_depth_MiB=%u passes=%u GPU_median_ms=%.4f CPU_submit_median_ms=%.4f\n",
                   nearSize,farSize,mib,mode?4:3,gpu[mode][gpu[mode].size()/2],cpu[mode][cpu[mode].size()/2]);
        }
        state->Release();back->Release();depth->Release();
        for(unsigned i=0;i<4;++i){surfaces[i]->Release();maps[i]->Release();}
    }
    begin->Release();end->Release();frequency->Release();disjoint->Release();d->Release();api->Release();DestroyWindow(window);
    puts("PASS hidden HAL pass-cost floor. Excludes all caster geometry and surface shadow filtering; not an in-game FPS measurement.");
}
