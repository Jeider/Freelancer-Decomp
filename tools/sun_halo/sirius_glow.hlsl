// Blend the star's light with its background. One mip pyramid per panel.
// The centre crop keeps identical sky pixels in all three views.
#ifdef PREVIEW_GL
#define float2 vec2
#define float3 vec3
#define float4 vec4
#define saturate(x) clamp(x,0.0,1.0)
uniform sampler2D Light,Sky;
uniform vec4 Frame,Tint,SkyMap;
float4 Source(float2 uv,float lod) { return textureLod(Light,uv,lod); }
float3 Background(float2 uv) { return texture(Sky,uv).rgb; }
#else
sampler2D Sky:register(s0);
sampler2D Light:register(s2);
float4 Frame:register(c0);
float4 Tint:register(c1);
float4 SkyMap:register(c2);
float4 Source(float2 uv,float lod) { return tex2Dlod(Light,float4(uv,0.0,lod)); }
float3 Background(float2 uv) { return tex2D(Sky,uv).rgb; }
#endif

float3 UnpackLight(float3 value)
{
    float3 l=(exp2(value*5.5)-1.0)/7.0;
    return l*l;
}

float3 Glow(float2 uv,float radius)
{
    float lod=log2(max(radius,1.0));
    float2 h=float2(0.52,-0.52)*radius/Frame.xy;
    float3 a=Source(uv+abs(h),lod).rgb;
    float3 b=Source(uv+h,lod).rgb;
    float3 c=Source(uv-h,lod).rgb;
    float3 d=Source(uv-abs(h),lod).rgb;
    return UnpackLight((a+b+c+d)*0.25);
}

float4 Compose(float2 uv)
{
    float4 disc=Source(uv,0.0);
    float R=Frame.z;
    float2 p=(uv-0.5)*Frame.xy/R;
    float r=length(p);
    float3 haze=Glow(uv,R*0.045)*0.18+Glow(uv,R*0.16)*0.16+Glow(uv,R*0.49)*0.11;
    float3 rgb=UnpackLight(disc.rgb)+haze;
    rgb+=Tint.rgb*0.085*exp(-max(0.0,r-1.0)*1.12);
    rgb+=Tint.rgb*0.13*exp(-abs(p.y)*47.0-abs(p.x)*0.79);
    float3 base=Background((uv-0.5)*SkyMap.xy+0.5)*(1.0-disc.a);
    float3 mapped=1.0-exp(-rgb*0.77);
    return float4(sqrt(saturate(mapped+(1.0-mapped)*base*base)),1.0);
}
#ifdef PREVIEW_GL
in vec2 UV;
out vec4 frag;
void main(){frag=Compose(UV);}
#else
float4 PSMain(float2 uv:TEXCOORD0):COLOR0 { return Compose(uv); }
#endif
