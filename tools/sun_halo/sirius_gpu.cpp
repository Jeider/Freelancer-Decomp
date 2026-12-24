// Standalone D3D9 check. Draw production bytecode with the shipped BGRA data, no game process.
#include <windows.h>
#include <d3d9.h>
#include <d3dx9tex.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <fstream>
#include <cstring>
#include <cmath>

constexpr int W = 1280, H = 800;
IDirect3DDevice9* Device;
IDirect3DSurface9* Target;
IDirect3DSurface9* Pixels;
constexpr int N = 160;
IDirect3DTexture9 *Core, *Scratch;
IDirect3DPixelShader9 *Mask, *Blur;
const float Params[] = {0.5f,0.5f,40.0f/105.1f,float(W)/H, 1,0,0.65f,0.9f};

void Check(HRESULT Result, int Line)
{
    if (FAILED(Result))
    {
        std::printf("D3D9 error %08lx at %d\n", Result, Line);
        std::exit(2);
    }
}
#define CHECK(call) Check((call), __LINE__)

std::vector<DWORD> Read(const char* File)
{
    std::ifstream Stream(File, std::ios::binary | std::ios::ate);
    if (!Stream || Stream.tellg() <= 0) std::exit(3);
    std::vector<DWORD> Data(size_t(Stream.tellg()) / sizeof(DWORD));
    Stream.seekg(0);
    if (!Stream.read((char*)Data.data(), Data.size()*sizeof(DWORD))) std::exit(4);
    return Data;
}

void Volume(unsigned Slot, unsigned Width, unsigned Size, const DWORD* Data, DWORD Address)
{
    IDirect3DVolumeTexture9* Texture;
    CHECK(Device->CreateVolumeTexture(Width, Size, Size, 1, 0, D3DFMT_A8R8G8B8,
                                      D3DPOOL_MANAGED, &Texture, nullptr));
    D3DLOCKED_BOX Box;
    CHECK(Texture->LockBox(0, &Box, nullptr, 0));
    for (unsigned Z = 0; Z < Size; ++Z)
        for (unsigned Y = 0; Y < Size; ++Y)
            std::memcpy((char*)Box.pBits + Z*Box.SlicePitch + Y*Box.RowPitch,
                        Data + (Z*Size+Y)*Width, Width*4);
    CHECK(Texture->UnlockBox(0));
    CHECK(Device->SetTexture(Slot, Texture));
    for (auto Key : {D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DSAMP_ADDRESSW})
        CHECK(Device->SetSamplerState(Slot, Key, Address));
    for (auto Key : {D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER})
        CHECK(Device->SetSamplerState(Slot, Key, D3DTEXF_LINEAR));
    Texture->Release();
}

void DrawQuad(IDirect3DPixelShader9* Shader, int Width, int Height, const float* Filter, float Time)
{
    struct V {float X,Y,Z,U,T;};
    const float X = -1.0f/Width, Y = 1.0f/Height;
    V Vertices[] = {{X-1,Y+1,0,0,0},{X+1,Y+1,0,1,0},{X-1,Y-1,0,0,1},{X+1,Y-1,0,1,1}};
    float View[8];
    std::memcpy(View, Params, sizeof(View));
    View[5] = Time;
    CHECK(Device->BeginScene());
    CHECK(Device->SetPixelShader(Shader));
    CHECK(Device->SetPixelShaderConstantF(0, View, 2));
    CHECK(Device->SetPixelShaderConstantF(2, Filter, 1));
    CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, Vertices, sizeof(V)));
    CHECK(Device->EndScene());
}

void CorePass(IDirect3DPixelShader9* Shader, IDirect3DTexture9* Dest,
              IDirect3DTexture9* Source, float X, float Y)
{
    IDirect3DSurface9* Surface;
    CHECK(Dest->GetSurfaceLevel(0, &Surface));
    CHECK(Device->SetRenderTarget(0, Surface));
    Surface->Release();
    CHECK(Device->SetTexture(3, Source));
    const float Filter[] = {X,Y,0,1.0f/N};
    DrawQuad(Shader,N,N,Filter,0);
    CHECK(Device->SetTexture(3, nullptr));
}

enum class Cover { Clear, Blocked, Horizon, Cockpit, Sliver, Ship };

