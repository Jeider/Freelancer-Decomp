// Stand-ins for the INI reader, particle and drawing interfaces. The test driver
// inserts the client's parser, intrusive lists, bucket walk, sort and far draw.
#include "effect_type_info.h"
#include "effect_type_list.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <typeinfo>
#include <unordered_set>
#include <vector>

#define FDUMP(...) assert(false)
float GetPerfGenericEffectPerf() { return 0; }
struct INI_Reader
{
    const char* Name;
    float Far;
    int Row = 0;
    bool read_value() { return ++Row <= 2; }
    bool is_value(const char* Key) { return !strcmp(Key, Row == 1 ? "nickname" : "far_clip"); }
    const char* get_value_string() { return Name; }
    float get_value_float(int) { return Far; }
    void log_link(const char*) { assert(false); }
};
// TYPE_PARSER

struct FVector { float X, Y, Z; };
struct FSpaceCamera
{
    float ZFar = 21000;
    float Eye[3] = {0, 0, 500};
    float* GetPosition() { return Eye; }
};
FSpaceCamera* AsCamera(FSpaceCamera* Cam) { return Cam; }
float Projection;
void CameraApplyPerspective(FSpaceCamera* Cam) { Projection = Cam->ZFar; }
struct FEffectBase
{
    virtual ~FEffectBase() = default;
    int Pad04 = 0;
    unsigned char Flags08 = 0, Pad09[0x37] = {};
    int EngineIndex = 0;
    char Pad44[0x14] = {};
    unsigned RefCount = 1, EffectTypeId = 0;
    void* Links[3] = {};
    float Distance = 0;
    bool Visible = true, Finished = false;
    int Updates = 0, Draws = 0;
    float DrawFar = 0;
    float GetWorldPos(FVector* P) { *P = {0, 0, 500 - Distance}; return 100000; }
    bool UpdateVisibility(float, FSpaceCamera*) { return Visible; }
    bool TickDraw(float Dt, FSpaceCamera*)
    {
        assert(Dt == 0.1f);
        ++Updates;
        if (Finished) Flags08 |= 2;
        return !Finished;
    }
    bool IsAlive() { return true; }
    void BuildGeometry(FSpaceCamera* Cam)
    {
        assert(Projection == Cam->ZFar);
        ++Draws;
        DrawFar = Projection;
    }
};
static_assert(sizeof(void*) == 4 && offsetof(FEffectBase, EffectTypeId) == 0x5c);
struct FVisEffectArch { bool Surface = false, EnergyShield = false; };
constexpr int GR_OK = 0;
namespace Iids { constexpr const char* AlchemySimulation = "simulation"; }
struct IAlchemySimulation
{
    bool Enabled = false, Running = false;
    unsigned Queued = 0, Visible = 0;
    int BeginSimulation(float Dt) { assert(!Running && Dt == .1f); return Enabled ? GR_OK : -1; }
    void StartSimulation() { assert(!Running); Running = true; }
    void FinishSimulation() { assert(Running); Running = false; }
    void Release() { assert(!Running); }
} Simulation;
struct FParticleEffect : FEffectBase
{
    unsigned char Flags7C = 0;
    FVisEffectArch* Vis = nullptr;
    bool AdvanceParticle(float Dt, FSpaceCamera* Cam, IAlchemySimulation* Batch, bool Draw)
    {
        assert(!Batch->Running);
        ++Batch->Queued;
        if (Draw) ++Batch->Visible;
        return TickDraw(Dt, Cam);
    }
};
struct FParticleEffectCruise : FParticleEffect {};
struct FBeamEffect : FEffectBase { unsigned char Flags70 = 0; };
struct IAlchemyRibbonBatch { int Flushes = 0; void FlushRibbons() { ++Flushes; } };
struct Benchmark
{
    bool SkipEffects = false, SkipEffectDraw = false;
    bool SuppressEffect(int) { return false; }
} G_SpaceBenchmark;
void EffectFreezeToWorld(FEffectBase*) {}
void EffectAddRef(FEffectBase* E) { ++E->RefCount; }
void EffectRelease(FEffectBase* E) { assert(E->RefCount > 1); --E->RefCount; }
// LIVE_LIST

