// Standalone D3D9 probe for [Debris] defaults and the actual shared relief function.
#include <windows.h>
#include <d3dx9.h>
#include <cassert>
#include <cstdio>
#include <fstream>
#include <sstream>
#include "../../src/freelancer/Client/debris_shader.h"

static void CheckProfiles()
{
    using S = EDebrisShader;
    S shader = S::Auto;
    assert(ResolveDebrisShader(shader, true) == S::Ship);
    assert(ResolveDebrisShader(shader, false) == S::Material);
    const struct { const char* text; S value; } choices[] = {
        {"Ship", S::Ship}, {"material", S::Material}, {"DEBRIS", S::Debris}, {"asteroid", S::Asteroid},
        {"Ice", S::Ice}
    };
    for (auto choice : choices)
    {
        assert(ReadDebrisShader(choice.text, shader));
        assert(shader == choice.value);
        assert(ResolveDebrisShader(shader, true) == shader);
        assert(ResolveDebrisShader(shader, false) == shader);
        assert(!ReadDebrisShader("shipwreck", shader) && shader == choice.value);
        assert(!ReadDebrisShader(nullptr, shader) && shader == choice.value);
        assert(!ReadDebrisShader("", shader) && shader == choice.value);
    }
    assert(ReadDebrisShader("Auto", shader) && shader == S::Auto);
    puts("PASS auto, five overrides, case, malformed and empty values");
}

static void Check(HRESULT hr)
{
    if (FAILED(hr)) { printf("HRESULT %08lx\n", hr); exit(2); }
}

int main(int argc, char** argv)
{
    setvbuf(stdout,nullptr,_IONBF,0);
    CheckProfiles();
    assert(argc == 2);
    std::ifstream include(argv[1]);
    assert(include);
    std::ostringstream source;
    source << "sampler2D DiffuseMap : register(s0);\n" << include.rdbuf() << R"(
float4 main(float2 uv:TEXCOORD0):COLOR0
{
    float cavity;
    float3 n = RockReliefNormalAt(float3(uv*8,50),uv,float3(0,0,1),
        tex2D(DiffuseMap,uv),ddx(uv),ddy(uv),RockStyle,RockStyle2,
        RockStyle3,RockLod,3,cavity);
    return float4(n.xy*.5+.5,n.z,cavity);
})";
    auto text = source.str();
    ID3DXBuffer *code=nullptr, *messages=nullptr;
    HRESULT result = D3DXCompileShader(text.c_str(),unsigned(text.size()),nullptr,nullptr,"main",
        "ps_3_0",D3DXSHADER_OPTIMIZATION_LEVEL3,&code,&messages,nullptr);
    if (messages) { puts((char*)messages->GetBufferPointer()); messages->Release(); }
    Check(result);
    auto* api = Direct3DCreate9(D3D_SDK_VERSION);
    assert(api);
    auto window = CreateWindowA("STATIC","debris probe",WS_POPUP,0,0,16,16,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE; pp.SwapEffect=D3DSWAPEFFECT_DISCARD; pp.hDeviceWindow=window;
    pp.BackBufferWidth=pp.BackBufferHeight=16;
    IDirect3DDevice9* device=nullptr;
    Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device));
    IDirect3DPixelShader9* shader=nullptr;
    Check(device->CreatePixelShader((DWORD*)code->GetBufferPointer(),&shader));
    code->Release();
    Check(device->SetPixelShader(shader));
    IDirect3DSurface9 *target=nullptr,*read=nullptr;
    Check(device->CreateRenderTarget(16,16,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&target,nullptr));
    Check(device->CreateOffscreenPlainSurface(16,16,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
    Check(device->SetRenderTarget(0,target));
    Check(device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    Check(device->SetRenderState(D3DRS_LIGHTING,FALSE));
    Check(device->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1));
    struct Vertex {float x,y,z,w,u,v;};
    Vertex quad[] = {{0,0,0,1,.48f,.48f},{16,0,0,1,.52f,.48f},
                     {0,16,0,1,.48f,.52f},{16,16,0,1,.52f,.52f}};
    // Sample the centre of texel 192, away from the point-filter rounding boundary.
    for (auto& vertex : quad) vertex.u+=.5f/384;
    // The diffuse has one painted line. The rock map forces a steep slope and a pit everywhere.
    for (int sampler : {0,13})
    {
        IDirect3DTexture9* texture=nullptr;
        Check(device->CreateTexture(384,1,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&texture,nullptr));
        D3DLOCKED_RECT lock;
        Check(texture->LockRect(0,&lock,nullptr,0));
        for (int x=0;x<384;++x)
            ((DWORD*)lock.pBits)[x]=sampler ? 0x00ffff00 : x>=193 ? 0xffffffff : 0xff404040;
        Check(texture->UnlockRect(0));
        Check(device->SetTexture(sampler,texture));
        texture->Release();
    }
    for (int profile : {0,1,2})
    {
        const float settings[]={.8f,500,700,1, .8f,float(profile),100,1, 0,1,1,3, 10,200,300,400};
        Check(device->SetPixelShaderConstantF(102,settings,4));
        Check(device->BeginScene());
        Check(device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(Vertex)));
        Check(device->EndScene());
        Check(device->GetRenderTargetData(target,read));
        D3DLOCKED_RECT lock;
        Check(read->LockRect(&lock,nullptr,D3DLOCK_READONLY));
        auto pixel=(const DWORD*)((const char*)lock.pBits+8*lock.Pitch);
        int flat=int((pixel[4]>>16)&255), edge=int((pixel[8]>>16)&255), cavity=int(pixel[4]>>24);
        printf("profile %d: flat %d, edge %d, cavity %d\n",profile,flat,edge,cavity);
        Check(read->UnlockRect());
        if (profile==0) assert(flat<100 && cavity<220);
        else
        {
            assert(abs(flat-128)<=1 && cavity==255);
            if (profile==1) assert(edge>=108 && edge<125);
            if (profile==2) assert(edge<100);
        }
    }
    read->Release(); target->Release(); shader->Release();
    device->Release(); api->Release(); DestroyWindow(window);
    puts("PASS D3D9 stone, scrap flat/painted edge, obsidian");
}
