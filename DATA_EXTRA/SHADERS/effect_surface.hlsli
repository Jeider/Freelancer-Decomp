// EffectSurface. All positions, noise periods and fade ranges are in authored
// metres. Both shell and attached passes use premultiplied colour and scene Z.
float4 View[3] : register(c0);
float4 Projection[4] : register(c3);
float4 Remap : register(c7);
float4 DepthRange : register(c8); // near, span, -1 billboard / 0 mesh / 1 ribbon
float4 VertexEye : register(c9);

struct Surface
{
    float4 Position : POSITION;
    float3 P : TEXCOORD0;
    float3 N : TEXCOORD1;
    float2 UV : TEXCOORD2;
    float4 Bounds : TEXCOORD3;
};

Surface VSMain(float3 P : POSITION, float3 Normal : NORMAL, float2 UV : TEXCOORD0)
{
    Surface Out;
    if (DepthRange.z < 0)
    {
        float3 Right = normalize(View[0].xyz);
        float3 Up = normalize(View[1].xyz);
        P = P.x * Right + P.y * Up;
        Normal = normalize(View[2].xyz);
    }
    else if (DepthRange.z > 0)
    {
        float3 Across = cross(Normal, VertexEye.xyz);
        P += Across * rsqrt(max(dot(Across, Across), 1e-10)) * UV.x;
        UV.x = sign(UV.x);
    }
    float4 M = float4(P, 1);
    float4 V = float4(dot(M,View[0]), dot(M,View[1]), dot(M,View[2]), 1);
    float4 H = float4(dot(V,Projection[0]), dot(V,Projection[1]),
                      dot(V,Projection[2]), dot(V,Projection[3]));
    Out.Bounds = H.w * 1.00001 + float4(H.xy, -H.xy);
    H.xy = H.xy * Remap.xy + H.w * Remap.zw;
    H.z = H.z * DepthRange.y + H.w * DepthRange.x;
    Out.Position = H;
    Out.P = P;
    Out.N = Normal;
    Out.UV = UV;
    return Out;
}

sampler3D NoiseMap : register(s0);
float4 EyeTime : register(c0);
float4 Visibility : register(c1); // gain, fade start, inverse span, far plane
float4 Color : register(c2);      // colour and brightness
float4 Glow : register(c3);       // scattering colour and brightness
float4 Noise : register(c4);      // period, detail frequency, warp, detail mix
float4 Flow : register(c5);       // axial m/s, spin rad/s, twist rad/m, evolution cycles/s
float4 Density : register(c6);    // noise low, high, floor, absorption
float4 Edge : register(c7);       // per material
float4 Accent : register(c8);     // secondary scattering colour and brightness
float4 Turbulence : register(c9); // eddy frequency, displacement, ridge sharpness and gain
float4 Ribbons : register(c10);   // angular scale, stretch, transition along meridian, outer weight
float4 NearFade : register(c11);  // xy fade range, z far LOD weight

#include "energy_density.hlsli"
float4 WallEye : register(c12);   // xyz in wall coordinates, w outer radius (0 in clear space)
float4 WallX : register(c13);     // effect to wall axes, w thickness
float4 WallY : register(c14);     // w samples per side
float4 WallZ : register(c15);
float4 WallNoise : register(c16);
float4 WallFlow : register(c17);
float4 WallDensity : register(c18);
float4 WallEdge : register(c19);
float4 WallTurbulence : register(c20);

sampler2D FrontWall : register(s2);
float4 FrontUV : register(c21);

float NearWallTransmission(float3 Delta, float4 Bounds)
{
    float3 ToPoint = float3(dot(WallX.xyz,Delta),dot(WallY.xyz,Delta),dot(WallZ.xyz,Delta));
    float3 Ray = normalize(ToPoint);
    float B = -dot(WallEye.xyz,Ray);
    float Impact2 = max(0, dot(WallEye.xyz,WallEye.xyz) - B*B);
    float Inner = WallEye.w - WallX.w;
    float Entry = B - sqrt(max(Inner*Inner - Impact2,0));
    float Stop = min(length(ToPoint), Entry);
    if (Stop <= 0) return 1;
    if (Stop >= WallX.w) return 0;
    // Inside the cavity the whole near interval was already sampled.
    // A ribbon intersecting the plasma still needs a shorter integral.
    [branch] if (FrontUV.x>0 && Stop>=Entry && Impact2<Inner*Inner)
    {
        float2 Ndc = (Bounds.xy-Bounds.zw)*1.00001/(Bounds.x+Bounds.z);
        return saturate(tex2Dlod(FrontWall,float4(Ndc*FrontUV.xy+FrontUV.zw,0,0)).a-1);
    }
    float Step = Stop / WallY.w;
    float Transmission = 1;
    [loop] for (int I=0; I<int(WallY.w); ++I)
    {
        float3 P = WallEye.xyz + Ray * ((I+0.5)*Step);
        float Depth = saturate((WallEye.w-length(P))/WallX.w);
        float3 Rotated;
        float4 Eddy, Bank, Body, Fine;
        float Mass;
        float Absorption = EnergyDensity(P, Depth, EyeTime.w, WallNoise, WallFlow, WallDensity,
                                         WallEdge, WallTurbulence, Rotated, Eddy, Bank, Body, Fine, Mass);
        Transmission *= exp2(-Absorption * Step * WallDensity.w / WallX.w);
        if (Transmission < 0.001) break;
    }
    return Transmission * (1-smoothstep(1-WallEdge.x,1,Stop/WallX.w));
}

