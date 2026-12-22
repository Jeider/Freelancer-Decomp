// The client parser, camera projection and shell pass run against a recording
// pipeline. With --gpu, replay its constants on a hidden D3D9 device too.
#include <windows.h>
#include <d3d9.h>
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <deque>
#include <map>
#include <string>
#include <vector>
#define FREELANCER_RP9
#define FDUMP(...) ((void)0)
#include "nebula_shell.h"

struct INI_Reader
{
    struct Key { const char* Name; std::vector<const char*> Values; };
    std::vector<Key> Keys;
    int Index = -1;
    char Scratch[256];
    bool read_value() { return ++Index < int(Keys.size()); }
    bool is_value(const char* Name) { return !_stricmp(Keys[Index].Name, Name); }
    unsigned get_num_parameters() { return unsigned(Keys[Index].Values.size()); }
    const char* get_value_string(unsigned I = 0)
    {
        strcpy_s(Scratch, Keys[Index].Values.at(I));
        return Scratch;
    }
    float get_value_float(unsigned I) { return float(atof(get_value_string(I))); }
};

struct FTransform { float Values[12] = {}; };
struct ICamera;
int SurfaceCalls = 0;
int ExteriorCalls = 0;
int BoundaryCalls = 0;
namespace EffectSurface
{
    void DrawShell(char const* Group, ICamera*, FTransform const&, float Radius, float Opacity, NebulaShellPass Pass)
    {
        assert(!strcmp(Group, "profile") && Radius == 200);
        if (Pass != NebulaShellPass::Effects) { ++BoundaryCalls; return; }
        if (Opacity == 0) { ++ExteriorCalls; return; }
        assert(std::abs(Opacity - .4f) < .0001f);
        ++SurfaceCalls;
    }
}
namespace Universe
{
    struct IZone
    {
        struct Pos { float x, y, z; };
        struct Rotation { float E[3][3]; };
        Pos GetPos() const { return {1000, 0, 0}; }
        float GetRadius() const { return 100; }
        FTransform const& GetTransform() const { static FTransform T; return T; }
        Rotation GetOrientation() const { return {{{1,0,0},{0,1,0},{0,0,1}}}; }
    } Zone;
    IZone* get_zone(unsigned, const char* Name) { return strcmp(Name, "missing") ? &Zone : nullptr; }
}
unsigned CreateID(const char*) { return 123; }
namespace Exclusion
{
    struct NebulaExclusionZone
    {
        Universe::IZone const* ZonePtr;
        float FogFar = -1;
        struct { unsigned Id = 0; } ZoneShellName;
        void set_zone_shell_name(const char* Name) { ZoneShellName.Id = CreateID(Name); }
    };
    struct NebulaExclusionZoneMgr
    {
        std::deque<NebulaExclusionZone> Zones;
        void push_back(Universe::IZone const* Z, Universe::IZone const*) { Zones.push_back({Z}); }
        NebulaExclusionZone* back() { return &Zones.back(); }
    };
}
struct FNebulaZoneShell
{
    struct { int EngineInstance; } Handle;
    float UserData[5];
    FNebulaShellLook Look;
};
using FNebulaZoneShellMap = std::map<unsigned, FNebulaZoneShell*>;
struct FNebulaEffect
{
    bool FlagLoaded = true;
    Universe::IZone* Zone = &Universe::Zone;
    Exclusion::NebulaExclusionZoneMgr* ExclusionMgr = nullptr;
    FNebulaZoneShellMap ZoneShells;
    Exclusion::NebulaExclusionZone* CurrentExclusion = nullptr;
    float ExclusionImmersion = 1;
    ~FNebulaEffect()
    {
        NebulaShell::Forget(this);
        delete ExclusionMgr;
        for (auto Pair : ZoneShells) delete Pair.second;
    }
};
int MeshLoads = 0;
bool ClientMeshHolderLoad(void*, const char*, void*) { ++MeshLoads; return true; }
void NebulaZoneShellDestroy(FNebulaZoneShell*) {}
namespace GraphicsSettings { enum { Nebulae }; int Quality = 3; int Get(int) { return Quality; } }
constexpr double kPi = 3.14159265358979323846;
double GetClientElapsedTime() { return 0; }
constexpr int W = 32, H = 16;
struct ICamera
{
    float View[9] = {1,0,0,0,1,0,0,0,1}, Eye[3] = {1000,0,0};
    int Rect[4] = {0,0,W,H};
    float* GetPosition() { return Eye; }
    float* GetViewTransform() { return View; }
    int* GetViewport() { return Rect; }
    float GetFovYDeg() { return 30; }
    float GetAspect() { return 2; }
    float GetZNear() { return 1; }
} Camera;
enum { GR_OK, RPExFilterPoint, RPExMipNone, RPExAddressClamp };
struct FRPExProgram { std::string Path; };
struct FRPExPassDesc {};
struct FRPExTexture {} Depth;
struct FRPExSamplerState { int Values[5]; };
struct RecordingDevice
{
    int Loads = 0, Releases = 0, Draws = 0;
    bool Available = true, HasDepth = true, Bound = false, CompileError = false;
    float Params[48] = {};
    std::string Selected;
    void SetInstanceUserData(int, float*) {}
    void SetRenderState(int, int) {}
    void CreateExProgram(int, const char* Path, const char* VS, const char* PS, FRPExProgram** Out)
    {
        assert(!strcmp(VS,"VSMain") && !strcmp(PS,"PSMain"));
        ++Loads;
        *Out = new FRPExProgram{Path};
    }
    void DestroyExProgram(FRPExProgram* P) { ++Releases; delete P; }
    int GetSceneDepth(FRPExTexture** Out) { *Out = &Depth; return !HasDepth; }
    int GetExTextureSize(FRPExTexture*, unsigned long* X, unsigned long* Y) { *X=W; *Y=H; return GR_OK; }
    int BeginExPass(FRPExPassDesc*) { assert(!Bound); Bound=true; return GR_OK; }
    void EndExPass() { assert(Bound); Bound=false; }
    int BindExProgram(FRPExProgram* P) { Selected=P->Path; return CompileError; }
    int BindExTexture(int I, FRPExTexture* D, const FRPExSamplerState*) { assert(!I && D==&Depth); return GR_OK; }
    int SetExPixelConstants(int I, const float* P, int N)
    {
        assert(!I && N==12);
        memcpy(Params,P,sizeof(Params));
        return GR_OK;
    }
    void DrawFullscreenQuad() { assert(Bound); ++Draws; }
} Device;
namespace DALib { auto* Pipeline = &Device; auto* Engine = &Device; }
namespace RenderEx
{
    bool IsAvailable() { return Device.Available; }
    auto* GetPipelineEx() { return &Device; }
    auto* GetDrawEx() { return &Device; }
    int GetExtraData() { return 1; }
}
#include "shell_client.inl"
#include "nebula_shell.inl"
#include "shell_gpu.inl"

