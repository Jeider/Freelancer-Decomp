#pragma once
#include <cmath>

inline float JumpHoleExteriorVisibility(bool HasIdle,float Opening)
{
    if(HasIdle) return 1;
    if(!std::isfinite(Opening) || Opening<=0) return 0;
    if(Opening>=1) return 1;
    return Opening*Opening*(3-2*Opening);
}

// Fade inside the authored limit. The short fog range needs a wider transition.
inline float JumpHoleRangeVisibility(float Distance, float Limit, float Fraction=.10f)
{
    if (!std::isfinite(Distance) || !std::isfinite(Limit) || Limit<=0) return 0;
    float T=(Limit-Distance)/(Limit*Fraction);
    if(T<=0) return 0;
    if(T>=1) return 1;
    return T*T*(3-2*T);
}

struct FJumpHoleVisualLod
{
    float Funnel;
    float Optics;
};

inline FJumpHoleVisualLod JumpHoleVisualLod(float Distance)
{
    // One continuous approach: diffuse cloud, resolved funnel, reflective mouth.
    FJumpHoleVisualLod Lod;
    Lod.Funnel=JumpHoleRangeVisibility(Distance,6400,.5f);
    Lod.Optics=JumpHoleRangeVisibility(Distance,3200,.5f);
    return Lod;
}

inline float JumpHolePbubbleLimit(float Near,float Far,float Perf)
{
    if(!std::isfinite(Near)||!std::isfinite(Far)||!std::isfinite(Perf)) return 0;
    Perf=Perf<0 ? 0 : Perf>1 ? 1 : Perf;
    return Near+(Far-Near)*(1-Perf);
}

// Retain the luminosity gradient of the blue source volume while matching its
// bright wall to the authored tunnel/nebula hue. The floor keeps smoky shadows.
inline bool JumpHolePaletteMultiplier(float const* Hue,float* Out)
{
    float Peak=0;
    for(int I=0;I<3;++I) {
        if(!std::isfinite(Hue[I]) || Hue[I]<0) return false;
        if(Hue[I]>Peak) Peak=Hue[I];
    }
    if(Peak<.001f) return false;
    float const Source[3]={.60f,.82f,1};
    for(int I=0;I<3;++I) Out[I]=(.18f+.82f*Hue[I]/Peak)/Source[I];
    Out[3]=0;
    return true;
}
