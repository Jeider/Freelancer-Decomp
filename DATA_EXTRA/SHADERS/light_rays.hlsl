#include "effect_surface.hlsli"

float4 PSMain(Surface In) : COLOR0
{
    float3 P = In.N * Noise.x;
    P.xz = Swirl(P.xz, EyeTime.w * Flow.y);
    P.y += EyeTime.w * Flow.x;
    float D = Clouds(P);
    float Core = exp2(-In.UV.x * In.UV.x * Edge.x);
    float Along = smoothstep(0,Edge.y,In.UV.y) * (1 - smoothstep(Edge.z,1,In.UV.y));
    float Front = 1 - abs(dot(normalize(EyeTime.xyz-In.P),In.N));
    return Scatter(Attenuation(In) * Along * saturate(Front * Edge.w), D * Core, D * Core * Core);
}
