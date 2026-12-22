// Both selection functions are extracted from engine sources by check_light_grid.py.
#include <windows.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
#include "space_benchmark.h"

FSpaceBenchmark G_SpaceBenchmark;

static bool Defer;
static PTP_WORK Queued;
static void Submit(PTP_WORK Job)
{
    if (Defer) Queued = Job;
    else SubmitThreadpoolWork(Job);
}
#define SubmitThreadpoolWork Submit
#include "space_light_grid.h"
#undef SubmitThreadpoolWork

struct FEngineLight
{
    unsigned Flags;
    int Type;
    float Position[3];
    struct { float Range; } D3d;
};
static FEngineLight Lights[420];
static int Size;
static FEngineLight* EngineLightGameListHead() { return Size ? Lights : nullptr; }
static FEngineLight* EngineLightGameListNext(FEngineLight* P) { return P+1 < Lights+Size ? P+1 : nullptr; }
static int NomadConfigInt(char const*, char const*, int Default) { return Default; }
static bool EngineLightAffectsPoint(FEngineLight const* P, float const*, float)
{
    // Reject some of the first four, catching accidental backfill.
    return !(P->Flags & 2);
}
namespace Reference
{
#include "reference.inl"
    void Rebuild()
    {
        LightGridResetPools(0x186a0);
        for (auto* L = EngineLightGameListHead(); L; L = EngineLightGameListNext(L))
        {
            if (!(L->Flags & 8)) continue;
            int Record[] = {0, int(L), int(L->Position[0]), int(L->Position[2]), int(L->D3d.Range)};
            LightGridInsert(&G_LightGridRoot, Record);
        }
    }
}
#include "current.inl"

static unsigned Queries;
static void Verify(float X, float Z, float Radius, int Slots, int Flag)
{
    float P[] = {X, 0, Z};
    void* Old[256] = {};
    void* New[256] = {};
    int A = Reference::CollectNearbyLights(Old, Slots, P, Radius, Flag);
    int B = CollectNearbyLights(New, Slots, P, Radius, Flag);
    if (A != B || memcmp(Old, New, A*sizeof(void*)))
    {
        fprintf(stderr, "mismatch query=%u size=%d slots=%d flag=%d x=%g z=%g radius=%g old=%d new=%d\n",
                Queries, Size, Slots, Flag, X, Z, Radius, A, B);
        exit(1);
    }
    ++Queries;
}

static std::mt19937 Rng(10465);
static void Generate(int N, int Kind)
{
    Size = N;
    for (int I=0; I<Size; ++I)
    {
        auto& L = Lights[I];
        L.Flags = 8 | (Rng() % 4);
        if (Kind == 3 && I < 270) L.Flags = 0;
        L.Position[0] = float(int(Rng()%20000)-10000) + 0.75f;
        L.Position[2] = float(int(Rng()%20000)-10000) - 0.25f;
        L.D3d.Range = Kind == 1 ? 5000.f : Kind == 2 ? 110000.f : float(1+Rng()%9000);
        if (Kind == 4 && I % 9 == 0) L.D3d.Range = 0;
        if (Kind == 5 && I < 275) L.Position[0] = L.Position[2] = L.D3d.Range = 0;
    }
}

