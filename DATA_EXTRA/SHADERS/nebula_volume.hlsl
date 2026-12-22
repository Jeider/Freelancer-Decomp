// Freelancer Decomp: a reimplementation of the Freelancer (2003) game client and engine,
// faithful to the behaviour of the original game.
// This file was reconstructed by reverse engineering the binaries of Freelancer 1.1,
// developed by Digital Anvil.
// Author: Giperion.

// Volumetric nebula, pass 1: the ray march (port-only; freelancer.exe Client/nebula_volume.cpp
// fills every constant from the nebula's INI values and DATA_EXTRA/VOLUMETRIC/volumetric.ini
// [Nebula]). Drawn as a fullscreen quad into a reduced-resolution target, once per nebula:
//   rgb = light scattered toward the camera (HDR on an FP16 target), a = transmittance.
// pass 2 (nebula_composite.hlsl) does back buffer = scene * a + tonemap(rgb).
// Everything is camera-relative: the camera sits at the origin, world axes.
//
// The same code draws the nebula from inside and from outside: the ray starts where it enters
// the zone (the camera itself when inside) and the march cap is measured from there, so
// crossing the surface changes nothing but the geometry. From outside the exterior constants
// add a level of detail (fewer steps, fewer shadow samples and faded edge detail with the
// distance to the zone entry), a large-scale shadow of the haze toward the key light (the far
// side of the nebula darker) and the fade-out at exterior_max_distance; all three are exactly
// off when the ray starts at the camera.
//
// The medium has two parts:
//   haze   -- thin and uniform inside the zone, coloured by [Fog] color, lit by the ambient,
//             the key light (shadowed by the clouds: light shafts) and its own glow;
//   clouds -- dense masses cut out of the base noise by a coverage threshold (empty corridors
//             between them), their edges eroded by the detail noise, the domain warped.
// Both thin out over a wide outer shell whose radius is displaced by low-frequency noise (the
// clouds also get sparse there: the coverage threshold rises toward the surface), and a thin
// haze halo reaches beyond the surface; from outside the shell is thinner still
// (exterior_shell_density), so the edge is soft, irregular and see-through. Far away the
// clouds' coverage ramp widens and their edge detail fades: soft masses, not blotches.
// Light is scattered, not emitted: albedo x (key light x two-lobe phase x shadow x powder +
// ambient x occlusion), with a multiple-scattering approximation (Wrenninge 2013: octaves with
// a weaker extinction and phase) so thick clouds are not black, plus a small self-glow.
// Lightning: up to 4 point lights (strikes placed inside the clouds by the CPU) scatter their
// light in clouds and haze near them (a diffusion falloff through the clouds) and show a small
// emissive core (NebulaPointLight).
// Register pressure: ps_3_0 has 32 temp registers and this shader uses all of them; loop
// invariants are precomputed on the CPU (see c19.w) and no array is indexed dynamically.
// See docs/re/rp9.md, "Volumetric nebula".

#include "nebula_volume.hlsli"

#ifndef NEBULA_RHEINLAND
#define NEBULA_RHEINLAND 0
#endif
#ifndef NEBULA_BANKS
#define NEBULA_BANKS 0
#endif
#ifndef NEBULA_ICE
#define NEBULA_ICE 0
#endif
#ifndef NEBULA_FACETED
#define NEBULA_FACETED 0
#endif
// Edge: the clouds' edge detail becomes fine fibres drawn out along the local flow (the warp).
#ifndef NEBULA_FIBRE
#define NEBULA_FIBRE 0
#endif
// Alien: glowing vein filaments threading the gas (tubes, not sheets: two ridges crossed).
#ifndef NEBULA_VEINS
#define NEBULA_VEINS 0
#endif
#ifndef NEBULA_BADLANDS
#define NEBULA_BADLANDS 0
#endif

#define NEBULA_MAX_STEPS 128
// The key-light shadow ray: fixed steps; volumetric.ini shadow_steps (0..6) gives the trailing
// ones zero weight. Far away (level of detail) the 3 pair-merged samples of ShadowStepHalf.
#ifndef NEBULA_FOUR_SHADOWS
#define NEBULA_FOUR_SHADOWS 0
#endif
#define NEBULA_SHADOW_STEPS 6
#define NEBULA_SHADOW_STEPS_HALF 3
#define NEBULA_MAX_EXCLUSIONS 8
// Point lights (lightning strikes inside the clouds, nebula_volume.cpp fills them; count in
// Misc.y, 0 = no light work beyond a few instructions per step). 0 compiles them out.
#ifndef NEBULA_POINT_LIGHTS
#define NEBULA_POINT_LIGHTS 1
#endif
#define NEBULA_MAX_POINT_LIGHTS 4

// s0: the INTZ scene depth (point, clamp). s1: the noise volume (linear, wrap).
sampler2D SceneDepth : register(s0);
sampler3D Noise : register(s1);
sampler2D PuffTexture : register(s2); // the nebula's own puff shape (PuffTex.w = 1)

float4 ProjZ : register(c0);         // projection z/w rows (RPExLinearDepth)
float4 ViewRect : register(c1);      // camera viewport in target UV: x0, y0, width, height
float4 ProjInv : register(c2);       // x 1/ScaleX, y 1/ScaleY, zw half a full-res texel
float4 CamRow[3] : register(c3);     // camera view rotation rows (world -> view, view looks -z)
float4 ZoneCentre : register(c6);    // xyz nebula centre, w < 0 reuses this frame's sky
float4 ZoneRow[3] : register(c7);    // zone local axis / radius, per row
float4 March : register(c10);        // x steps, y march cap (m from the zone entry), z step
                                     // distribution, w jitter
float4 Medium : register(c11);       // x haze sigma (1/m), y cloud sigma at density 1, z clear
                                     // radius ([Fog] near), w debug view (1 cloud, 2 shadow)
float4 NoiseSpace : register(c12);   // xyz zone up axis (unit), w layer stretch - 1
float4 BaseNoise : register(c13);    // xyz base tile offset (camera + drift), w 1/base tile (m)
float4 DetailNoise : register(c14);  // xyz detail tile offset, w 1/detail tile
float4 WarpNoise : register(c15);    // xyz warp tile offset, w 1/warp tile
float4 Shape : register(c16);        // x coverage threshold, y 1/ramp width, z erosion,
                                     // w wispiness
float4 ShapeMore : register(c17);    // x warp amplitude (m), yz cloud near fade range (m),
                                     // w haze tail to the zone surface (0/1)
// The .w of c19 and c22 hold reciprocals of other constants: loop invariants computed in the
// shader would each hold a temp register through the march (ps_3_0 has 32, all in use). The
// same reason puts other derived values into constants (marked "see c19.w").
float4 HazeAlbedo : register(c18);   // rgb haze albedo, w custom smooth near fade
float4 HazeEmission : register(c19); // rgb haze self-glow, w 1 / [Fog] near (0 = no clear radius)
float4 CloudEmission : register(c20); // rgb cloud self-glow, w powder strength
float4 PuffColourA : register(c21);  // rgb cloud albedo a, w powder factor (sigma * 2 * length)
float4 PuffColourB : register(c22);  // rgb cloud albedo b, w 1 / the cloud near fade width
float4 Ambient : register(c23);      // rgb ambient light, w occlusion factor (sigma * dist * k)
float4 AoStep : register(c24);       // xyz occlusion probe offset (noise space, m)
float4 KeyDir : register(c25);       // xyz toward the key light, w forward phase g
float4 KeyColour : register(c26);    // rgb key light (0 = none), w backward phase g
float4 KeyDirNoise : register(c27);  // xyz key direction in noise space, w backward lobe weight
float4 Scatter : register(c28);      // x multiple-scattering strength, y extinction, z phase,
                                     // w extinction^2 (precomputed: see c19.w)
float4 ShadowStep[NEBULA_SHADOW_STEPS] : register(c29); // x distance along the key (m), y optical
                                     // weight (sigma * density * length; 0 = step unused)
float4 Misc : register(c35);         // x exclusion count, y point light count, z in-shader
                                     // tonemap mode (8-bit target only), w its exposure
float4 TargetSize : register(c36);   // xy target pixels, z tonemap white, w exclusion density
// Exclusion zones (up to 8, nearest first): centre + 1 / edge fraction, then the three local
// rows; row 0's w is the haze density scale inside the zone minus 1, row 1's w the zone's
// bounding radius (m). (Reciprocal and offset precomputed: see c19.w.)
float4 ExclusionCentre[NEBULA_MAX_EXCLUSIONS] : register(c37);
float4 ExclusionRow0[NEBULA_MAX_EXCLUSIONS] : register(c45);
float4 ExclusionRow1[NEBULA_MAX_EXCLUSIONS] : register(c53);
float4 ExclusionRow2[NEBULA_MAX_EXCLUSIONS] : register(c61);
// Point lights (lightning, count in Misc.y, nearest first; unused ones are zero):
// LightPos xyz camera-relative position, w the base cloud amount (0..1) at the strike;
// LightColour rgb the light's radiance at its core (colour x peak x flicker envelope), w the
// squared distance camera - light (precomputed: see c19.w).
float4 LightPos[NEBULA_MAX_POINT_LIGHTS] : register(c69);
float4 LightColour[NEBULA_MAX_POINT_LIGHTS] : register(c73);
float4 Lod : register(c77);          // x LOD start (m to the zone entry), y 1 / LOD range,
                                     // z step fraction at full LOD, w LOD of the shadow switch
