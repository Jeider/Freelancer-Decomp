// Custom [Exclusion Zones] shell_shader. See NebulaShell::Draw.
#include "common.hlsli"

sampler2D SceneDepth : register(s0);
float4 ProjZ : register(c0);
float4 ViewRect : register(c1);
float4 ProjInv : register(c2);
float4 CamRow[3] : register(c3);
float4 ShellCentre : register(c6); // xyz relative to eye in metres, w radius * shell_scalar
float4 ShellAxis[3] : register(c7);
float4 ShellTint : register(c10);  // exclusion_tint / 255, w max_alpha * immersion fade
float4 ShellParams : register(c11); // seconds, immersion, zone radius, shell_scalar

FFullscreenVertex VSMain(float3 Position : POSITION, float2 UV : TEXCOORD0)
{
    return RPExFullscreenVS(Position, UV);
}

float3 ShellLocal(float3 V)
{
    return float3(dot(V, ShellAxis[0].xyz), dot(V, ShellAxis[1].xyz), dot(V, ShellAxis[2].xyz));
}

// Local coordinates in shell radii. Stop at opaque geometry, including
// off-axis surfaces whose view Z is shorter than the distance along the ray.
void ShellRay(float2 UV, out float3 Eye, out float3 Direction, out float Limit)
{
    float2 ViewUV = (UV - ViewRect.xy) / ViewRect.zw;
    clip(min(ViewUV, 1.0 - ViewUV));
    float2 XY = (ViewUV * float2(2, -2) + float2(-1, 1)) * ProjInv.xy;
    float3 Ray = XY.x * CamRow[0].xyz + XY.y * CamRow[1].xyz - CamRow[2].xyz;
    float DistanceScale = length(Ray);
    Eye = ShellLocal(-ShellCentre.xyz) / ShellCentre.w;
    Direction = ShellLocal(Ray) / DistanceScale;
    float Depth = tex2D(SceneDepth, UV).r;
    Limit = Depth < 1.0 ? RPExLinearDepth(Depth, ProjZ) * DistanceScale / ShellCentre.w : 1.0e20;
}
