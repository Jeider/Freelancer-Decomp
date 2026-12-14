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

float2 EdgeBanks(float4 Base, float4 Detail, float Density, float Strength, float Sharpness, float DetailFade)
{
    // Trace two contours across a bank. Keep the wide stripe continuous,
    // break up its companion into wisps and soften both on long ray steps.
    float Fold = Base.a + 0.16 * (Detail.r - 0.5) + 0.06 * (Detail.g - 0.5) * DetailFade;
    float Width = 0.62 + (0.38 + 0.80 * Sharpness) * DetailFade;
    float2 Lips = saturate(1.0 - abs(Fold - float2(0.52, 0.71)) * float2(6.5, 9.0) * Width);
    // A rounded crest avoids a hard reversal as a sample crosses the ridge.
    Lips = Lips * Lips * (3.0 - 2.0 * Lips);
    float Stripe = dot(Lips, float2(0.667, 0.387));
    float Light = smoothstep(0.26, 0.80, Base.a + 0.54 * (Detail.a - 0.5));
    float Shoulder = 4.0 * Density * (1.0 - Density);
    float Glow = Light * (0.025 + 0.32 * Shoulder + 0.34 * Stripe * Width * Detail.g);
    float Body = Density * (1.0 + Strength * (Detail.r - 0.5));
    return float2(saturate(Body + Stripe * Strength * Density * 0.42), saturate(Glow * Strength));
}

// The lower right edge_exterior tile has dark, scalloped banks with a
// broken, pale shoulder on one side. Use the same lobes in the green haze.
float2 EdgeBillows(float4 Clumps, float Relief)
{
    float Billow = Clumps.r + (Clumps.g - 0.5) * 0.09 * Relief;
    float Lobe = smoothstep(0.20, 0.80, Billow);
    float Shoulder = 4.0 * Lobe * (1.0 - Lobe);
    float Light = smoothstep(0.26, 0.76, Clumps.a);
    float Cap = Shoulder * (0.16 + 2.84 * Light);
    float Veil = 0.14 + 0.34 * Light + 0.52 * Cap;
    return float2(0.10 + Cap, Veil);
}

// Small wisps share the bank's world-space detail field. Its cell size follows
// [Clouds] puff_radius. Fade them in and out across the near ramp, mixing the
// two light contributions by density before the normal extinction calculation.
float2 EdgeNearPuffs(float2 Bank, float4 Detail, float Fade, float Outer, float DetailFade)
{
    float Fluff = Detail.r + 0.14 * (Detail.g - 0.5) * DetailFade;
    float Tuft = smoothstep(0.39, 0.72, Fluff) * smoothstep(0.28, 0.69, Detail.a);
    float Puff = 0.30 * Tuft * (1.0 - Outer) * (4.0 * Fade * (1.0 - Fade));
    float Highlight = 0.018 + 0.15 * (1.0 - Tuft) * Detail.a;
    float Body = Bank.x * Fade;
    float Density = Body + Puff;
    return float2(Density, (Body * Bank.y + Puff * Highlight) / max(Density, 0.00001));
}

float EdgeNearThreads(float4 Base, float4 Detail, float Fade, float DetailFade)
{
    // Each side of the fold carries a pair. Follow the wide banks and
    // use the smaller detail field to vary the length of the strands.
    float Fold = abs(lerp(Base.a, Detail.a, 0.14) - 0.4915);
    float2 Thread = saturate(1.0 - abs(Fold - float2(0.0435, 0.132)) * float2(38.0, 43.0));
    Thread = Thread * Thread * (3.0 - 2.0 * Thread);
    float2 Fray = smoothstep(0.36, 0.72, float2(Detail.r, 1.0 - Detail.r));
    float Near = smoothstep(0.0, 0.075, Fade) * (1.0 - Fade);
    return dot(Thread * Fray, float2(1.0, 0.88)) * (6.8 * Near * DetailFade);
}

