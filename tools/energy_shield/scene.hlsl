// Only used by the standalone preview. The shield shader has no sky or laser inputs.
sampler3D Noise : register(s0);
float4 Right : register(c0);
float4 Up : register(c1);
float4 Look : register(c2);
float4 Power : register(c3);

float3 Stars(float2 P, float Seed)
{
    float2 Cell = floor(P);
    float3 H = frac(float3(Cell.xyx + Seed) * float3(0.1031, 0.1030, 0.0973));
    H += dot(H, H.yzx + 33.33);
    H = frac((H.xxy + H.yzz) * H.zyx);
    float2 S = frac(P) - 0.14 - 0.72 * H.xy;
    float D = dot(S, S);
    float Flux = saturate((H.z - 0.85) * 6.67);
    float Bright = pow(Flux, 6);
    float3 Colour = lerp(float3(0.48, 0.64, 1), float3(1, 0.84, 0.72), H.y);
    return Colour * Bright * (1.3 * exp2(-D * 850) + 0.18 * exp2(-D * 75));
}

float4 Sky(float2 UV : TEXCOORD0) : COLOR0
{
    float3 V = normalize(Look.xyz + (2 * UV.x - 1) * Right.xyz + (1 - 2 * UV.y) * Up.xyz);
    float3 P = float3(V.x, V.y + 0.52 * V.x, V.z);
    float3 A = tex3D(Noise, P * 0.64).rgb - 0.5;
    float3 B = tex3D(Noise, P * 1.53 + A * 0.4).rgb - 0.5;
    float3 C = tex3D(Noise, P * 4.7 - B * 0.56).rgb - 0.5;
    float3 D = tex3D(Noise, P * 13.2 + C * 0.61).rgb - 0.5;
    float Dust = B.g + C.r * 0.51 + D.b * 0.24 + A.r;
    float Nebula = exp2(-abs(P.y - A.b - 0.44 * B.b - Dust * 0.24) * 4.2);
    float3 Col = float3(0.012, 0.014, 0.045);
    Col += float3(0.11, 0.035, 0.18) * saturate(A.g + 0.35 + B.r);
    Col += lerp(float3(0.025,0.07,0.22),float3(0.28,0.09,0.30),saturate(A.b * 2 + 0.4))
         * Nebula * saturate(0.50 + Dust * 1.4);
    Col += float3(0.14, 0.24, 0.31) * pow(saturate(Dust + 0.45), 4) * Nebula;
    float2 Grid = float2(atan2(V.x, V.z), asin(V.y));
    Col += Stars(Grid * 62, 18) + Stars(Grid * 127, 39) * 0.66 + Stars(Grid * 217, 8) * 0.38;
    return float4(Col, 1);
}

row_major float4x4 LocalToClip : register(c0);
struct BeamPoint
{
    float4 Position : POSITION;
    float2 UV : TEXCOORD0;
};
BeamPoint BeamVS(float3 P : POSITION, float2 UV : TEXCOORD0)
{
    BeamPoint Out;
    Out.Position = mul(float4(P, 1), LocalToClip);
    Out.UV = UV;
    return Out;
}

float4 Laser(float2 UV : TEXCOORD0) : COLOR0
{
    float R = abs(UV.y);
    float3 Col = lerp(float3(0.22,0.8,1), float3(1,0.68,0.23), Power.x);
    float Halo = exp2(-R * 6) * 0.26 + exp2(-R * 19) * 0.55;
    float Core = exp2(-R * R * 430);
    float End = 1 - smoothstep(0.90, 1, abs(UV.x));
    return float4((Col * Halo + lerp(Col, 1, 0.64) * Core) * End * Power.y, 0);
}
