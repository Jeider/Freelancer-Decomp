// Offscreen SM3 preview. stdin = M03 vertex stream. --video writes raw BGRA frames.
#define NOMINMAX
#include <windows.h>
#include <d3dx9.h>
#include <fcntl.h>
#include <io.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "../../src/freelancer/Client/tradelane_visual_noise.h"

constexpr int W = 1920, H = 1080;
constexpr float Radius = 4000;
constexpr char ShieldFile[] = "DATA_EXTRA/SHADERS/energy_shield.hlsl";
constexpr char SceneFile[] = "tools/energy_shield/scene.hlsl";
using Vec = D3DXVECTOR3;
struct ModelVertex { Vec P; DWORD Colour; };
struct UVVertex { Vec P; float U, V; };
static std::vector<ModelVertex> Models;
static unsigned Counts[3]; // station and docks, positive generator, negative generator
static IDirect3DDevice9* Device;
static IDirect3DSurface9 *Target, *Cpu, *Depth;
static IDirect3DVolumeTexture9* Noise;
static ID3DXMesh* Sphere;
static IDirect3DVertexShader9 *VS, *BeamVS;
static IDirect3DPixelShader9 *Shield, *Halo, *Sky, *Laser;

static void CheckResult(HRESULT Result, int Line)
{
    if (FAILED(Result))
    {
        fprintf(stderr, "D3D9 failure %08lx on line %d\n", Result, Line);
        exit(1);
    }
}
#define Check(Expression) CheckResult(Expression, __LINE__)

static void Compile(char const* File, char const* Entry, IDirect3DPixelShader9** Pixel, IDirect3DVertexShader9** Vertex = nullptr)
{
    ID3DXBuffer *Code = nullptr, *Errors = nullptr, *Listing = nullptr;
    HRESULT Result = D3DXCompileShaderFromFileA(File, nullptr, nullptr, Entry, Pixel ? "ps_3_0" : "vs_3_0",
                                               D3DXSHADER_OPTIMIZATION_LEVEL3, &Code, &Errors, nullptr);
    if (Errors)
    {
        fprintf(stderr, "%s\n", static_cast<char*>(Errors->GetBufferPointer()));
        Errors->Release();
    }
    Check(Result);
    DWORD* Bytes = static_cast<DWORD*>(Code->GetBufferPointer());
    Check(D3DXDisassembleShader(Bytes, FALSE, nullptr, &Listing));
    char const* Stats = strstr(static_cast<char*>(Listing->GetBufferPointer()), "approximately");
    if (Stats) fprintf(stderr, "%s %s", Entry, Stats);
    if (Pixel) Check(Device->CreatePixelShader(Bytes, Pixel));
    else Check(Device->CreateVertexShader(Bytes, Vertex));
    Listing->Release();
    Code->Release();
}

static void CreateNoise()
{
    constexpr unsigned N = TradeLaneNoiseSize;
    std::vector<std::uint32_t> Data(N*N*N);
    BuildTradeLaneNoise(Data.data());
    Check(Device->CreateVolumeTexture(N,N,N,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&Noise,nullptr));
    D3DLOCKED_BOX Box;
    Check(Noise->LockBox(0, &Box, nullptr, 0));
    for (unsigned Z = 0; Z < N; ++Z)
        for (unsigned Y = 0; Y < N; ++Y)
            memcpy(static_cast<char*>(Box.pBits) + Z*Box.SlicePitch + Y*Box.RowPitch,
                   Data.data() + (Z*N + Y)*N, N*4);
    Check(Noise->UnlockBox(0));
    Device->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_LINEAR);
    Device->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR);
}

static void Beam(Vec Axis, Vec Eye, float Length, float Width, float Warm, float Power, float Start = -1)
{
    if (Power <= 0) return;
    Vec Across;
    D3DXVec3Cross(&Across, &Axis, &Eye);
    D3DXVec3Normalize(&Across, &Across);
    Vec A = Axis * Length, B = Across * Width;
    UVVertex Quad[] = {{A*Start-B,Start,-1},{A-B,1,-1},{A*Start+B,Start,1},{A+B,1,1}};
    float Params[] = {Warm, Power, 0, 0};
    Check(Device->SetPixelShaderConstantF(3, Params, 1));
    Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, Quad, sizeof(UVVertex)));
}

