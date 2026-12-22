#include "effect_surface.hlsli"

// Two tapered streams running from the poles to the same emitter.
float4 PSMain(Surface In) : COLOR0
{
    float3 P = In.P;
    P.y = abs(P.y);
    P.xz = Swirl(P.xz, Flow.y * EyeTime.w + P.y * Flow.z);
    P.y = (P.y + EyeTime.w * Flow.x) / Edge.z;
    float3 Field = CloudStructure(P / Noise.x, EyeTime.w * Flow.w);
    float Face = abs(dot(normalize(In.N), normalize(EyeTime.xyz - In.P)));
    float Fade = smoothstep(0,Edge.x,In.UV.y) * (1 - smoothstep(Edge.y,1,In.UV.y));
    float Strand = pow(saturate(Face), Edge.w);
    return Scatter(Attenuation(In) * Fade * Strand, Field.x, Field.x * Field.x + Field.y);
}