using Clock = std::chrono::steady_clock;
static unsigned Checksum;
static void Time(int N, int Kind)
{
    Generate(N, Kind);
    for (int Mode : {0, 1, 2})
    {
        double Samples[301];
        int Ready = 0;
        auto const* Last = &G_LightGrid.Current();
        for (auto& Elapsed : Samples)
        {
            Lights[0].Position[0] += 1.f;
            auto Start = Clock::now();
            if (Mode == 0) Reference::Rebuild();
            else if (Mode == 1)
            {
                auto& Data = G_LightGrid.Input;
                G_GridLights.clear();
                Data.clear();
                for (auto* L = EngineLightGameListHead(); L; L = EngineLightGameListNext(L))
                {
                    if (!(L->Flags & 8)) continue;
                    G_GridLights.push_back(L);
                    Data.push_back({int(L->Position[0]),int(L->Position[2]),int(L->D3d.Range)});
                }
                G_LightGrid.Start(false);
            }
            else LightGridRebuild();
            auto Submitted = Clock::now();
            // The game updates docking, camera and the star system in this gap.
            if (Mode == 2) while (Clock::now()-Submitted < std::chrono::microseconds(80)) YieldProcessor();
            auto Draw = Clock::now();
            void* Items[4];
            for (int I = 0; I < 160; ++I)
            {
                float P[] = {float(I*73-5840), 0, float(I*57-4560)};
                int Count = Mode ? CollectNearbyLights(Items,4,P,100,1) :
                                   Reference::CollectNearbyLights(Items,4,P,100,1);
                Checksum += Count;
                if (Count) Checksum += static_cast<FEngineLight*>(Items[0])-Lights;
            }
            Elapsed = std::chrono::duration<double,std::micro>((Submitted-Start)+(Clock::now()-Draw)).count();
            if (Mode == 2 && Last != &G_LightGrid.Current()) ++Ready;
            Last = &G_LightGrid.Current();
        }
        std::sort(Samples, Samples+301);
        printf("%d lights, %d mode, rebuild + 160 lookups median %.3f us p95 %.3f us async reads %d\n",
               N, Mode, Samples[150], Samples[285], Ready);
    }
}

int main()
{
    // The test hides local lights without mutating their lifetime or owners.
    Generate(128, 1);
    for (int I=0; I<Size; ++I) Lights[I].Type = 1 + I%3;
    G_SpaceBenchmark.SkipLights = true;
    LightGridRebuild();
    if (G_GridLights.size()!=42) return 3;
    for (auto* L : G_GridLights) if (L->Type!=3) return 4;
    G_SpaceBenchmark = {};
    LightGridRebuild();
    if (G_GridLights.size()!=128) return 5;
    LightGridReset();
    puts("PASS system benchmark keeps directional lights and restores all local sources");

    Generate(128, 1);
    Defer = true;
    LightGridRebuild();
    if (!Queued) return 2;
    Reference::Rebuild();
    Verify(0,0,50000,16,1);
    Generate(92, 0);
    LightGridRebuild();
    Reference::Rebuild();
    Verify(0,0,50000,16,1);
    Defer = false;
    SubmitThreadpoolWork(Queued);
    WaitForThreadpoolWorkCallbacks(Queued, FALSE);
    Verify(0,0,50000,16,1);
    LightGridReset();
    Reference::LightGridResetPools(0x186a0);
    Verify(0,0,50000,16,1);

    for (int Frame=0; Frame<1800; ++Frame)
    {
        Generate(Frame%17 == 0 ? 0 : Rng()%421, Frame%6);
        LightGridRebuild();
        if (Frame%11 == 0) LightGridRebuild();
        Reference::Rebuild();
        for (int J=0; J<40; ++J)
        {
            static const int Limits[] = {0,1,4,16,256};
            if (J==20 && Size) Lights[Rng()%Size].Flags ^= 1;
            float X = float(int(Rng()%24000)-12000) + .875f;
            float Z = float(int(Rng()%24000)-12000) - .125f;
            Verify(X,Z, J%4 ? float(Rng()%500)+.25f : 40000.f, Limits[J%5], J%2);
        }
        if (Frame%19 == 0)
        {
            LightGridRebuild();
            LightGridReset();
            Reference::LightGridResetPools(0x186a0);
            Verify(0,0,110000,4,1);
        }
    }
    printf("PASS %u ordered light queries incl late and discarded jobs, resets and pool exhaustion\n",Queries);
    puts("Modes: 0 original, 1 serial, 2 automatic. Fixed 80 us overlap excluded.");
    for (int N : {8,32,64,128,256}) Time(N,0);
    printf("Checksum %u\n", Checksum);
}
