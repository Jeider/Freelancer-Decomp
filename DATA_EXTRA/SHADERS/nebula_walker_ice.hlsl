// Tau-37. The side walls of exclusion_ice have broad blue faces and pale,
// branching seams along the folds. Keep both features in the density field.
#define NEBULA_FACETED 1
#define NEBULA_POINT_LIGHTS 0

// Bend whole slabs using the smooth channels. The tetrahedral field further
// down the march supplies the sharp changes of slope along the edges.
float3 IceFlow(float4 Field)
{
    float2 Flow = Field.ra - 0.5 + 0.12 * (Field.gb - 0.5);
    return float3(Flow.x + Flow.y * 0.35, Flow.y - Flow.x * 0.45, Flow.y * 0.65 - Flow.x);
}

// A lit shoulder, then a smaller fracture that splits off as the ice thickens.
// Evaluate before the near fade and exclusion masks so they cannot draw a rim.
float IceSeam(float Density, float4 Base, float2 Detail, float Relief)
{
    float Fold = Base.a + 0.39 * (Base.g - 0.5);
    float Shoulder = 4.0 * Density * (1.0 - Density);
    float2 Edge = Fold - float2(0.46, 0.57) + (Detail - 0.5) * 0.24;
    // At coarse steps spread the same light over a broader seam.
    float Width = 0.48 + 0.52 * Relief;
    float2 Line = saturate(1.0 - abs(Edge) * float2(12.0, 17.0) * Width);
    float Split = dot(Line * Line, float2(1.0, 0.55)) * Width;
    float Frost = smoothstep(0.36, 0.72, Detail.x + 0.33 * (Detail.y - 0.5));
    return Shoulder * (0.16 + Fold) * (0.18 + Frost)
         + Split * smoothstep(0.30, 0.66, Base.g);
}

#include "nebula_volume.hlsl"