// The streaks on the Sigma-8 exclusion wall and edge_exterior_alpha
// follow the same curve in pairs, thinning out between the larger folds.
float EdgeFilaments(float4 Base, float3 Warp, float DetailFade, float StepWidth)
{
    float Bend = Base.a - 0.5;
    float Fold = abs(Warp.x + 0.075 * Bend - 0.021);
    float Turn = abs(Bend + 0.21 * (Base.r - 0.5) - 0.008);
    // Broaden sub-step ridges and conserve their integrated brightness.
    float Scale = rcp(1.0 + 48.0 * StepWidth);
    float3 Distance = abs(float3(Fold, Fold, Turn) - float3(0.026, 0.059, 0.088));
    float3 Thread = saturate(1.0 - Distance * float3(87.0, 100.0, 31.0) * Scale);
    Thread = Thread * Thread * (3.0 - 2.0 * Thread);
    float Gap = saturate(1.95 - 2.6 * Base.r);
    float Fray = saturate(0.61 + 1.36 * Warp.z + 1.05 * (Base.g - 0.5));
    float Streaks = dot(Thread, float3(1.0, 0.62, 0.84)) * (0.83 * Scale);
    return Streaks * Gap * Fray * DetailFade;
}

// Cross two different edge_exterior tiles inside the cloud. Stagger the
// rows and fade the paint to the underlying volume across tile boundaries.
// The UVs always advance in the same direction, even at the end of a row.
float4 EdgeTiles(float4 Grid, out float2 Weight)
{
    // The bend returns to zero with matching slopes at each end of its cycle.
    float4 Wave = frac(Grid.yxwz * float4(0.71, 0.53, 0.59, 0.67)) - 0.5;
    Grid += Wave * (0.5 - abs(Wave)) * float4(0.73, -0.87, -0.79, 0.68);
    Grid.xz += floor(Grid.yw) * float2(0.38197, -0.41421);
    float4 UV = frac(Grid);
    float4 Border = UV - 0.5;
    Border *= Border;
    float2 Radius = max(Border.xz, Border.yw) + 0.40 * min(Border.xz, Border.yw);
    Weight = saturate((0.25 - Radius) * 9.0);
    Weight = Weight * Weight * (3.0 - 2.0 * Weight);
    return UV * 0.46 + float4(0.02, 0.02, 0.52, 0.52);
}

float EdgePaint(sampler2D Atlas, float3 Zone, float Footprint)
{
    float4 Grid = Zone.xyzy + Zone.zzxx * float4(0.35, -0.48, -0.56, 0.29);
    float2 Weight;
    float4 UV = EdgeTiles(Grid, Weight);
    float Mip = clamp(log2(max(1.0, Footprint * 384.0)), 1.0, 6.0);
    float2 A = tex2Dlod(Atlas, float4(UV.xy, 0.0, Mip)).ga;
    float2 B = tex2Dlod(Atlas, float4(UV.zw, 0.0, Mip)).ga;
    float2 Ink = float2(A.x, B.x) + 0.45 * float2(A.y, B.y);
    float Paint = dot(Ink - 0.59, Weight) * 1.12;
    return smoothstep(-0.46, 0.46, Paint);
}

// Rough pigment in a bank has a broad body and a broken edge. Filter along
// its thickness but keep fine grain across it. Adjacent cells have different
// grain, with zero contribution at the boundary.
float EdgeGrain(sampler2D Atlas, float3 Zone, float3 Ray, float Mip)
{
    float2 Layer = Zone.zx * 4.0;
    float2 Offset = frac(Layer) - 0.5;
    float2 Body = 1.0 - smoothstep(0.21, 0.5, abs(Offset));
    float2 Axis = Ray.zx * Ray.zx;
    float LenSq = max(1.0, dot(Ray, Ray));
    float2 Shift = 0.25 * Offset * Ray.zx / max(0.09 * LenSq, Axis);
    float4 UV = Zone.xyzy - Shift.xxyy * Ray.xyzy;
    UV = UV * float4(0.72, 1.48, 0.72, 1.48) + UV.yxwz * float4(0.19, -0.26, -0.14, 0.24);
    float2 Weight;
    UV = EdgeTiles(UV * 2.0 + floor(Layer.xxyy) * float4(0.37, 0.61, 0.94, 0.58), Weight);
    float2 Ink;
    Ink.x = tex2Dlod(Atlas, float4(UV.xy, 0.0, Mip)).g;
    Ink.y = tex2Dlod(Atlas, float4(UV.zw, 0.0, Mip)).g;
    return dot(Body * (1.10 * Weight) * (smoothstep(0.382, 0.589, Ink) - 0.50), Axis) / LenSq;
}

#include "nebula_volume.hlsl"
