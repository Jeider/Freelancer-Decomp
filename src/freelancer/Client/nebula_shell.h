#pragma once
#include <cmath>

// The same three INI keys describe both the native mesh and its replacement.
struct FNebulaShellLook
{
    float ShellScalar;
    float MaxAlpha;
    float Tint[3];
};

inline float NebulaShellAlpha(float Immersion, float MaxAlpha)
{
    double Alpha = (static_cast<double>(Immersion) - 0.2f) * 1.25f;
    if (Alpha < 0.0)
        Alpha = 0.0;
    else if (Alpha > 1.0)
        Alpha = 1.0;
    return static_cast<float>(Alpha * MaxAlpha);
}

// The wall belongs to both the unobstructed background and the opaque
// scene. Other effects are drawn once, after those images are blended.
enum class NebulaShellPass { OuterWall, InnerWall, Effects };

// Camera rows are float4 registers. Forward in the depth buffer is positive Z.
inline void WallInViewSpace(float const* Wall, float const* Rows, float* View)
{
    for (int I = 0; I < 3; ++I)
    {
        float const* R = Rows + 4*I;
        View[I] = R[0]*Wall[0] + R[1]*Wall[1] + R[2]*Wall[2];
    }
    View[2] = -View[2];
    View[3] = Wall[3];
}

// From the cavity every ray hits a complete wall. During the crossing
// a ray either enters the cavity or stays in the material up to the exit.
inline bool BehindOpaqueWall(float const* Centre, float Inner, float const* InvProjection)
{
    if (!(Inner > 0)) return false;
    float const DistanceSq = Centre[0]*Centre[0] + Centre[1]*Centre[1] + Centre[2]*Centre[2];
    if (DistanceSq > Centre[3]) return false;
    if (DistanceSq <= Inner*Inner) return true;
    float const X = InvProjection[0], Y = InvProjection[1];
    float const DX = Centre[0]*X, DY = Centre[1]*Y;
    float const Dot = Centre[2] - (DX < 0 ? -DX : DX) - (DY < 0 ? -DY : DY);
    // The shader splits the chord at closest approach. Require one
    // complete thickness on the far side alone, even at grazing angles.
    float const Thickness = std::sqrt(Centre[3]) - Inner;
    if (Dot > 0)
        return DistanceSq + Thickness*Thickness - Dot*Dot/(1+X*X+Y*Y) <= Centre[3];
    // For outward rays the remaining interval starts at the eye.
    // The unnormalized negative dot is a conservative lower bound.
    return DistanceSq + Thickness*(Thickness - 2*Dot) <= Centre[3];
}

#ifdef FREELANCER_RP9
struct FNebulaEffect;
struct FTransform;
struct ICamera;
class INI_Reader;

namespace NebulaShell
{
    bool UseNative();
    FNebulaShellLook* Add(FNebulaEffect* Nebula, char const* Mesh);
    void SetShader(FNebulaEffect* Nebula, INI_Reader& Reader);
    void Forget(FNebulaEffect* Nebula);
    void PrepareSystem();
    bool FindEnclosingShell(char const* Group, FTransform const& Effect, FTransform& World, float& Radius);
    void Draw(FNebulaEffect const* Nebula, ICamera* Camera, float Far, NebulaShellPass Phase = NebulaShellPass::Effects);
}
#endif
