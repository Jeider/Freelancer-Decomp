// Blend whole opaque silhouettes with the same frame's unobstructed nebula.
sampler2D Background : register(s0);
sampler2D Visibility : register(s1);
sampler2D SceneDepth : register(s2);
float4 Projection : register(c0); // z scale, z offset, distance fade enabled, unused
float4 ViewRay : register(c1); // UV to view-plane scale and offset
float4 FogRange : register(c2); // start, inverse interval, local weight
#include "object_fog_visibility.hlsli"
struct Pixel { float4 Position : POSITION0; float2 Uv : TEXCOORD0; };
Pixel VSMain(float3 Position : POSITION0,float2 Uv : TEXCOORD0)
{
    Pixel Out; Out.Position=float4(Position,1); Out.Uv=Uv; return Out;
}
float4 PSCopy(Pixel In) : COLOR0 { return tex2D(Background,In.Uv); }
float4 PSMain(Pixel In) : COLOR0
{
    float2 Mask=tex2D(Visibility,In.Uv).rg;
    float DeviceDepth=tex2D(SceneDepth,In.Uv).r;
    // Another opaque surface can replace the colour/depth without writing our mask.
    // In particular, never fade a nearer ship or a planet through a stale attachment.
    float Match=ObjectFogDepthMatch(DeviceDepth,Mask.y,Projection.xy);
    float Fade=(1-saturate(Mask.x))*Match;
    // The local opaque scene is absent from Background. Restore its cloud detail
    // gradually over the nearest visible face, including hulls without a mask.
    // Use radial distance so turning the camera cannot shift the transition.
    if(Projection.z>0 && DeviceDepth<1) {
        float2 XY=In.Uv*ViewRay.xy+ViewRay.zw;
        float Z=-Projection.y/max(Projection.x-DeviceDepth,1e-7);
        float Distance=Z*sqrt(1+dot(XY,XY));
        float T=saturate((Distance-FogRange.x)*FogRange.y);
        float Veil=FogRange.z*T*T*(3-2*T);
        Fade+=Veil*(1-Fade);
    }
    return float4(tex2D(Background,In.Uv).rgb,Fade);
}
