// Standalone RP9 format selection and upload test. No Freelancer instance required.
#include "RP9Ex.h"
#include <d3dx9.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <vector>

static void Require(bool Ok, const char* What)
{
    if (!Ok)
    {
        std::fprintf(stderr, "Failed: %s\n", What);
        std::exit(1);
    }
}
#define CHECK(Call) Require((Call) >= 0, #Call)

static std::vector<unsigned char> Read(const char* Path)
{
    FILE* File = std::fopen(Path, "rb");
    Require(File != nullptr, Path);
    std::fseek(File, 0, SEEK_END);
    std::vector<unsigned char> Data(std::ftell(File));
    std::rewind(File);
    Require(std::fread(Data.data(), 1, Data.size(), File) == Data.size(), Path);
    std::fclose(File);
    return Data;
}

static void* Create(FDirectX9& Pipe, unsigned Format, int Expected, int Size = 8, int Levels = 1)
{
    void* Handle = nullptr;
    CHECK(Pipe.CreateTexture(Size, Size, &Format, Levels, 0, &Handle));
    int Actual = 0;
    CHECK(Pipe.GetTextureFormat(Handle, &Actual));
    std::printf("class %u -> format %d, %d levels\n", Format, Actual, Levels);
    Require(Actual == Expected, "unexpected format");
    return Handle;
}

// RP9 stores the native texture pointer first in FRp9TextureHandle.
static IDirect3DTexture9* Texture(void* Handle)
{
    return *static_cast<IDirect3DTexture9**>(Handle);
}

static void CheckAlpha(FDirectX9& Pipe)
{
    void* Handle = Create(Pipe, 21, 7);
    DWORD Pixels[64];
    for (unsigned i = 0; i < 64; ++i)
        Pixels[i] = ((i * 255 / 63) << 24) | 0x001d715b;
    unsigned Src = 7;
    CHECK(Pipe.SetTextureLevelData(Handle, 0, 8, 8, 32, &Src, Pixels, nullptr, nullptr));
    D3DLOCKED_RECT Lock;
    CHECK(Texture(Handle)->LockRect(0, &Lock, nullptr, D3DLOCK_READONLY));
    for (int Y = 0; Y < 8; ++Y)
        Require(!std::memcmp(Pixels + Y*8, (char*)Lock.pBits + Y*Lock.Pitch, 32), "RGBA round trip");
    CHECK(Texture(Handle)->UnlockRect(0));
    CHECK(Pipe.DestroyTexture(Handle));
}

static void* LoadEdge(FDirectX9& Pipe, bool Full, int Levels)
{
    // DAOT is the class selected by Shading for opaque 24-bit TGA.
    Pipe.PipelineStates_[PipelineStateTextureAllow32Bit].Value = Full;
    void* Handle = Create(Pipe, 16, Full ? 8 : 3, 2048, Levels);
    void* Reference = Full ? Create(Pipe, 21, 7, 2048, Levels) : nullptr;
    unsigned Src = 2;
    for (int Level = 0; Level < Levels; ++Level)
    {
        int Size = 2048 >> Level;
        char Path[32];
        sprintf_s(Path, "edge%d.bgra", Level);
        auto Rgba = Read(Path);
        Require(Rgba.size() == Size*Size*4, "BGRA size");
        std::vector<unsigned char> Data(Size*Size*3);
        for (int i = 0; i < Size*Size; ++i)
        {
            Require(Rgba[4*i+3] == 255, "opaque input");
            std::memcpy(Data.data()+i*3, Rgba.data()+i*4, 3);
        }
        D3DLOCKED_RECT Ref;
        if (Full)
        {
            unsigned Argb = 7;
            CHECK(Pipe.SetTextureLevelData(Reference, Level, Size, Size, Size*4, &Argb, Rgba.data(), nullptr, nullptr));
            CHECK(Texture(Reference)->LockRect(Level, &Ref, nullptr, D3DLOCK_READONLY));
        }
        CHECK(Pipe.SetTextureLevelData(Handle, Level, Size, Size, Size*3, &Src, Data.data(), nullptr, nullptr));
        D3DLOCKED_RECT Lock;
        CHECK(Texture(Handle)->LockRect(Level, &Lock, nullptr, D3DLOCK_READONLY));
        unsigned Mismatches = 0;
        for (int Y = 0; Y < Size; ++Y)
        {
            auto* Row = (unsigned char*)Lock.pBits + Y*Lock.Pitch;
            if (Full)
                Require(!std::memcmp(Rgba.data() + Y*Size*4, (char*)Ref.pBits + Y*Ref.Pitch, Size*4), "RGBA reference");
            for (int X = 0; X < Size; ++X)
            {
                auto* Bgr = Data.data() + (Y*Size + X)*3;
                if (Full)
                    Mismatches += std::memcmp(Bgr, Row + X*4, 3) != 0;
                else
                {
                    unsigned Value = ((unsigned short*)Row)[X];
                    unsigned B = Value & 31, G = (Value >> 5) & 63, R = Value >> 11;
                    Mismatches += (B*255+15)/31 != Bgr[0] || (G*255+31)/63 != Bgr[1] ||
                                  (R*255+15)/31 != Bgr[2];
                }
            }
        }
        CHECK(Texture(Handle)->UnlockRect(Level));
        if (Full) CHECK(Texture(Reference)->UnlockRect(Level));
        std::printf("%s MIP%d RGB changed: %u / %d\n", Full ? "XRGB" : "565", Level, Mismatches, Size*Size);
        Require(Full ? Mismatches == 0 : Mismatches > 0, "colour precision");
    }
    if (Full) CHECK(Pipe.DestroyTexture(Reference));
    return Handle;
}

