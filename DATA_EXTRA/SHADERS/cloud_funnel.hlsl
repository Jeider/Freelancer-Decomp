#include "effect_surface.hlsli"

// The hardpoint is at the core. One arc coordinate runs through the
// narrow conduit, out to the crown and around the far side of the veil.
float4 PSMain(Surface In) : COLOR0
{
    float Weight = Attenuation(In);
    float S = In.UV.y;
    float Arc = S * Edge.y;
    float T = EyeTime.w * Flow.w;
    float Radius = length(In.P.xz);
    float2 Around = In.P.xz * (Ribbons.x / max(Radius, max(Edge.x,1e-5)));
    float Along = (Arc + EyeTime.w * Flow.x) / (Noise.x * Ribbons.y);
    float2 Turn = Swirl(Around, Flow.y * EyeTime.w + Flow.z * Arc);
    float3 Q = float3(Turn.x, Along, Turn.y);
    float4 Eddy = tex3D(NoiseMap, Q * Turbulence.x + float3(T,0,0));
    float3 Fold = Q + (Eddy.gbr - 0.5) * Turbulence.y;
    float4 Body = tex3D(NoiseMap, Fold + float3(0,0,T));
    // Keep fine structure on nearby folds even with the core far away.
    float Lod = NearFade.z * smoothstep(0,Noise.x,length(EyeTime.xyz-In.P));
    float4 Detail = 0.5;
    [branch] if (Lod < 1)
    {
        float3 Fine = Fold.zxy * Noise.y + (Body.gbr - 0.5) * Noise.z;
        Detail = lerp(tex3Dlod(NoiseMap,float4(Fine,0)),0.5,Lod);
    }

    float D = smoothstep(Density.x,Density.y,lerp(Body.r, Detail.r, Noise.w));
    float Vein = Body.g - 0.5 + (Detail.b - 0.5) * Noise.w;
    float Width = 1 + fwidth(Vein) * Turbulence.z;
    float Strand = exp2(-abs(Vein) * Turbulence.z / Width) * Turbulence.w / Width;

    // Feather the silhouette like a column of plasma. Body and filament
    // use the same flow and never terminate at the membrane.
    float Face = abs(dot(normalize(In.N),normalize(EyeTime.xyz - In.P)));
    float Throat = exp2(-S * Edge.w);
    float Spiral = 1 - smoothstep(0,Ribbons.z,S);
    float Mass = lerp(Density.z * Throat,1,D);
    float3 Tint = lerp(Glow.rgb * Glow.a, Accent.rgb * Accent.a, Eddy.b);
    float3 Light = Color.rgb * Color.a * Mass * lerp(Ribbons.w,1,Spiral);
    Light += Tint * Spiral * Mass * (Throat + Strand + Body.b * D);
    Weight *= smoothstep(0,Edge.z,Face) * (1 - smoothstep(Ribbons.z,1,S));
    // Opposite hardpoints share the core. Complementary weights remove
    // the open ring even when the two emitter axes are slightly tilted.
    Weight *= smoothstep(-Edge.x,Edge.x,In.P.y);
    // At the light the flow is emissive. Drawing it after the glare must
    // not stamp a dark silhouette across the white disc.
    return float4(Light * Weight,saturate(Weight * Mass * Density.w * (1 - Throat)));
}
