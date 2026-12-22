// Standalone D3D9 probe for exterior asteroid depth, planetary limbs and subpixel motion.
#include <windows.h>
#include <d3dx9.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <vector>
#include "RP9MeshInstances.h"

static void Check(HRESULT hr, int line)
{
    if (FAILED(hr)) { printf("D3D error %08lx at line %d\n", hr, line); exit(1); }
}
#define CHECK(x) Check(x, __LINE__)
static void Require(bool ok, const char* test)
{
    printf("%s %s\n", ok ? "PASS" : "FAIL", test);
    if (!ok) exit(2);
}

constexpr int Width = 512, Height = 256;
constexpr float Focal = 1370.85f, Far = 21000;
struct Vertex { float position[3], normal[3], uv[2]; };
struct Instance { float centre[4], rotation[4]; DWORD colour; };
struct Program { IDirect3DVertexShader9* vs; IDirect3DPixelShader9* ps; };
static IDirect3DDevice9* device;
static IDirect3DSurface9 *target, *readback;
static FRp9MeshInstances renderer;
static float vs[15][4], ps[32][4];
static Program mesh, smallRock;
static IDirect3DVertexBuffer9 *quad, *rock;
static unsigned vertices;

static ID3DXBuffer* Compile(const char* file, const char* entry, const char* profile)
{
    ID3DXBuffer *code = nullptr, *errors = nullptr;
    HRESULT hr = D3DXCompileShaderFromFileA(file, nullptr, nullptr, entry, profile, 0, &code, &errors, nullptr);
    if (errors) { puts((const char*)errors->GetBufferPointer()); errors->Release(); }
    CHECK(hr);
    return code;
}

static Program Load(const char* file, const char* vertex, const char* pixel)
{
    Program result;
    auto* code = Compile(file, vertex, "vs_3_0");
    CHECK(device->CreateVertexShader((DWORD*)code->GetBufferPointer(), &result.vs));
    code->Release();
    code = Compile(file, pixel, "ps_3_0");
    CHECK(device->CreatePixelShader((DWORD*)code->GetBufferPointer(), &result.ps));
    code->Release();
    return result;
}

static IDirect3DVertexBuffer9* Buffer(const void* data, unsigned bytes)
{
    IDirect3DVertexBuffer9* vb;
    CHECK(device->CreateVertexBuffer(bytes, 0, 0, D3DPOOL_MANAGED, &vb, nullptr));
    void* dst;
    CHECK(vb->Lock(0, 0, &dst, 0));
    memcpy(dst, data, bytes);
    CHECK(vb->Unlock());
    return vb;
}

static void Set(float* c, float x, float y, float z, float w)
{
    c[0] = x; c[1] = y; c[2] = z; c[3] = w;
}

static void Slice(bool distant, bool oldClamp = false)
{
    float a = Far / (Far - 3.6f);
    Set(vs[4], 2*Focal/Width, 2*Focal/Height, distant ? 1.f : a, distant ? -Far : -3.6f*a);
    Set(vs[6], Far, Focal, 1.5f, oldClamp ? 1.f - 1.f/4194304 : 0.f);
    ps[15][1] = distant || oldClamp ? 0.f : Far;
}

static void Draw(Program p, IDirect3DVertexBuffer9* geometry, unsigned n,
                 IDirect3DVertexBuffer9* instances, unsigned count, int kind, bool tiny)
{
    Set(vs[8], float(kind), 4, tiny ? 2.f : 1.f, 0);
    CHECK(device->SetRenderState(D3DRS_ZWRITEENABLE, !kind));
    CHECK(device->SetRenderState(D3DRS_ALPHABLENDENABLE, kind));
    CHECK(device->SetRenderState(D3DRS_CULLMODE, kind && geometry == rock ? D3DCULL_CW : D3DCULL_NONE));
    CHECK(device->SetVertexShader(p.vs));
    CHECK(device->SetPixelShader(p.ps));
    CHECK(device->SetVertexShaderConstantF(0, vs[0], 15));
    CHECK(device->SetPixelShaderConstantF(0, ps[0], 32));
    CHECK(renderer.Draw(device, geometry, instances, n, 0, count));
}

static void Plane(float x, float depth, float r, float g)
{
    Instance item = {{x, 0, -depth, depth*15/Focal}, {0,0,0,1}, 0x00990000};
    auto* instances = Buffer(&item, sizeof(item));
    Set(ps[0], r, g, 0, 1);
    Draw(mesh, quad, 6, instances, 1, 0, false);
    instances->Release();
}

static void Begin()
{
    CHECK(device->Clear(0, nullptr, D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER, 0, 1, 0));
    CHECK(device->BeginScene());
}

static std::vector<DWORD> Read()
{
    CHECK(device->EndScene());
    CHECK(device->GetRenderTargetData(target, readback));
    D3DLOCKED_RECT lock;
    CHECK(readback->LockRect(&lock, nullptr, D3DLOCK_READONLY));
    std::vector<DWORD> pixels(Width*Height);
    for (int y=0; y<Height; ++y)
        memcpy(&pixels[y*Width], (BYTE*)lock.pBits + y*lock.Pitch, Width*4);
    CHECK(readback->UnlockRect());
    for (auto& pixel : pixels) pixel &= 0xffffff;
    return pixels;
}

