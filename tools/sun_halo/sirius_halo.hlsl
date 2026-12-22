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

// The old effect has two faint coronas at a 1:2 size ratio.
// Keep the field in the billboard plane so that no streaks converge on the star.
float3 SiriusHalo(float2 p, float time)
{
    float r = length(p);
    float4 drift = Field(float3(p*0.19+float2(0.37,0.51),0.27+time*0.005))-0.5;
    float4 mist = Field(float3(p*0.48+drift.xy*0.12,0.8-time*0.006))-0.5;
    float4 wisp = Field(float3(p*1.04+mist.xy*0.13,0.2+time*0.007))-0.5;
    float inner = r*1.94+drift.x*0.30+mist.g*0.16+wisp.z*0.06;
    float outer = r*0.97+drift.z*0.38+mist.r*0.17+wisp.w*0.04;

    float pearl = Curve(inner).b*(1.0-smoothstep(0.82,1.0,inner));
    float blue = Curve(outer).b*(1.0-smoothstep(0.82,1.0,outer));
    float close = smoothstep(-0.14,0.38,drift.y+0.72*mist.z+0.4*wisp.r);
    float far = smoothstep(-0.08,0.4,drift.w+0.75*mist.y+0.32*wisp.g);
    float haze = Curve(r*0.64).a;
    float3 light = float3(0.79,0.95,1.0)*pearl*(0.004+0.42*close)
                 + float3(0.35,0.74,1.0)*blue*(0.002+0.26*far)
                 + float3(0.28,0.70,1.0)*haze*(0.28+0.9*close+0.65*far);
    return light*smoothstep(0.23,0.35,r)*(1.0-smoothstep(0.93,1.15,r));
}

// Approximate unoccluded, centred star_glow and star_center in the preview only.
// One unit on the plane is 40 km. Star radius 4 km, scales 25 and 20.
float3 CompareSun(float2 uv, float3 sky)
{
    float2 p = (uv-0.5)*View.xy*(View.z/(40.0*View.y));
    float r = length(p);
    float3 center = lerp(float3(1.0,1.0,1.0),float3(0.0,0.6,1.0),smoothstep(0.10,0.58,r));
    float3 glow = lerp(float3(0.7,0.9,1.0),float3(0.0,0.3,0.7),smoothstep(0.0,0.95,r));
    float core = Curve(r/2.0).r;
    float soft = Curve(r/2.5).g;
    float3 disc = saturate(center*(core*core*core)*1.44);
    float3 base = 1.0-(1.0-sky)*(1.0-disc)*(1.0-glow*soft*soft);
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
