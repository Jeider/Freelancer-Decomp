#include "common.hlsli"

// Volumetric shell in the local coordinates of its zone. The fullscreen
// triangle strip also covers the near plane while flying through the wall.
float4 View[3] : register(c0);
float4 Projection[4] : register(c3);
float4 Remap : register(c7);
float4 DepthRange : register(c8);

struct WallVertex
{
    float4 Position : POSITION;
    float2 UV : TEXCOORD0;
    float3 Ray : TEXCOORD1;
    float2 Bounds : TEXCOORD2;
    float2 ZRange : TEXCOORD3;
};

WallVertex VSMain(float3 Position : POSITION, float2 UV : TEXCOORD0)
{
    WallVertex Out;
    Out.Position = float4(Position.xy,0,1);
    Out.UV = UV;
    float2 XY = (UV * float2(2,-2) + float2(-1,1) - Remap.zw) / Remap.xy;
    Out.Bounds = XY;
    XY /= float2(Projection[0].x,Projection[1].y);
    Out.Ray = normalize(View[2].xyz) + XY.x * normalize(View[0].xyz) + XY.y * normalize(View[1].xyz);
    Out.ZRange = DepthRange.xy;
    return Out;
}

sampler3D NoiseMap : register(s0);
sampler2D Depth : register(s1);
float4 EyeTime : register(c0);
float4 Visibility : register(c1);
float4 Color : register(c2);
float4 Glow : register(c3);
float4 Noise : register(c4);
float4 Flow : register(c5);
float4 Density : register(c6);
float4 Edge : register(c7);
float4 Accent : register(c8);
float4 Turbulence : register(c9);
float4 Ribbons : register(c10);
float4 NearFade : register(c11); // xy fade range, z far LOD weight, w far samples
float4 ProjectionZ : register(c12);
float4 Wall : register(c13); // outer radius, thickness, samples per side, inverse zone scale

// Only opaque geometry limits an energy field. Clear depth represents
// open sky, even when the object far plane lies in front of the anomaly.
float SceneDistance(WallVertex In)
{
    float Z = (tex2D(Depth,In.UV).r - In.ZRange.x) / In.ZRange.y;
    return Z < 1 ? RPExLinearDepth(saturate(Z),ProjectionZ) * length(In.Ray) * Wall.w : 1.0e20;
}