struct FZItem
{
    virtual void Draw(FSpaceCamera*) = 0;
    virtual int Slot04() = 0;
    float DistSq;
    void* Object;
};
std::vector<FZItem*> Queue;
void* ZItemAlloc(size_t Size) { return malloc(Size); }
void ZItemQueuePushBucket2(FZItem* Item) { Queue.push_back(Item); }
// QUEUE_SORT

enum { kGameOptEffectsGroup, kGameOptParticles, kGameOptBatchParticles,
       kGameOptUseDynVb, kGameOptCopyToDynVb };
bool Particles = true;
bool GetGameOption(int Key) { return Key != kGameOptParticles || Particles; }
float GetClientFrameTimeCapped() { return 0.5f; }
float G_SpaceDrawRange = 20000, G_SpaceDrawFar = 21000;
int G_FieldEnclosure = 0;
namespace VisibleDraw { bool FullyHidden(float, float, float, float, float, float, float) { return false; } }
struct IAlchemy
{
    void QueryInterface(const char*, void** Out) { *Out = &Simulation; }
    bool Active = false, Fail = false;
    void SetUseMaterialBatcher(bool) {}
    void SetDrawFlags(unsigned char*) {}
    int BeginDraw() { assert(!Active); Active = !Fail; return Fail ? -1 : 0; }
    void EndDraw() { assert(Active); Active = false; }
};
struct Batcher
{
    void FlushAll(unsigned) { assert(Projection == 1000000); }
};
namespace DALib
{
    IAlchemy Engine;
    IAlchemy* Alchemy = &Engine;
    Batcher Batch;
    Batcher* MaterialBatcher = &Batch;
}
// PARTICLES

struct Planet : FZItem
{
    void Draw(FSpaceCamera*) override { assert(Projection == 250000); }
    int Slot04() override { return 1; }
};

void Frame(FEffectBase& Effect, bool ExpectFar)
{
    FSpaceCamera Camera;
    auto* Cam = &Camera;
    unsigned LayerFlags = 0x100;
    bool KeepDistantScene = false;
    // PREPARE
    assert(Queue.size() == (ExpectFar ? 1 : 0));
    if (ExpectFar)
    {
        FZItem* Particle = Queue.front();
        Planet Behind, InFront;
        Behind.DistSq = Effect.Distance * Effect.Distance * 2;
        InFront.DistSq = Effect.Distance * Effect.Distance / 2;
        Queue.push_back(&InFront);
        Queue.push_back(&Behind);
        SortBucketNodes(Queue);
        assert(Queue[0] == &Behind && Queue[1] == Particle && Queue[2] == &InFront);
        Camera.ZFar = 250000;
        CameraApplyPerspective(Cam);
        for (auto* Item : Queue) Item->Draw(Cam);
        assert(!DALib::Engine.Active && Camera.ZFar == 250000 && Projection == 250000);
        free(Particle);
        Queue.clear();
    }
    Camera.ZFar = G_SpaceDrawFar;
    CameraApplyPerspective(Cam);
    StartParticleSimulation(Cam, Distant);
    Distant.FinishSimulation();
    if (Particles)
        for (int Type = 0; Type < 0x2b; ++Type)
            EffectTypeBucketWalk(Cam, 0.1f, Type, nullptr, &Distant);
}

