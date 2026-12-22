#include "effect_surface.hlsli"

// Follow the same sightline to a slower bank behind the visible shell.
float4 PSMain(Surface In) : COLOR0
{
    float Weight = Attenuation(In);
    float3 Ray = normalize(In.P - EyeTime.xyz);
    float Depth = max(Edge.z, 0);
    float B = dot(In.P, Ray);
    float Exit = sqrt(B * B + Depth * (2 * length(In.P) + Depth)) - B;
    float3 Back = In.P + Ray * Exit;
    float T = EyeTime.w;
    Back.xz = Swirl(Back.xz, Flow.y * T * Edge.w + Back.y * Flow.z);
    Back.y += Flow.x * T * Edge.w;
    float3 Far = CloudStructure(Back / Noise.x, T * Flow.w * Edge.w);

    float3 P = In.P;
    P.xz = Swirl(P.xz, Flow.y * T + P.y * Flow.z);
    P.y += Flow.x * T;
    float3 Near = CloudStructure(P / Noise.x, T * Flow.w);
    float Clear = 1 - Near.x * Density.w;
    float Belt = exp2(-abs(normalize(In.P).y - Edge.x) * Edge.y);
    float D = Near.x + Far.x * Clear;
    float3 Tint = lerp(Glow.rgb * Glow.a, Accent.rgb * Accent.a, Far.z);
    float3 Light = Tint * (Far.x * Far.x + Far.y) * Clear * Belt;
    // Thin folds light up where the background breaks through the front bank.
    Light += Glow.rgb * Glow.a * (Far.x + Far.y) * Near.x * Clear * Belt;
    Light += Glow.rgb * Glow.a * Near.y * (1 - Near.z);
    Light += Accent.rgb * Accent.a * Near.z * (Near.y + Near.x * Near.x);
    return float4(Weight * (Color.rgb * Color.a * D + Light), saturate(Weight * D * Density.w));
}