void TestQuality(int Quality, bool Available, bool Native, bool GPU)
{
    GraphicsSettings::Quality = Quality;
    Device = RecordingDevice();
    Device.Available = Available;
    MeshLoads = 0;
    FNebulaEffect Field;
    INI_Reader Reader{{
        {"exclusion", {"one"}}, {"fog_far", {"17000"}}, {"zone_shell", {"solar\\nebula_mod\\REMORA.3db"}},
        {"shell_scalar", {"2"}}, {"max_alpha", {"0.8"}}, {"exclusion_tint", {"255","128","0"}},
        {"exclusion", {"two"}}, {"zone_shell", {"solar/nebula_mod/REMORA.3db"}},
        {"shell_shader", {"local.hlsl"}}, {"shell_scalar", {"0.1"}}, {"max_alpha", {"2"}},
        {"exclusion", {"missing"}}, {"zone_shell", {"other.3db"}}, {"shell_shader", {"oops.hlsl"}},
        {"exclusion", {"three"}}, {"zone_shell", {"remora.3db"}}, {"shell_shader", {"off"}},
        {"exclusion", {"four"}}, {"fog_far", {"9000"}}, {"shell_shader", {"orphan.hlsl"}},
        {"exclusion", {"five"}}, {"zone_shell", {"remora.3db"}}, {"shell_shader", {"../escape.hlsl"}},
        {"exclusion", {"six"}}, {"zone_shell", {"remora.3db"}}, {"max_alpha", {"0"}}
    }};
    ParseExclusionZonesSection(&Field, Reader, 0);
    auto& Zones = Field.ExclusionMgr->Zones;
    assert(Zones.size()==6 && Zones[0].FogFar==17000 && Zones[3].FogFar==9000);
    assert(Zones[0].ZoneShellName.Id==123 && !Zones[3].ZoneShellName.Id);
    assert((MeshLoads>0)==Native && Field.ZoneShells.empty()!=Native);
    auto Draw = [&](int Zone, const char* Expected) {
        int Before = Device.Draws;
        Field.CurrentExclusion = &Zones[Zone];
        NebulaShell::Draw(&Field, &Camera, 5000);
        assert(!Device.Bound && Device.Draws==Before+(Expected ? 1 : 0));
        if (Expected) assert(Device.Selected==std::string("SHADERS\\")+Expected);
    };
    NebulaShell::Defaults.clear();
    NebulaShell::PrepareSystem();
    Draw(0,nullptr);
    Draw(1,Native ? nullptr : "local.hlsl");
    INI_Reader Rule{{{"exclusion_shader", {"remora.3db", "nebula_shell_sample.hlsl"}}}};
    Rule.read_value();
    NebulaShell::ReadDefault(Rule);
    NebulaShell::PrepareSystem();
    if (Native)
    {
        Draw(0,nullptr);
        assert(!Device.Loads);
        return;
    }
    assert(Device.Loads==2 && !MeshLoads);
    Draw(1,"local.hlsl");
    assert(Device.Params[27]==100 && Device.Params[40]==1 && Device.Params[43]==1);
    for (int I : {2,3,4,5}) Draw(I,nullptr);
    Field.ExclusionImmersion = .2f;
    Draw(0,nullptr);
    Field.ExclusionImmersion = .6f;
    Draw(0,"nebula_shell_sample.hlsl");
    assert(Device.Params[27]==200 && std::abs(Device.Params[41]-128.f/255.f)<.0001f);
    assert(Device.Params[42]==0 && std::abs(Device.Params[43]-.4f)<.0001f);
    if (GPU) TestGPU(Device.Params);
    Device.HasDepth = false;
    Draw(0,nullptr);
    Device.HasDepth = true;
    Device.CompileError = true;
    Draw(0,nullptr);
    Device.CompileError = false;
    Draw(0,"nebula_shell_sample.hlsl");
    INI_Reader Profile{{{"exclusion_shader", {"remora.3db", "@profile"}}}};
    Profile.read_value();
    NebulaShell::ReadDefault(Profile);
    NebulaShell::PrepareSystem();
    SurfaceCalls = ExteriorCalls = BoundaryCalls = 0;
    Draw(0,nullptr);
    Draw(1,"local.hlsl");
    Draw(2,nullptr);
    Field.CurrentExclusion = nullptr;
    NebulaShell::Draw(&Field, &Camera, 5000, NebulaShellPass::OuterWall);
    assert(BoundaryCalls==1);
    NebulaShell::Draw(&Field, &Camera, 5000, NebulaShellPass::InnerWall);
    assert(BoundaryCalls==2);
    NebulaShell::Draw(&Field, &Camera, 5000);
    assert(SurfaceCalls==1 && ExteriorCalls==3);
    Field.FlagLoaded = 0;
    NebulaShell::Draw(&Field, &Camera, 5000);
    assert(ExteriorCalls==3);
    Field.FlagLoaded = 1;
    NebulaShell::Defaults.clear();
    NebulaShell::PrepareSystem();
    Draw(0,nullptr);
    assert(SurfaceCalls==1);
    Draw(1,"local.hlsl");
    assert(Device.Loads==2 && Device.Releases==1 && !MeshLoads);
}

int main(int argc, char** argv)
{
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    TestQuality(3,false,true,false);
    for (int I=0; I<4; ++I)
    {
        TestQuality(I,true,I==0,I==3 && argc==2 && !strcmp(argv[1],"--gpu"));
        assert(NebulaShell::Shells.empty() && Device.Loads==Device.Releases);
    }
    NebulaShell::Shutdown();
    puts("PASS RP8, RP9 levels 0..3, native loads, off, filename, local override, bad shader, depth, fade, reload and release");
}
