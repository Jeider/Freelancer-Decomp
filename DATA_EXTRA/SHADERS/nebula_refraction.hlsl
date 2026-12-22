// [Exterior] refraction_px. The only input is the sky, before objects and HUD.
float4 ToZone[3] : register(c0);

struct LensVertex
{
    float4 Position : POSITION;
    float3 Ray : TEXCOORD0;
};

LensVertex VSMain(float3 P : POSITION, float2 Slope : TEXCOORD0)
{
    LensVertex O;
    float3 D = float3(Slope, -1.);
    O.Position = float4(P, 1.);
    O.Ray = float3(dot(ToZone[0].xyz, D), dot(ToZone[1].xyz, D), dot(ToZone[2].xyz, D));
    return O;
}

sampler2D Sky : register(s0);
float4 Eye : register(c0);       // camera in unit ellipsoid, w shift limit in pixels
float4 Frame : register(c1);     // inverse target dimensions, game time
float4 Limits : register(c2);    // viewport texel centres

float4 PSMain(float3 Ray : TEXCOORD0, float2 Pixel : VPOS) : COLOR0
{
    // Distance of the forward ray to the centre, measured in zone space.
    float T = max(0., -dot(Eye.xyz, Ray) / dot(Ray, Ray));
    float3 Q = Eye.xyz + Ray * T;
    float Cover = 1. - dot(Q, Q);
    clip(Cover);
    float2 Phase = float2(dot(Q, float3(6., 9., -4.)), dot(Q, float3(-8., 4., 7.)));
    float2 Ripple = sin(Phase + Frame.z * float2(.53, -.37));
    float2 Shift = (.40 * Q.xy + .42 * Ripple) * (Eye.w * Cover * Cover);
    float2 UV = (Pixel + .5 + Shift) * Frame.xy;
    return tex2D(Sky, clamp(UV, Limits.xy, Limits.zw));
}