int main()
{
    const char* Name = "EFT_EQUIP_ATTACHED_INSANELY_LARGE";
    int Type = EffectTypeIndexFromName(Name);
    int Large = EffectTypeIndexFromName("EFT_EQUIP_ATTACHED_LARGE");
    assert(Type < 0x2b && Large < 0x2b);
    for (float Far : {0.f, -1.f, INFINITY, NAN, 1000000.f})
    {
        INI_Reader Input{Name, Far};
        assert(LoadEffectTypeSection(&Input));
        assert(G_EffectTypeFarClip[Type] == (Far == 1000000 ? Far : 0));
        assert(G_EffectTypeFarClip[Large] == 0);
    }
    FParticleEffect Ring, Nearby, Other;
    Ring.EffectTypeId = Nearby.EffectTypeId = Type;
    Other.EffectTypeId = Large;
    Other.Distance = 92500;
    Nearby.Distance = 500;
    for (auto* Effect : {&Ring, &Nearby, &Other}) EffectTypeListLink(Effect);
    for (float Distance : {19999.f, 20000.f, 82000.f, 92500.f, 360000.f, 19500.f})
    {
        Ring.Distance = Distance;
        int Before = Ring.Updates;
        Frame(Ring, Distance >= 20000);
        assert(Ring.RefCount == 2 && Ring.Updates == Before + 1 && Ring.Draws == Ring.Updates);
        assert(Ring.DrawFar == (Distance >= 20000 ? 1000000 : 21000));
        for (auto* Local : {&Nearby, &Other})
            assert(Local->DrawFar == 21000 && Local->Updates == Before + 1 && Local->Draws == Local->Updates);
    }
    Ring.Distance = 92500;
    Particles = false;
    Frame(Ring, false);
    assert(Ring.Updates == 6);
    Particles = true;
    G_FieldEnclosure = 2;
    Frame(Ring, false);
    assert(Ring.DrawFar == 21000);
    G_FieldEnclosure = 0;
    Ring.Visible = false;
    Frame(Ring, false);
    assert(Ring.Updates == 8 && Ring.Draws == 7);
    Ring.Visible = true;
    DALib::Engine.Fail = true;
    Frame(Ring, true);
    assert(Ring.Updates == 9 && Ring.Draws == 7);
    DALib::Engine.Fail = false;
    Ring.Finished = true;
    Frame(Ring, false);
    assert(Ring.RefCount == 1 && Ring.Updates == 10 && Ring.Draws == 7);
    FVisEffectArch Visual;
    Nearby.Vis = &Visual;
    IAlchemyRibbonBatch Batch;
    FSpaceCamera Camera;
    CameraApplyPerspective(&Camera);
    EffectTypeBucketWalk(&Camera, 0.1f, Type, nullptr, nullptr, 0.f, &Batch);
    assert(Batch.Flushes == 0);
    Visual.EnergyShield = true;
    EffectTypeBucketWalk(&Camera, 0.1f, Type, nullptr, nullptr, 0.f, &Batch);
    assert(Batch.Flushes == 1);
    Visual.EnergyShield = false;
    Visual.Surface = true;
    EffectTypeBucketWalk(&Camera, 0.1f, Type, nullptr, nullptr, 0.f, &Batch);
    assert(Batch.Flushes == 2);
    FParticleEffectCruise Cruise;
    Cruise.EffectTypeId = Type;
    EffectTypeListLink(&Cruise);
    Simulation.Enabled = true;
    Frame(Cruise, false);
    assert(Cruise.Updates == 1 && Cruise.Draws == 1 && Simulation.Queued == 2);
    G_SpaceBenchmark.SkipEffectDraw = true;
    Frame(Cruise, false);
    assert(Cruise.Updates == 2 && Cruise.Draws == 1 && Simulation.Visible == 2);
    G_SpaceBenchmark.SkipEffectDraw = false;
    Cruise.Distance = 92500;
    Frame(Cruise, true);
    assert(Cruise.Updates == 3 && Cruise.Draws == 2 && Simulation.Queued == 5);
    Cruise.Distance = 0;
    Cruise.Finished = true;
    Frame(Cruise, false);
    assert(Cruise.Updates == 4 && Cruise.Draws == 2 && Cruise.RefCount == 1);
    assert(!Simulation.Running && Other.RefCount == 2 && Nearby.RefCount == 2);
    EffectTypeListUnlinkAndRelease(&Nearby);
    EffectTypeListUnlinkAndRelease(&Other);
    puts("PASS: EffectType, distant ALE ordering, one tick, projection, options, lifetime, shield/surface barriers");
}