float4 Exterior : register(c78);     // x volume strength (exterior fade), y pixel angle (rad),
                                     // z 1 / detail texel (m; 0 = no detail fade), w 1 = ignore
                                     // the scene depth (drawn before the opaque scene)
float4 Budget : register(c79);       // x instructions per step, y per exclusion and step, z the
                                     // executed-instruction budget, w 1 / haze shadow fade-in (m)
float4 MacroShadow : register(c80);  // x haze extinction, y inverse cloud fade, z interleave steps
float4 ShadowStepHalf[NEBULA_SHADOW_STEPS_HALF] : register(c81); // pair-merged shadow steps
float4 LightShape : register(c84);   // x soft core radius^2 (m^2), y 1 / light radius^2,
                                     // z 1 - g^2 (phase), w extinction factor light - sample
float4 LightMore : register(c85);    // x 1 / emissive core radius^2, y haze scale, z emissive
                                     // core strength, w 1 = one midpoint cloud sample per light
float4 LightExtra : register(c86);   // x 1 = cores ignore the medium (debug positions),
                                     // y light radius^2 (m^2), z 1 + g^2, w 2 g (phase)
float4 PuffColourDelta : register(c87); // rgb cloud albedo b - a (same reason as c19.w)
// The outer shell and the halo (NebulaShellProfile / NebulaHalo, all in the zone's unit space):
float4 Shell : register(c88);        // x 1 / shell width, y displacement amplitude, z the radius
                                     // where the displacement can start to matter (1 - width -
                                     // amplitude), w the coverage rise at the surface
float4 Halo : register(c89);         // x halo end (1 + halo_extent), y 1 / halo_extent, z halo
                                     // density, w the ray span's radius^2 ((end + amplitude)^2)
float4 ShellNoise : register(c90);   // xyz displacement noise offset (tile), w its frequency
                                     // (tiles per unit of normalised radius)
float4 ShellMore : register(c91);    // x exterior_shell_density - 1 times the camera's exterior
                                     // weight, y coverage softening and z detail fade at full
                                     // LOD, w the middle of the coverage ramp (Shape.x + 0.5 /
                                     // Shape.y; precomputed: see c19.w)
float4 KeyLocal : register(c92);     // xyz the key direction in the zone's unit space, w its
                                     // squared length (precomputed: see c19.w)
// Objects the scene depth does not hold (NebulaVolume::Note*: what the frame drew before this
// pass). Opaque spheres -- planets and moons, which the far bucket draws without a depth test --
// end the ray where it hits them: xyz centre (camera-relative), w |centre|^2 - radius^2 (1e30 =
// unused). Star glows (additive sprites drawn without depth): xyz centre, w 1 / glow radius (m);
// StarDistance xyz their distances (-1 unused); StarWeight xyz how much of the scene the glow is
// at its centre (sprite alpha x star_glow_weight; 0 unused). Inside a glow the scene is
// attenuated by the transmittance up to the star, not by the whole ray's.
float4 FarSphere[4] : register(c93);
float4 StarGlow[3] : register(c97);
float4 StarDistance : register(c100);
float4 StarWeight : register(c101);
// Asteroid cubes fading out at the end of the extended spawn distance (CliAsteroidDrawNearField)
// write depth while translucent: x the view depth where their alpha reaches 0, y 1 / the fade
// band, z the view depth up to which a pixel can belong to such a cube (0 = none).
float4 AsteroidFade : register(c102);
// Fog ramp: x start, y inverse length. Hollow backdrop: z inner radius, w inverse edge width
// in the ellipsoid's unit space; w = 0 preserves solid nebulae.
float4 Atmosphere : register(c106);
// Edge veins: x vein_emission, y pulse amplitude, z time * 2 pi * rate, w unused.
// Banks with a vortex use y bend, z extra light and w inverse reach instead.
float4 Veins : register(c107);
float4 ExclusionSkip : register(c108); // xyz camera-relative centre, w radius^2 (0 = none): the
float4 AlienVeins : register(c109); // rgb vein colour, w strength (nebula_alien.hlsl)
#if NEBULA_BANKS
float4 BankRimColour : register(c111); // yzw bank rim tint, x reserved for the alien style
#else
float4 AlienMore : register(c111); // x fraction of space that holds veins
#endif
float4 AlienShape : register(c110); // x 1 / vein cell (m), y sharpness, z stretch along the flow, w pulse phase
                                       // camera inside an exclusion zone's clear core
// The nebula's puff texture: x density weight, y colour weight, z 1 / tile (m), w 1 = bound;
// PuffTexUv: the shape's atlas rectangle (u0, v0, du, dv).
float4 PuffTex : register(c103);
float4 PuffTexUv : register(c104);
float4 PuffTexOffset : register(c105); // xyz texture drift offset, w rounded base-shape lobes

FFullscreenVertex VSMain(float3 Position : POSITION, float2 TexCoord : TEXCOORD0)
{
    return RPExFullscreenVS(Position, TexCoord);
}

// World (camera-relative) -> noise space: the zone's up axis compressed by the layer stretch,
// so the clouds flatten into decks.
float3 NebulaToNoise(float3 P)
{
    return P + NoiseSpace.xyz * (dot(P, NoiseSpace.xyz) * NoiseSpace.w);
}

// Base-shape cloud amount (no erosion) at a noise-space point: shadow rays and occlusion.
#if NEBULA_FACETED
// The tetrahedral field is baked once on the CPU. A single filtered lookup keeps
// the same faceted macro shape in view/shadow rays without overflowing SM3 registers.
sampler3D FacetedNoise : register(s3);
float4 NebulaFacetedNoise(float3 Q)
{
    return tex3Dlod(FacetedNoise, float4(Q, 0.0));
}
#endif

#if NEBULA_ICE
// Integer wave vectors make the folds periodic across the CPU's wrapped world coordinates.
// Noise bends the strata; a finer harmonic splits them into frost filaments. Both view and
// shadow rays use this same macro field, so the ice has volume and self-shadowing.
float2 NebulaIceField(float3 Pn, float4 Base)
{
    float3 Q = Pn * BaseNoise.w + BaseNoise.xyz;
    float Phase = dot(Q, float3(1.0, 1.0, 0.0)) * 6.2831853 +
                  (Base.r - 0.5) * 5.0 + (Base.a - 0.5) * 3.0;
    float Fold = saturate(1.0 - abs(sin(Phase)));
    float Fibre = saturate(1.0 - abs(sin(Phase * 4.0 + Base.b * 8.0)));
    return float2(lerp(Base.r, 0.20 + 0.64 * Fold * Fold, 0.9),
                  saturate(Fold * 0.9 + Fibre * Fibre * 0.25));
}
#endif

#if NEBULA_BADLANDS
// Lines RGB baked once into a periodic density field. View and shadow probes share
// one volume lookup; the original painted image is never drawn over the scene.
sampler3D LinesVolume : register(s3);
float4 NebulaLinesField(float3 Pn)
{
    return tex3Dlod(LinesVolume, float4(Pn * BaseNoise.w + BaseNoise.xyz, 0.0));
}
#endif

float NebulaBaseCloud(float3 Pn)
{
#if NEBULA_BADLANDS
    return NebulaCloudFromBase(NebulaLinesField(Pn).x, Shape.xy);
#elif NEBULA_ICE
    float4 Base = tex3Dlod(Noise, float4(Pn * BaseNoise.w + BaseNoise.xyz, 0.0));
    return NebulaCloudFromBase(NebulaIceField(Pn, Base).x, Shape.xy);
#elif NEBULA_FACETED
    float2 Base = NebulaFacetedNoise(Pn * BaseNoise.w + BaseNoise.xyz).rg;
    return NebulaCloudFromBase(saturate(Base.x + (Base.y - 0.5) * PuffTexOffset.w), Shape.xy);
#else
    float2 Base = tex3Dlod(Noise, float4(Pn * BaseNoise.w + BaseNoise.xyz, 0.0)).rg;
    return NebulaCloudFromBase(saturate(Base.x + (Base.y - 0.5) * PuffTexOffset.w), Shape.xy);
#endif
}

// One exclusion zone (centre + 1 / edge fraction, the three local rows, row 0's w the haze
// density scale inside it minus 1). Combine the exclusion masks before applying the cloud floor.
void NebulaExclusionZone(float3 P, float4 Centre, float4 Row0, float3 Row1, float3 Row2,
                         inout float Thin, inout float KeepClouds)
{
    float3 L = NebulaZoneLocal(P, Centre.xyz, Row0.xyz, Row1, Row2);
    float E = NebulaExclusionImmersion(L, Centre.w);
    Thin *= 1.0 + Row0.w * E;
    KeepClouds *= 1.0 - E;
}

