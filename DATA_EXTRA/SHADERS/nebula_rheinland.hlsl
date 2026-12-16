// clouds_rh in the Bismarck starsphere: dark dust banks, a bright folded
// boundary and muted blue-green gaps. All samples stay in world space.
#define NEBULA_RHEINLAND 1
// The brown fields use the native background flash. Leave SM3 temporaries
// for the folded rim instead of reserving four volumetric lightning cores.
#define NEBULA_POINT_LIGHTS 0

// Bend the broad fronts with the smooth noise channels. The finer cellular
// noise only breaks up the lip of the bank, so it stays stable in flight.
float3 RheinlandWarp(float4 Field)
{
    float2 Flow = Field.ra - 0.5;
    return float3(Flow.x + 0.4 * Flow.y, Flow.y, 0.6 * Flow.y - Flow.x);
}

// Measure the rim before applying the camera fade, shell or exclusion masks.
// A clear pocket must not light up just because it reduces the local density.
float RheinlandRim(float Density, float Fold, float Detail)
{
    float Lip = 4.0 * Density * (1.0 - Density);
    float Sun = smoothstep(0.35, 0.79, Fold + 0.16 * (Detail - 0.5));
    return Lip * Sun;
}

// The chestnut knots of clouds_rh have their own cores, away from the lip.
float RheinlandDust(float4 Clumps, float Relief)
{
    float Lobe = Clumps.r + 0.12 * (Clumps.g - 0.5) * Relief;
    return smoothstep(0.42, 0.75, Lobe + 0.32 * (Clumps.a - 0.5));
}

// Keep the glint on a narrow, sunlit part of the column. On coarse rays
// spread the same light over a wider shoulder to avoid a sparkling rim.
float3 RheinlandGold(float3 Light, float Dust, float StepSize)
{
    float Warm = max(Light.r - Light.b, 0.0);
    float Core = smoothstep(0.245, 0.55, Dust);
    float Copper = smoothstep(0.04, 0.29, Warm);
    float3 Bank = Light * lerp(1.0, float3(0.78, 0.76, 0.66), Copper);
    Bank *= 1.0 - Core * float3(0.55, 0.60, 0.62);

    float Sharpness = lerp(0.52, 1.0, saturate(1.70 - 65.0 * StepSize));
    float Edge = (Dust - 0.18) * 29.0 * Sharpness;
    float Lip = Sharpness / (1.0 + Edge * Edge);
    float Gold = smoothstep(0.145, 0.34, Warm) * Lip;
    return Bank + float3(1.63, 0.88, 0.15) * Gold
                + float3(0.12, 0.30, 0.36) * (Gold * Gold);
}

// The Koenigsberg pocket has pairs of curved green wisps in the gaps.
// Follow two contours of the warped field, broken up by the dust banks.
// This reuses the base sample and never changes extinction or the gold rim.
float RheinlandFilaments(float4 Base, float Threshold)
{
    float Fold = Base.r - Threshold + 0.30 * (Base.a - 0.5);
    float2 Strand = saturate(1.0 - abs(Fold + float2(0.13, 0.21)) * float2(15.0, 19.0));
    float Gap = saturate((0.535 - Base.a) * 5.0);
    return dot(Strand * Strand, float2(1.0, 0.48)) * Gap;
}

#include "nebula_volume.hlsl"
