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
    float Light = 0.035 + 0.965 * smoothstep(0.34, 0.82, Fold);
    return Lip * Light * (0.55 + 0.9 * smoothstep(0.25, 0.75, Detail));
}

// Broad, dusty lobes across the golden folds. Keep the centre darker
// and spread the light across the shoulder, as in clouds_rh.
float RheinlandDust(float4 Clumps, float Relief)
{
    float Lobe = smoothstep(0.14, 0.86, Clumps.r + (Clumps.g - 0.5) * 0.19 * Relief);
    float Shoulder = 4.0 * Lobe * (1.0 - Lobe);
    float Light = smoothstep(0.24, 0.76, Clumps.a);
    return Shoulder * (0.37 + 2.44 * Light) - 1.0;
}

// Shape the integrated gold once per ray. A smooth shoulder limits the
// highlights. The warm mask leaves the cool gaps alone.
float3 RheinlandGold(float3 Light, float Dust)
{
    float Warm = smoothstep(0.06, 0.24, Light.r - Light.b);
    float Contrast = lerp(-0.32, 0.38, smoothstep(0.30, 0.90, Light.r));
    float Relief = Dust / max(Light.r, 0.01);
    float Gain = lerp(0.48, 1.62, smoothstep(-0.72, 0.82, Contrast + 1.78 * Relief));
    return Light * lerp(1.0, Gain, Warm);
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