// The medium at a camera-relative point P, T metres along the ray. Haze: 0..1 of the haze
// density; Cloud: 0..1 of the cloud density; ColourNoise: puff colour a/b blend; Warped: the
// warped noise-space point (the light probes start there); Local: P in the zone's unit space.
// ExRange: the ray's span through the exclusion zones' bounding spheres (x..y) and the number
// of zones to test there (z). DetailFade: 1 = full edge detail, 0 = its mean (far away).
// LodF: the level of detail (0..1); far away the coverage ramp widens about its middle
// (ShellMore.y): soft masses instead of hard-edged blotches.
// The nebula's puff texture projected through the cloud space on three planes (each tiled into
// the shape's atlas rectangle, inset half a percent against bleeding from its neighbours) and
// blended by the axis the sample leans to: rgb colour, a coverage.
float2 NebulaPuffTexture(float3 Pn)
{
    float3 Q = Pn * PuffTex.z + PuffTexOffset.xyz;
#if NEBULA_ICE
    // Mirrored tiles avoid seams in the non-tileable white_circle image. RGB only:
    // its sprite silhouette must never cut holes in the volume. Explicit mip 2
    // suppresses sub-step sparkle from the 2048px source at kilometre scales.
    float3 A = tex2Dlod(PuffTexture, float4(PuffTexUv.xy +
        (0.005 + 0.99 * abs(frac(Q.xy * 0.5) * 2.0 - 1.0)) * PuffTexUv.zw, 0, 2)).rgb;
    float3 B = tex2Dlod(PuffTexture, float4(PuffTexUv.xy +
        (0.005 + 0.99 * abs(frac(Q.yz * 0.5 + 0.25) * 2.0 - 1.0)) * PuffTexUv.zw, 0, 2)).rgb;
    float Frost = saturate((RPExLuminance((A + B) * 0.5) - 0.52) * 2.5);
    return float2(0.35 + 0.65 * Frost, Frost);
#else
    // Retain only coverage and brightness between texture fetches.
    float4 Tx = tex2Dlod(PuffTexture,
        float4(PuffTexUv.xy + (0.005 + 0.99 * frac(Q.xy)) * PuffTexUv.zw, 0.0, 0.0));
    float2 Result = float2(Tx.a, RPExLuminance(Tx.rgb));
    Tx = tex2Dlod(PuffTexture,
        float4(PuffTexUv.xy + (0.005 + 0.99 * frac(Q.yz + 0.5)) * PuffTexUv.zw, 0.0, 0.0));
    Result += float2(Tx.a, RPExLuminance(Tx.rgb));
    Tx = tex2Dlod(PuffTexture,
        float4(PuffTexUv.xy + (0.005 + 0.99 * frac(Q.zx + 0.25)) * PuffTexUv.zw, 0.0, 0.0));
    return (Result + float2(Tx.a, RPExLuminance(Tx.rgb))) * (1.0 / 3.0);
#endif
}

#if NEBULA_VEINS
// One vein sample at a noise-space point: the core of two crossed ridges (a tube), pulsing.
float NebulaVein(float3 W, float3 Flow)
{
    float3 Q = W * AlienShape.x;
    Q -= Flow * (dot(Q, Flow) * AlienShape.z);
    float N1 = tex3Dlod(Noise, float4(Q, 0.0)).g;
    float N2 = tex3Dlod(Noise, float4(Q * 1.13 + float3(0.37, 0.11, 0.73), 0.0)).b;
    float Tube = (1.0 - abs(N1 * 2.0 - 1.0)) * (1.0 - abs(N2 * 2.0 - 1.0));
    return pow(saturate((Tube - 0.75) * 4.0), AlienShape.y * 0.5) * (0.7 + 0.3 * sin(AlienShape.w + N1 * 12.566));
}
#endif

void NebulaMedium(float3 P, float T, float3 ExRange, float DetailFade, float LodF, float Dt,
                  out float Haze, out float Cloud, out float ColourNoise, out float3 Warped,
                  out float3 Local, out float Filaments)
{
    Filaments = 0.0;
    Haze = 0.0;
    Cloud = 0.0;
    ColourNoise = 0.5;
    Warped = float3(0.0, 0.0, 0.0);

    // The nebula zone: a core, a wide outer shell whose radius is displaced by low-frequency
    // noise (an irregular silhouette, big lobes) and over which the medium thins out, and a thin
    // haze halo beyond the surface. Inside the radius where the displacement cannot reach the
    // shell the profile is 1 and the noise lookup is skipped. Nothing beyond the halo's end
    // (Halo.x; the CPU sets it to 1 without a halo). Only the radius stays live through the
    // exclusion test (temp registers), the profile is evaluated after it.
    Local = NebulaZoneLocal(P, ZoneCentre.xyz, ZoneRow[0].xyz, ZoneRow[1].xyz, ZoneRow[2].xyz);
    float Qd = length(Local);
    [branch] if (Qd > Shell.z)
        Qd += Shell.y * (2.0 * tex3Dlod(Noise, float4(Local * ShellNoise.w + ShellNoise.xyz,
                                                       0.0)).a - 1.0);
    if (Qd >= Halo.x)
        return;

    // Exclusion zones: reduce the local density according to immersion. Only
    // where the ray runs through one of their bounding spheres.
    float Thin = 1.0;
    float KeepClouds = 1.0;
    // Unrolled (no dynamic array index: ps_3_0 has no relative constant addressing in pixel
    // shaders, a loop would select each array element with a cmp chain -- slower and short of
    // temp registers), zone 0 always, the rest only up to the last zone the ray crosses.
    if (T >= ExRange.x && T <= ExRange.y)
    {
        NebulaExclusionZone(P, ExclusionCentre[0], ExclusionRow0[0], ExclusionRow1[0].xyz,
                            ExclusionRow2[0].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 1.5)
            NebulaExclusionZone(P, ExclusionCentre[1], ExclusionRow0[1], ExclusionRow1[1].xyz,
                                ExclusionRow2[1].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 2.5)
            NebulaExclusionZone(P, ExclusionCentre[2], ExclusionRow0[2], ExclusionRow1[2].xyz,
                                ExclusionRow2[2].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 3.5)
            NebulaExclusionZone(P, ExclusionCentre[3], ExclusionRow0[3], ExclusionRow1[3].xyz,
                                ExclusionRow2[3].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 4.5)
            NebulaExclusionZone(P, ExclusionCentre[4], ExclusionRow0[4], ExclusionRow1[4].xyz,
                                ExclusionRow2[4].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 5.5)
            NebulaExclusionZone(P, ExclusionCentre[5], ExclusionRow0[5], ExclusionRow1[5].xyz,
                                ExclusionRow2[5].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 6.5)
            NebulaExclusionZone(P, ExclusionCentre[6], ExclusionRow0[6], ExclusionRow1[6].xyz,
                                ExclusionRow2[6].xyz, Thin, KeepClouds);
        [branch] if (ExRange.z > 7.5)
            NebulaExclusionZone(P, ExclusionCentre[7], ExclusionRow0[7], ExclusionRow1[7].xyz,
                                ExclusionRow2[7].xyz, Thin, KeepClouds);

        // A shared floor keeps overlapping exclusions from clearing the same cloud twice.
        KeepClouds += (1.0 - KeepClouds) * TargetSize.w;
        Thin = max(Thin, KeepClouds);
    }

    // The clear radius around the camera ([Fog] near).
    float ClearT = saturate(T * HazeEmission.w);
    float Clear = HazeEmission.w > 0.0 ? ClearT * ClearT * (3.0 - 2.0 * ClearT) : 1.0;
    float Outer;
    float Profile = NebulaShellProfile(Qd, Shell.x, ShellMore.x, Outer);
    Haze = max(Profile, NebulaHalo(Qd, Halo.x, Halo.y, Halo.z)) * Thin * Clear;
    // Reuse the clear-ramp temporary to stay within ps_3_0 register limits.
    ClearT = saturate((T - Atmosphere.x) * Atmosphere.y);
    Haze *= Atmosphere.y > 0.0 ? ClearT * ClearT * (3.0 - 2.0 * ClearT) : 1.0;
    // A world-anchored outer cloud shell, with no medium in the central cavity.
    // Reuse ClearT so the ps_3_0 march does not need another live temporary.
    ClearT = saturate((Qd - Atmosphere.z) * Atmosphere.w);
    ClearT = Atmosphere.w > 0.0 ? ClearT * ClearT * (3.0 - 2.0 * ClearT) : 1.0;
    Haze *= ClearT;
    Profile *= ClearT;
    // The halo holds no clouds: no warp / base lookups (the light probes start unwarped).
    float3 Pn = NebulaToNoise(P);
    Warped = Pn;
    if (Profile <= 0.0)
        return;

    // Domain warp (wisps, swirls), then the base shape cut by the coverage threshold. Across
    // the shell the threshold rises toward 1 (Outer^2 * Shell.w of the way: sparse puffs and
    // wisps near the surface, none beyond it), and far away the ramp widens about its middle
    // (LOD 0 = exactly NebulaCloudFromBase).
#if NEBULA_FIBRE
    float3 Warp = EdgeWarp(tex3Dlod(Noise, float4(Pn * WarpNoise.w + WarpNoise.xyz, 0.0)));
#elif NEBULA_RHEINLAND
    float3 Warp = RheinlandWarp(tex3Dlod(Noise, float4(Pn * WarpNoise.w + WarpNoise.xyz, 0.0)));
#elif NEBULA_BANKS
    float Current = 0;
    [branch] if (Veins.w > 0)
    {
        // Keep this sign so SM3 does not retain the local-zone offset
        // across the eight exclusion tests (32 temporary registers).
        float3 ToCentre = ZoneCentre.xyz - P;
        float3 V = ToCentre * Veins.w;
        float Pull = saturate(1 - dot(V,V));
        Pull *= Pull;
        Pn -= BankVortex(ToCentre,NoiseSpace.xyz,Pull * Veins.y);
        Current = Pull * Veins.z;
    }
    float3 Warp = BankWarp(tex3Dlod(Noise, float4(Pn * WarpNoise.w + WarpNoise.xyz, 0.0)));
#elif NEBULA_ICE
    // Only the low-frequency channels bend the ice. The 8/16-cell Worley channels
    // would crumple thin sheets below the ray step size and turn them into grain.
    float4 WarpSample = tex3Dlod(Noise, float4(Pn * WarpNoise.w + WarpNoise.xyz, 0.0));
    float3 Warp = float3(WarpSample.r, WarpSample.a, (WarpSample.r + WarpSample.a) * 0.5) - 0.5;
#elif NEBULA_FACETED
    float3 Warp = IceFlow(tex3Dlod(Noise, float4(Pn * WarpNoise.w + WarpNoise.xyz, 0.0)));
#else
    float3 Warp = tex3Dlod(Noise, float4(Pn * WarpNoise.w + WarpNoise.xyz, 0.0)).rgb - 0.5;
#endif
    Warped = Pn + Warp * ShapeMore.x;
#if NEBULA_FACETED
    float4 Base = NebulaFacetedNoise(Warped * BaseNoise.w + BaseNoise.xyz);
#elif NEBULA_BADLANDS
    float4 Base = NebulaLinesField(Warped);
#else
    float4 Base = tex3Dlod(Noise, float4(Warped * BaseNoise.w + BaseNoise.xyz, 0.0));
#endif
    ColourNoise = Base.a;
#if NEBULA_FIBRE
    float2 Threads = EdgeFilaments(Base, Warp, DetailFade, Dt * BaseNoise.w, Shape.w);
    float Opening = Threads.y * saturate(Veins.x);
    // Thin the mist locally. The march weights filament light by SigmaH,
    // so keep the original emission per metre when reducing that density.
    float Mist = 1.0 - 0.60 * Opening;
    Haze *= Mist;
    Filaments = Threads.x / Mist;
#elif NEBULA_RHEINLAND
    Filaments = RheinlandFilaments(Base, Shape.x) * DetailFade;
#elif NEBULA_BANKS
    Filaments = BankWisps(Base, Shape.x, Dt * BaseNoise.w);
    if (Veins.w > 0) Filaments += BankCurrent(Base,Dt * BaseNoise.w) * DetailFade;
    Filaments *= KeepClouds * (1.0 - Outer);
    Base.g = lerp(0.5, Base.g, saturate(1.8 - 52.0 * Dt * BaseNoise.w));
#endif
    // A second scale of rounded cellular lobes builds cumulus-like cloud shoulders.
    Base.r = saturate(Base.r + (Base.g - 0.5) * PuffTexOffset.w);
#if NEBULA_ICE
    float2 Ice = NebulaIceField(Warped, Base);
    Base.r = Ice.x;
    ColourNoise = Ice.y;
#endif
    float Rise = Outer * Outer * Shell.w * (1.0 - Shape.x);
    float C = saturate((Base.r - ShellMore.w - Rise) * (Shape.y / (1.0 + LodF * ShellMore.y)) + 0.5);
#if NEBULA_FIBRE
    float Fade = saturate((T - ShapeMore.y) * PuffColourB.w);
    Fade = Fade * Fade * (3.0 - 2.0 * Fade);
    Cloud = C * Profile * KeepClouds * Clear * Fade;
    [branch] if (Cloud > 0.0)
    {
        float4 Detail = tex3Dlod(Noise, float4(Warped * DetailNoise.w + DetailNoise.xyz, 0.0));
        float2 Bank = EdgeBanks(Base, Detail, C, Shape.z, DetailFade);
        Cloud = Bank.x * Profile * KeepClouds * Clear * Fade;
        ColourNoise = Bank.y;
        // Let the green cloud behind the fold show through its unlit parts.
        Cloud *= 1.0 - 0.82 * Opening * saturate(1.0 - 4.0 * Bank.y);
    }
#elif NEBULA_BANKS
    // Break the curls in the gaps as well as the faces of the larger banks.
    // Sample along the fold so the lobes follow the same flow as the rim.
    float Dust = 0.5;
    if (DetailFade > 0.0)
    {
        float3 Cell = Warped * DetailNoise.w + DetailNoise.xyz;
        Dust = lerp(Dust, tex3Dlod(Noise, float4(Cell, 0.0)).g, DetailFade);
    }
    float Knot = smoothstep(0.32, 0.62, Dust);
    Filaments *= (0.25 + 1.65 * Knot) * (1 + Current);
    C = NebulaErode(C, Dust.xx, Shape.z, Shape.w);
    ColourNoise = BankRim(C, Base.a, Knot) * (1 + Current);
    float NearFade = saturate((T - ShapeMore.y) * PuffColourB.w);
    NearFade = NearFade * NearFade * (3.0 - 2.0 * NearFade);
    Cloud = C * Profile * KeepClouds * NearFade * Clear;
#else
    if (C > 0.0)
    {
        // Only inside a cloud: the detail lookup that erodes its edges (far away blended
        // toward the detail's mean, so the edges do not shimmer once a texel is under a pixel).
        float2 Detail = float2(0.5, 0.5);
        if (DetailFade > 0.0)
            Detail = lerp(Detail, tex3Dlod(Noise, float4(Warped * DetailNoise.w + DetailNoise.xyz,
                                                          0.0)).gb, DetailFade);
        C = NebulaErode(C, Detail, Shape.z, Shape.w);
#if NEBULA_RHEINLAND
        ColourNoise = saturate(RheinlandRim(C, Base.a, Detail.x));
#elif NEBULA_FACETED
        ColourNoise = saturate(IceSeam(C, Base, Detail, DetailFade));
#endif
        // The clouds fade in over the [Clouds] near_fade_distance range, like retail's puffs.
        float NearFade = saturate((T - ShapeMore.y) * PuffColourB.w);
        if (HazeAlbedo.w > 0.5)
            NearFade = NearFade * NearFade * (3.0 - 2.0 * NearFade);
        Cloud = C * Profile * KeepClouds * NearFade * Clear;
    }
#endif
}