static void Render(float Time, bool DisableShield = false, int Beams = -1, int Contacts = -1)
{
    float Yaw = -0.23f + 0.095f*Time;
    float Pitch = 0.05f + Time*0.022f;
    float Distance = 16200 - 670*Time;
    Vec Aim(0,0,0);
    if (Time >= 5 && Time < 10)
    {
        float T = (Time-5)*0.2f;
        Yaw = 0.36f + 0.44f*T;
        Distance = 9400 - 3060*T;
        Pitch = 0.19f - 0.18f*T;
        Aim = Vec(2540 + 970*T, 65, 0);
    }
    if (Time >= 10)
    {
        Yaw = 0.45f - 0.094f*(Time-10);
        Distance = 13250 + 410*(Time-10);
        Pitch = -0.18f + 0.031f*(Time-10);
    }
    Vec Eye = Vec(sinf(Yaw)*cosf(Pitch), sinf(Pitch), -cosf(Yaw)*cosf(Pitch))*Distance;
    Vec Up(0,1,0);
    D3DXMATRIX View, Projection;
    D3DXMatrixLookAtLH(&View, &Eye, &Aim, &Up);
    D3DXMatrixPerspectiveFovLH(&Projection, 0.78f, float(W)/H, 10, 40000);
    D3DXMATRIX LocalToClip = View * Projection;
    float Shutdown = std::clamp((Time-12.0f)/1.8f, 0.f, 1.f);
    if (Beams < 0) Beams = Time < 7.5f ? 3 : Time < 10.8f ? 2 : 0;
    if (Contacts < 0) Contacts = Beams;
    float Power = Time < 12.f ? 1.f : 0.f;
    Check(Device->Clear(0, nullptr, D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER, 0xff000000, 1, 0));
    Check(Device->BeginScene());
    Device->SetVertexShader(nullptr);
    Device->SetPixelShader(Sky);
    Device->SetTexture(0, Noise);
    Device->SetRenderState(D3DRS_ZENABLE, FALSE);
    Device->SetRenderState(D3DRS_ZWRITEENABLE, FALSE);
    Device->SetRenderState(D3DRS_ALPHABLENDENABLE, FALSE);
    float X = 1/Projection._11, Y = 1/Projection._22;
    float SkyParams[] = {View._11*X, View._21*X, View._31*X, 0,
                         View._12*Y, View._22*Y, View._32*Y, 0,
                         View._13, View._23, View._33, 0};
    Device->SetPixelShaderConstantF(0, SkyParams, 3);
    struct Screen { float X, Y, Z, W, U, V; };
    Screen Quad[] = {{-.5f,-.5f,0,1,0,0},{W-.5f,-.5f,0,1,1,0},
                     {-.5f,H-.5f,0,1,0,1},{W-.5f,H-.5f,0,1,1,1}};
    Device->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1);
    Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, Quad, sizeof(Screen)));

    Device->SetTransform(D3DTS_VIEW, &View);
    Device->SetTransform(D3DTS_PROJECTION, &Projection);
    Device->SetTexture(0, nullptr);
    Device->SetPixelShader(nullptr);
    Device->SetRenderState(D3DRS_ZENABLE, TRUE);
    Device->SetRenderState(D3DRS_ZWRITEENABLE, TRUE);
    Device->SetFVF(D3DFVF_XYZ | D3DFVF_DIFFUSE);
    Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST, Counts[0]/3, Models.data(), sizeof(ModelVertex)));
    if (Beams & 1)
        Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST, Counts[1]/3, Models.data()+Counts[0], sizeof(ModelVertex)));
    if (Beams & 2)
        Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST, Counts[2]/3, Models.data()+Counts[0]+Counts[1], sizeof(ModelVertex)));

    Device->SetRenderState(D3DRS_ZWRITEENABLE, FALSE);
    Device->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
    Device->SetVertexShader(BeamVS);
    Check(Device->SetVertexShaderConstantF(0, LocalToClip, 4));
    Device->SetPixelShader(Laser);
    Device->SetFVF(D3DFVF_XYZ | D3DFVF_TEX1);
    if (Beams & 1) Beam(Vec(1,0,0), Eye, 5130, 298, 1, Power, 0);
    if (Beams & 2) Beam(Vec(-1,0,0), Eye, 5130, 298, 1, Power, 0);
    Beam(Vec(0,1,0), Eye, 4000, 185, 0, Power*0.40f);

    if (!DisableShield)
    {
        D3DXMATRIX ViewRows, ProjectionRows;
        D3DXMatrixTranspose(&ViewRows, &View);
        D3DXMatrixTranspose(&ProjectionRows, &Projection);
        float Remap[] = {1,1,0,0};
        float Scale[] = {Radius,0,1,0};
        float Params[] = {Eye.x/Radius, Eye.y/Radius, Eye.z/Radius, 0,
                          Time, 1, Shutdown, (Contacts & 1) ? Power : 0,
                          0.32f, 0.96f, 0.54f, 0,
                          1, 0, 0, (Contacts & 2) ? Power : 0};
        Device->SetVertexShader(VS);
        Device->SetPixelShader(Shield);
        Device->SetTexture(0, Noise);
        Check(Device->SetVertexShaderConstantF(0, ViewRows, 3));
        Check(Device->SetVertexShaderConstantF(3, ProjectionRows, 4));
        Check(Device->SetVertexShaderConstantF(7, Remap, 1));
        Check(Device->SetVertexShaderConstantF(8, Scale, 1));
        Check(Device->SetPixelShaderConstantF(0, Params, 4));
        Check(Sphere->DrawSubset(0));
        Scale[0] = Radius * 1.12f;
        Check(Device->SetVertexShaderConstantF(8, Scale, 1));
        Device->SetPixelShader(Halo);
        Check(Sphere->DrawSubset(0));
    }
    Check(Device->EndScene());
}

