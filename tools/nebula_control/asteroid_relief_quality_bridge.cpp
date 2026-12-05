// Offline fixture only: drive the real renderer's Common preference callback.
#include "common_exports.h"
#undef COMMON_API
#define COMMON_API
#include "graphics_policy.h"
static int Quality=3;
static int Highlights=3;
extern "C" void __cdecl SetReliefQuality(int Value) { Quality=Value; }
extern "C" __declspec(dllexport) void __cdecl SetHighlightQuality(int Value) { Highlights=Value; }
extern "C" float __cdecl PortGraphicsRenderValue(const char* Key,float Authored)
{
    int Values[GraphicsSettings::Count];
    for(int I=0;I<GraphicsSettings::Count;++I) Values[I]=GraphicsSettings::Default(I);
    Values[GraphicsSettings::Relief]=Quality;
    Values[GraphicsSettings::Highlights]=Highlights;
    return GraphicsSettings::RenderValue(Values,Key,Authored);
}
