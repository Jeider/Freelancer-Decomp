#pragma once
#include "port_config.h"
#include "graphics_settings.h"
#include "nebula_volume.h"

// Only Pythonlancer-generated nebulae, independently of the containing system.
// The receiver scope is cleared after drawing; low/off retain their old route.
inline unsigned NebulaFogShapeScope(FNebulaEffect const* Nebula)
{
    static bool const Enabled = PortConfigInt("Render", "nebula_object_fog_shape_test", 1) != 0;
    return Enabled && GraphicsSettings::Get(GraphicsSettings::Nebulae)>=2 &&
        NebulaVolume::UsesMaterialFog(Nebula) ? 512u : 0u;
}

// Solid solar hulls, including NON_TARGETABLE structures and mining asteroids.
// Celestial bodies, jump-hole effects and waypoints have separate draw paths.
inline bool NebulaFogSolarHull(int ManagerKind, unsigned Type)
{
    return ManagerKind==2 && (Type & (0x0fu | 0x200u | 0x800u))==0;
}