// A synthetic silhouette crossing the white disc at the same angle in both renders.
bool Obstacle(int X, int Y, Cover Kind)
{
    if (Kind==Cover::Blocked) return true;
    if (Kind==Cover::Horizon || Kind==Cover::Cockpit) return Y<H/2;
    if (Kind==Cover::Sliver) return X<W/2+42;
    if (Kind!=Cover::Ship) return false;
    int x = std::abs(X-W/2);
    int y = Y-H/2;
    if (y < -77 || y > 63) return false;
    if (y < -51) return x*x + (y+51)*(y+51) < 26*26;
    if (y < -38) return x < 30+(y+51)/2;
    if (y < -23) return x < 36 || std::abs(y+31)*9+x < 99;
    if (y < -10) return x < 32+(y+23)/2;
    if (y < 14) return x < 38+(y+10)/2;
    return x < 50+(y-14)*0.43 && x > (y-14)*0.81;
}

void Render(const char* File, IDirect3DPixelShader9* Shader, float Time, bool UseBase,
            bool Bloom=false, Cover Kind=Cover::Clear, const char* Capture=nullptr)
{
    if (UseBase)
    {
        auto Base = Read("base.bgra");
        if (Kind!=Cover::Clear)
            for (int Y=0; Y<H; ++Y)
                for (int X=0; X<W; ++X)
                    if (Obstacle(X,Y,Kind)) Base[Y*W+X] = 0xff0a0c15;
        D3DLOCKED_RECT Lock;
        CHECK(Pixels->LockRect(&Lock, nullptr, 0));
        for (int Y = 0; Y < H; ++Y)
            std::memcpy((char*)Lock.pBits + Y*Lock.Pitch, Base.data()+Y*W, W*4);
        CHECK(Pixels->UnlockRect());
        CHECK(Device->UpdateSurface(Pixels, nullptr, Target, nullptr));
    }
    else CHECK(Device->Clear(0, nullptr, D3DCLEAR_TARGET, 0, 1, 0));
    if (Bloom)
    {
        CHECK(Device->SetRenderState(D3DRS_ALPHABLENDENABLE, FALSE));
        CorePass(Mask, Core, nullptr, 0, 0);
        CorePass(Blur, Scratch, Core, 1.0f/N, 0);
        CorePass(Blur, Core, Scratch, 0, 1.0f/N);
        CHECK(Device->SetRenderTarget(0, Target));
        CHECK(Device->SetTexture(3, Core));
        CHECK(Device->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE));
    }
    const float Filter[] = {0,0,Bloom ? 1.0f : 0.0f,1.0f/N};
    DrawQuad(Shader,W,H,Filter,Time);
    CHECK(Device->SetTexture(3, nullptr));
    CHECK(Device->GetRenderTargetData(Target, Pixels));
    if (Capture)
    {
        RECT Crop = {W/2-270,H/2-180,W/2+270,H/2+180};
        CHECK(D3DXSaveSurfaceToFileA(Capture,D3DXIFF_PNG,Pixels,nullptr,&Crop));
    }
    D3DLOCKED_RECT Lock;
    CHECK(Pixels->LockRect(&Lock, nullptr, D3DLOCK_READONLY));
    std::ofstream Out(File, std::ios::binary);
    for (int Row = 0; Row < H; ++Row)
        Out.write((char*)Lock.pBits + Row*Lock.Pitch, W*4);
    CHECK(Pixels->UnlockRect());
}

