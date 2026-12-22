// Freelancer Decomp: a reimplementation of the Freelancer (2003) game client and engine,
// faithful to the behaviour of the original game.
// This file was reconstructed by reverse engineering the binaries of Freelancer 1.1,
// developed by Digital Anvil.
// Author: Giperion.

// Volumetric nebula, pass 2: the composite (port-only; freelancer.exe Client/nebula_volume.cpp).
// Upsamples the reduced-resolution ray-march result (nebula_volume.hlsl: rgb in-scattered
// light, HDR on an FP16 target; a transmittance) onto the back buffer with blending
// ONE, SRCALPHA:
//   back buffer = scene * a + tonemap(rgb * exposure).
// Only the volume's own light is tonemapped; the scene behind it is attenuated, not remapped.
// With an 8-bit ray-march target (and in the debug views) the ray march already wrote
// display values and Tonemap.y is 0 (plain clamp).
// Depth-aware: where the four nearest low-resolution samples see about the same depth as this
// pixel it filters bilinearly. Interleaved rays keep their matched neighbours
// at silhouettes. Other kernels fall back to the closest depth.
// Drawn once per nebula, farthest first; a far nebula drawn in the background pass (before the
// opaque scene, Upsample.w) filters plainly.
// See docs/re/rp9.md, "Volumetric nebula".

#include "nebula_volume.hlsli"
#include "nebula_wall.hlsli"

// s0: the INTZ scene depth (point, clamp). s1: the ray-march target (linear, clamp).
sampler2D SceneDepth : register(s0);
sampler2D Volume : register(s1);

float4 ProjZ : register(c0);       // projection z/w rows (RPExLinearDepth)
float4 LowSize : register(c1);     // ray-march target: width, height, 1/width, 1/height
float4 Upsample : register(c2);    // xy half a full-res texel, z relative depth threshold,
                                   // w 1 = no depth test (drawn before the opaque scene: plain
                                   // bilinear)
float4 Tonemap : register(c3);     // x exposure, y mode (0 clamp, 1 Reinhard luma, 2 ACES),
                                   // z Reinhard white, w upsample_blur (low-res texels)
float4 ViewRect : register(c4);
float4 ProjInv : register(c5);
float4 CamRow[3] : register(c6);
float4 StarGlow[3] : register(c9); // camera-relative world centre, inverse radius
float4 StarWeight : register(c12); // xyz sprite weight, w minimum transmission
float4 StarDistance : register(c13);
float4 FarSphere[4] : register(c14); // depthless far planets: centre, centre^2 - radius^2
float4 VisibilityFade : register(c18); // start/inverse width in metres, exterior strength, interior weight
float4 FadeZoneCentre : register(c19); // xyz centre, w bound radius squared in zone space
float4 FadeZoneRow[3] : register(c20);
float4 SimpleFogColour : register(c23); // fog colour; w = close ice sky behind existing scatter
float4 ExclusionCoreHaze : register(c24); // rgb interior colour, w extinction / metre
float4 ExclusionCoreSphere : register(c25); // camera-relative faded skip centre, radius squared
float4 ObjectDepthRepair : register(c26); // repair, outer bound squared, finite cap, interior cloud strength
float4 CoreRamp : register(c27); // x haze start, y length, z inverse length, w volume desaturation
float4 ObjectLayer : register(c28); // near, scaled inverse fog distance, local gas weight, local density
float4 EnclosingWall : register(c29); // view-space centre, radius squared or zero

float4 ApplyExclusionCoreHaze(float4 Value, float Distance)
{
    // Integral of smoothstep over the skipped interval. The density must not
    // increase when crossing from the marched part into the clear core.
    float D = max(Distance - CoreRamp.x, 0.0);
    float U = saturate(D * CoreRamp.z);
    float Length = CoreRamp.y * U * U * U * (1.0 - 0.5 * U) + max(D - CoreRamp.y, 0.0);
    float T = exp(-Length * ExclusionCoreHaze.w);
    return float4(ExclusionCoreHaze.rgb * (1.0 - T) + Value.rgb * T, Value.a * T);
}

FFullscreenVertex VSMain(float3 Position : POSITION, float2 TexCoord : TEXCOORD0)
{
    return RPExFullscreenVS(Position, TexCoord);
}

float LinearDepthAt(float2 Uv)
{
    return RPExLinearDepth(tex2Dlod(SceneDepth, float4(Uv, 0.0, 0.0)).r, ProjZ);
}

float MarchedDepthAt(float2 Uv)
{
    return LinearDepthAt(NebulaDepthSampleUv(Uv, Upsample.xy));
}

