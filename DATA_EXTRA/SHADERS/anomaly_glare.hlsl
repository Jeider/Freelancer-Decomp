#include "effect_surface.hlsli"

// Additive light at the hardpoint. The disc and the corona follow local
// currents. Only the thin diffraction streak stays aligned to the lens.
float4 PSMain(Surface In) : COLOR0
{
    // Limit angular size on approach without fading out the emitter.
    // Keep the billboard at the original depth for hull occlusion.
    float Scale = max(1, Ribbons.w / max(length(EyeTime.xyz), 1e-4));
    In.UV *= Scale;
    clip(1 - dot(In.UV,In.UV));
    float3 P = In.P * Scale;
    In.P = 0; // fade the entire flare with the distance to its source
    float Weight = Attenuation(In);
    float R = length(P);
    float T = EyeTime.w;
    float3 Direction = P / max(R, Edge.x);
    Direction.xz = Swirl(Direction.xz, Flow.y * T + Flow.z * R);
    float3 Q = Direction * (Edge.y / Noise.x);
    Q.y -= Flow.x * T / Noise.x;
    float3 Field = CloudStructure(Q, T * Flow.w);
    float Fringe = Field.x + Field.y;
    float Radius = Edge.x * (1 + Noise.z * (Field.x - 0.5));
    float Core = 1 - smoothstep(Radius, Radius + Edge.z, R);
    float Halo = exp2(-R / Edge.y);
    float Corona = exp2(-abs(R - Radius) / Edge.z);
    float Streak = exp2(-abs(In.UV.y) * Edge.w - abs(In.UV.x) * Ribbons.x);
    float3 Light = Color.rgb * Color.a * Core;
    Light += Glow.rgb * Glow.a * (Halo + Corona * Fringe * Ribbons.y);
    Light += Accent.rgb * Accent.a * Streak;
    Weight *= 1 - smoothstep(Ribbons.z, 1, length(In.UV));
    return float4(Light * Weight, 0);
}