int main()
{
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    auto Window = CreateWindowA("STATIC","Sirius offline",WS_POPUP,0,0,W,H,0,0,GetModuleHandle(0),0);
    auto Api = Direct3DCreate9(D3D_SDK_VERSION);
    if (!Api || !Window) return 1;
    D3DADAPTER_IDENTIFIER9 Adapter = {};
    CHECK(Api->GetAdapterIdentifier(0, 0, &Adapter));
    std::printf("D3D9 %s\n", Adapter.Description);
    D3DPRESENT_PARAMETERS P = {};
    P.Windowed = TRUE;
    P.SwapEffect = D3DSWAPEFFECT_DISCARD;
    P.BackBufferWidth = W;
    P.BackBufferHeight = H;
    P.BackBufferFormat = D3DFMT_A8R8G8B8;
    CHECK(Api->CreateDevice(0,D3DDEVTYPE_HAL,Window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&P,&Device));
    CHECK(Device->GetRenderTarget(0, &Target));
    CHECK(Device->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&Pixels,nullptr));
    auto Data = Read("sirius_a.bin");
    if (Data.size()!=3+512+64*64*64 || Data[0]!=0x31524953 || Data[1]!=512 || Data[2]!=64) return 5;
    Volume(2,512,1,Data.data()+3,D3DTADDRESS_CLAMP);
    Volume(1,64,64,Data.data()+3+512,D3DTADDRESS_WRAP);
    IDirect3DVertexShader9* VS;
    IDirect3DPixelShader9 *Disc, *Halo;
    CHECK(Device->CreateVertexShader(Read("VSMain.cso").data(), &VS));
    CHECK(Device->CreatePixelShader(Read("PSDisc.cso").data(), &Disc));
    CHECK(Device->CreatePixelShader(Read("PSHalo.cso").data(), &Halo));
    CHECK(Device->CreatePixelShader(Read("PSCoreMask.cso").data(), &Mask));
    CHECK(Device->CreatePixelShader(Read("PSCoreBlur.cso").data(), &Blur));
    for (auto Texture : {&Core, &Scratch})
        CHECK(Device->CreateTexture(N,N,1,D3DUSAGE_RENDERTARGET,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,Texture,nullptr));
    for (auto Key : {D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV})
        CHECK(Device->SetSamplerState(3, Key, D3DTADDRESS_CLAMP));
    for (auto Key : {D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER})
        CHECK(Device->SetSamplerState(3, Key, D3DTEXF_LINEAR));
    CHECK(Device->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
    CHECK(Device->SetVertexShader(VS));
    CHECK(Device->SetRenderState(D3DRS_ZENABLE, FALSE));
    CHECK(Device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE));
    CHECK(Device->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE));
    CHECK(Device->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ONE));
    CHECK(Device->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCCOLOR));
    Render("disc.raw",Disc,0,false);
    IDirect3DTexture9* Depth;
    CHECK(Device->CreateTexture(2,2,1,0,D3DFMT_R32F,D3DPOOL_MANAGED,&Depth,nullptr));
    for (int Pass = 0; Pass < 2; ++Pass)
    {
        D3DLOCKED_RECT Lock;
        CHECK(Depth->LockRect(0,&Lock,nullptr,0));
        // Upper left foreground, upper right cockpit, lower left behind star, lower right sky.
        float Values[] = {0.45f,0.95f,0.75f,1.0f};
        if (!Pass) for (float& Z : Values) Z = 1.0f;
        std::memcpy(Lock.pBits, Values, 8);
        std::memcpy((char*)Lock.pBits+Lock.Pitch, Values+2, 8);
        CHECK(Depth->UnlockRect(0));
        CHECK(Device->SetTexture(0, Depth));
        Render(Pass ? "depth.raw" : "halo.raw", Halo, 0, true);
        if (!Pass) Render("motion.raw", Halo, 15, true);
        CHECK(Device->SetTexture(0, nullptr));
    }
    Depth->Release();
    CHECK(Device->CreateTexture(W,H,1,0,D3DFMT_R32F,D3DPOOL_MANAGED,&Depth,nullptr));
    for (auto Kind : {Cover::Clear, Cover::Blocked, Cover::Horizon, Cover::Cockpit, Cover::Sliver, Cover::Ship})
    {
        D3DLOCKED_RECT Lock;
        CHECK(Depth->LockRect(0,&Lock,nullptr,0));
        for (int Y=0; Y<H; ++Y)
        {
            auto Row = (float*)((char*)Lock.pBits+Y*Lock.Pitch);
            for (int X=0; X<W; ++X)
                Row[X] = Obstacle(X,Y,Kind) ? (Kind==Cover::Cockpit ? 0.95f : 0.45f) : 1.0f;
        }
        CHECK(Depth->UnlockRect(0));
        CHECK(Device->SetTexture(0, Depth));
        switch (Kind)
        {
        case Cover::Clear: Render("clear.raw",Halo,0,true,true,Kind,"clear.png"); break;
        case Cover::Blocked: Render("blocked.raw",Halo,0,true,true,Kind); break;
        case Cover::Horizon: Render("horizon.raw",Halo,0,true,true,Kind,"horizon.png"); break;
        case Cover::Cockpit: Render("cockpit.raw",Halo,0,true,true,Kind); break;
        case Cover::Sliver: Render("sliver.raw",Halo,0,true,true,Kind,"sliver.png"); break;
        case Cover::Ship:
            Render("before.raw",Halo,0,true,false,Kind,"before.png");
            Render("after.raw",Halo,0,true,true,Kind,"after.png");
            break;
        }
        CHECK(Device->SetTexture(0, nullptr));
    }
    Depth->Release();
    Core->Release();
    Scratch->Release();
    Mask->Release();
    Blur->Release();
    VS->Release();
    Disc->Release();
    Halo->Release();
    Pixels->Release();
    Target->Release();
    Device->Release();
    Api->Release();
    DestroyWindow(Window);
    return 0;
}
