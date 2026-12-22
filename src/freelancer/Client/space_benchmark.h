#pragma once

#include "effect_type_info.h"

// Temporary rendering switches from [SystemBenchmark] in FX/vis_effects.ini.
// The client loads them on system entry. Never write them to player preferences.
struct FSpaceBenchmark
{
    bool SkipEffects = false;
    bool SkipEffectDraw = false;
    bool SkipType[kEffectTypeCount] = {};
    bool SkipLights = false;
    bool SkipShadows = false;
    bool SkipSurfaces = false;
    bool SkipNebula = false;
    bool SkipPost = false;

    bool SuppressEffect(unsigned Type) const
    {
        return SkipEffects || (Type < kEffectTypeCount && SkipType[Type]);
    }
};

extern FSpaceBenchmark G_SpaceBenchmark;
