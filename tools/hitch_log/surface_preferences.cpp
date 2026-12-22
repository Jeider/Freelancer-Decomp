// Standalone RP9 test only. Default quality, with no user files or game initialization.
#include "graphics_policy.h"

static int Values[GraphicsSettings::Count];
static bool Cached = false;

extern "C" __declspec(dllexport) void __cdecl SetTestPreferences(bool cached)
{
    for (int i = 0; i < GraphicsSettings::Count; ++i)
        Values[i] = GraphicsSettings::Default(i);
    Cached = cached;
}

extern "C" __declspec(dllexport) float __cdecl PortGraphicsRenderValue(char const* key, float authored)
{
    if (Cached)
    {
        if (!strcmp(key, "room_quality")) return float(Values[GraphicsSettings::Interiors]);
        if (!strcmp(key, "space_relief_quality")) return float(Values[GraphicsSettings::Relief]);
        if (!strcmp(key, "space_highlight_quality")) return float(Values[GraphicsSettings::Highlights]);
        if (!strcmp(key, "environment_maps")) return Values[GraphicsSettings::Reflections] ? authored : 0;
    }
    return GraphicsSettings::RenderValue(Values, key, authored);
}
