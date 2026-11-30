#include "RP9Ex.h"
#include "BaseNeuralSupersample.h"
#include <cstdio>
#include <cstdlib>
#include <crtdbg.h>

static void __cdecl Quiet(int,const char*,...){}
static void R(bool ok,const char* why){if(!ok){printf("FAIL %s\n",why);exit(2);}}
static unsigned TextureAttempts=0;
static HRESULT WINAPI FailTexture(IDirect3DDevice9*,UINT,UINT,UINT,DWORD,D3DFORMAT,D3DPOOL,IDirect3DTexture9** texture,HANDLE*)
{++TextureAttempts;*texture=nullptr;return D3DERR_OUTOFVIDEOMEMORY;}

int main(){
    setvbuf(stdout,nullptr,_IONBF,0);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    FDUMP=&Quiet;_set_abort_behavior(0,_WRITE_ABORT_MSG|_CALL_REPORTFAULT);
    for(int k:{_CRT_WARN,_CRT_ERROR,_CRT_ASSERT}){_CrtSetReportMode(k,_CRTDBG_MODE_FILE);_CrtSetReportFile(k,_CRTDBG_FILE_STDERR);}
    HWND window=CreateWindowA("STATIC","offline interior failure fixture",WS_POPUP,0,0,64,64,0,0,GetModuleHandle(nullptr),0);
    auto* d3d=Direct3DCreate9(D3D_SDK_VERSION);R(d3d!=nullptr,"D3D9");
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.EnableAutoDepthStencil=TRUE;pp.AutoDepthStencilFormat=D3DFMT_D24S8;
    IDirect3DDevice9* device=nullptr;
    R(SUCCEEDED(d3d->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device)),"device");
    auto* p=new FDirectX9();p->Outer_=&p->Inner_;p->Device_=device;p->DeviceReady_=1;
    R(p->ExRoomMaterialPrepare(false),"rigid shader prepares");
    // Rename only the staged shader beside THIS test executable. Never touch game assets.
    char module[MAX_PATH]={};GetModuleFileNameA(nullptr,module,MAX_PATH);
    std::string root=module;root.resize(root.find_last_of("\\/"));
    R(root.find("\\probe\\bin")!=std::string::npos,"private probe path");
    const auto shader=root+"/../DATA_EXTRA/SHADERS/room_material.hlsl";
    const auto saved=shader+".fixture_saved";
    R(MoveFileA(shader.c_str(),saved.c_str())!=0,"temporarily missing shader");
    bool first=p->ExRoomMaterialPrepare(true);
    R(MoveFileA(saved.c_str(),shader.c_str())!=0,"restore staged shader");
    R(!first && p->Ex_->bRoomSkinFailed,"first skin failure latched");
    for(unsigned i=0;i<1000;++i)R(!p->ExRoomMaterialPrepare(true),"no repeated skin compile even after source restored");
    R(p->ExRoomMaterialPrepare(false),"failed skin shader preserves rigid renderer");
    p->ExRoomMaterialRelease();
    R(p->ExRoomMaterialPrepare(true),"full release permits shader recovery");
    puts("PASS missing skin shader: 1000 draws retain fallback; full release recovers");
    {
        BaseNeuralSupersample ss;
        // Fault injection into this fixture's own COM device only. The D3D9 ABI
        // has 119 methods, CreateTexture at slot 23. All others keep their native calls.
        void*** object=reinterpret_cast<void***>(device);
        void** original=*object;void* hooked[119];memcpy(hooked,original,sizeof(hooked));
        hooked[23]=reinterpret_cast<void*>(&FailTexture);*object=hooked;
        for(unsigned i=0;i<1000;++i)R(ss.Begin(device,1.5f)==D3DERR_OUTOFVIDEOMEMORY,"native fallback after texture failure");
        R(TextureAttempts==1,"failed allocation attempted only once for same device/size/format");
        R(ss.Begin(device,2.f)==D3DERR_OUTOFVIDEOMEMORY && TextureAttempts==2,"changed size retries once");
        ss.Reset();R(ss.Begin(device,2.f)==D3DERR_OUTOFVIDEOMEMORY && TextureAttempts==3,"explicit reset retries once");
        *object=original;ss.Reset();
        R(ss.Begin(device,1.5f)==S_OK,"supersampling recovers on real GPU");
        R(SUCCEEDED(ss.End(false)),"restore native targets");
        ss.Reset();
    }
    puts("PASS supersample OOM: bounded retries, size/reset recovery, real GPU targets and restore");
    delete p;d3d->Release();DestroyWindow(window);
}
