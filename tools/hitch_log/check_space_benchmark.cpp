// Standalone client config test. Use the real reader, effect names and system IDs.
#include <windows.h>
#include <cassert>
#include <cstdio>
#include <string>
#include "common_ini.h"
#include "common_id.h"
#include "space_benchmark.h"

namespace RenderEx
{
    bool Available = true;
    bool IsAvailable() { return Available; }
    void* GetExtraData() { return nullptr; }
}

static int Warnings = 0;
#define FDUMP(...) (++Warnings)
struct RuntimeHitchScope { RuntimeHitchScope(const char*, const char*, double) {} };

void GetFileSysPath(char* Path, const char* File, void*)
{
    assert(strcmp(File, "FX\\vis_effects.ini") == 0);
    strcpy_s(Path, MAX_PATH, "profiles.ini");
}

FSpaceBenchmark G_SpaceBenchmark;
#include "benchmark.inl"

int main()
{
    auto& Test = G_SpaceBenchmark;
    int Trail = EffectTypeIndexFromName("EFT_ENGINE_LARGE_TRAIL");
    int Shot = EffectTypeIndexFromName("EFT_WEAPON_LARGE_PROJ");
    LoadSpaceBenchmark(CreateID("ASF_HQ"));
    assert(Test.SkipEffects && Test.SkipLights && Test.SkipShadows && Test.SkipSurfaces);
    assert(Test.SkipNebula && Test.SkipPost && Test.SuppressEffect(0));
    LoadSpaceBenchmark(CreateID("asf_prom"));
    assert(Test.SuppressEffect(Trail) && Test.SuppressEffect(Shot) && !Test.SuppressEffect(0));
    assert(!Test.SuppressEffect(kEffectTypeCount) && Warnings == 1);
    assert(Test.SkipLights && !Test.SkipShadows && !Test.SkipSurfaces);
    assert(!Test.SkipEffects && !Test.SkipEffectDraw && !Test.SkipNebula && !Test.SkipPost);
    LoadSpaceBenchmark(CreateID("ku_tgk"));
    assert(!Test.SkipLights && !Test.SuppressEffect(Trail) && !Test.SuppressEffect(Shot));
    LoadSpaceBenchmark(CreateID("surface"));
    assert(Test.SkipSurfaces && Test.SkipShadows && !Test.SkipLights);
    LoadSpaceBenchmark(CreateID("draw"));
    assert(Test.SkipEffectDraw && !Test.SuppressEffect(Trail) && Test.SkipShadows && !Test.SkipSurfaces);
    LoadSpaceBenchmark(CreateID("fog"));
    assert(Test.SkipNebula && Test.SkipPost && Test.SkipEffects && !Test.SkipEffectDraw);
    LoadSpaceBenchmark(0);
    assert(!Test.SkipNebula && !Test.SkipPost && !Test.SkipEffects);
    RenderEx::Available = false;
    LoadSpaceBenchmark(CreateID("asf_hq"));
    assert(!Test.SkipEffects && !Test.SkipLights && !Test.SkipSurfaces);
    puts("PASS system benchmark, effect filters, isolation and reset");
}
