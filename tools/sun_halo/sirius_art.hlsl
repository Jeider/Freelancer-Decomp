// Three independent studies for Sirius A. Coordinates in stellar radii, +Y up.
// Viewport.xy = panel dimensions, z = radius in pixels, w = elapsed time in s.
// Hotspot.xy = position in stellar radii, z = limb flare strength, w = spark strength.
// The output stores log radiance and the solid disc's coverage for the bloom pass.
#ifdef PREVIEW_GL
#define float2 vec2
#define float3 vec3
#define float4 vec4
#define lerp mix
#define saturate(x) clamp(x,0.0,1.0)
uniform highp sampler3D Cells;
uniform vec4 Viewport,Hotspot;
float4 Flow(float3 p) { return textureLod(Cells,p,0.0)*2.0-1.0; }
#else
sampler3D Cells : register(s1);
float4 Viewport : register(c0);
float4 Hotspot : register(c1);
float4 Flow(float3 p) { return tex3Dlod(Cells,float4(p,0.0))*2-1; }
#endif

float2 Turn(float2 p, float a)
{
    float s=sin(a), c=cos(a);
    return float2(c*p.x-s*p.y,s*p.x+c*p.y);
}

float Band(float d, float k)
{
    return exp2(-abs(d)*k);
}

// A differential rotation shears large structures. Flow at two scales folds
// the plasma back on itself, with cool gaps and fine, bright folds.
float3 Surface(float3 normal, float t, float pixelRadius)
{
    float3 q = normal;
#if STYLE == 0
    q.xy=Turn(q.xy,-0.52);
    q.xz=Turn(q.xz,0.54+0.58*q.y*q.y+t*0.024);
#elif STYLE == 1
    q.xy=Turn(q.xy,-0.37);
    q.xz=Turn(q.xz,1.4+1.6*q.y+t*0.032);
    q.y*=1.68;
#else
    q.xy=Turn(q.xy,2.4*normal.z-t*0.072);
    q.xz=Turn(q.xz,1.7+t*0.011);
#endif
    float3 shift=float3(t*0.007,-t*0.009,0.0);
    float4 large=Flow(q*0.36+shift);
    float4 fold=Flow(q*0.86+large.gbr*0.155-shift*0.6);
    float3 bent=q+large.brg*0.144+fold.gbr*0.072;
    float4 field=Flow(bent*1.63+shift*1.3);
    float4 fine=Flow(bent*5.7+field.bgr*0.086-shift);
    float detail=smoothstep(12.0,124.0,pixelRadius*normal.z);
    float sheet=large.r+0.51*fold.r+0.225*field.r+0.075*detail*fine.r;
    float threads=Band(sheet+0.12,12.0)+0.73*Band(fold.b+0.27*field.a,18.0);
    float heat=0.46+0.45*large.b+0.28*fold.a+0.22*field.g+detail*0.17*fine.r;
    float knots=saturate(0.61*heat+0.44*fold.g+0.23*field.b);
    float fire=heat+0.32*threads+knots*knots*0.62;
    float light=exp2((fire-0.79)*4.56);
    float flash=light*light*0.12;
    float rim=1.0-normal.z;
#if STYLE == 0
    float3 colour=float3(0.003,0.015,0.24)+float3(0.013,0.32,1.51)*light;
    colour+=float3(0.61,1.24,1.45)*flash+float3(0.03,0.81,1.5)*threads*knots;
    colour+=float3(0.008,0.086,0.58)*normal.z*normal.z;
    return colour+float3(0.12,0.46,1.6)*rim*rim;
#elif STYLE == 1
    float3 colour=float3(0.033,0.004,0.17)+float3(0.39,0.078,1.05)*light;
    colour+=float3(1.0,0.47,0.95)*flash;
    colour+=float3(0.04,0.42,1.43)*saturate(normal.y+0.18)*(0.26+light);
    colour+=float3(1.45,0.14,0.46)*saturate(-normal.y+0.24)*(0.14+light);
    return colour+float3(.78,.32,1.5)*rim*rim;
#else
    float core=normal.z*normal.z;
    float3 colour=float3(0.28,0.009,0.002)+float3(1.60,0.245,0.009)*light;
    colour+=float3(1.1,0.86,0.27)*flash;
    colour+=float3(1.4,0.58,0.070)*core*core*(0.4+light);
    return colour+float3(2.0,0.22,0.012)*rim*rim;
#endif
}