// A field straddling the scene far plane is submitted in both passes. In
// ku_tgk its distant instances must never overwrite the station or the ship.
static void ForegroundTest()
{
    const int mid = Width*Height/2 + Width/2;
    for (float depth : {30.f, 576.f})
    {
        Begin();
        Slice(true);
        Plane(0, 60000, 1, 0);
        CHECK(device->Clear(0, nullptr, D3DCLEAR_ZBUFFER, 0, 1, 0));
        Slice(false);
        D3DRECT foreground = {Width/2-5, Height/2-5, Width/2+5, Height/2+5};
        float z = vs[4][2] + vs[4][3] / depth;
        CHECK(device->Clear(1, &foreground, D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER, 0x00ff00, z, 0));
        Plane(0, 60000, 1, 0);
        auto pixels = Read();
        printf("foreground %.0f m: centre %06lx, outside %06lx\n", depth, pixels[mid], pixels[mid+10]);
        Require(pixels[mid] == 0x00ff00 && pixels[mid+10] == 0xff0000,
                "foreground occludes far rock, background stays visible");
    }
}

static void DepthTests()
{
    const int mid = Width*Height/2 + Width/2;
    for (int order=0; order<2; ++order)
    {
        Begin();
        Slice(true);
        if (order) Plane(0, 82000, 1, 0);
        Plane(0, 60000, 0, 1);
        if (!order) Plane(0, 82000, 1, 0);
        Require(Read()[mid] == 0x00ff00, "60 km rock wins against 82 km rock");
    }
    for (int i : {0, 5, 15})
    {
        Begin();
        Slice(true);
        ps[15][0] = float(i + 1);
        int base = 16 + (i / 4) * 4;
        ps[base+2][i%4] = -26000;
        ps[base+3][i%4] = 1500.f*1500.f;
        Plane(0, 56000, 1, 0);
        Plane(79*56000/Focal, 56000, 1, 0);
        Plane(-36*23000/Focal, 23000, 0, 1);
        auto pixels = Read();
        Require(!pixels[mid] && !pixels[mid+77] && pixels[mid+81] == 0xff0000 &&
                pixels[mid-36] == 0x00ff00, "Sigma-8 limb, foreground and background");
        memset(ps[16], 0, sizeof(float)*64);
        ps[15][0] = 0;
    }
    Begin();
    Slice(true);
    Plane(0, 60000, 1, 0);
    CHECK(device->Clear(0, nullptr, D3DCLEAR_ZBUFFER, 0, 1, 0));
    Slice(false);
    Plane(0, 18000, 0, 1);
    Plane(45*60000/Focal, 60000, 1, 0);
    auto pixels = Read();
    Require(pixels[mid] == 0x00ff00 && !pixels[mid+45], "near Z reset and far fragments excluded from near pass");
    // The small-LOD branch must obey the same planet mask, including its alpha rim.
    Begin();
    Slice(true);
    ps[15][0] = 1;
    ps[18][0] = -26000;
    ps[19][0] = 1500.f*1500.f;
    Set(ps[0],1,1,1,1);
    Set(ps[5],1,1,1,0);
    Instance pair[] = {{{0,0,-56000,108}, {0,0,0,1}, 0x00990000},
                       {{100*56000/Focal,0,-56000,108}, {0,0,0,1}, 0x00990000}};
    auto* instances = Buffer(pair, sizeof(pair));
    for (int kind=0; kind<2; ++kind)
        Draw(smallRock, quad, 6, instances, 2, kind, true);
    instances->Release();
    pixels = Read();
    printf("small rock: occulted %06lx %06lx, clear %06lx %06lx %06lx %06lx\n",
           pixels[mid], pixels[mid+2], pixels[mid+99], pixels[mid+100], pixels[mid+101], pixels[mid+102]);
    Require(!pixels[mid] && !pixels[mid+2] && pixels[mid+100] && pixels[mid+102],
            "small rock centre and soft rim behind the planet");
    ps[15][0] = 0;
    for (float z : {20990.f, 21000.f, 21010.f})
    {
        Begin();
        Slice(true);
        Plane(0, z, 0, 1);
        CHECK(device->Clear(0, nullptr, D3DCLEAR_ZBUFFER, 0, 1, 0));
        Slice(false);
        Plane(0, z, 0, 1);
        Require(Read()[mid] == 0x00ff00, "continuous crossing of 21 km");
    }
}

