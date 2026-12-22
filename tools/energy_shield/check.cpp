#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <vector>
#include "energy_shield.h"
#include "tradelane_visual_noise.h"

constexpr int GR_OK = 0, RPExPassKeepDepth = 1, RPExFilterLinear = 2, RPExMipNone = 0;
constexpr int RPExAddressWrap = 1, RPExFormatA8R8G8B8 = 0;
constexpr int kGameOptNebula = 0, kGameOptEffectsGroup = 1;
int GetGameOption(int Option) { return Option; }
double ClientTime = 100;
double GetClientAccumulatedTime() { return ClientTime; }
namespace Timing
{
    double SimulationTime = 42;
    double GetGlobalTime() { return SimulationTime; }
}
namespace GraphicsSettings { int Quality, Anomalies; int Get(int) { return Quality; } }
namespace NebulaVolume { float EffectVisibility(float const*, float const*) { return 1; } }
#define FDUMP(...) ((void)0)
struct FVector { float X, Y, Z; };
struct FMatrix { float D[3][3]; };
struct FTransform { FMatrix Rotation; FVector Translation; };
struct FVisEffectArch
{
    bool EnergyShield;
    float ShaderRadius, ShaderColor[3];
    unsigned FeedSystem, FeedStation, FeedEmitter, FeedEffect;
    float FeedColor[3];
};
struct FEffectArch {} Laser, Other;
struct FEffectBase { int Flags08 = 0, EngineIndex = 5; void* Owner = nullptr; };
void* EffectWatchedObject(FEffectBase const* Effect) { return Effect->Owner; }
struct FEffectListNode
{
    FEffectListNode* Next;
    FEffectArch* Slot0;
    FEffectBase* Effect;
};
struct FArch { struct { unsigned Id; } Nickname; };
struct FObject { FArch* Archetype; };
struct FClientGameobj
{
    FClientGameobj* ListNext = nullptr;
    FObject* Object = nullptr;
    struct { void* Head; } EffectList;
    struct Point { float x,y,z; } Position;
    Point get_position() { return Position; }
};
enum class EClientGameobjKind { Solar = 2 };
unsigned System = 1;
unsigned StarSysGetActiveSystemId() { return System; }
FClientGameobj* First = nullptr;
FClientGameobj* ClientObjDb_GetKindHead(int const* Kind) { assert(*Kind == 2); return First; }
FEffectArch* FindEffectArch(unsigned const* Id) { return *Id == 4 ? &Laser : nullptr; }
#include "attached.inl"
struct FSpaceCamera
{
    float View[9] = {1,0,0,0,1,0,0,0,1};
    float Eye[3] = {25000,0,-24000};
    int Viewport[4] = {0,90,1599,809};
    float* GetViewTransform() { return View; }
    float* GetPosition() { return Eye; }
    int* GetViewport() { return Viewport; }
};
struct FRPExProgram {} Program;
struct FRPExTexture {} Texture;
struct FRPExBuffer {} Buffer;
struct FRPExSamplerState { int Values[5]; };
struct FRPExPassDesc { void* Target; int Flags, Clear; };
struct Recorder
{
    int Programs = 0, Buffers = 0, Textures = 0, Draws = 0;
    bool FailCompile = false, FailDraw = false, InPass = false;
    float Vertex[36] = {}, Pixel[16] = {};
    int CreateExProgram(void*, char const*, char const*, char const*, FRPExProgram** Out)
    {
        *Out = &Program;
        ++Programs;
        return FailCompile ? -1 : GR_OK;
    }
    int CreateExVertexBuffer(unsigned Bytes, FVector* Data, FRPExBuffer** Out)
    {
        for (unsigned I = 0; I < Bytes/sizeof(FVector); ++I)
        {
            auto V = Data[I];
            assert(std::abs(V.X*V.X + V.Y*V.Y + V.Z*V.Z - 1) < 0.00001f);
        }
        ++Buffers;
        *Out = &Buffer;
        return GR_OK;
    }
    int CreateExVolumeTexture(int,int,int,int,void*,FRPExTexture** Out)
    {
        ++Textures;
        *Out = &Texture;
        return GR_OK;
    }
    void DestroyExProgram(FRPExProgram*) { --Programs; }
    void DestroyExVertexBuffer(FRPExBuffer*) { --Buffers; }
    void DestroyExTexture(FRPExTexture*) { --Textures; }
    int GetSceneDepth(FRPExTexture**) { return -1; }
    int GetExTextureSize(FRPExTexture*, unsigned long*, unsigned long*) { return -1; }
    int GetWindow(HWND*,int*,int*,int* W,int* H) { *W = 1600; *H = 900; return GR_OK; }
    int GetProjection(float*) { return GR_OK; }
    int GetDepthRange(float* A, float* B) { *A = 0.25f; *B = 1; return GR_OK; }
    void SetRenderState(int,int) {}
    int BeginExPass(FRPExPassDesc* Pass)
    {
        assert(!InPass && Pass->Flags == RPExPassKeepDepth);
        InPass = true;
        return GR_OK;
    }
    void EndExPass() { assert(InPass); InPass = false; }
    int BindExTexture(int, FRPExTexture*, FRPExSamplerState*) { return GR_OK; }
    int BindExProgram(FRPExProgram*) { return GR_OK; }
    int SetExVertexConstants(int Start, float* Values, int Count)
    {
        memcpy(Vertex + 4*Start, Values, Count*16);
        return GR_OK;
    }
    int SetExPixelConstants(int Start, float* Values, int Count)
    {
        memcpy(Pixel + 4*Start, Values, Count*16);
        return GR_OK;
    }
    int DrawExVertexBuffer(FRPExBuffer*,int,int,int,int,unsigned Count)
    {
        assert(InPass && Count > 0);
        ++Draws;
        return FailDraw ? -1 : GR_OK;
    }
} GPU;
namespace DALib { Recorder* Pipeline = &GPU; }
namespace RenderEx
{
    bool IsAvailable() { return true; }
    Recorder* GetPipelineEx() { return &GPU; }
    Recorder* GetDrawEx() { return &GPU; }
    void* GetExtraData() { return nullptr; }
}
#include "draw.inl"

