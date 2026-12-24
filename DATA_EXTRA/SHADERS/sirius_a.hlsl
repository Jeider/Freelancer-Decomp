#include "common.hlsli"

sampler2D SceneDepth : register(s0);
sampler3D Flow : register(s1);
sampler3D Profiles : register(s2);
sampler2D CoreLight : register(s3);
float4 Sun : register(c0);   // projected centre, radius in viewport heights, aspect
float4 Light : register(c1); // gain, time, front depth, world viewport max depth
float4 CoreFilter : register(c2); // blur step xy, bloom available, mask texel size

float4 Curve(float r) { return tex3Dlod(Profiles,float4(r,0.5,0.5,0.0)); }
float4 Field(float3 p) { return tex3Dlod(Flow,float4(p,0.0)); }

#include "sirius_light.hlsli"

FFullscreenVertex VSMain(float3 Position : POSITION, float2 Uv : TEXCOORD0)
{
    return RPExFullscreenVS(Position, Uv);
}

float2 Plane(float2 uv)
{
    // Match the bottom-up coordinates of the original study.
    return (uv-Sun.xy)*float2(Sun.w,-1.0)/Sun.z;
}

float4 PSDisc(FFullscreenVertex In) : COLOR0
{
    float2 p = Plane(In.TexCoord);
    [branch] if (dot(p,p) > 2.5*2.5) return 0;
    return float4(SiriusDisc(p,Light.x),0.0);
}

// A small square locked to the star. Only the visible white source feeds the lens.
// The blue corona, ships and other bright effects never enter this mask.
static const float CoreSpan = 0.8;

bool Cockpit(float depth)
{
    return depth < 0.99999994 && depth > Light.w+0.00000012;
}

bool Visible(float depth)
{
    return depth >= 0.99999994 || (!Cockpit(depth) && depth >= Light.z);
}

float CoreSample(float2 uv)
{
    float depth = tex2Dlod(SceneDepth,float4(uv,0,0)).r;
    return all(uv >= 0.0) && all(uv <= 1.0) && Visible(depth) ? 1.0 : 0.0;
}

float4 PSCoreMask(FFullscreenVertex In) : COLOR0
{
    float2 p = (In.TexCoord-0.5)*CoreSpan;
    float r = length(p);
    [branch] if (r >= 0.21) return 0;
    float2 scale = Sun.z/float2(Sun.w,1.0);
    float2 uv = Sun.xy + p*scale;
    float2 d = scale*(0.25*CoreSpan*CoreFilter.w);
    float coverage = 0.25*(CoreSample(uv+d) + CoreSample(uv-d) +
                           CoreSample(uv+float2(d.x,-d.y)) + CoreSample(uv+float2(-d.x,d.y)));
    float light = coverage*(1.0-smoothstep(0.145,0.21,r));
    return float4(light,light,0,0);
}

float2 CoreAt(float2 uv)
{
    return tex2Dlod(CoreLight,float4(uv,0,0)).rg;
}

// Two Gaussian widths in one texture. Each linear tap covers two neighbouring texels.
float4 PSCoreBlur(FFullscreenVertex In) : COLOR0
{
    float2 sum = CoreAt(In.TexCoord);
    float2 total = 1.0;
    [unroll] for (int i = 0; i < 14; ++i)
    {
        float distance = 1.5+2.0*i;
        float2 offset = distance*CoreFilter.xy;
        float2 weight = 2.0*exp(-0.5*distance*distance/float2(3.0*3.0,10.0*10.0));
        if (i >= 7) weight.r = 0.0; // Beyond five sigmas of the narrow filter.
        sum += weight*(CoreAt(In.TexCoord+offset)+CoreAt(In.TexCoord-offset));
        total += 2.0*weight;
    }
    return float4(sum/total,0,0);
}

float3 CoreBloom(float2 p)
{
    float2 uv = 0.5 + float2(p.x,-p.y)/CoreSpan;
    float2 dx = float2(2.0*CoreFilter.w,0);
    float2 dy = dx.yx;
    // Bend only the light towards the exposed part of the core. Never warp the ship.
    float2 gradient = float2(CoreAt(uv+dx).r-CoreAt(uv-dx).r,
                             CoreAt(uv+dy).r-CoreAt(uv-dy).r);
    float2 bent = CoreAt(uv+gradient*(4.0*CoreFilter.w));
    float3 light = float3(0.67,0.72,0.78)*bent.r + float3(0.29,0.43,0.60)*bent.g;
    return light*(1.0-smoothstep(0.30,0.36,length(p)));
}

float4 PSHalo(FFullscreenVertex In) : COLOR0
{
    float2 p = Plane(In.TexCoord);
    float r2 = dot(p,p);
    [branch] if (r2 > 1.15*1.15) return 0;
    float depth = tex2Dlod(SceneDepth,float4(In.TexCoord,0,0)).r;
    [branch] if (Cockpit(depth)) return 0;
    float3 halo = 0;
    [branch] if (r2 >= 0.23*0.23 && Visible(depth))
        halo = saturate(SiriusHalo(p,Light.y)*Light.x);
    [branch] if (CoreFilter.z > 0.5 && r2 < 0.36*0.36)
        halo += (1.0-halo)*saturate(CoreBloom(p)*Light.x);
    return float4(halo,0.0);
}