float Attenuation(Surface In)
{
    clip(In.Bounds);
    float D = length(In.P - EyeTime.xyz);
    float End = min(Visibility.y + rcp(Visibility.z), Visibility.w);
    float Start = min(Visibility.y, End - rcp(Visibility.z));
    float Weight = Visibility.x * (1 - smoothstep(max(Start,0), End, D));
    if (NearFade.y > NearFade.x) Weight *= smoothstep(NearFade.x, NearFade.y, D);
    [branch] if (WallEye.w > 0) Weight *= NearWallTransmission(In.P-EyeTime.xyz,In.Bounds);
    return Weight;
}

float2 Swirl(float2 XZ, float Angle)
{
    float S, C;
    sincos(Angle, S, C);
    return float2(C*XZ.x - S*XZ.y, S*XZ.x + C*XZ.y);
}

float Clouds(float3 P)
{
    float3 Q = P / Noise.x;
    float T = EyeTime.w * Flow.w;
    float4 A = tex3D(NoiseMap, Q + float3(T,0,0));
    float3 B = Q + (A.gbr - 0.5) * Noise.z;
    float4 C = tex3D(NoiseMap, B - float3(0,0,T));
    float D = C.r;
    [branch] if (NearFade.z < 1)
    {
        float3 Fine = B * Noise.y + (C.gbr - 0.5) * Noise.z + float3(0,T,0);
        float Detail = tex3Dlod(NoiseMap, float4(Fine,0)).r;
        D = lerp(D, Detail, Noise.w * (1-NearFade.z));
    }
    return lerp(Density.z, 1, smoothstep(Density.x,Density.y,D));
}

// Advection in noise space. Large cells carry smaller curls and broken wisps.
// xyz store the cloud mass, light caught in folds and the secondary tint.
float3 CloudStructure(float3 Q, float T)
{
    float4 Eddy = tex3D(NoiseMap, Q * Turbulence.x + float3(0, T, 0));
    float3 Curl = Q + (Eddy.gbr - 0.5) * Turbulence.y;
    float4 Bank = tex3D(NoiseMap, Curl - float3(T, 0, 0));
    float3 Fold = Curl + (Bank.brg - 0.5) * Noise.z;
    float4 Body = tex3D(NoiseMap, Fold + float3(0, 0, T));
    float4 Detail = 0.5, Lace = 0.5;
    [branch] if (NearFade.z < 1)
    {
        float3 Fine = Fold.zxy * Noise.y + Body.gbr;
        Detail = tex3Dlod(NoiseMap, float4(Fine,0));
        Lace = tex3Dlod(NoiseMap, float4(Fine.yzx * Noise.y + Detail.brg,0));
        Detail = lerp(Detail,0.5,NearFade.z);
        Lace = lerp(Lace,0.5,NearFade.z);
    }
    float Base = lerp(Body.r, Detail.r, Noise.w) + (Lace.r - 0.5) * Noise.w * Noise.w;
    float D = lerp(Density.z, 1, smoothstep(Density.x, Density.y, Base));

    // Integrate the narrowest filaments over the pixel footprint.
    float Vein = Body.g - 0.5 + (Detail.b - 0.5 + (Lace.g - 0.5) * Noise.w) * Noise.w;
    float Width = 1 + fwidth(Vein) * Turbulence.z;
    float Ridge = exp2(-abs(Vein) * Turbulence.z / Width) / Width;
    float Light = Ridge * Turbulence.w * Detail.r * (Bank.b + Lace.r);
    return float3(D, D * Light, smoothstep(Density.x, Density.y, Eddy.b));
}

float4 Scatter(float Weight, float D, float Highlight)
{
    float3 Light = Color.rgb * (D * Color.a) + Glow.rgb * (Highlight * Glow.a);
    return float4(Light * Weight, saturate(Weight * D * Density.w));
}