float VolumeFootprintDepthDiff(float2 Uv, float Depth)
{
    // A bilinear colour tap reads four low-res texels, not the full-res depth at
    // its centre. Check the exact scene-depth taps that produced all four colours.
    // Clamp centres before adding the raymarch offset, matching the volume sampler
    // at screen borders as well.
    float2 Base = floor(Uv * LowSize.xy - 0.5 + 0.0001);
    float2 Lo = clamp((Base + 0.5) * LowSize.zw, LowSize.zw * 0.5, 1 - LowSize.zw * 0.5);
    float2 Hi = clamp((Base + 1.5) * LowSize.zw, LowSize.zw * 0.5, 1 - LowSize.zw * 0.5);
    float4 D = float4(MarchedDepthAt(Lo),
                      MarchedDepthAt(float2(Hi.x, Lo.y)),
                      MarchedDepthAt(float2(Lo.x, Hi.y)),
                      MarchedDepthAt(Hi));
    float4 Diff = abs(D - Depth) / max(Depth, 1.0e-3);
    return max(max(Diff.x, Diff.y), max(Diff.z, Diff.w));
}

float4 FinishVolume(float4 Value, float2 Uv, float DeviceDepth)
{
    // The full-resolution depth covers all opaque materials, including thin hulls
    // that did not write a spawn visibility mask.
    bool Surface = ObjectDepthRepair.x > 0.5 && DeviceDepth < 1.0;
    float LayerOpacity = 0.0;
    if ((Surface || StarWeight.w > 0.0 || VisibilityFade.y > 0.0 || ExclusionCoreHaze.w > 0.0) && Upsample.w < 0.5)
    {
        float2 ViewUv = (Uv - ViewRect.xy) / ViewRect.zw;
        float2 ViewXY = float2(ViewUv.x * 2.0 - 1.0, 1.0 - ViewUv.y * 2.0) * ProjInv.xy;
        float3 Dir = normalize(ViewXY.x * CamRow[0].xyz + ViewXY.y * CamRow[1].xyz - CamRow[2].xyz);
        float SceneT = DeviceDepth < 1.0 ? RPExLinearDepth(DeviceDepth, ProjZ) /
            max(abs(dot(Dir, CamRow[2].xyz)), 1.0e-4) : 1.0e30;
        [unroll] for (int I = 0; I < 4; ++I)
        {
            float B = dot(Dir, FarSphere[I].xyz);
            float D = B * B - FarSphere[I].w;
            float Hit = B - sqrt(max(D, 0.0));
            if (FarSphere[I].w < 1.0e29 && D >= 0.0 && Hit > 0.0)
                SceneT = min(SceneT, Hit);
        }
        // A low-resolution sky sample can miss thin station geometry. Check
        // its true depth before applying any background gas to the hull.
        float GasStart = 0.0;
        if (EnclosingWall.w > 0.0)
        {
            GasStart = NebulaWallExit(ViewXY, EnclosingWall);
            if (SceneT <= GasStart)
                return float4(0, 0, 0, 1);
        }
        if (VisibilityFade.y > 0.0 && Value.a < 0.99999)
        {
            float2 Span = NebulaZoneSpan(Dir, FadeZoneCentre.xyz, FadeZoneRow[0].xyz,
                FadeZoneRow[1].xyz, FadeZoneRow[2].xyz, FadeZoneCentre.w);
            float FogLength = max(min(Span.y, SceneT) - max(Span.x, GasStart), 0.0);
            // Ordinary linear distance fog: blend towards the authored fog colour.
            // Never divide by the current opacity or amplify a nearly clear sample:
            // that promoted sun scattering into bright asteroid silhouettes.
            float Fade = saturate((FogLength - VisibilityFade.x) * VisibilityFade.y) * VisibilityFade.z;
            if (SimpleFogColour.w > 0.5)
            {
                // Ice has a distant fog backdrop, not a translucent overlay on the system sky.
                // Fill only the unabsorbed SKY fraction behind the marched layers: replacing
                // all RGB would erase their shape. Finite-depth ships/asteroids/planets retain
                // the ray-integrated fog (including exclusion zones), with no extra overlay.
                Fade *= SceneT > 1.0e20 ? 1.0 : 0.0;
                Value.rgb += Value.a * SimpleFogColour.rgb * Fade;
            }
            else
                Value.rgb = lerp(Value.rgb, SimpleFogColour.rgb, Fade);
            Value.a *= 1.0 - Fade;
        }
        if (StarWeight.w > 0.0 && DeviceDepth >= 1.0)
        {
        float3 Along = float3(dot(Dir, StarGlow[0].xyz), dot(Dir, StarGlow[1].xyz), dot(Dir, StarGlow[2].xyz));
        float3 Offset = sqrt(max(StarDistance.xyz * StarDistance.xyz - Along * Along, 0.0)) *
                        StarDistance.xyz / max(Along, 1.0e-3 * max(StarDistance.xyz, 1.0));
        float3 W = saturate((1.0 - Offset * float3(StarGlow[0].w, StarGlow[1].w, StarGlow[2].w)) * StarWeight.xyz);
        W *= Along > 0.0 ? 1.0 : 0.0;
        W *= StarDistance.xyz < SceneT ? 1.0 : 0.0;
        Value.a = lerp(Value.a, max(Value.a, StarWeight.w), max(max(W.x, W.y), W.z));
        }
        if (ExclusionCoreHaze.w > 0.0 && ExclusionCoreSphere.w > 0.0)
        {
            // Fill only the skipped interval, bounded by full-resolution scene depth.
            // This has no noise/shadow samples and fades with the existing skip sphere.
            float B = dot(Dir, ExclusionCoreSphere.xyz);
            float D = B * B - dot(ExclusionCoreSphere.xyz, ExclusionCoreSphere.xyz) + ExclusionCoreSphere.w;
            Value = ApplyExclusionCoreHaze(Value, min(SceneT, B + sqrt(max(D, 0.0))));
        }
        if (Surface)
        {
            // Include the gas in the exclusion core before weighting the foreground.
            float Range = saturate((SceneT - CoreRamp.x) * CoreRamp.z);
            float Near = smoothstep(0.0, 0.10, Range) * (1.0 - smoothstep(0.40, 1.0, Range));
            float Opacity = 1.0 - Value.a;
            float Extra = 0.90 * Near * Value.a * Value.a * saturate(10.0 * Opacity);
            Value.rgb *= 1.0 + Extra;
            Value.a -= Opacity * Extra;

            // In thin gas keep a soft layer even on unlit faces. Let the volume
            // take over smoothly as it thickens, preserving its local variations.
            // ONE/SRCALPHA places this layer over the hull, beneath the lit volume.
            float Distance = (SceneT - GasStart - ObjectLayer.x) * ObjectLayer.y;
            float Coverage = 0.48 * ObjectLayer.z * smoothstep(0.0, 0.65, Distance);
            LayerOpacity = Coverage * smoothstep(0.25, 1.0, Value.a);
        }
    }
    // Grade only the lit volume, before blending it with the scene. The same
    // display-space control applies to both FP16 and pre-tonemapped targets.
    float3 Colour = RPExTonemap(Value.rgb * Tonemap.x, Tonemap.y, Tonemap.z);
    float Luma = dot(Colour, float3(0.2126, 0.7152, 0.0722));
    Colour = lerp(Colour, Luma.xxx, CoreRamp.w);
    float4 Result = float4(Colour + SimpleFogColour.rgb * LayerOpacity, Value.a - LayerOpacity);
    if (VisibilityFade.w > 0.0)
    {
        // Keep the full exterior result. In the pocket, lay a small fraction
        // of the depth-clipped cloud light over linear fog, closing at fog_far.
        float Z = RPExLinearDepth(DeviceDepth, ProjZ);
        float Fog = DeviceDepth < 1.0 ? saturate((Z - ObjectLayer.x) * ObjectLayer.y) : 1.0;
        float Mist = ObjectDepthRepair.w * smoothstep(0.0, 0.35, Fog);
        float Transmission = lerp(1.0, Result.a, Mist);
        float4 Interior = float4(Result.rgb * Mist + SimpleFogColour.rgb * Fog * Transmission,
                                 (1.0 - Fog) * Transmission);
        Result = lerp(Result, Interior, VisibilityFade.w);
    }
    return Result;
}