// The nearest hit of the ray on the opaque far spheres (FarSphere), 1e30 for none (a camera inside
// a sphere does not count).
float NebulaFarSphereHit(float3 Dir)
{
    float4 B = float4(dot(Dir, FarSphere[0].xyz), dot(Dir, FarSphere[1].xyz),
                      dot(Dir, FarSphere[2].xyz), dot(Dir, FarSphere[3].xyz));
    float4 Disc = B * B - float4(FarSphere[0].w, FarSphere[1].w, FarSphere[2].w, FarSphere[3].w);
    float4 Hit = B - sqrt(max(Disc, 0.0));
    Hit = (Disc >= 0.0) * (Hit > 0.0) > 0.0 ? Hit : 1.0e30;
    return min(min(Hit.x, Hit.y), min(Hit.z, Hit.w));
}

// How much of a scene pixel at view depth ViewZ is an asteroid fading out (AsteroidFade): its
// alpha there, 1 for everything that is not in the fade band.
float NebulaAsteroidKeep(float ViewZ)
{
    return ViewZ < AsteroidFade.z ? saturate((AsteroidFade.x - ViewZ) * AsteroidFade.y) : 1.0;
}

// The mean density of the shell / halo profile (without the displacement) a third and two thirds
// along [T0, T0 + Length] of the ray: the uniform haze integrated in closed form beyond the march.
float NebulaTailDensity(float3 Dir, float T0, float Length)
{
    float Outer;
    float Q1 = length(NebulaZoneLocal(Dir * (T0 + Length * 0.3333), ZoneCentre.xyz, ZoneRow[0].xyz,
                                      ZoneRow[1].xyz, ZoneRow[2].xyz));
    float Q2 = length(NebulaZoneLocal(Dir * (T0 + Length * 0.6667), ZoneCentre.xyz, ZoneRow[0].xyz,
                                      ZoneRow[1].xyz, ZoneRow[2].xyz));
    return 0.5 * (max(NebulaShellProfile(Q1, Shell.x, ShellMore.x, Outer),
                      NebulaHalo(Q1, Halo.x, Halo.y, Halo.z)) +
                  max(NebulaShellProfile(Q2, Shell.x, ShellMore.x, Outer),
                      NebulaHalo(Q2, Halo.x, Halo.y, Halo.z)));
}

#if NEBULA_POINT_LIGHTS
// A strike's emissive core: a Gaussian blob (LightMore.x = 1 / its radius^2) integrated across
// the ray, i.e. by the ray's closest approach to the light; LightMore.z its strength.
// PosSquared: the light's squared distance from the camera; LT: its distance along the ray.
float NebulaCoreGlow(float PosSquared, float LT)
{
    return exp(-max(PosSquared - LT * LT, 0.0) * LightMore.x) * LightMore.z;
}

