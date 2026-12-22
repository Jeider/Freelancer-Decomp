// Optional example. No system selects this shader by default.
#include "nebula_shell.hlsli"

float4 PSMain(float2 UV : TEXCOORD0) : COLOR0
{
    float3 Eye, Dir;
    float Limit;
    ShellRay(UV, Eye, Dir, Limit);

    // See the inside of a unit sphere, with a drifting band in its local frame.
    float B = dot(Eye, Dir);
    float Disc = B * B + 1.0 - dot(Eye, Eye);
    clip(Disc);
    float T = sqrt(max(Disc, 0.0)) - B;
    clip(min(T, Limit - T));
    float3 P = Eye + Dir * T;
    float Phase = ShellParams.x * 0.18;
    float Latitude = P.y + 0.12 * sin(P.x * 5 + Phase) + 0.06 * sin(P.z * 11 - Phase);
    float Band = exp2(-36.0 * Latitude * Latitude);
    return float4(ShellTint.rgb, ShellTint.a * (0.12 + 0.88 * Band));
}