// Interleaved rays use four bilinear taps at +/- half a low-res texel.
// Their combined weights form a separable three-texel tent on each axis.
// Drop only the samples across the silhouette, keeping all other phases.
float4 InterleavedVolume(float2 Low, float Depth)
{
    float2 Centre = floor(Low + 0.5);
    float2 Offset = Low - Centre;
    float3 Wx = float3(0.25 - 0.5 * Offset.x, 0.5, 0.25 + 0.5 * Offset.x);
    float3 Wy = float3(0.25 - 0.5 * Offset.y, 0.5, 0.25 + 0.5 * Offset.y);
    float Limit = max(Depth, 1.0e-3) * Upsample.z;
    float4 Sum = 0.0;
    float Weight = 0.0;
    [unroll] for (int Y = 0; Y < 3; ++Y)
    [unroll] for (int X = 0; X < 3; ++X)
    {
        float2 Uv = clamp(Centre + float2(X, Y) - 0.5, 0.5, LowSize.xy - 0.5) * LowSize.zw;
        float Error = abs(MarchedDepthAt(Uv) - Depth);
        float W = Error < Limit ? Wx[X] * Wy[Y] : 0.0;
        Sum += tex2Dlod(Volume, float4(Uv, 0, 0)) * W;
        Weight += W;
    }
    // A very thin object can miss the whole footprint. Keep the wide repair below.
    return Weight > 1.0e-5 ? Sum / Weight : float4(0, 0, 0, -1);
}

