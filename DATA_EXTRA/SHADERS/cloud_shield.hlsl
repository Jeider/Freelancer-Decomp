#include "effect_surface.hlsli"

// Smoke follows the sphere. The two polar caps brighten where the flow arrives.
float4 PSMain(Surface In) : COLOR0
{
    float3 N = normalize(In.P);
    float3 P = In.P;
    P.xz = Swirl(P.xz, Flow.y * EyeTime.w + P.y * Flow.z);
    P.y -= Flow.x * EyeTime.w;
    float D = Clouds(P);
    float Facing = dot(N,normalize(EyeTime.xyz-In.P));
    float Rim = exp2(-abs(Facing) * Edge.x);
    float Cap = exp2((abs(N.y)-1) * Edge.y);
    float Weight = Attenuation(In) * (Facing < 0 ? Edge.w : 1);
    return Scatter(Weight, D, D * (Rim + Cap * Edge.z));
}