// One lightning point light at the sample P = Dir * T. PointIn += the radiance it scatters
// here, before albedo: its core radiance x falloff (inverse square with a soft core,
// LightShape.x = core^2, windowed to 0 at the light radius, 1 / radius^2 in LightShape.y) x a
// near-isotropic Henyey-Greenstein phase (LightShape.z = 1 - g^2, LightExtra.z = 1 + g^2,
// LightExtra.w = 2 g) x the medium between light and sample, an optical depth estimate -- the
// haze plus the mean of the cloud here and at the strike (PosCloud.w), with bMidSample one
// base-shape sample halfway instead -- times the distance, scaled by LightShape.w, through the
// diffusion falloff 1 / (1 + tau) (multiple scattering carries the light much farther through
// a cloud than a shadow ray would).
// CoreIn += its emissive core when the light lies in this step's segment [SegStart, SegEnd).
// Everything is derived from ToLight (which changes per step): terms that depend only on the
// light and the ray would be hoisted out of the march by the compiler, one temp register each.
void NebulaPointLight(float4 PosCloud, float4 Colour, float3 P, float T, float3 Dir, float Cloud,
                      float SigmaH, float3 Warped, bool bMidSample, float SegStart, float SegEnd,
                      inout float3 PointIn, inout float3 CoreIn)
{
    float3 ToLight = PosCloud.xyz - P;
    float D2 = dot(ToLight, ToLight);
    float Window = saturate(1.0 - D2 * LightShape.y);
    [branch] if (Window > 0.0)
    {
        float InvD = rsqrt(max(D2, 1.0));
        float Along = dot(Dir, ToLight);
        float Fall = LightShape.x / (D2 + LightShape.x) * Window * Window;
        float PhaseDenom = max(LightExtra.z - LightExtra.w * (Along * InvD), 1.0e-4);
        float PointPhase = LightShape.z / (PhaseDenom * sqrt(PhaseDenom));
        float Between = 0.5 * (Cloud + PosCloud.w);
        [branch] if (bMidSample)
            Between = 0.25 * (Cloud + PosCloud.w) +
                      0.5 * NebulaBaseCloud(Warped + NebulaToNoise(ToLight) * 0.5);
        // Diffuse transport, not a shadow ray: light that multiply scatters through a dense
        // cloud falls off like 1 / (1 + tau) (diffusion through a conservative slab), not
        // exp(-tau) -- with cloud_density 12 exp would leave nothing a cloud cell away.
        float Tau = (SigmaH + Medium.y * Between) * (D2 * InvD) * LightShape.w;
        PointIn += Colour.rgb * (Fall * PointPhase / (1.0 + Tau));
        // The light's distance along the ray is T + Along, the ray's closest approach to it
        // D2 - Along^2.
        float LT = T + Along;
        [branch] if (LT >= SegStart && LT < SegEnd)
            CoreIn += Colour.rgb *
                      (exp(-max(D2 - Along * Along, 0.0) * LightMore.x) * LightMore.z);
    }
}

// The emissive core of a light beyond the marched part (TMarched) and in front of the scene /
// the zone exit (TFar).
void NebulaCoreBeyond(float4 PosCloud, float4 Colour, float3 Dir, float TMarched, float TFar,
                      inout float3 CoreIn)
{
    float LT = dot(Dir, PosCloud.xyz);
    [branch] if (LT >= TMarched && LT < TFar)
        CoreIn += Colour.rgb * NebulaCoreGlow(Colour.w, LT);
}
#endif