float4 FilterVolume(float2 TexCoord, float DeviceDepth)
{
    float Depth = RPExLinearDepth(DeviceDepth, ProjZ);

    // The four low-resolution texels around this pixel.
    float2 Low = TexCoord * LowSize.xy - 0.5;
    // BuildRaymarchConstants sets a half-texel radius for interleaved rays.
    [branch] if (abs(Tonemap.w * 0.75 - 0.5) < 0.0001 && Upsample.z > 0.0)
    {
        float4 Value = InterleavedVolume(Low, Depth);
        if (Value.a >= 0.0)
            return Value;
    }

    float2 Base = floor(Low + 0.0001);
    float2 Frac = Low - Base;
    float2 Uv00 = (Base + float2(0.5, 0.5)) * LowSize.zw;
    float2 Uv10 = Uv00 + float2(LowSize.z, 0.0);
    float2 Uv01 = Uv00 + float2(0.0, LowSize.w);
    float2 Uv11 = Uv00 + LowSize.zw;

    // Their depths: the full-res texel each one was marched with (half a texel in).
    float D00 = MarchedDepthAt(Uv00);
    float D10 = MarchedDepthAt(Uv10);
    float D01 = MarchedDepthAt(Uv01);
    float D11 = MarchedDepthAt(Uv11);
    float4 Diff = abs(float4(D00, D10, D01, D11) - Depth) / max(Depth, 1.0e-3);
    float MaxDiff = max(max(Diff.x, Diff.y), max(Diff.z, Diff.w));

    if (MaxDiff < Upsample.z)
    {
        // Smooth: bilinear, or with upsample_blur four bilinear taps around the pixel (about a
        // 3x3 low-res tent at 1): the march's per-pixel step jitter otherwise shows as a fine
        // diagonal lattice, the coarser the fewer the steps and the lower the resolution.
        [branch] if (Tonemap.w > 0.0)
        {
            // Validate each tap's entire bilinear footprint. Testing only its centre
            // let neighbouring fog leak onto ships and asteroids, especially at 1/4 res.
            float2 R = LowSize.zw * (0.75 * Tonemap.w);
            float4 TapDiff = float4(VolumeFootprintDepthDiff(TexCoord + float2(-R.x, -R.y), Depth),
                                    VolumeFootprintDepthDiff(TexCoord + float2(R.x, -R.y), Depth),
                                    VolumeFootprintDepthDiff(TexCoord + float2(-R.x, R.y), Depth),
                                    VolumeFootprintDepthDiff(TexCoord + float2(R.x, R.y), Depth));
            if (max(max(TapDiff.x, TapDiff.y), max(TapDiff.z, TapDiff.w)) < Upsample.z)
            {
                float4 Sum = tex2Dlod(Volume, float4(TexCoord + float2(-R.x, -R.y), 0.0, 0.0)) +
                             tex2Dlod(Volume, float4(TexCoord + float2(R.x, -R.y), 0.0, 0.0)) +
                             tex2Dlod(Volume, float4(TexCoord + float2(-R.x, R.y), 0.0, 0.0)) +
                             tex2Dlod(Volume, float4(TexCoord + float2(R.x, R.y), 0.0, 0.0));
                return Sum * 0.25;
            }
        }
        return tex2Dlod(Volume, float4(TexCoord, 0.0, 0.0));
    }

    // Depth edge: the best-matching sample (read at its texel centre).
    float2 BestUv = Uv00;
    float Best = Diff.x;
    if (Diff.y < Best)
    {
        Best = Diff.y;
        BestUv = Uv10;
    }
    if (Diff.z < Best)
    {
        Best = Diff.z;
        BestUv = Uv01;
    }
    if (Diff.w < Best)
    {
        Best = Diff.w;
        BestUv = Uv11;
    }
    // Small fading meshes have holes in their coverage mask. All four nearest
    // low-res rays can hit the background, even though this full-res pixel is a
    // real object. Never use the opaque cloud behind it when a nearby ray reached
    // the same surface. Sky pixels and already-matched samples keep their exact
    // previous path; the underlying density/light field is not altered.
    [branch] if (ObjectDepthRepair.x > 0.5 && Best > Upsample.z && DeviceDepth < 1.0)
    {
        float Score = 1.0e20;
        [unroll] for (int Y = -2; Y <= 3; ++Y)
        [unroll] for (int X = -2; X <= 3; ++X)
        {
            if (X >= 0 && X <= 1 && Y >= 0 && Y <= 1)
                continue; // already rejected above
            float2 Uv = clamp((Base + float2(X + 0.5, Y + 0.5)) * LowSize.zw,
                              LowSize.zw * 0.5, 1.0 - LowSize.zw * 0.5);
            float Error = abs(MarchedDepthAt(Uv) - Depth) / max(Depth, 1.0e-3);
            float2 Offset = Uv * LowSize.xy - (Low + 0.5);
            float Candidate = Error + dot(Offset, Offset) * 0.0001;
            if (Error <= Upsample.z && Candidate < Score)
            {
                BestUv = Uv;
                Score = Candidate;
            }
        }
        [branch] if (Score > 1.0e19)
        {
            // A subpixel mesh may be absent from the low-res buffer altogether.
            // Approximate the PREFIX of this ray's optical depth, not the entire
            // cloud behind the surface. This uses the existing integrated light
            // and transmission, with no new fog colour/density. Prefer a real
            // matching ray whenever one exists (above).
            float4 Value = tex2Dlod(Volume, float4(BestUv, 0, 0));
            float2 ViewUv = (TexCoord - ViewRect.xy) / ViewRect.zw;
            float2 ViewXY = float2(ViewUv.x * 2 - 1, 1 - ViewUv.y * 2) * ProjInv.xy;
            float3 Ray = ViewXY.x * CamRow[0].xyz + ViewXY.y * CamRow[1].xyz - CamRow[2].xyz;
            float RayLength = length(Ray);
            float3 Dir = Ray / RayLength;
            float2 Span = NebulaZoneSpan(Dir, FadeZoneCentre.xyz, FadeZoneRow[0].xyz,
                FadeZoneRow[1].xyz, FadeZoneRow[2].xyz, ObjectDepthRepair.y);
            float Start = max(Span.x, 0.0);
            if (ExclusionCoreSphere.w > 0.0)
            {
                float B = dot(Dir, ExclusionCoreSphere.xyz);
                float D = B * B - dot(ExclusionCoreSphere.xyz, ExclusionCoreSphere.xyz) + ExclusionCoreSphere.w;
                Start = max(Start, B + sqrt(max(D, 0.0)));
            }
            float Device = tex2Dlod(SceneDepth, float4(NebulaDepthSampleUv(BestUv, Upsample.xy), 0, 0)).r;
            float End = min(Span.y, Device < 1.0 ? RPExLinearDepth(Device, ProjZ) * RayLength : 1.0e30);
            [unroll] for (int I = 0; I < 4; ++I)
            {
                float B = dot(Dir, FarSphere[I].xyz);
                float D = B * B - FarSphere[I].w;
                float Hit = B - sqrt(max(D, 0.0));
                if (FarSphere[I].w < 1.0e29 && D >= 0.0 && Hit > 0.0)
                    End = min(End, Hit);
            }
            // Without a haze tail the stored optical depth stops at the march
            // cap, even if the ray points into a much larger nebula.
            if (ObjectDepthRepair.z > 0.0)
                End = min(End, Start + ObjectDepthRepair.z);
            float Fraction = saturate((Depth * RayLength - Start) / max(End - Start, 1.0e-3));
            float T = exp(log(max(Value.a, 1.0e-6)) * Fraction);
            Value.rgb *= (1.0 - T) / max(1.0 - Value.a, 1.0e-6);
            Value.a = T;
            return Value;
        }
    }
    return tex2Dlod(Volume, float4(BestUv, 0.0, 0.0));
}

float4 PSComposite(float2 TexCoord : TEXCOORD0) : COLOR0
{
    // A far nebula drawn in the background pass has no scene depth.
    if (Upsample.w > 0.5)
        return FinishVolume(tex2Dlod(Volume, float4(TexCoord, 0.0, 0.0)), TexCoord, 1.0);

    float DeviceDepth = tex2Dlod(SceneDepth, float4(TexCoord, 0.0, 0.0)).r;
    return FinishVolume(FilterVolume(TexCoord, DeviceDepth), TexCoord, DeviceDepth);
}