static double Motion(bool fixed, double& energy)
{
    std::vector<Instance> items;
    for (int y=-7; y<8; ++y)
        for (int x=-15; x<16; ++x)
        {
            float depth = ((x+y)&1) ? 60000.f : 82000.f;
            Instance item = {{x*15*depth/Focal, y*15*depth/Focal, -depth, 108.f}, {}, 0x00990000};
            D3DXQUATERNION q;
            D3DXQuaternionRotationYawPitchRoll(&q, x*.83f, y*.7f, (x-y)*.34f);
            memcpy(item.rotation, &q, 16);
            items.push_back(item);
        }
    auto* instances = Buffer(items.data(), unsigned(items.size()*sizeof(Instance)));
    std::vector<DWORD> previous;
    double delta = 0;
    energy = 0;
    for (int i=0; i<=16; ++i)
    {
        Begin();
        Slice(fixed, !fixed);
        vs[5][2] = (i / 16.f) * 2 / Width;
        for (int kind=0; kind<2; ++kind)
        {
            if (fixed) Draw(smallRock, quad, 6, instances, unsigned(items.size()), kind, true);
            Draw(mesh, rock, vertices, instances, unsigned(items.size()), kind, fixed);
        }
        auto pixels = Read();
        for (size_t j=0; j<pixels.size(); ++j)
        {
            int value = pixels[j] & 255;
            energy += value;
            if (i) delta += std::abs(value - int(previous[j]&255));
        }
        previous.swap(pixels);
    }
    instances->Release();
    return delta / std::max(energy, 1.);
}

int main(int argc, char** argv)
{
    if (argc != 2) return 1;
    HWND window = CreateWindowA("STATIC", "Far rocks", WS_POPUP, 0, 0, Width, Height,
                                 nullptr, nullptr, GetModuleHandle(nullptr), nullptr);
    auto* api = Direct3DCreate9(D3D_SDK_VERSION);
    if (!api) return 1;
    D3DADAPTER_IDENTIFIER9 adapter = {};
    CHECK(api->GetAdapterIdentifier(0, 0, &adapter));
    puts(adapter.Description);
    D3DPRESENT_PARAMETERS params = {};
    params.Windowed=TRUE; params.SwapEffect=D3DSWAPEFFECT_DISCARD;
    params.BackBufferWidth=Width; params.BackBufferHeight=Height;
    params.BackBufferFormat=D3DFMT_A8R8G8B8;
    params.EnableAutoDepthStencil=TRUE; params.AutoDepthStencilFormat=D3DFMT_D24S8;
    CHECK(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&params,&device));
    CHECK(device->GetRenderTarget(0, &target));
    CHECK(device->CreateOffscreenPlainSurface(Width,Height,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&readback,nullptr));
    auto file = "DATA_EXTRA/SHADERS/asteroid_simple.hlsl";
    mesh = Load(file, "VSLite", "PSLite");
    Load(file, "VSLite", "PSFogComposite");
    Load("DATA_EXTRA/SHADERS/far_rocks.hlsl", "VSMesh", "PSMesh");
    Load("DATA_EXTRA/SHADERS/far_rocks.hlsl", "VSMain", "PSMain");
    IDirect3DTexture9* texture;
    CHECK(device->CreateTexture(1,1,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&texture,nullptr));
    D3DLOCKED_RECT lock;
    CHECK(texture->LockRect(0,&lock,nullptr,0));
    *(DWORD*)lock.pBits=0xffffffff;
    CHECK(texture->UnlockRect(0));
    CHECK(device->SetTexture(0,texture));
    CHECK(device->SetRenderState(D3DRS_ZENABLE,TRUE));
    CHECK(device->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
    CHECK(device->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));
    CHECK(device->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));
    const Vertex plane[]={{{-1,-1,0},{0,0,1}},{{-1,1,0},{0,0,1}},{{1,1,0},{0,0,1}},
                          {{-1,-1,0},{0,0,1}},{{1,1,0},{0,0,1}},{{1,-1,0},{0,0,1}}};
    quad=Buffer(plane,sizeof(plane));
    std::ifstream input(argv[1],std::ios::binary);
    input.read((char*)&vertices,4);
    std::vector<Vertex> model(vertices);
    input.read((char*)model.data(), sizeof(Vertex)*vertices);
    if (!input) return 1;
    rock=Buffer(model.data(),vertices*sizeof(Vertex));
    Set(vs[1],1,0,0,0); Set(vs[2],0,1,0,0); Set(vs[3],0,0,1,0);
    Set(vs[5],1,1,0,0); Set(vs[7],4500,1.f/700,100000,1.f/30000);
    Set(vs[11],1,1,1,0);
    ForegroundTest();
    smallRock = Load(file, "VSSmall", "PSSmall");
    DepthTests();
    Set(ps[0],1,1,1,1);
    Set(ps[5],.15f,.15f,.15f,0); Set(ps[6],.8f,.8f,.8f,0); Set(ps[7],.8f,0,.6f,1);
    memcpy(vs[11],ps[5],12*sizeof(float));
    double oldEnergy, newEnergy;
    double oldDelta=Motion(false,oldEnergy), newDelta=Motion(true,newEnergy);
    printf("Tagaki mesh: frame delta %.5f -> %.5f; total intensity ratio %.3f\n",
           oldDelta,newDelta,newEnergy/oldEnergy);
    Require(newEnergy>0 && oldEnergy>0 && newDelta<oldDelta, "subpixel movement stability");
    Require(std::abs(newEnergy/oldEnergy-1.)<.05, "aggregate brightness within 5 percent");
    return 0;
}
