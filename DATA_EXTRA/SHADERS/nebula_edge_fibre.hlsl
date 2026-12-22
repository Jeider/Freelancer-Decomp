// Edge in the Cadiz sky (edge_tile01). Wide green banks with darker
// hollows and overlapping, cyan-lit wisps like the edge_cloud puffs.
#define NEBULA_FIBRE 1
#define NEBULA_POINT_LIGHTS 0

float3 EdgeWarp(float4 NoiseSample)
{
    // Bend the layers with the smooth noise channels. Both lookup offsets
    // are already world-anchored, including the stretch along the zone up axis.
    float2 Flow = NoiseSample.ra - 0.5;
    return float3(0.55 * Flow.y, Flow.x + 0.35 * Flow.y, -0.65 * Flow.x);
}

// A soft shoulder separates each dark core from the lit gas around it.
float2 EdgeBanks(float4 Base, float4 Detail, float Density, float Strength, float DetailFade)
{
    float Rough = (Detail.r - 0.5) * DetailFade * Strength;
    float Body = saturate(Density * (1.0 + Rough));
    float Shoulder = 4.0 * Body * (1.0 - Body);
    float Fold = Base.a + 0.18 * Rough;
    float Light = smoothstep(0.25, 0.73, Fold + 0.37 * (Detail.a - 0.5) * DetailFade);
    return float2(Body, Light * (0.022 + 0.76 * Shoulder));
}

// Dense lobes cut into the lit gas. The fine cells break up the surface
// of each lobe, then fade out before the ray can skip over them.
float3 EdgeBillows(float4 Clump, float Grain, float Relief)
{
    float Lobes = Clump.r + 0.25 * (Clump.g - 0.5);
    float Teeth = Grain - 0.5;
    float Body = smoothstep(0.317, 0.683, Lobes + 0.54 * Teeth * Relief);
    float Core = smoothstep(0.376, 0.727, Clump.a + 0.12 * Teeth * Relief);
    float Rim = 4.0 * Body * (1.0 - Body);
    float Light = Core * Rim * saturate(0.71 + Teeth * 2.45 * Relief);
    float Density = 0.30 + 1.52 * Body;
    float Veil = 0.12 + 0.57 * Core + 1.45 * Light;
    return float3(Density, Veil, 0.043 + 5.25 * Light);
}

static const float EdgeClumpScale = 4.69;
// Measure depth in clump tiles. Cadiz has smaller clouds than Sigma-8.
static const float EdgeCrestNear = 0.635;
static const float EdgeCrestFar = 1.517;
static const int EdgeCrestSteps = 160;

// The broad cloud folds share a thinner layer of chipped, sunlit gas.
// Integrate the layer at constant spatial frequency, independent of the
// distance to opaque geometry and of the main march's interleaving.
float EdgeCrests(sampler3D Field, float3 Origin, float3 Ray, float Start, float End)
{
    float Shade = 0.0;
    float Weight = 0.0;
    const float Spacing = (EdgeCrestFar - EdgeCrestNear) / EdgeCrestSteps;
    float Front = max(Start, EdgeCrestNear);
    float Back = min(End, EdgeCrestFar);

    [fastopt] [loop] for (int Step = 0; Step < EdgeCrestSteps; ++Step)
    {
        float T = EdgeCrestNear + (Step + 0.5) * Spacing;
        if (T >= Back)
            break;

        float3 Hit = Origin + T * Ray;
        float4 Clump = tex3Dlod(Field, float4(Hit, 0.0));
        float Cover = saturate(1.0 - 18.0 * abs(Clump.a - 0.5));
        [branch] if (Cover > 0.0)
        {
            float3 Fold = Hit * float3(1.12, 2.27, 1.34) + 0.169 * (Clump.rgr - 0.5);
            float4 Bank = tex3Dlod(Field, float4(Fold, 0.0));
            float3 Cut = Fold * float3(3.65, 3.74, 3.47) + 0.135 * (Bank.ara - 0.5);
            float4 Chips = tex3Dlod(Field, float4(Cut, 0.0));

            // Light the shoulder on just one side of the cut.
            float Face = Bank.a + 0.20 * (Bank.g - 0.5)
                       + 0.36 * (Chips.a - 0.5) + 0.21 * (Chips.g - 0.5);
            float Edge = smoothstep(0.448, 0.561, Face);
            float Ridge = saturate(1.01 - 5.22 * (Face - 0.5));
            float Flecks = saturate(0.55 + 2.6 * (Chips.r - 0.5) - 0.87 * Bank.g);
            float Value = Edge * (0.40 + Ridge * (0.79 + Flecks * 1.98));
            float Fade = smoothstep(0.0, 0.193, T - Front) *
                         smoothstep(0.0, 0.212, Back - T);
            float W = Cover * Cover * (3.0 - 2.0 * Cover) * Fade * Spacing;
            Shade += W * (Value - 0.416);
            Weight += W;
        }
    }
    // Let isolated flecks fade with the thickness of the lit layer.
    return Shade / (0.022 + Weight);
}

// x is the light on the two narrow ridges. y follows the wider fold that
// contains them, including the dark space between the ridges.
float2 EdgeFilaments(float4 Base, float3 Warp, float DetailFade, float StepWidth, float Sharpness)
{
    float Scale = rcp(1.0 + 48.0 * StepWidth);
    float Fold = abs(Warp.x + 0.075 * (Base.a - 0.5) - 0.021);
    float Width = (90.0 * Scale) * (0.77 + Sharpness * Scale);
    float2 Thread = saturate(1.0 - abs(Fold - float2(0.026, 0.059)) * Width);
    float Gap = saturate(1.95 - 2.6 * Base.r);
    float Light = dot(Thread * Thread, float2(1.75, 1.17)) * Scale * Gap;
    float Opening = (1.0 - smoothstep(0.074, 0.15, Fold)) * saturate(5.0 * (0.90 - Base.r));
    return float2(Light, Opening) * DetailFade;
}

#include "nebula_volume.hlsl"