static void DrawSky(IDirect3DDevice9* Device, IDirect3DTexture9* Clouds, void* Edge, const char* Path)
{
    CHECK(Device->Clear(0, nullptr, D3DCLEAR_TARGET, D3DCOLOR_XRGB(2, 10, 5), 1, 0));
    CHECK(Device->BeginScene());
    CHECK(Device->SetRenderState(D3DRS_ZENABLE, FALSE));
    CHECK(Device->SetRenderState(D3DRS_LIGHTING, FALSE));
    CHECK(Device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE));
    CHECK(Device->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE));
    CHECK(Device->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA));
    CHECK(Device->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_ONE));
    CHECK(Device->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_MODULATE));
    for (auto Sampler : {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER})
        CHECK(Device->SetSamplerState(0, Sampler, D3DTEXF_LINEAR));
    D3DXMATRIX Projection;
    D3DXMatrixPerspectiveFovLH(&Projection, 2.f*atanf(384.f/730.85068f), 1360.f/768.f, .1f, 500.f);
    CHECK(Device->SetTransform(D3DTS_PROJECTION, &Projection));
    CHECK(Device->SetFVF(D3DFVF_XYZ | D3DFVF_DIFFUSE | D3DFVF_TEX1));
    for (int Layer = 0; Layer < 2; ++Layer)
    {
        auto Vertices = Read(Layer ? "edge.vb" : "clouds.vb");
        CHECK(Device->SetTexture(0, Layer ? Texture(Edge) : Clouds));
        CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST, UINT(Vertices.size()/72), Vertices.data(), 24));
    }
    CHECK(Device->SetTexture(0, nullptr));
    CHECK(Device->EndScene());
    IDirect3DSurface9* Target = nullptr;
    CHECK(Device->GetRenderTarget(0, &Target));
    CHECK(D3DXSaveSurfaceToFileA(Path, D3DXIFF_PNG, Target, nullptr, nullptr));
    Target->Release();
}

int main(int argc, char** argv)
{
    Require(argc == 2, "expected number of Edge mips");
    int Levels = std::atoi(argv[1]);
    Require(Levels > 0 && Levels <= 12, "invalid mip count");
    std::setbuf(stdout, nullptr);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    HWND Window = CreateWindowA("STATIC", "Texture test", WS_POPUP, 0,0,64,64, nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    auto* Api = Direct3DCreate9(D3D_SDK_VERSION);
    Require(Window && Api, "D3D9");
    D3DADAPTER_IDENTIFIER9 Adapter;
    CHECK(Api->GetAdapterIdentifier(0, 0, &Adapter));
    std::printf("%s\n", Adapter.Description);
    D3DDISPLAYMODE Mode;
    CHECK(Api->GetAdapterDisplayMode(0, &Mode));
    D3DPRESENT_PARAMETERS Params = {};
    Params.Windowed = TRUE;
    Params.BackBufferWidth = 1360;
    Params.BackBufferHeight = 768;
    Params.SwapEffect = D3DSWAPEFFECT_DISCARD;
    Params.BackBufferFormat = D3DFMT_X8R8G8B8;
    IDirect3DDevice9* Device = nullptr;
    CHECK(Api->CreateDevice(0, D3DDEVTYPE_HAL, Window, D3DCREATE_HARDWARE_VERTEXPROCESSING, &Params, &Device));
    FDirectX9 Pipe;
    Pipe.Outer_ = &Pipe.Inner_;
    Pipe.Device_ = Device;
    Pipe.DeviceReady_ = 1;
    Pipe.D3d_ = Api;
    Pipe.AdapterIndex_ = 0;
    Pipe.Field230_ = Pipe.PfIndex(Mode.Format);
    Pipe.PipelineStates_[PipelineStateTextureAllowDxt].Value = 1;
    Pipe.PipelineStates_[PipelineStateTextureLod].Value = 1;
    Pipe.PopulateFormatCatalog();
    for (int Full : {0, 1})
    {
        Pipe.PipelineStates_[PipelineStateTextureAllow32Bit].Value = Full;
        CHECK(Pipe.DestroyTexture(Create(Pipe, 15, Full ? 8 : 3))); // DAOP
        CHECK(Pipe.DestroyTexture(Create(Pipe, 19, Full ? 7 : 6))); // DAA1
        CHECK(Pipe.DestroyTexture(Create(Pipe, 20, Full ? 7 : 5))); // DAA4
        CHECK(Pipe.DestroyTexture(Create(Pipe, 21, Full ? 7 : 5))); // DAA8
        for (unsigned Explicit : {3, 5, 6, 10, 12, 14})
            CHECK(Pipe.DestroyTexture(Create(Pipe, Explicit, Explicit)));
    }
    CheckAlpha(Pipe);
    IDirect3DTexture9* Clouds = nullptr;
    CHECK(D3DXCreateTextureFromFileExA(Device, "clouds.dds", D3DX_DEFAULT, D3DX_DEFAULT, D3DX_DEFAULT,
          0, D3DFMT_DXT1, D3DPOOL_MANAGED, D3DX_FILTER_NONE, D3DX_FILTER_NONE, 0, nullptr, nullptr, &Clouds));
    for (bool Full : {false, true})
    {
        void* Edge = LoadEdge(Pipe, Full, Levels);
        DrawSky(Device, Clouds, Edge, Full ? "full.png" : "legacy.png");
        CHECK(Pipe.DestroyTexture(Edge));
    }
    Clouds->Release();
    Pipe.Device_ = nullptr;
    Pipe.DeviceReady_ = 0;
    Pipe.D3d_ = nullptr;
    Device->Release();
    Api->Release();
    DestroyWindow(Window);
    std::puts("PASS");
}
