// Folded dust banks and smaller curls suspended in the gaps. Both use the
// same world-space volume. The palette comes from the field and its profile.
#define NEBULA_BANKS 1

// Rotation by 2*atan(Bend). Return just the displacement in the plane
// perpendicular to the zone axis, so the existing layer stretch is preserved.
float3 BankVortex(float3 Offset, float3 Up, float Bend)
{
    float3 Tangent = cross(Up,Offset);
    return (Tangent + Bend * cross(Up,Tangent)) * (2*Bend / (1 + Bend*Bend));
}

// A pair of luminous folds follows the same wave through the thin gas.
float BankCurrent(float4 Base, float StepSize)
{
    float Wave = Base.a - 0.5 + 0.46 * (Base.r - 0.5) + 0.21 * (Base.g - 0.5);
    float Focus = rcp(1 + 24 * StepSize);
    float D = (abs(Wave)-0.08) * 32 * Focus;
    return Base.a * Focus / (1 + D*D);
}

float3 BankWarp(float4 Field)
{
    // Bend the fronts with Rheinland's long waves. Keep cellular detail
    // out of the warp so a small camera movement cannot flip the folds.
    float2 Flow = Field.ra - 0.5;
    Flow.x += 0.12 * (Field.g - 0.5);
    return float3(Flow.x + 0.4 * Flow.y, Flow.y, 0.6 * Flow.y - Flow.x);
}

float BankWisps(float4 Base, float Threshold, float StepSize)
{
    // Two soft curls in the thin gas. Broaden the profile on coarse rays
    // and conserve its area instead of dropping a strand between samples.
    float Fold = Base.r - Threshold + 0.34 * (Base.a - 0.5);
    float Focus = rcp(1.0 + 26.0 * StepSize);
    float D = (abs(Fold + 0.19) - 0.065) * 23.0 * Focus;
    return Focus * saturate(3.2 * (0.75 - Base.a)) / (1.0 + D * D);
}

float BankRim(float Density, float Fold, float Knot)
{
    // As in Crow, the rounded shoulder catches light. A second noise
    // channel breaks the ridge into arcs separated by dense dust.
    float Lip = 4.0 * Density * (1.0 - Density);
    float Crest = smoothstep(0.25, 0.76, Fold - 0.23 * (Knot - 0.5));
    return Lip * (0.18 + Crest * Lip) * (1.65 - 1.36 * Knot);
}

#include "nebula_volume.hlsl"
