#include "RP9ShaderManifest.h"
#include <cassert>

int main(int argc,char** argv) {
    assert(argc==3);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    SetEnvironmentVariableA("FREELANCER_SHADER_CACHE_DIR",argv[2]);
    HWND window=CreateWindowA("STATIC","Badlands offline check",WS_POPUP,0,0,64,64,
                              nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3D9* api=Direct3DCreate9(D3D_SDK_VERSION);
    IDirect3DDevice9* device=nullptr;
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    assert(SUCCEEDED(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device)));
    std::vector<Rp9Startup::FJob> jobs;std::string error;
    assert(Rp9Startup::Build(argv[1],jobs,error,3,3,3));
    Rp9Startup::DirectoryInclude include(argv[1]);
    int count=0,badlands=0,shafts=0;
    for(auto const& job:jobs) {
        if(job.Name.find("nebula_")!=0)continue;
        std::vector<unsigned char> code;std::string message;bool hit=false,stored=false;
        HRESULT result=Rp9ShaderCache::Compile(job.Text,&include,job.Entry,job.Profile,job.Flags,
                                               &code,&message,&hit,&stored);
        if(!message.empty())puts(message.c_str());
        assert(SUCCEEDED(result));
        if(!strcmp(job.Profile,"vs_3_0")) {
            IDirect3DVertexShader9* shader=nullptr;
            assert(SUCCEEDED(device->CreateVertexShader((DWORD*)code.data(),&shader)));shader->Release();
        } else {
            IDirect3DPixelShader9* shader=nullptr;
            assert(SUCCEEDED(device->CreatePixelShader((DWORD*)code.data(),&shader)));shader->Release();
        }
        ++count;if(job.Name=="nebula_badlands.hlsl")++badlands;
        if(job.Name=="nebula_sun_rays.hlsl")++shafts;
        printf("PASS %s %s: %zu bytes, cache %s\n",job.Name.c_str(),job.Entry,code.size(),hit?"hit":"stored");
    }
    assert(badlands==2 && shafts>=4 && count>=18);
    device->Release();api->Release();DestroyWindow(window);
    printf("PASS %d production nebula stages; Badlands VS/PS included in startup manifest\n",count);
}