static std::vector<DWORD> Read()
{
    Check(Device->GetRenderTargetData(Target, Cpu));
    D3DLOCKED_RECT Rect;
    Check(Cpu->LockRect(&Rect, nullptr, D3DLOCK_READONLY));
    std::vector<DWORD> Pixels(W*H);
    for (int Y = 0; Y < H; ++Y)
        memcpy(Pixels.data() + Y*W, static_cast<char*>(Rect.pBits) + Y*Rect.Pitch, W*4);
    Check(Cpu->UnlockRect());
    return Pixels;
}

static void Save(char const* Name, float Time, int Beams = -1)
{
    Render(Time, false, Beams);
    Check(D3DXSaveSurfaceToFileA(Name, D3DXIFF_PNG, Target, nullptr, nullptr));
}

int main(int argc, char** argv)
{
    _setmode(_fileno(stdin), _O_BINARY);
    if (fread(Counts, sizeof(Counts), 1, stdin) != 1) return 1;
    ModelVertex V;
    while (fread(&V, sizeof(V), 1, stdin)) Models.push_back(V);
    if (Models.empty() || Models.size()%3 || Counts[0]+Counts[1]+Counts[2] != Models.size()) return 1;
    HWND Window = CreateWindowA("STATIC", "Shield test", WS_POPUP, 0,0,64,64, nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3D9* Api = Direct3DCreate9(D3D_SDK_VERSION);
    if (!Api || !Window) return 1;
    D3DADAPTER_IDENTIFIER9 Adapter;
    Check(Api->GetAdapterIdentifier(0,0,&Adapter));
    fprintf(stderr, "%s, %zu station and generator triangles\n", Adapter.Description, Models.size()/3);
    D3DPRESENT_PARAMETERS PP = {};
    PP.Windowed = TRUE;
    PP.SwapEffect = D3DSWAPEFFECT_DISCARD;
    PP.BackBufferWidth = PP.BackBufferHeight = 64;
    PP.BackBufferFormat = D3DFMT_A8R8G8B8;
    Check(Api->CreateDevice(0,D3DDEVTYPE_HAL,Window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&PP,&Device));
    Check(Device->CreateRenderTarget(W,H,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&Target,nullptr));
    Check(Device->CreateDepthStencilSurface(W,H,D3DFMT_D24S8,D3DMULTISAMPLE_NONE,0,TRUE,&Depth,nullptr));
    Check(Device->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&Cpu,nullptr));
    Check(Device->SetRenderTarget(0,Target));
    Check(Device->SetDepthStencilSurface(Depth));
    Device->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    Device->SetRenderState(D3DRS_LIGHTING, FALSE);
    Device->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ONE);
    Device->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_ONE);
    Device->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1);
    Device->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_DIFFUSE);
    Compile(ShieldFile, "VSMain", nullptr, &VS);
    Compile(SceneFile, "BeamVS", nullptr, &BeamVS);
    Compile(ShieldFile, "PSMain", &Shield);
    Compile(ShieldFile, "PSHalo", &Halo);
    Compile(SceneFile, "Sky", &Sky);
    Compile(SceneFile, "Laser", &Laser);
    CreateNoise();
    Check(D3DXCreateSphere(Device, 1, 192, 112, &Sphere, nullptr));
    if (argc == 2 && !strcmp(argv[1], "--video"))
    {
        _setmode(_fileno(stdout), _O_BINARY);
        for (int Frame = 0; Frame < 900; ++Frame)
        {
            Render(Frame / 60.f);
            auto Pixels = Read();
            if (fwrite(Pixels.data(), 4, Pixels.size(), stdout) != Pixels.size()) return 2;
        }
    }
    else
    {
        Save("out/stations/energy_shield/feeds/shield.png", 2.2f);
        auto Active = Read();
        Render(2.2f);
        if (Active != Read()) return 3;
        Render(2.2f, true);
        if (Active == Read()) return 4;
        Save("out/stations/energy_shield/feeds/one.png", 2.2f, 2);
        Save("out/stations/energy_shield/feeds/none.png", 2.2f, 0);
        Save("out/stations/energy_shield/feeds/contact.png", 7.2f);
        Save("out/stations/energy_shield/feeds/disconnected.png", 7.2f, 2);
        Save("out/stations/energy_shield/feeds/shutdown.png", 12.94f);

        // Keep camera, time and geometry identical. Only the two HLSL inputs change.
        Render(2.2f, false, 0, 0);
        auto Base = Read();
        Render(2.2f, false, 0, 1);
        auto Positive = Read();
        Render(2.2f, false, 0, 2);
        auto Negative = Read();
        Render(2.2f, false, 0, 3);
        auto Both = Read();
        int Left = 0, Right = 0;
        for (int I = 0; I < W*H; ++I)
        {
            if (I%W < W/3)
            {
                if (Base[I] != Positive[I] || Negative[I] != Both[I]) return 6;
                Left += Negative[I] != Base[I];
            }
            if (I%W > 2*W/3)
            {
                if (Base[I] != Negative[I] || Positive[I] != Both[I]) return 7;
                Right += Positive[I] != Base[I];
            }
        }
        if (Left < 100 || Right < 100) return 8;
        fprintf(stderr, "PASS independent contacts, left %d pixels, right %d pixels\n", Left, Right);
        Render(14.f);
        auto Off = Read();
        Render(14.f, true);
        if (Off != Read()) return 5;
        fprintf(stderr, "PASS active, deterministic pause, clean shutdown\n");
    }
    Sphere->Release();
    Noise->Release();
    VS->Release();
    BeamVS->Release();
    Shield->Release();
    Halo->Release();
    Sky->Release();
    Laser->Release();
    Target->Release();
    Cpu->Release();
    Depth->Release();
    Device->Release();
    Api->Release();
    DestroyWindow(Window);
    return 0;
}
