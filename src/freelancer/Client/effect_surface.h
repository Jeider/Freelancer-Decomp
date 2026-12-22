#pragma once

struct FEffectSurface;
class FClientGameobj;
struct FTransform;
struct ICamera;
enum class NebulaShellPass;

namespace EffectSurface
{
    void PrepareSystem();
    void Shutdown();
    bool SuppressAttached(FEffectSurface const& Surface, FClientGameobj const* Owner);
    bool NativeNpcSurface(unsigned Archetype, float const* Eye);
    bool AppliesTo(FEffectSurface const& Surface, FClientGameobj const* Owner);
    bool InsideWall(FEffectSurface const& Surface, FClientGameobj const* Owner,
                    FTransform const& World, float const* Eye);
    bool DrawAttached(FEffectSurface const& Surface, ICamera* Camera, FTransform const& World,
                      FClientGameobj const* Owner, float Opacity);
    void DrawInteriors(ICamera* Camera);
    void DrawShell(char const* Group, ICamera* Camera, FTransform const& World, float Radius,
                   float Opacity, NebulaShellPass Pass);
}
