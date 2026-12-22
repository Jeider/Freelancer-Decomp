#include "effect_surface.hlsli"

// The meridian bounds a curved volume. Integrate from its front face
// towards the opposite side of the local cross-section. The strands live
// in the hardpoint frame and keep moving when the camera stops.
float4 PSMain(Surface In) : COLOR0
{
    float2 Radial = normalize(In.P.xz);
    float3 Ray = normalize(In.P-EyeTime.xyz);
    float3 Offset = In.P - float3(Radial.x,0,Radial.y) * Ribbons.x;
    float Entry = -dot(Offset,Ray);
    clip(min(Entry,Radial.x-Edge.x));
    float Along = dot(Ray.xz,float2(-Radial.y,Radial.x));
    float Chord = 2*Entry / max(0.35,1-Along*Along);
    float Weight = Attenuation(In);
    float T = EyeTime.w;
    float S,C;
    sincos(T * Flow.x / Ribbons.x,S,C);
    float3 Light = 0;
    float Mass = 0;
    float Samples = lerp(8,4,NearFade.z);
    float Step = Chord / Samples;
    [loop] for (int I=0; I<Samples; ++I)
    {
        // The last sample covers only the remainder of the chord during a LOD transition.
        float Fraction = saturate(Samples-I);
        float3 P = In.P + Ray*((I+0.5*Fraction)*Step);
        float R = length(P.xz);
        float2 Axis = P.xz / max(R,1e-4);
        float Arch = smoothstep(Edge.x,Edge.y,Axis.x);
        float2 D = float2(R-Ribbons.x,P.y) / Ribbons.y;
        float Envelope = saturate(1-dot(D,D));
        float2 Wind = float2(C*P.x-S*P.z,S*P.x+C*P.z);
        float3 Q = float3(Wind.x,P.y,Wind.y) / Noise.x;
        float4 Bank = tex3Dlod(NoiseMap,float4(Q*Turbulence.x+float3(0,T*Flow.w,0),0));
        float4 Fine = tex3Dlod(NoiseMap,float4(Q*Noise.y + (Bank.gbr-0.5)*Noise.z,0));

        float2 Curl = D + ((Bank.gb-0.5)+(Fine.ra-0.5)*Noise.w)*Turbulence.y;
        float2 Strand = Swirl(Curl,Axis.y*Flow.z + T*Flow.y);
        float Line = abs(Strand.x + Strand.y*Strand.y - Noise.w);
        float Filament = exp2(-Line*Turbulence.z) * exp2(-dot(Curl,Curl)*Ribbons.z);
        float Knot = smoothstep(Edge.z,Edge.w,Bank.r);
        float Power = Arch * Envelope * Envelope * (Ribbons.w + Knot) * Fraction;
        float Haze = Power * (Density.z + smoothstep(Density.x,Density.y,Fine.g));
        float3 Tint = lerp(Glow.rgb*Glow.a,Accent.rgb*Accent.a,Bank.b);
        Light += Color.rgb*Color.a*Haze + Tint*Power*Filament*Turbulence.w;
        Mass += Haze;
    }
    // Keep the hue where several strands overlap. Limit the radiance
    // before applying the wall so its transmission stays linear.
    Light *= Step / Ribbons.y;
    float Peak = max(Light.r,max(Light.g,Light.b));
    float Gain = rcp(1+Peak);
    float Opacity = saturate(Density.w*(Peak+Mass*Step/Ribbons.y)*Gain);
    return float4(Light*Gain,Opacity)*Weight;
}
