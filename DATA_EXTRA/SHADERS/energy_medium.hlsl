#include "energy_field.hlsli"

// Only the suspended mist moves.
float3 Current(float3 P)
{
    float S,C;
    sincos(Flow.y * EyeTime.w + Flow.z * P.y,S,C);
    P.xz = float2(C*P.x-S*P.z,S*P.x+C*P.z);
    P.y += Flow.x * EyeTime.w;
    return P;
}

float4 Suspension(float3 P)
{
    float T = EyeTime.w * Flow.w;
    float3 Q = Current(P) / Noise.x;
    float4 Bank = tex3Dlod(NoiseMap,float4(Q + float3(T,0,0),0));
    float3 Fold = Q + (Bank.gbr - 0.5) * Turbulence.y;
    float4 Mass = tex3Dlod(NoiseMap,float4(Fold - float3(0,0,T),0));
    float4 Fine = tex3Dlod(NoiseMap,float4(Fold * Noise.y + (Mass.gbr - 0.5)*Noise.z,0));
    float DensityHere = smoothstep(Density.x,Density.y,lerp(Mass.r,Fine.r,Noise.w));
    float Vein = Mass.g - 0.5 + (Fine.b - 0.5)*Noise.w;
    float Strand = exp2(-abs(Vein)*Turbulence.z) * Fine.r;
    float3 Tint = lerp(Glow.rgb*Glow.a,Accent.rgb*Accent.a,Bank.b);
    float3 Light = Color.rgb*Color.a + Tint*(DensityHere*Turbulence.x + Strand*Turbulence.w);
    return float4(Light,lerp(Density.z,1,DensityHere));
}

// One fixed field in zone space. The channels control brightness, broad
// caustics and colour independently. No animation or camera-space UVs.
float4 HullLight(float3 P, float3 Normal, float Path)
{
    float3 Q = (P + P.yzx * Ribbons.y) / max(Ribbons.x,1);
    float4 Field = tex3Dlod(NoiseMap,float4(Q,0));
    float Ridge = (Field.g - 0.5) * Ribbons.z;
    float Focus = rcp(1 + Ridge*Ridge);
    float3 ToCore = -P / max(length(P),1);
    float Facing = dot(Normal,ToCore);
    float3 Cyan = Glow.rgb*Glow.a, Violet = Accent.rgb*Accent.a;
    float3 Light = Cyan * pow(saturate(Facing),Edge.z) * Edge.w;
    Light += Violet * saturate(-Facing) * Edge.y * Field.r;
    float3 Tint = lerp(Violet,Cyan,smoothstep(Density.x,Density.y,Field.b));
    Light += Tint * (Focus + Field.a*Noise.w) * Ribbons.w * Field.r;

    // Approximate the short column in front of a hull with the same sample.
    float Transmission = exp2(-Density.w * lerp(Density.z,1,Field.r) * Path);
    float3 Haze = Color.rgb*Color.a + Tint*(Field.r*Turbulence.x);
    return float4(lerp(Haze,Light,Transmission),1-Transmission*(1-Edge.x));
}

// On a silhouette the default two-pixel derivative may reach a different
// object. Reconstruct the slope on the side closest to the centre sample.
float3 SurfaceSlope(WallVertex In, float3 Hit, float2 Pixel, float3 Delta)
{
    float A = tex2Dlod(Depth,float4(In.UV-Pixel,0,0)).r;
    float B = tex2Dlod(Depth,float4(In.UV+Pixel,0,0)).r;
    float2 Z = saturate((float2(A,B)-In.ZRange.x)/In.ZRange.y);
    float3 Back = Hit - (In.Ray-Delta) * (RPExLinearDepth(Z.x,ProjectionZ)*Wall.w);
    float3 Front = (In.Ray+Delta) * (RPExLinearDepth(Z.y,ProjectionZ)*Wall.w) - Hit;
    return dot(Back,Back) < dot(Front,Front) ? Back : Front;
}

float4 PSMain(WallVertex In) : COLOR0
{
    float3 Eye = EyeTime.xyz;
    float3 Ray = normalize(In.Ray);
    float Distance = SceneDistance(In);
    // Take derivatives before discarding pixels. A quad straddling a
    // silhouette has no usable normal and must not light the background.
    float3 Hit = Ray * min(Distance,NearFade.y);
    float3 Dx = ddx(Hit), Dy = ddy(Hit);
    float2 Pixel = float2(ddx(In.UV.x),ddy(In.UV.y));
    float3 Right = ddx(In.Ray), Down = ddy(In.Ray);
    float Scale = max(length(Right),length(Down)) * Distance;
    clip(1 - abs(In.Bounds));
    clip(Distance-Visibility.y);
    float Path = saturate((Distance-Visibility.y)*Visibility.z);
    float4 Hull = 0;
    // A zero pattern period leaves nearby opaque surfaces untouched.
    // The distant mist still fades in and stops at the scene depth.
    bool LightHulls = Ribbons.x > 0;
    [branch] if (!LightHulls && Distance <= NearFade.x)
        return 0;
    [branch] if (LightHulls && Distance < NearFade.y)
    {
        if (length(Dx) > 4*Scale) Dx = SurfaceSlope(In,Hit,float2(Pixel.x,0),Right);
        if (length(Dy) > 4*Scale) Dy = SurfaceSlope(In,Hit,float2(0,Pixel.y),Down);
        float3 N = cross(Dx,Dy);
        N = max(length(Dx),length(Dy)) < 8*Scale && dot(N,N) > 0 ? normalize(N) : 0;
        if (dot(N,Ray) > 0) N = -N;
        Hull = HullLight(Eye+Hit,N,Path);
        [branch] if (Distance <= NearFade.x)
            return Hull * Visibility.x;
    }

    float Samples = lerp(Wall.z,NearFade.w,NearFade.z);
    float Step = Path / Samples;
    float3 Light = 0;
    float Transmission = 1;
    [loop] for (int I=0; I<Samples; ++I)
    {
        float Span = Step * saturate(Samples-I);
        float Travel = Visibility.y + (I*Step + 0.5*Span) / Visibility.z;
        float4 Sample = Suspension(Eye + Ray*Travel);
        float Extinction = exp2(-Density.w * Sample.a * Span);
        Light += Sample.rgb * (Transmission * (1-Extinction));
        Transmission *= Extinction;
    }
    float4 Mist = float4(Light,1-Transmission);
    return lerp(Hull,Mist,smoothstep(NearFade.x,NearFade.y,Distance)) * Visibility.x;
}
