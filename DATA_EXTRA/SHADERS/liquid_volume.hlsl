#include "common.hlsli"

// Optional spherical interior of a VisEffect. Coordinates follow the hardpoint.
sampler2D Scene : register(s0);
sampler2D Depth : register(s1);
sampler3D NoiseMap : register(s2);
float4 EyeTime : register(c0);
float4 Right : register(c1);
float4 Up : register(c2);
float4 Forward : register(c3);
float4 ProjectionZ : register(c4);
float4 Viewport : register(c5);
float4 Projection : register(c6); // inverse XY scales, depth offset and span
float4 Sphere : register(c7);     // radius, visibility, sample count
float4 Liquid : register(c8);     // scattering colour, optical depth per radius
float4 Accent : register(c9);     // colour and brightness of focused light
float4 Optics : register(c10);    // index, turbulence, dispersion, focus
float4 Noise : register(c11);
float4 Flow : register(c12);

FFullscreenVertex VSMain(float3 Position : POSITION, float2 UV : TEXCOORD0)
{
    return RPExFullscreenVS(Position, UV);
}

float ViewZ(float2 UV)
{
    float Z = (tex2Dlod(Depth, float4(UV,0,0)).r - Projection.z) / Projection.w;
    return RPExLinearDepth(saturate(Z), ProjectionZ);
}

float3 Current(float3 P)
{
    float S,C;
    sincos(Flow.y * EyeTime.w + P.y * Flow.z, S,C);
    P.xz = float2(C*P.x - S*P.z, S*P.x + C*P.z);
    P.y -= Flow.x * EyeTime.w;
    return P / Noise.x;
}

float4 PSMain(FFullscreenVertex In) : COLOR0
{
    float2 UV = In.TexCoord;
    float2 ClipXY = (UV * float2(2,-2) + float2(-1,1) - Viewport.zw) / Viewport.xy;
    clip(1 - abs(ClipXY));
    float2 XY = ClipXY * Projection.xy;
    float3 Ray = Forward.xyz + XY.x * Right.xyz + XY.y * Up.xyz;
    float Scale = length(Ray);
    Ray /= Scale;

    float3 Eye = EyeTime.xyz;
    float B = dot(Eye, Ray);
    float Radial = Sphere.x*Sphere.x - dot(Eye,Eye);
    float H = B*B + Radial;
    clip(H);
    float HalfChord = sqrt(max(H,0));
    float Start = max(0, -B - HalfChord);
    float Chord = HalfChord - B - Start;
    clip(Chord);
    if (Radial < 0) clip(ViewZ(UV)*Scale - Start);

    // The near current bends the entire image. Using destination depth
    // here would pin the hull in place and bend only its surroundings.
    float T = Flow.w * EyeTime.w;
    float3 Q0 = Current(Eye + Ray * (Start + min(Chord, Sphere.x) * 0.18));
    float3 Drift = tex3Dlod(NoiseMap, float4(Q0 + float3(T,0,0),0)).gbr - 0.5;
    float Eta = 1 / Optics.x;
    float3 Shift = Drift * ((1-Eta) * Optics.y * saturate(Chord / Sphere.x));
    if (Radial < 0)
    {
        float3 N = (Eye + Start * Ray) / Sphere.x;
        Shift += (refract(Ray,N,Eta) - Ray) * saturate(Start/Sphere.x) * Chord / max(Sphere.x,Start+Chord);
    }
    float2 Offset = float2(dot(Shift,Right.xyz),dot(Shift,Up.xyz)) - XY * dot(Shift,Forward.xyz);
    Offset *= float2(0.5,-0.5) * Viewport.xy / Projection.xy;
    float2 Margin = (1 - abs(ClipXY)) * Viewport.xy * 0.5;
    float2 Safe = Margin / max(abs(Offset)*(1+abs(Optics.z)),1e-6);
    // Fade the displacement itself. Blending two images leaves a ghost.
    Offset *= Sphere.y * saturate(min(Safe.x,Safe.y));
    float2 SampleUV = UV + Offset;
    float2 Spread = Offset * Optics.z;

    // Sample depth, extinction and colour along the same displaced ray.
    XY += Offset * float2(2,-2) * Projection.xy / Viewport.xy;
    Ray = Forward.xyz + XY.x * Right.xyz + XY.y * Up.xyz;
    Scale = length(Ray);
    Ray /= Scale;
    B = dot(Eye, Ray);
    HalfChord = sqrt(max(B*B + Radial,0));
    Start = max(0, -B - HalfChord);
    float Stop = min(ViewZ(SampleUV) * Scale, HalfChord - B);
    float Span = Stop - Start;
    clip(Span);
    if (Radial < 0) clip(min(ViewZ(SampleUV+Spread),ViewZ(SampleUV-Spread))*Scale - Start);

    float Step = Span / Sphere.z;
    float3 Tint = 0;
    float Transmission = 1;
    [loop] for (int I = 0; I < int(Sphere.z); ++I)
    {
        float3 P = Eye + Ray * (Start + (I + 0.5) * Step);
        float3 Q = Current(P);
        float4 A = tex3Dlod(NoiseMap, float4(Q + float3(T,0,0),0));
        float3 Curl = A.gbr - 0.5;
        float3 Fold = Q + Curl * Noise.z;
        float4 Cell = tex3Dlod(NoiseMap, float4(Fold - float3(0,0,T),0));
        float4 Detail = tex3Dlod(NoiseMap, float4(Fold * Noise.y + Cell.brg,0));
        float Mass = lerp(Cell.r, Detail.r, Noise.w) * (2 * A.g);
        float Focus = exp2(-abs(Cell.g - 0.5 + (Detail.g - 0.5) * Noise.w) * Optics.w);
        float Scatter = 1 - exp(-Step / Sphere.x * Liquid.w * Mass);
        Tint += Transmission * Scatter * (Liquid.rgb * Mass + Accent.rgb * Accent.w * Focus * Detail.b);
        Transmission *= 1 - Scatter;
    }

    float4 Through = tex2Dlod(Scene,float4(SampleUV,0,0));
    Through.r = tex2Dlod(Scene,float4(SampleUV + Spread,0,0)).r;
    Through.b = tex2Dlod(Scene,float4(SampleUV - Spread,0,0)).b;
    // The captured colour is already clamped to LDR. Retain the white
    // point of bright emitters through the liquid, on the refracted ray.
    float White = min(Through.r,min(Through.g,Through.b));
    float3 Scattered = Through.rgb * Transmission + Tint;
    return float4(lerp(Through.rgb, Scattered, Sphere.y * (1 - White*White)), Through.a);
}
