// Standalone visual study. Reuse the production candidate's simulation clock
// and strike schedule so the two views always show the same event.
#include "../../DATA_EXTRA/SHADERS/gas_puff.hlsl"

sampler3D Smoke : register(s1);

struct Cloud
{
    float4 Position : POSITION;
    float3 Eye : TEXCOORD0;
    float3 Ray : TEXCOORD1;
    float4 Shape : TEXCOORD2;
    float3 Light : TEXCOORD3;
    float3 Drift : TEXCOORD4;
    float3 Curl : TEXCOORD5;
};

Cloud VSCloud(float3 Corner : POSITION, float3 Centre : NORMAL, float2 UV : TEXCOORD0)
{
    Cloud O;
    Puff Mine = VSMain(Centre, Centre, UV);
    O.Shape = Mine.Shape;
    O.Light = Mine.Light;

    // Project the sphere's tangents. The quad only bounds the work on screen.
    float3 C = ToView(Centre) / 51;
    float2 Scale = float2(Projection[0].x, Projection[1].y);
    float2 Slope = Corner.xy / Scale;
    if (C.z > 1.001)
    {
        float Z = C.z * C.z - 1;
        Slope = (C.xy * C.z + Corner.xy * sqrt(Z + C.xy * C.xy)) / Z;
    }
    O.Position = float4(Slope * Scale, .5, 1);
    O.Ray = View[2].xyz + View[0].xyz * Slope.x + View[1].xyz * Slope.y;
    O.Eye = -(View[0].xyz * C.x + View[1].xyz * C.y + View[2].xyz * C.z);
    float T = Mine.Shape.z;
    O.Drift = float3(.027, -.016, .011) * T + Mine.Shape.y * float3(.13, .31, .23);
    O.Curl = sin(float3(.83, -.57, .71) * T + float3(0, 2, 4) + Mine.Shape.y);
    // Vary the viewing axis of the shared cloud between mines. Keep the
    // orientation fixed in the field while the camera moves around it.
    float Angle = Mine.Shape.y * 2;
    float2 U = float2(cos(Angle), sin(Angle));
    float2 V = float2(-U.y, U.x);
    O.Eye.xz = float2(dot(O.Eye.xz, U), dot(O.Eye.xz, V));
    O.Ray.xz = float2(dot(O.Ray.xz, U), dot(O.Ray.xz, V));
    return O;
}

// Project a broken discharge inside the cloud. Only evaluated during a flash.
float ArcDistance(float3 Eye, float3 Ray, float Phase, float Side)
{
    float3 A = float3(0, .04, 0) - Eye;
    float Gap = 1;
    [loop] for (int i = 1; i <= 21; ++i)
    {
        float X = i * .027 * Side;
        float Y = X * (.46 - .15 * Phase) + .069 * sin(13*X + Phase);
        Y += .024 * sin(47*X - Phase) + .015 * sin(231*X + Phase);
        float3 B = float3(X, .04 + Y, .09 * sin(X * 8) + .02 * sin(X * 125)) - Eye;
        float3 Edge = cross(B - A, Ray);
        float3 D = cross(A, Ray);
        D += Edge * saturate(-dot(D, Edge) / max(1e-8, dot(Edge, Edge)));
        Gap = min(Gap, dot(D, D));
        A = B;
    }
    return sqrt(Gap);
}

float4 PSCloud(Cloud I) : COLOR0
{
    float3 Ray = normalize(I.Ray);
    float Mid = -dot(I.Eye, Ray);
    float3 Closest = I.Eye + Ray * Mid;
    float Delta = 1 - dot(Closest, Closest);
    clip(Delta);
    float Half = sqrt(Delta);
    float Start = max(0, Mid - Half);
    float Length = Mid + Half - Start;
    clip(Length);

    float Near = I.Shape.x;
    float Detail = Near * saturate(I.Light.y / 3);
    // A centred lattice lets new samples enter at the transparent ends.
    // Widen the 3D texture filter as the spacing grows.
    float Step = 2 / (8 + 68 * Detail * Detail);
    float First = ceil((Start - Mid) / Step);
    float Count = floor(Half / Step) - First + 1;
    float Mip = max(0, log2(Step * 45));
    float3 P = Closest + Ray * (First * Step);
    float3 Air = Tint.rgb;
    float3 Ice = lerp(Air, 1, .52);
    float Density = I.Shape.w * (7.5 + 5.5 * Near);
    float Flash = I.Light.y > 1.5 ? I.Light.x : 0;
    float3 Radiance = 0;
    float Tr = 1;
    float Occlusion = 1;
    [loop] for (int i = 0; i < Count; ++i)
    {
        float3 Q = P;
        [branch] if (Near > 0)
        {
            float Eddy = tex3Dlod(Smoke, float4(P * .39 + I.Drift, 0)).a - .5;
            Q += Near * (.24 * Eddy * I.Curl + .085 * cross(P, I.Curl)) * saturate(3 * (1 - dot(P,P)));
        }
        float4 S = tex3Dlod(Smoke, float4(Q * .5 + .5, Mip));
        float Radius2 = dot(P,P);
        float A = 1 - exp2(-Density * Step * S.r * saturate(5 * (1 - Radius2)));
        float3 Lit = Air * (.045 + 1.57 * S.g * S.g) + Ice * (3.4 * S.b);
        Lit += Air * (.37 * exp2(-9 * Radius2));
        Lit += Flash * Ice * (1.35 * exp2(-14 * (P.y*P.y + P.z*P.z) - 3 * Radius2));
        Radiance += Tr * A * Lit;
        Tr *= 1 - A;
        if (dot(P, Ray) < 0) Occlusion = Tr;
        P += Ray * Step;
    }
    [branch] if (Flash > 0 && I.Light.y > 2.5)
    {
        float Phase = I.Light.z * 6.2831853;
        float Gap = min(ArcDistance(I.Eye, Ray, Phase, 1), ArcDistance(I.Eye, Ray, Phase, -1));
        float Bolt = exp2(-260 * Gap) + .19 * exp2(-39 * Gap);
        float Side = I.Light.z < .5 ? 1 : -1;
        float Fork = ArcDistance(I.Eye, Ray, Phase + 3.8, .51 * Side);
        Bolt += .54 * exp2(-280 * Fork);
        Radiance += Ice * (Flash * 2.8 * Bolt * Occlusion * smoothstep(.1, .53, 1 - Tr));
    }
    float3 Hot = max(Radiance - .52, 0);
    Radiance = min(Radiance, .52) + Hot / (1 + 2.3 * Hot);
    return float4(Radiance, 1 - Tr);
}