#if STYLE == 0
// Oriented arches with different separations between the two footpoints.
// Each section of the arch carries a wider sheath and a pair of narrow strands.
float Arch(float2 p, float2 axis, float span, float height, float2 warp, float t)
{
    float2 q=float2(dot(p,float2(-axis.y,axis.x)),dot(p,axis));
    float phase=sin(t+axis.y*4.0);
    q.x += (q.y-1.0)*(axis.x*0.48+0.19*phase);
    float2 a=(q-float2(0.0,1.04))/float2(span,height*(0.96+phase*0.16));
    float theta=a.x*1.27-t;
    float d=length(a)-1.0+warp.x*0.16;
    float twist=sin(theta*3.0+a.y*2.3);
    float strand=Band(d,44.0)+0.67*Band(d+0.15+twist*0.13+warp.y*0.19,64.0);
    float wisp=Band(d+warp.y*0.32,7.0);
    float foot=Band(q.y-0.91,9.0)*Band(d,5.0);
    return (4.4*strand+0.75*wisp+6.6*foot)*smoothstep(0.65,0.91,q.y)*
           (0.71+0.44*sin(theta*4.4+warp.y*2.7));
}

float3 Crown(float2 p,float r,float2 dir,float t,float mask)
{
    float dr=max(0.0,r-1.0);
    float3 seed=float3(dir*0.55,(r-1.0)*0.45-t*0.035);
    float4 wind=Flow(seed);
    float4 eddy=Flow(seed*2.83+wind.zxy*0.11);
    float4 licks=Flow(seed*7.7+wind.rgb*0.24+eddy.bgr*0.12);
    float2 warp=wind.rg*0.62+eddy.rg*0.37+licks.rg*0.21;
    float field=saturate(0.50+wind.a*0.54+eddy.b*0.32+licks.a*0.28);
    float veil=exp2(-dr*5.45)*field*field;
    float fires=exp2(-dr*16.0)*exp2(5.5*(field-0.52));
    float arc=Arch(p,float2(-0.73,0.684),0.435,0.55,warp,t*0.12);
    arc+=Arch(p,float2(0.991,0.134),0.20,0.32,warp.yx,-t*0.14)*0.73;
    arc+=Arch(p,float2(0.507,-0.862),0.33,0.45,warp,t*0.09)*0.84;
    arc*=max(0.0,0.87+0.59*warp.y+0.40*licks.g);
    float fringe=Band(r-1.0+0.023*warp.x,99.0);
    float3 colour=float3(0.044,0.10,1.16)*veil*2.2+float3(0.03,0.39,1.55)*fires;
    colour+=float3(0.61,2.15,3.8)*fringe;
    float sparks=Band(licks.g+0.49,25.0)*Band(licks.b-0.29,31.0)*Hotspot.w;
    colour+=float3(1.7,2.9,5.3)*sparks*exp2(-dr*2.9);
    return colour*(1.0-0.94*mask)+float3(.38,1.52,2.8)*arc;
}
#elif STYLE == 1
// A luminous sheet folded around the star. The upper portion is behind the
// photosphere, while the nearer strands are carried over its lower hemisphere.
float3 Veil(float2 p,float r,float t,float mask)
{
    float2 q=Turn(p,-0.39);
    q.y-=0.075*sin(q.x*2.06+t*0.22);
    float2 e=float2(q.x,q.y*3.05);
    float d=length(e);
    float2 along=e/max(d,0.003);
    float3 orbit=float3(Turn(along,-t*0.11),d*0.14);
    float4 fog=Flow(orbit*0.71);
    float4 strands=Flow(orbit*2.64+fog.rbg*0.10);
    float4 silk=Flow(orbit*5.45+strands.brg*0.086);
    float shift=0.14*fog.r+0.045*strands.a+0.013*silk.b;
    float edge=d-1.81+shift+along.x*0.30;
    float thread=Band(edge,43.0)+0.48*Band(edge+0.27+fog.b*0.16,62.0);
    thread+=0.40*Band(edge-0.54+strands.g*0.069,58.0);
    float dust=Band(edge+shift*0.45,3.52);
    float energy=exp2(1.86*fog.b+0.93*strands.r+0.56*silk.a);
    float front=1.0-mask*smoothstep(-0.12,0.1,q.y);
    float3 tint=lerp(float3(1.8,0.13,0.55),float3(0.15,0.59,2.0),smoothstep(-1.7,1.7,q.x));
    float3 belt=tint*dust*0.54+float3(2.78,1.53,2.70)*thread;
    float mantle=exp2(-abs(r-1.0)*8.8);
    float3 colour=lerp(float3(1.36,0.09,0.54),float3(0.10,0.74,1.62),saturate(q.y*0.6+0.53));
    float4 waves=Flow(float3(q*1.1,t*0.017)+fog.rgb*0.081);
    colour*=mantle*exp2(waves.b*2.65)*(1.0-mask*0.75);
    float motes=Band(silk.r+0.31,34.0)*Band(strands.g-0.11,46.0)*Hotspot.w;
    return colour+front*(belt*energy+float3(2.2,1.3,1.0)*motes*Band(edge,1.48));
}
#else
// Trailing arms are transported on a twisted radial field. A warm channel
// follows the hot inner layers, a crimson channel traces the cooling wind.
float3 Wind(float2 p,float r,float2 dir,float t,float mask)
{
    float dr=max(0.0,r-1.0);
    float twist=log2(max(r,0.75))*1.13-0.052*t;
    float2 a=Turn(dir,twist);
    float3 seed=float3(a*0.51,dr*0.37-t*0.061);
    float4 wind=Flow(seed);
    float4 fold=Flow(seed*2.7+wind.rgb*0.16);
    float4 fine=Flow(seed*7.7+fold.bgr*0.10+wind.rgb*0.19);
    float strand=0.35*wind.r+0.139*fold.b+0.047*fine.a;
    float lane=a.y+strand-0.092;
    float flame=exp2(1.94*wind.b+1.36*fold.a+0.73*fine.g);
    float feather=Band(lane,3.8)*3.2+Band(lane+strand*0.54,16.0)*2.6;
    float decay=lerp(3.21,2.23,a.x*0.5+0.5);
    float plume=feather*flame*exp2(-dr*decay);
    float blaze=exp2(-dr*8.9)*flame;
    float3 heat=lerp(float3(1.79,0.67,0.081),float3(0.87,0.042,0.013),saturate(dr*1.34));
    float embers=Band(fine.g+0.18,43.0)*Band(fine.b-0.38,26.0)*Hotspot.w;
    float3 colour=heat*(plume+blaze*0.84)+float3(2.1,1.3,0.28)*embers*exp2(-dr*1.3);
    colour+=float3(1.67,0.67,0.042)*Band(r-1.0+strand*0.075,43.0);
    return colour*(1.0-mask*0.83);
}
#endif