int main()
{
    FSpaceCamera Cam;
    FTransform World = {{{{0,0,1},{0,1,0},{-1,0,0}}}, {25000,0,-40000}};
    FVisEffectArch Vis = {true, 4000, {0.23f,0.9f,1}, 1,2,3,4, {0.32f,0.96f,0.54f}};
    FClientGameobj Core, Gen1, Gen2;
    auto draw = [&](float Phase) { return EnergyShield::Draw(&Cam, World, Vis, &Core, 0.8f, Phase); };
    for (int Quality = 0; Quality <= 3; ++Quality)
    {
        GraphicsSettings::Quality = Quality;
        GPU.Draws = 0;
        EnergyShield::PrepareSystem();
        int Passes = Quality < 2 ? 0 : Quality - 1;
        assert(GPU.Programs == Passes && GPU.Textures == (Passes > 0) && GPU.Buffers == (Passes > 0));
        Vis.EnergyShield = false;
        assert(!draw(0));
        Vis.EnergyShield = true;
        ClientTime += 2.5;
        Timing::SimulationTime += 2.5;
        assert(draw(0) == (Passes > 0) && GPU.Draws == Passes && !GPU.InPass);
        if (Passes)
        {
            assert(GPU.Vertex[11] == 16000 && GPU.Pixel[0] == -4 && GPU.Pixel[2] == 0);
            assert(GPU.Vertex[29] == 0.8f && GPU.Vertex[33] == 0.25f && GPU.Vertex[34] == 0.75f);
            assert(GPU.Pixel[4] == 2.5f && GPU.Pixel[5] == 0.8f && GPU.Pixel[7] == 1.f);
            assert(GPU.Pixel[15] == 1 && GPU.Pixel[10] == 1);
            // F1 leaves the client clock running. Redrawing the background must
            // not advance the field, including during the final shutdown wave.
            for (float Phase : {0.f, 0.5f})
            {
                assert(draw(Phase));
                float Before[16];
                memcpy(Before, GPU.Pixel, sizeof(Before));
                for (int Frame = 0; Frame < 600; ++Frame)
                {
                    ClientTime += 1.0 / 60;
                    assert(draw(Phase));
                    assert(memcmp(Before, GPU.Pixel, sizeof(Before)) == 0);
                }
                ClientTime += 0.015625;
                Timing::SimulationTime += 0.015625;
                assert(draw(Phase));
                assert(GPU.Pixel[4] == Before[4] + 0.015625f);
            }
            assert(draw(0.5f) && GPU.Pixel[6] == 0.5f && GPU.Pixel[7] == 0 && GPU.Pixel[15] == 0);
            GPU.FailDraw = true;
            assert(!draw(0) && !GPU.InPass);
            GPU.FailDraw = false;
        }
        EnergyShield::Shutdown();
        assert(!GPU.Programs && !GPU.Buffers && !GPU.Textures);
        printf("PASS anomalies=%d, %d passes\n", Quality, Passes);
    }
    puts("PASS F1: active and shutting down, 600 paused frames each, no jump on resume at quality 2 and 3");
    EnergyShield::PrepareSystem();
    FArch Station = {{2}}, Emitter = {{3}}, Barrel = {{5}};
    FObject StationObject = {&Station}, EmitterObject = {&Emitter};
    Core.Object = &StationObject;
    Gen1.Object = Gen2.Object = &EmitterObject;
    Gen1.Position = {25000,0,-45000};
    Gen2.Position = {25000,0,-35000};
    FEffectBase A, B;
    A.Owner = &Gen1;
    B.Owner = &Gen2;
    FEffectListNode Head1{}, Head2{}, Node1{&Head1,&Laser,&A}, Node2{&Head2,&Laser,&B};
    Gen1.EffectList.Head = &Head1;
    Gen2.EffectList.Head = &Head2;
    Head1.Next = &Node1;
    Head2.Next = &Node2;
    First = &Gen1;
    Gen1.ListNext = &Core;
    Core.ListNext = &Gen2;
    auto Check = [&](float Plus, float Minus, float Blue = 0.54f)
    {
        assert(draw(0));
        assert(GPU.Pixel[7] == Plus && GPU.Pixel[15] == Minus && GPU.Pixel[10] == Blue);
    };
    Check(1,1);
    assert(draw(0.5f) && GPU.Pixel[7] == 0 && GPU.Pixel[15] == 0);
    First = &Core;                          // gen1_laser destroyed
    Check(0,1);
    Head2.Next = &Head2;                    // beam removed before the solar
    Check(0,0);
    Core.ListNext = nullptr;                // shield_down save, no emitters
    Check(0,0);
    StationObject.Archetype = &Barrel;
    Check(1,1,1);
    StationObject.Archetype = &Station;
    System = 9;
    Check(1,1,1);
    System = 1;
    First = &Gen1;
    Check(1,0);
    A.EngineIndex = -1;                     // detached ALE can still be fading out
    Check(0,0);
    A.EngineIndex = 5;
    A.Flags08 = 2;
    Check(0,0);
    A.Flags08 = 0;
    Node1.Slot0 = &Other;
    Check(0,0);
    Node1.Slot0 = &Laser;
    Gen1.Position.x += 5000;
    Check(0,0);
    Gen1.Position.x -= 5000;
    Head2.Next = &Node2;
    Core.ListNext = &Gen2;
    Check(1,1);
    EnergyShield::Shutdown();
    puts("PASS M03 independent live lasers, no emitters, reload, other host/system, detached and unrelated FX");
    GPU.FailCompile = true;
    EnergyShield::PrepareSystem();
    assert(!draw(0) && !GPU.Programs && !GPU.Textures && !GPU.Buffers);
    puts("PASS unselected effects, compile/draw fallback, shutdown, transform, viewport and depth range");
}
