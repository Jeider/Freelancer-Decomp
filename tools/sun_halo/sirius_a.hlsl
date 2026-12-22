// Offline Sirius A study. The WebGL runner compiles the same surface and optics.
// Viewport: width, height, apparent radius in pixels, radius/distance.
// Look: seconds, optical glare, rotation about the spin axis, detail gain.
// Transit: occluder centre x,y and radius in disc radii, visible flux fraction.
#ifdef PREVIEW_GL
#define float2 vec2
#define float3 vec3
#define float4 vec4
#define lerp mix
#define saturate(v) clamp(v,0.0,1.0)
uniform sampler2D Sky;
uniform highp sampler3D Cells;
uniform vec4 Viewport, Look, Transit;
vec4 Field(vec3 p) { return textureLod(Cells,p,0.0); }
#else
sampler2D Sky : register(s0);
sampler3D Cells : register(s1); // RG flow, B variation, A cell interiors. Wrap, linear.
float4 Viewport : register(c0);
float4 Look : register(c1);
float4 Transit : register(c2);
float4 Field(float3 p) { return tex3Dlod(Cells,float4(p,0.0)); }
#endif

// Impact parameter of a camera ray through a sphere, for centred perspective.
float3 Photosphere(float2 p, float mu)
{
    float k = Viewport.w;
    float ca = sqrt(1.0-k*k);
    float3 ray = normalize(float3(k*p,-ca));
    float3 n = float3(p*ca, k*dot(p,p)) / (ca*ca + k*k*dot(p,p)) - mu*ray;
    n = normalize(n);
    float s = sin(Look.z), c = cos(Look.z);
    n = float3(n.x*c+n.z*s,n.y,n.z*c-n.x*s);

    // At small screen sizes and at grazing angles, integrate away the grain.
    // RP9 CreateExVolumeTexture supplies just the base level.
    float span = Viewport.z*mu;
    float time = Look.x;
    float4 flow = Field(n*1.35+float3(0.0,0.003*time,0.0));
    float3 bend = (flow.rgb-0.5)*0.12;
    float fine = Field(n*6.6+bend+float3(0.003*time,0.0,0.002*time)).a;
    float4 cells = Field(n.zxy*4.3-bend.yzx+float3(0.0,0.0,-0.004*time));
    float detail = 0.070*(flow.b-0.5)*smoothstep(18.0,60.0,span)
                 + (0.080*(cells.a-0.55)+0.065*(cells.r-0.5))*smoothstep(64.0,145.0,span)
                 + 0.115*(fine-0.55)*smoothstep(110.0,225.0,span);
    detail *= Look.w;

    // Approximate broadband limb darkening. The two coefficients are art controls.
    float edge = 1.0-mu;
    float light = (1.0-0.52*edge-0.09*edge*edge)*(1.0+detail);
    float3 source = float3(0.741,0.846,1.0)*light;
    // Compressed highlights simulated for the cockpit and a neutral-density filter.
    float3 exposed = source*(1.0+0.43*Look.y);
    float3 roll = max(exposed-0.75,float3(0.0,0.0,0.0));
    return min(exposed,float3(0.75,0.75,0.75)) + 0.25*(1.0-exp(-4.0*roll));
}

float3 Sirius(float2 uv,float3 background)
{
    float2 p = (uv-0.5)*Viewport.xy/Viewport.z;
    float r = length(p);
    float inv = 1.0/Viewport.z;
    float k = Viewport.w;
    float mu = sqrt(saturate(1.0-dot(p,p)/(1.0-k*k+k*k*dot(p,p))));
    float mask = 1.0-smoothstep(1.0-inv*0.68,1.0+inv*0.68,r);
    float edge = length(p-Transit.xy)-Transit.z;
    float blocked = 1.0-smoothstep(-0.68*inv,0.68*inv,edge);
    float3 colour = lerp(background,float3(0.0007,0.0014,0.003),blocked);
    // Both silhouettes may coincide. Subtract the blocked area before anti-aliasing.
    if (mask>blocked && Transit.w>0.0)
        colour += (Photosphere(p,mu)-background)*(mask-blocked);

    // The broad blue light belongs to the optics. Occluding the source reduces it.
    float flux = Transit.w;
    float2 dir = p/max(r,0.0001);
    float outwards = max(0.0,r-1.0);
    float broad = (0.21*exp(-outwards*1.02)+0.019*exp(-outwards*0.32))*flux;
    // Distance to the visible crescent. Near the tips neither radial projection
    // necessarily hits the unoccluded surface.
    float gap = max(outwards,-edge);
    if (Transit.x<2.0 && gap>0.0)
    {
        float x = 0.5*Transit.x;
        float2 local = (p-Transit.xy)/max(0.0001,edge+Transit.z);
        if ((r<1.0 || dir.x>x) && (edge>=0.0 || local.x>-x))
            gap = length(float2(p.x-x,abs(p.y)-sqrt(saturate(1.0-x*x))));
        broad *= exp(-max(0.0,gap-outwards)*1.5);
    }
    float rim = exp(-gap*19.0);
    float haze = exp(-gap*4.65);
    float arc = (rim*0.93+haze*0.37)*min(1.0,flux*7.0);
    float glare = Look.y;
    float distanceBoost = 1.0-smoothstep(0.075,0.29,k);
    float3 glow = float3(0.07,0.26,1.0)*broad*(0.10+glare*(0.83+0.69*distanceBoost));
    glow += float3(0.37,0.65,1.0)*arc*(0.055+glare*(1.16+1.28*distanceBoost));

    // Aperture scatter is stationary in the camera. No rotating spokes on the star.
    float radius = max(r,1.0);
    float a = abs(dot(p,float2(0.995,0.0998)));
    float b = abs(dot(p,float2(-0.0998,0.995)));
    float axes = exp(-min(a,b)*39.0/radius) + 0.56*exp(-abs(a-b)*34.0/radius);
    float streak = exp(-abs(p.y)*49.0)*exp(-abs(p.x)*0.58);
    float scatter = (axes*0.115*exp(-0.95*outwards)+0.19*streak)*glare*flux;
    if (r>0.8 && r<5.0 && glare>0.0)
    {
        float3 seed = float3(dir,0.23);
        float coarse = Field(seed*1.25).b;
        float rays = Field(seed*6.0).g;
        float shafts = pow(saturate(coarse*0.73+rays*0.53),4.0);
        float strength = (0.075+0.19*distanceBoost)*smoothstep(12.0,55.0,Viewport.z);
        scatter += shafts*strength*exp(-gap*2.35)*flux*smoothstep(0.83,1.1,r);
    }
    scatter *= (0.68+distanceBoost)*exp(-max(0.0,gap-outwards)*3.0);
    float3 skyLight = glow + float3(0.33,0.64,1.0)*scatter;
    return saturate(colour+(1.0-colour)*(1.0-exp(-skyLight)));
}

#ifdef PREVIEW_GL
in vec2 UV;
out vec4 OutputColour;
void main() {
    vec3 background = texture(Sky,UV).rgb;
    vec3 radiance = Sirius(UV,background*background);
    OutputColour=vec4(sqrt(radiance),1.0);
}
#else
float4 PSMain(float2 uv : TEXCOORD0) : COLOR0
{
    float3 background = tex2D(Sky,uv).rgb;
    return float4(sqrt(Sirius(uv,background*background)),1.0);
}
#endif
