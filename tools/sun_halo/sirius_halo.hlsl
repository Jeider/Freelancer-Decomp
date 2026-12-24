// Sirius A. Standalone comparison of the same two sun sprites with/without a corona.
// View = frame size in pixels, distance in km, seconds. Gain.x = added light.
// Profiles = LensGlowSpike, glow2, softened kioncanring, small-flare.
// Linear filtered 512x1 lookup with clamp addressing. Noise volume wraps on all axes.
#ifdef PREVIEW_GL
#define float2 vec2
#define float3 vec3
#define float4 vec4
#define lerp mix
#define saturate(x) clamp(x,0.0,1.0)
uniform sampler2D Sky, Profiles;
uniform highp sampler3D Flow;
uniform vec4 View, Gain;
vec4 Curve(float r) { return textureLod(Profiles,vec2(r,0.5),0.0); }
vec4 Field(vec3 p) { return textureLod(Flow,p,0.0); }
#else
sampler2D Sky : register(s0);
sampler3D Flow : register(s1);
sampler2D Profiles : register(s2);
float4 View : register(c0);
float4 Gain : register(c1);
float4 Curve(float r) { return tex2Dlod(Profiles,float4(r,0.5,0.0,0.0)); }
float4 Field(float3 p) { return tex3Dlod(Flow,float4(p,0.0)); }
#endif

#include "../../DATA_EXTRA/SHADERS/sirius_light.hlsli"

float3 CompareSun(float2 uv, float3 sky)
{
    float2 p = (uv-0.5)*View.xy*(View.z/(40.0*View.y));
    float3 base = 1.0-(1.0-sky)*(1.0-SiriusDisc(p,1.0));
    float3 halo = SiriusHalo(p,View.w);
    return saturate(base+(1.0-base)*halo*Gain.x);
}

#ifdef PREVIEW_GL
in vec2 UV;
out vec4 OutputColour;
void main() { OutputColour=vec4(CompareSun(UV,texture(Sky,UV).rgb),1.0); }
#else
float4 PSMain(float2 uv : TEXCOORD0) : COLOR0
{
    return float4(CompareSun(uv,tex2D(Sky,uv).rgb),1.0);
}
#endif
