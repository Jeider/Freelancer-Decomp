#include "effect_surface.hlsli"

// One jet in the frame of the emitting hardpoint. V follows its meridian.
float4 PSMain(Surface In) : COLOR0
{
    float3 P = In.P;
    P.xz = Swirl(P.xz, Flow.y * EyeTime.w + P.y * Flow.z);
    P.y += EyeTime.w * Flow.x;
    float D = Clouds(P);
    float Rim = abs(dot(normalize(In.N), normalize(EyeTime.xyz-In.P)));
    float Band = smoothstep(0,Edge.x,In.UV.y) * (1 - smoothstep(Edge.y,1,In.UV.y));
    return Scatter(Attenuation(In) * Band, D, D * (exp2(-Rim * Edge.z) + exp2(-In.UV.y * Edge.w)));
}
