// Compile just the selected station rock programs with the game's x86 cache rules.
#define NOMINMAX
#include "RP9ShaderStartup.h"
#include <cstdio>

int main() {
    const std::string source="D:/work/Freelancer-Decomp/DATA_EXTRA/SHADERS/";
    std::vector<Rp9Startup::FJob> all,rocks;
    std::string error;
    if(!Rp9Startup::Build(source,all,error)) {
        puts(error.c_str());return 1;
    }
    for(auto& job:all)
        if(job.Text.find("#define SURFACE_ROCK 1\n")!=std::string::npos) rocks.push_back(job);
    printf("%u rock shaders\n",unsigned(rocks.size()));
    if(rocks.empty()) return 2;
    std::vector<Rp9Startup::Result> results;
    unsigned last=~0u;
    if(!Rp9Startup::Prepare(rocks,source,results,[&](unsigned done,unsigned total) {
        if(last!=done) {printf("%u/%u\n",done,total);fflush(stdout);last=done;}
        return true;
    })) return 3;
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);
    if(!api) return 4;
    HWND window=CreateWindowA("STATIC","rock profiles",WS_POPUP,0,0,16,16,nullptr,nullptr,nullptr,nullptr);
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.hDeviceWindow=window;
    IDirect3DDevice9* device=nullptr;
    if(FAILED(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device))) return 5;
    for(size_t i=0;i<rocks.size();++i) {
        auto& r=results[i];
        if(FAILED(Rp9Startup::Validate(device,rocks[i],r))) {puts(r.Message.c_str());return 6;}
        std::vector<unsigned char> check;
        bool hit=false;
        if(FAILED(Rp9Startup::Compile(rocks[i],source,check,error,hit,true)) || !hit || check!=r.Code) return 7;
        printf("PS %u: %u bytes, verified HIT\n",unsigned(i),unsigned(check.size()));
    }
    device->Release();api->Release();DestroyWindow(window);
}