float4 PSRaymarch(float2 TexCoord : TEXCOORD0) : COLOR0
{
    // Outside the camera's viewport: nothing.
    float2 ViewUv = (TexCoord - ViewRect.xy) / ViewRect.zw;
    if (any(ViewUv < 0.0) || any(ViewUv > 1.0))
        return float4(0.0, 0.0, 0.0, 1.0);

    // The scene depth of the full-resolution texel this pixel stands for (the composite reads
    // the same one).
    float2 DepthUv = NebulaDepthSampleUv(TexCoord, ProjInv.zw);
    float Device = tex2Dlod(SceneDepth, float4(DepthUv, 0.0, 0.0)).r;
    // The local opaque pass only adds depth. Leave the first pass in the
    // target wherever the ray still ends in sky, including its original alpha.
    [branch] if (ZoneCentre.w < 0.0 && Device >= 1.0)
    {
        clip(-1.0);
        return 0.0;
    }

    // View ray: D3D view space (x right, y up, z forward) at z = 1, then into world axes
    // (the game's view looks down -z: world = x * Row0 + y * Row1 - Row2).
    float2 Ndc = float2(ViewUv.x * 2.0 - 1.0, 1.0 - ViewUv.y * 2.0);
    float2 ViewXY = Ndc * ProjInv.xy;
    float3 Dir = ViewXY.x * CamRow[0].xyz + ViewXY.y * CamRow[1].xyz - CamRow[2].xyz;
    float DirLength = length(Dir);
    Dir /= DirLength;

    // Where the ray runs: from the zone entry (the camera when inside) to the scene (sky =
    // depth 1.0 = unlimited; everything before the opaque scene: Exterior.w), the zone exit
    // and the march cap counted from the entry. "The zone" here is the halo's outer bound
    // (Halo.w: the displaced halo end), so the march covers the shell and the halo.
    // Opaque spheres drawn without depth (far planets) end the ray as well.
    bool bSceneDepth = Device < 1.0 && Exterior.w < 0.5;
    float SceneT = bSceneDepth ? RPExLinearDepth(Device, ProjZ) * DirLength : 1.0e30;
    SceneT = min(SceneT, NebulaFarSphereHit(Dir));
    float2 Span = NebulaZoneSpan(Dir, ZoneCentre.xyz, ZoneRow[0].xyz, ZoneRow[1].xyz,
                                 ZoneRow[2].xyz, Halo.w);
    float TStart = max(Span.x, 0.0);
    // Inside an exclusion zone's clear core: start at the core's wall (the bubble is clear).
    [branch] if (ExclusionSkip.w > 0.0)
    {
        float SkipB = dot(Dir, ExclusionSkip.xyz);
        float SkipD = SkipB * SkipB - (dot(ExclusionSkip.xyz, ExclusionSkip.xyz) - ExclusionSkip.w);
        TStart = max(TStart, SkipB + sqrt(max(SkipD, 0.0)));
    }
    if (Span.y <= TStart)
        return float4(0.0, 0.0, 0.0, 1.0);
    float TFar = min(Span.y, SceneT);
    float TEnd = min(TFar, TStart + March.y);
    if (TEnd <= TStart)
    {
        // The scene is in front of the zone -- unless it is an asteroid fading out: the medium
        // behind it is added after the (empty) march, as far as the asteroid lets it through.
        if (!bSceneDepth || NebulaAsteroidKeep(RPExLinearDepth(Device, ProjZ)) >= 1.0)
            return float4(0.0, 0.0, 0.0, 1.0);
        TFar = TStart;
        TEnd = TStart;
    }

    // Each 2x2 group covers four depths per segment (1,5 / 7,3 eighths).
    // PSComposite combines them at half-texel offsets on continuous surfaces.
    float2 Pixel = floor(TexCoord * TargetSize.xy);
    float Phase = 0.125 + frac(0.5 * (Pixel.x + Pixel.y)) + 0.5 * frac(0.5 * Pixel.y);
    float Jitter = NebulaInterleavedGradient(TexCoord * TargetSize.xy) * March.w + 0.5 * (1.0 - March.w);
    Jitter = lerp(Jitter, Phase, MacroShadow.z);

    // Level of detail by the distance to the zone entry (0 from inside).
#if NEBULA_FOUR_SHADOWS
    // The camera is strictly inside the ray bound. All rays enter at zero.
    float LodF = 0.0;
#else
    float LodF = saturate((max(Span.x, 0.0) - Lod.x) * Lod.y); // the real zone entry, not the exclusion skip
    bool bHalfShadow = LodF >= Lod.w;
    // The large-scale haze shadow toward the key light, faded in with the entry distance (0
    // from inside, where the owner-tuned look has none).
    float MacroWeight = saturate(max(Span.x, 0.0) * Budget.w);
#endif

    // The ray's span through the exclusion zones' bounding spheres (nearest first): the
    // exclusion loop runs only there and only over the zones up to the last one hit.
    float3 ExRange = float3(1.0e30, -1.0e30, 0.0);
    [loop] for (int Ex = 0; Ex < NEBULA_MAX_EXCLUSIONS; ++Ex)
    {
        if (Ex >= Misc.x)
            break;
        float3 C = ExclusionCentre[Ex].xyz;
        float R = ExclusionRow1[Ex].w;
        float B = dot(Dir, C);
        float Disc = B * B - (dot(C, C) - R * R);
        if (Disc >= 0.0)
        {
            float Root = sqrt(Disc);
            ExRange.x = min(ExRange.x, B - Root);
            ExRange.y = max(ExRange.y, B + Root);
            ExRange.z = Ex + 1.0;
        }
    }

#if NEBULA_POINT_LIGHTS
    // Each light already rejects samples outside its radius in NebulaPointLight.
    // Avoid keeping an additional per-ray light-sphere interval live through the march;
    // those registers are needed by textured cloud samples on ps_3_0.
#endif

    // Step count: the LOD fraction, then capped so the executed instructions stay under the
    // device's limit with the exclusion zones this ray has to test (the per-light cost is in
    // Budget.x).
    float Steps = floor(March.x * lerp(1.0, Lod.z, LodF) + 0.5);
#if !NEBULA_FOUR_SHADOWS
    // Keep the last interval fractional during the exterior fade. NextT clamps
    // it to the ray exit, so crossing an integer never moves the entire grid.
    if (Exterior.x < 1.0 && LodF == 0.0)
        Steps = March.x;
#endif
    float StepBudget = Budget.z;
#if NEBULA_FIBRE
    // Include the second, shorter integration in the SM3 instruction cap.
    StepBudget -= 68.0 * EdgeCrestSteps;
#endif
    Steps = max(min(Steps, floor(StepBudget / (Budget.x + Budget.y * ExRange.z))), 1.0);
    if (TEnd <= TStart)
        Steps = 0.0;

    // Per-pixel light terms (the angle to the key light is the same along the whole ray): the
    // single-scattering phase and two multiple-scattering octaves (weaker, wider).
    float CosKey = dot(Dir, KeyDir.xyz);
    float G1 = Scatter.z;
    float G2 = Scatter.z * Scatter.z;
    float Phase0 = NebulaPhaseDual(CosKey, KeyDir.w, KeyColour.w, KeyDirNoise.w);
    float Phase1 = Scatter.x * NebulaPhaseDual(CosKey, KeyDir.w * G1, KeyColour.w * G1, KeyDirNoise.w);
    float Phase2 = Scatter.x * Scatter.x *
                   NebulaPhaseDual(CosKey, KeyDir.w * G2, KeyColour.w * G2, KeyDirNoise.w);
    float Ext1 = Scatter.y;
    float Ext2 = Scatter.w;
    // Powder (dark, unlit-looking edges) mostly when looking away from the light.
    float PowderMix = CloudEmission.w * saturate(0.5 - 0.5 * CosKey);
    bool bKey = dot(KeyColour.rgb, float3(1.0, 1.0, 1.0)) > 0.0;

    float3 Light = float3(0.0, 0.0, 0.0);
#if NEBULA_RHEINLAND || NEBULA_FIBRE
    float FilamentLight = 0.0;
#endif
#if NEBULA_RHEINLAND
    float BrownDust = 0.0;
#endif
    float Transmittance = 1.0;
    float ShadowSum = 0.0;
    float ShadowCount = 0.0;
    // Debug views 1 and 2 accumulate in Light instead (fewer live registers): x the clouds'
    // optical depth along the ray, y the visible-weighted shadow, z its weight.
    float PrevT = TStart;
    float SpanLength = TEnd - TStart;
#if NEBULA_FACETED
    // The bright ice folds nearest the camera were crossing several ray
    // intervals as a single moving band. Borrow samples from the hazy tail.
    // Short rays ending on local hulls already have enough samples.
    float IceFocus = Exterior.x * (1.0 - LodF) * smoothstep(0.35, 1.0, SpanLength / March.y);
#endif
    // [fastopt]: without it the June 2010 HLSL compiler (d3dx9_43, what RP9 compiles with)
    // spends minutes on this loop.
    [fastopt] [loop] for (int Step = 0; Step < NEBULA_MAX_STEPS; ++Step)
    {
        if (Step >= Steps || Transmittance < 0.01)
            break;
        // Steps crowd toward the entry (distribution > 1); the sample sits inside its
        // segment at the jittered fraction.
#if NEBULA_FACETED
        float U = saturate((Step + 1.0) / Steps);
        float IceU = saturate(U * lerp(1.0, U * U * U, 0.5 * IceFocus));
        float IceDepth = pow(IceU, March.z);
        float NextT = TStart + SpanLength * IceDepth;
#elif NEBULA_FIBRE
        // Spend more of the existing samples in the first few kilometres.
        float U = saturate((Step + 1.0) / Steps);
        float Front = U * lerp(1.0, U * U * U * U * U, 0.47 * Exterior.x);
        float NextT = TStart + SpanLength * pow(saturate(Front), March.z);
#else
        float NextT = TStart + SpanLength * pow(saturate((Step + 1.0) / Steps), March.z);
#endif
        float Dt = NextT - PrevT;
        float T = lerp(PrevT, NextT, Jitter);
        PrevT = NextT;
        float3 P = Dir * T;

        // Edge detail fade (LOD only): once a detail texel is smaller than the pixel footprint
        // or half the step; and with the LOD toward the base shape (ShellMore.z).
        float DetailFade = (1.0 - LodF * (1.0 - saturate(2.0 - max(T * Exterior.y, 0.5 * Dt) * Exterior.z))) *
                           (1.0 - LodF * ShellMore.z);

#if NEBULA_FACETED
        // Keep the original detail footprint at this depth. The slope of
        // u^p is p * u^p / u. IceU is positive even on the first step.
        float IceDt = (SpanLength * March.z / Steps) * (IceDepth / IceU);
        DetailFade *= saturate(2.0 - 0.6 * IceDt * Exterior.z);
#elif NEBULA_BANKS
        // The dust uses the coarser of the two Worley channels.
        DetailFade *= saturate(2.0 - 0.43 * Dt * Exterior.z);
#elif NEBULA_RHEINLAND
        // Inside a field LodF is zero even when the ray step spans several
        // detail texels. Fade those frequencies before they reach the rim.
        DetailFade *= saturate(2.0 - 0.6 * Dt * Exterior.z);
#elif NEBULA_FIBRE
        DetailFade *= saturate(2.0 - 0.56 * Dt * Exterior.z);
#endif
        float Haze;
        float Cloud;
        float ColourNoise;
        float3 Warped;
        float3 Local;
        float Filaments;
        NebulaMedium(P, T, ExRange, DetailFade, LodF, Dt, Haze, Cloud, ColourNoise, Warped, Local, Filaments);
#if NEBULA_FIBRE
        // Keep a round secondary layer inside the stretched folds. Both
        // scales use full 3D coordinates relative to the nebula centre.
        float Veil = 1.0;
        float Relief = DetailFade * saturate(1.56 - 77.0 * Dt * BaseNoise.w);
        [branch] if (Cloud > 0.0 && Relief > 0.0)
        {
            float3 Cell = (P - ZoneCentre.xyz) * (EdgeClumpScale * BaseNoise.w) + ShellNoise.xyz;
            float4 Clump = tex3Dlod(Noise, float4(Cell, 0.0));
            float3 Fold = Cell * float3(1.38, 2.13, 1.55) + 0.126 * (Clump.aar - 0.5);
            float4 Dust = tex3Dlod(Noise, float4(Fold, 0.0));
            float Grain = dot(Dust, float4(0.49, 0.31, 0.047, 0.153));
            float3 Bank = EdgeBillows(Clump, Grain, Relief);
            Cloud *= lerp(1.0, Bank.x, Relief);
            Veil = lerp(1.0, Bank.y, Relief * saturate(6.0 * Cloud));
            // Break the brightest rims with smaller pockets of cold gas.
            float Cold = smoothstep(0.245, 0.715, Dust.a + 0.32 * (Dust.g - 0.5));
            float Rim = Bank.z * (1.0 + (0.78 - 1.56 * Cold) * Relief);
            ColourNoise = lerp(ColourNoise, saturate((0.55 * ColourNoise + 0.014) * Rim), Relief);
        }
        // Coarse steps miss the pockets that darken each fold. Match their
        // average shading as detail fades on lower quality settings.
        ColourNoise *= lerp(0.28, 1.0, Relief);
#endif
#if !NEBULA_FOUR_SHADOWS && !NEBULA_FIBRE && !NEBULA_BANKS
        if (Cloud > 0.0 && PuffTex.w > 0.5 && DetailFade > 0.0)
        {
            // The retail puff's own shape and shading inside the cloud masses: its coverage
            // carves the density, its brightness moves the colour between puff_colora / _colorb.
            float2 Tx = NebulaPuffTexture(Warped);
            float Cover = saturate(Tx.x * 1.6);
            Cloud *= lerp(1.0, Cover, PuffTex.x * DetailFade);
            ColourNoise = lerp(ColourNoise, saturate(Tx.y), PuffTex.y * DetailFade);
        }
#endif
        // Fade distant clouds before the march cap; do not use the scene-depth endpoint,
        // which would incorrectly remove cloud fog in front of an opaque object.
        if (MacroShadow.y > 0.0)
        {
            float FarFade = saturate((TStart + March.y - T) * MacroShadow.y);
            Cloud *= FarFade * FarFade * (3.0 - 2.0 * FarFade);
        }
        float SigmaH = Medium.x * Haze;
        float SigmaC = Medium.y * Cloud;
        float Sigma = SigmaH + SigmaC;

        if (Sigma > 0.0)
        {
#if NEBULA_POINT_LIGHTS
            // Lightning (NebulaPointLight): the lights' in-scattered radiance, weighted by the
            // haze / cloud albedo like the rest (added to Radiance below), and the emissive
            // cores of lights inside this step's segment, seen through the medium up to it.
            // Before the key-light part, so only PointRadiance stays live through it (ps_3_0
            // has 32 temp registers).
            float3 PointRadiance = float3(0.0, 0.0, 0.0);
            [branch] if (Misc.y > 0.5)
            {
                float3 PointIn = float3(0.0, 0.0, 0.0);
                float3 CoreIn = float3(0.0, 0.0, 0.0);
                float SegStart = PrevT - Dt;
                bool bMid = LightMore.w > 0.5 && !bHalfShadow;
                NebulaPointLight(LightPos[0], LightColour[0], P, T, Dir, Cloud, SigmaH, Warped,
                                 bMid, SegStart, PrevT, PointIn, CoreIn);
                [branch] if (Misc.y > 1.5)
                {
                    NebulaPointLight(LightPos[1], LightColour[1], P, T, Dir, Cloud, SigmaH,
                                     Warped, bMid, SegStart, PrevT, PointIn, CoreIn);
                    [branch] if (Misc.y > 2.5)
                    {
                        NebulaPointLight(LightPos[2], LightColour[2], P, T, Dir, Cloud, SigmaH,
                                         Warped, bMid, SegStart, PrevT, PointIn, CoreIn);
                        [branch] if (Misc.y > 3.5)
                            NebulaPointLight(LightPos[3], LightColour[3], P, T, Dir, Cloud,
                                             SigmaH, Warped, bMid, SegStart, PrevT, PointIn,
                                             CoreIn);
                    }
                }
                float3 LightAlbedo = PuffColourA.rgb + PuffColourDelta.rgb * ColourNoise;
                PointRadiance = PointIn * ((SigmaH * LightMore.y) * HazeAlbedo.rgb +
                                           SigmaC * LightAlbedo) / Sigma;
                Light += CoreIn * lerp(Transmittance, 1.0, LightExtra.x);
            }
#endif

            // Key-light shadow: optical depth of the base-shape clouds toward the light, in
            // exponentially growing steps (the weights carry sigma, density and length); far
            // away the pair-merged half set. A zero weight ends the set (shadow_steps below the
            // maximum: the unused samples were fetched for nothing). A cheaper set for haze-only
            // samples does not fit ps_3_0's temp registers.
            float Tau = 0.0;
            if (bKey)
            {
#if NEBULA_FOUR_SHADOWS
                // Fixed indices avoid dynamic addressing. Keep each accumulation in order.
                [unroll] for (int Shadow = 0; Shadow < 4; ++Shadow)
                {
                    float4 Probe = ShadowStep[Shadow];
                    [branch] if (Probe.y > 0.0)
                        Tau += NebulaBaseCloud(Warped + KeyDirNoise.xyz * Probe.x) * Probe.y;
                }
#else
                // Edge uses one shadow step. Keep the full set there to leave
                // ps_3_0 registers for its high-frequency crest integral.
#if !NEBULA_FIBRE
                if (bHalfShadow)
                {
                    [loop] for (int Half = 0; Half < NEBULA_SHADOW_STEPS_HALF; ++Half)
                    {
                        float4 HalfSample = ShadowStepHalf[Half];
                        if (HalfSample.y <= 0.0)
                            break;
                        Tau += NebulaBaseCloud(Warped + KeyDirNoise.xyz * HalfSample.x) *
                               HalfSample.y;
                    }
                }
                else
#endif
                {
                    [loop] for (int Shadow = 0; Shadow < NEBULA_SHADOW_STEPS; ++Shadow)
                    {
                        float4 ShadowSample = ShadowStep[Shadow];
                        if (ShadowSample.y <= 0.0)
                            break;
                        Tau += NebulaBaseCloud(Warped + KeyDirNoise.xyz * ShadowSample.x) *
                               ShadowSample.y;
                    }
                }
                // From outside: the haze between the sample and the zone surface toward the
                // light (the sun side lit, the far side darker); none in the halo (outside the
                // surface the exit would be meaningless).
                [branch] if (MacroWeight > 0.0)
                {
                    float LB = dot(Local, KeyLocal.xyz);
                    float LC = dot(Local, Local) - 1.0;
                    float Exit = (-LB + sqrt(max(LB * LB - KeyLocal.w * LC, 0.0))) / KeyLocal.w;
                    Tau += MacroShadow.x * (LC < 0.0 ? max(Exit, 0.0) : 0.0) * MacroWeight;
                }
#endif
            }
            float ShadowT = exp(-Tau);
            ShadowSum += ShadowT;
            ShadowCount += 1.0;
            // Ambient occlusion: the cloud one probe step up the zone's axis (dark undersides).
            // ao_strength 0 skips the probe (one noise fetch per step).
            float Occlusion = 1.0;
            [branch] if (Ambient.w > 0.0)
                Occlusion = exp(-NebulaBaseCloud(Warped + AoStep.xyz) * Ambient.w);

            float3 Key = KeyColour.rgb;
#if NEBULA_BANKS
            // The folded banks use one scattering octave to keep room for
            // both the curls and the four lightning lights on ps_3_0.
            float KeyTerm = Phase0 * ShadowT + Phase1 * exp(-Tau * Ext1);
#else
            float KeyTerm = Phase0 * ShadowT + Phase1 * exp(-Tau * Ext1) + Phase2 * exp(-Tau * Ext2);
#endif
            float Powder = lerp(1.0, 1.0 - exp(-Cloud * PuffColourA.w), PowderMix);
            float3 Albedo = PuffColourA.rgb + PuffColourDelta.rgb * ColourNoise;
#if NEBULA_FACETED
            // Blue absorption in the ice, milky light escaping at the creases.
            float3 Face = float3(0.52, 0.65, 1.17);
            float3 Seam = float3(1.21, 1.02, 1.44) * (Veins.x * ColourNoise);
            float3 CloudRadiance = Albedo * Face * (Key * (KeyTerm * Powder) + Ambient.rgb * Occlusion)
                                 + CloudEmission.rgb * (Face + Seam);
            float3 HazeRadiance = HazeAlbedo.rgb * (Key * (Phase0 * ShadowT) + Ambient.rgb * Occlusion)
                                + HazeEmission.rgb;
#elif NEBULA_FIBRE
            // Dark green interiors and mint highlights. Local albedo and fog
            // colour remain authored per nebula.
            float3 Rim = float3(0.59, 1.0, 0.55 + 0.36 * ColourNoise) * (Veins.x * ColourNoise);
            float3 CloudRadiance = Albedo * (Key * (KeyTerm * Powder) + Ambient.rgb * Occlusion) +
                                   CloudEmission.rgb * (0.18 * Veil + Rim);
            float3 HazeRadiance = HazeAlbedo.rgb * (Key * (Phase0 * ShadowT) + Ambient.rgb * Occlusion) +
                                  CloudEmission.rgb * (0.47 * Veil);
#elif NEBULA_BANKS
            // Integrate the curls with the thin gas, including in front of
            // geometry. Neither a shell nor an exclusion creates a bright rim.
            float3 Rim = CloudEmission.rgb * BankRimColour.yzw * Veins.x;
            float3 CloudRadiance = Albedo * (Key * (KeyTerm * Powder) + Ambient.rgb * Occlusion)
                                 + CloudEmission.rgb * 0.53 + Rim * ColourNoise;
            float3 HazeRadiance = HazeAlbedo.rgb * (Key * (Phase0 * ShadowT) + Ambient.rgb * Occlusion)
                                + HazeEmission.rgb + Rim * (0.55 * Filaments);
#elif NEBULA_RHEINLAND
            // Dust absorbs light in the core. Copper at the edge turns gold where
            // the line of sight follows a fold. The local cloud tint lights the dust.
            float3 Rim = float3(1.0, 1.05, 0.74) * (Veins.x * ColourNoise);
            float3 Dust = lerp(CloudEmission.rgb, Albedo, 0.35);
            float3 CloudRadiance = Dust * (Key * (KeyTerm * Powder) + Ambient.rgb * Occlusion) +
                                   CloudEmission.rgb * (0.68 + Rim);
            float3 HazeRadiance = HazeAlbedo.rgb * (Key * (Phase0 * ShadowT) + Ambient.rgb * Occlusion) +
                                  HazeEmission.r * float3(0.52, 0.93, 1.0);
#else
            float VeinGlow = 4.0 * Cloud * (1.0 - Cloud);
#if NEBULA_ICE
            VeinGlow *= pow(saturate(ColourNoise), 3.0);
#endif
            float3 CloudRadiance = Albedo * (Key * (KeyTerm * Powder) + Ambient.rgb * Occlusion) +
                                   CloudEmission.rgb * (1.0 + Veins.x * VeinGlow *
                                   (1.0 + Veins.y * sin(Veins.z + ColourNoise * 6.2832)));
            float3 HazeRadiance = HazeAlbedo.rgb * (Key * (Phase0 * ShadowT) + Ambient.rgb * Occlusion) +
                                  HazeEmission.rgb;
#endif
            float3 Radiance = (SigmaH * HazeRadiance + SigmaC * CloudRadiance) / Sigma;
#if NEBULA_POINT_LIGHTS
            Radiance += PointRadiance;
#endif

            // Energy-conserving step: the fraction absorbed here is replaced by the radiance.
            float Alpha = 1.0 - exp(-Sigma * Dt);
            [branch] if (Medium.w > 0.5)
                Light += float3(SigmaC * Dt, Transmittance * Alpha * ShadowT, Transmittance * Alpha);
            else
                Light += Transmittance * Alpha * Radiance;
#if NEBULA_RHEINLAND || NEBULA_FIBRE
            FilamentLight += Transmittance * Alpha * (SigmaH * Filaments / Sigma);
#endif
#if NEBULA_RHEINLAND
            // Integrate brown knots even where the bank has no lit rim.
            float Relief = saturate(1.75 - 52.0 * Dt * BaseNoise.w);
            float Knot = 0.76;
            [branch] if (Cloud > 0.0 && Relief > 0.0)
            {
                float3 Cell = (P - ZoneCentre.xyz) * BaseNoise.w * 3.8 + ShellNoise.xyz;
                float4 Clumps = tex3Dlod(Noise, float4(Cell, 0.0));
                // Retain full relief only in dense dust. Thin folds must not
                // flicker between a bright rim and a dark knot in flight.
                float Strength = Relief * saturate(1.6 * Cloud);
                Knot = lerp(Knot, 0.58 + 0.42 * RheinlandDust(Clumps, Relief), Strength);
            }
            BrownDust += Transmittance * Alpha * (SigmaC / Sigma) * Knot;
#endif
            Transmittance *= 1.0 - Alpha;
#if NEBULA_VEINS
            // Veins: two noise ridges (each a sheet) crossed into tubes, read with the coordinates
            // squeezed along the local flow so they run long and bend with it; pure glow (they do
            // not absorb), pulsing slowly along their length, only inside the nebula.
            [branch] if (Medium.w < 0.5 && DetailFade > 0.0)
            {
                float4 FlowSample = tex3Dlod(Noise, float4(Warped * WarpNoise.w + WarpNoise.xyz, 0.0));
                float3 Flow = normalize(FlowSample.rgb - 0.5 + float3(1.0e-4, 0.0, 0.0));
                // Sparseness: the flow sample's own coarse channel keeps veins only in AlienMore.x of
                // space (fewer veins, not thinner ones).
                float Keep = smoothstep(1.0 - AlienMore.x - 0.06, 1.0 - AlienMore.x + 0.06, FlowSample.a);
                // At the middle of the step, not the jittered sample: neighbouring pixels read the thin
                // tubes at the same depths, so they do not sparkle.
                float Vein = NebulaVein(Warped + NebulaToNoise(Dir) * (PrevT - 0.5 * Dt - T), Flow);
                // Only the nearest few cells: far along the ray thousands of veins would sum into a flat glow.
                Vein *= Keep * saturate(1.0 - T * AlienShape.x * 0.33);
                Light += Transmittance * AlienVeins.rgb * (AlienVeins.w * Vein * Dt * 0.01 *
                         saturate(Haze * 4.0 + Cloud) * DetailFade);
            }
#endif
        }
    }

    if (Medium.w > 1.5)
        return float4((Light.z > 0.0 ? Light.y / Light.z : 1.0).xxx, 0.0);
    if (Medium.w > 0.5)
        return float4((1.0 - exp(-Light.x)).xxx, 0.0);

#if NEBULA_FIBRE
    // Shade only the light scattered by the gas. Keep the transparency and
    // the separate cyan filaments intact.
    float Scale = EdgeClumpScale * BaseNoise.w;
    [branch] if (TStart * Scale < EdgeCrestFar && TEnd * Scale > EdgeCrestNear && Exterior.x > 0.0)
    {
        float Crests = EdgeCrests(Noise, ShellNoise.xyz - ZoneCentre.xyz * Scale,
                                  Dir, TStart * Scale, TEnd * Scale);
        Light *= max(0.28, 1.0 + 1.85 * Crests * Exterior.x * (1.0 - Transmittance));
    }
    float Hollow = 1.0 - smoothstep(0.18, 0.62, Light.g);
    Light += float3(0.13, 0.36, 0.39) * (Veins.x * FilamentLight * Hollow);
#elif NEBULA_RHEINLAND
    // Keep green filaments independent of the dust and its golden edge.
    float Hollow = 1.0 - smoothstep(0.18, 0.58, Light.r);
    Light = RheinlandGold(Light, BrownDust, SpanLength * BaseNoise.w / max(Steps, 1.0));
    Light += float3(1.05, 5.2, 3.2) * (HazeEmission.r * FilamentLight * Hollow);
#endif
#if NEBULA_POINT_LIGHTS
    // Emissive cores of the lights beyond the marched part (past the march cap or an early
    // exit), in front of the scene, seen through what was marched.
    {
        float3 CoreIn = float3(0.0, 0.0, 0.0);
        NebulaCoreBeyond(LightPos[0], LightColour[0], Dir, PrevT, TFar, CoreIn);
        NebulaCoreBeyond(LightPos[1], LightColour[1], Dir, PrevT, TFar, CoreIn);
        NebulaCoreBeyond(LightPos[2], LightColour[2], Dir, PrevT, TFar, CoreIn);
        NebulaCoreBeyond(LightPos[3], LightColour[3], Dir, PrevT, TFar, CoreIn);
        Light += CoreIn * lerp(Transmittance, 1.0, LightExtra.x);
    }
#endif

    // Beyond the march cap the haze goes on to the halo's end (or the scene): integrated in
    // closed form as uniform haze, its density the mean of the shell / halo profile (without
    // the displacement) a third and two thirds along the rest -- a ray through the thin outer
    // layers stays thin -- lit with the mean shadow of the marched part.
    float MeanShadow = ShadowCount > 0.0 ? ShadowSum / ShadowCount : 1.0;
    float3 TailRadiance = HazeAlbedo.rgb * (KeyColour.rgb * (Phase0 * MeanShadow) + Ambient.rgb);
#if NEBULA_FIBRE
    // Edge uses the banks' steady emission for the diffuse haze too. The
    // retail background flash in c19 would illuminate the whole volume.
    TailRadiance += CloudEmission.rgb;
#else
    TailRadiance += HazeEmission.rgb;
#endif
    float TLoop = Transmittance;
    float TailSigma = 0.0;
    if (ShapeMore.w > 0.5 && TFar > TEnd && Transmittance >= 0.01)
    {
        float TailLength = min(TFar - TEnd, 1.0e7);
        TailSigma = Medium.x * NebulaTailDensity(Dir, TEnd, TailLength);
        float TailAlpha = 1.0 - exp(-TailSigma * TailLength);
        Light += Transmittance * TailAlpha * TailRadiance;
        Transmittance *= 1.0 - TailAlpha;
    }

    // The transmittance up to each star (StarDistance): 1 in front of the zone entry; inside the
    // marched part an estimate with the extinction spread evenly over it (recording it per step
    // would need a temp register the march does not have); beyond it the tail's closed form (all
    // of it when the star lies beyond the scene or the zone exit).
    float3 TProbe = exp(log(max(TLoop, 1.0e-6)) *
                        saturate((StarDistance.xyz - TStart) / max(PrevT - TStart, 1.0e-3)));
    TProbe = StarDistance.xyz > PrevT
                 ? TLoop * exp(-TailSigma * clamp(StarDistance.xyz - TEnd, 0.0, max(TFar - TEnd, 0.0)))
                 : TProbe;

    // An asteroid fading out at the end of the extended spawn distance wrote its depth with a
    // fraction Keep (its alpha) of its colour: the march stopped there, but 1 - Keep of the pixel
    // is the scene behind it. The haze behind it, out to the zone exit, is added for that part
    // (in closed form like the tail), so a fading asteroid does not cut its silhouette out of the
    // nebula behind it.
    if (bSceneDepth)
    {
        float Keep = NebulaAsteroidKeep(RPExLinearDepth(tex2Dlod(SceneDepth, float4(NebulaDepthSampleUv(TexCoord, ProjInv.zw),
                                                                                   0.0, 0.0)).r,
                                                        ProjZ));
        float2 SpanAll = NebulaZoneSpan(Dir, ZoneCentre.xyz, ZoneRow[0].xyz, ZoneRow[1].xyz,
                                        ZoneRow[2].xyz, Halo.w);
        float BehindStart = max(TFar, TStart);
        float BehindLength = min(SpanAll.y - BehindStart, 1.0e7);
        if (Keep < 1.0 && BehindLength > 0.0)
        {
            float BehindAlpha = (1.0 - exp(-Medium.x * BehindLength *
                                           NebulaTailDensity(Dir, BehindStart, BehindLength))) *
                                (1.0 - Keep);
            Light += Transmittance * BehindAlpha * TailRadiance;
            Transmittance *= 1.0 - BehindAlpha;
        }
    }

    // Star glows (additive, no depth): where a glow is most of the scene the pixel takes the
    // transmittance up to the star instead of the whole ray's, so a star in front of (or inside)
    // the nebula stays visible. W: the glow's weight, falling from StarWeight at its centre to 0
    // at its radius (the offset measured in the sprite's plane).
    {
        float3 Along = float3(dot(Dir, StarGlow[0].xyz), dot(Dir, StarGlow[1].xyz),
                              dot(Dir, StarGlow[2].xyz));
        float3 Dist = StarDistance.xyz;
        float3 Offset = sqrt(max(Dist * Dist - Along * Along, 0.0)) * Dist / max(Along, 1.0e-3 * Dist);
        float3 W = Along > 0.0
                       ? saturate((1.0 - Offset * float3(StarGlow[0].w, StarGlow[1].w, StarGlow[2].w)) *
                                  StarWeight.xyz)
                       : 0.0;
        float3 TStar = lerp(Transmittance.xxx, max(TProbe, Transmittance), W);
        Transmittance = max(max(TStar.x, TStar.y), TStar.z);
    }

#if NEBULA_FIBRE
    // The local fog emission and ambient light set the brightness of the
    // whole bank, including the cyan threads. Keep full strength from
    // quarter intensity up, with a small glow even in unlit pockets.
    float FieldLight = dot(CloudEmission.rgb + Ambient.rgb, float3(0.2126, 0.7152, 0.0722));
    Light *= lerp(0.20, 1.0, saturate(4.0 * FieldLight));
#endif

    // Exterior fade-out toward exterior_max_distance (1 when inside or near).
    if (Exterior.x < 1.0)
    {
        Light *= Exterior.x;
        Transmittance = lerp(1.0, Transmittance, Exterior.x);
    }

    // 8-bit target: tonemap here (the composite then passes it through).
    if (Misc.z > 0.5)
        Light = RPExTonemap(Light * Misc.w, Misc.z, TargetSize.z);
    return float4(Light, Transmittance);
}