float4 Star(float2 uv)
{
    float2 p=(uv-0.5)*Viewport.xy/Viewport.z;
    float r=length(p);
    float2 dir=p/max(0.0001,r);
    float t=Viewport.w;
    float mask=saturate(0.5+(1.0-r)*Viewport.z);
    float3 radiance=float3(0.0,0.0,0.0);
    if(mask>0.0)
        radiance=Surface(float3(p,sqrt(saturate(1.0-r*r))),t,Viewport.z)*mask;
#if STYLE == 0
    if(r>0.70 && r<3.6)
        radiance+=Crown(p,r,dir,t,mask)*smoothstep(0.70,0.94,r)*(1.0-smoothstep(2.5,3.6,r));
#elif STYLE == 1
    if(r<4.2)
        radiance+=Veil(p,r,t,mask)*(1.0-smoothstep(2.8,4.2,r));
#else
    if(r>0.78 && r<5.0)
        radiance+=Wind(p,r,dir,t,mask)*smoothstep(0.78,1.0,r)*(1.0-smoothstep(3.1,5.0,r));
#endif
    // Unresolved hot spots on the limb streak along the camera's horizontal axis.
#if STYLE == 0
    float3 tint=float3(0.25,0.76,1.0);
#elif STYLE == 1
    float3 tint=float3(0.91,0.47,1.0);
#else
    float3 tint=float3(1.0,0.46,0.065);
#endif
    float2 offset=p-Hotspot.xy;
    float dist=length(offset);
    float glint=Band(offset.y, min(148.0,Viewport.z*1.14))*Band(offset.x,2.1);
    float spill=2.3*Band(dist,10.0)+7.1*Band(dist,31.0);
    radiance+=Hotspot.z*tint*(glint*1.6+spill);
    // The sqrt keeps soft colour gradients even in the outermost RGBA8 texels.
    return float4(log2(1.0+7.0*sqrt(max(radiance,float3(0.0,0.0,0.0))))/5.5,mask);
}
#ifdef PREVIEW_GL
in vec2 UV;
out vec4 OutputColour;
void main(){ OutputColour=Star(UV); }
#else
float4 PSMain(float2 uv:TEXCOORD0):COLOR0 { return Star(uv); }
#endif
