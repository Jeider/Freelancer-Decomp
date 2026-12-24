// Shared by the Sigma-42 runtime and the offline WebGL comparison.
// p is in units of half the authored star_center scale (40 km for Sirius A).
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

float3 SiriusDisc(float2 p, float optics)
{
    float r = length(p);
    float3 center = lerp(float3(1.0,1.0,1.0),float3(0.0,0.6,1.0),smoothstep(0.10,0.58,r));
    float3 glow = lerp(float3(0.7,0.9,1.0),float3(0.0,0.3,0.7),smoothstep(0.0,0.95,r));
    float core = Curve(r/2.0).r;
    float soft = Curve(r/2.5).g;
    float3 disc = saturate(center*(core*core*core)*1.44);

    // The bright part of glow2_ring minus glow2, measured in the original
    // star_glow sprite. The rim peaks at texel 357 of 512, then fades outwards.
    float u = r/2.5;
    float rim = 1.0-smoothstep(0.696,0.712,u);
    float skirt = saturate((0.948-u)*4.0)*(1.0-smoothstep(0.902,0.932,u));
    float ring = (14.0/255.0)*smoothstep(0.686,0.696,u)*(rim+skirt);
    float3 tint = lerp(float3(0.7,0.9,1.0),float3(0.0,0.3,0.7),saturate(u));
    return 1.0-(1.0-disc)*(1.0-saturate((glow*soft*soft+tint*ring)*optics));
}
