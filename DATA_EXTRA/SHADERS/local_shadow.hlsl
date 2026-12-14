row_major float4x4 ObjectToShadow : register(c0);
// alpha test enabled, alpha reference, diffuse alpha, caster (1 ordinary, -1 NPC, 2 player)
float4 Cutout : register(c4);
sampler2D ColourMap : register(s0);
struct ShadowPixel { float4 Position:POSITION0; float2 Uv:TEXCOORD0; float Depth:TEXCOORD1; };
ShadowPixel VSMain(float3 Position:POSITION0, float2 Uv:TEXCOORD0)
{
    ShadowPixel Out;
    Out.Position = mul(float4(Position,1),ObjectToShadow);
    Out.Depth = Out.Position.z;
    Out.Uv = Uv;
    return Out;
}
float4 PSMain(ShadowPixel In):COLOR0
{
    if (Cutout.x > 0.5) clip(tex2D(ColourMap,In.Uv).a * Cutout.z - Cutout.y);
    // Hardware depth stays unchanged. Reserve [2,3] in the R32F map for the
    // player's hull so a closer external occluder still wins the depth test.
    float Stored = Cutout.w > 1.0 ? In.Depth + 2.0 : In.Depth * Cutout.w;
    return Stored.xxxx;
}
