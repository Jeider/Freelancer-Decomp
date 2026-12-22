// Gas mines. The field submits screen bounds back to front in a single batch.
float4 Frame : register(c0);        // projection scale xy, simulation seconds, detail
float4 Remap : register(c1);        // camera viewport relative to the render target
float4 Tint : register(c0);         // field diffuse, fog start
float4 Fog : register(c1);          // fog colour, inverse linear range
float4 Depth : register(c2);        // device depth A + B / viewZ, inverse target size
float4 Limits : register(c3);       // radius and near plane, metres

sampler2D SceneDepth : register(s0);
sampler3D Smoke : register(s1);
sampler3D Medium : register(s2);
sampler3D Distant : register(s3);

struct Cloud
{
    float4 Position : POSITION;
    float3 Eye : TEXCOORD0;
    float3 Ray : TEXCOORD1;
    float4 Shape : TEXCOORD2;
    float3 Light : TEXCOORD3;
    float3 Drift : TEXCOORD4;
    float3 Curl : TEXCOORD5;
    float3 Distance : TEXCOORD6;    // view Z, highlight fade, projected diameter / target height
};

Cloud VSMain(float3 Centre : POSITION, float3 Right : NORMAL, float3 Up : TEXCOORD0,
             float3 Forward : TEXCOORD1, float3 Mine : TEXCOORD2, float2 Corner : TEXCOORD3)
{
    Cloud O;
    float Seed = frac(Mine.y);
    float Variation = frac(Seed * 37.61);
    float Distance = length(Centre);
    float Near = 1 - smoothstep(125, 270 + 145 * Frame.w, Distance);
    O.Shape = float4(Near, Seed * 6.2831853, Frame.z * (.24 + .17 * Variation), Mine.x);

    // Each mine has its own clock. One strike 20-60 s into each 80 s window
    // keeps consecutive strikes 40-120 s apart, even across window boundaries.
    float Offset = frac(Mine.z);
    float LocalTime = Frame.z + 80 * Offset;
    float Window = floor(LocalTime / 80);
    float3 Key = float3(Offset, Seed, frac(Window * .61803399));
    Key += dot(Key, Key.yzx + 9.19);
    float3 Roll = frac((Key.xxy + Key.yzz) * Key.zyx);

    float Age = LocalTime - 80 * Window - 20 - 40 * Roll.x;
    float Flash = saturate(1 - abs(Age) / .12);
    Flash += .46 * saturate(1 - abs(Age - .215) / .055);
    Flash *= .5 + .5 * Roll.y;
    O.Light = float3(Flash * Near, Frame.w, Roll.z);

    // Clamp to the camera's own viewport before applying its subrect.
    float3 C = Centre / 51;
    float2 Ndc = Corner;
    if (C.z > 1.001)
    {
        float Z = C.z * C.z - 1;
        float2 Tangent = (C.xy * C.z + Corner * sqrt(Z + C.xy * C.xy)) / Z;
        Ndc = clamp(Tangent * Frame.xy, -1, 1);
    }
    float2 Slope = Ndc / Frame.xy;
    O.Position = float4(Ndc * Remap.xy + Remap.zw, .5, 1);
    O.Ray = Forward + Right * Slope.x + Up * Slope.y;
    O.Eye = -(Right * C.x + Up * C.y + Forward * C.z);
    O.Distance = float3(Centre.z, smoothstep(120, 510, Distance),
                        51 * Frame.y * Remap.y / max(1, Distance));
    float T = O.Shape.z;
    O.Drift = float3(.027, -.016, .011) * T + O.Shape.y * float3(.13, .31, .23);
    O.Curl = sin(float3(.83, -.57, .71) * T + float3(0, 2, 4) + O.Shape.y);
    // Vary the viewing axis of the shared cloud between mines. Keep the
    // orientation fixed in the field while the camera moves around it.
    float Angle = O.Shape.y * 2;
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

float4 PSMain(Cloud I, float2 Pixel : VPOS) : COLOR0
{
    float RayLength = length(I.Ray);
    float3 Ray = I.Ray / RayLength;
    float Mid = -dot(I.Eye, Ray);
    float3 Closest = I.Eye + Ray * Mid;
    float Delta = 1 - dot(Closest, Closest);
    clip(Delta);
    float Half = sqrt(Delta);

    // Integrate only the portion of the cloud in front of opaque geometry.
    float Device = tex2Dlod(SceneDepth, float4((Pixel + .5) * Depth.zw, 0, 0)).r;
    float SceneZ = Device < 1 ? -Depth.y / max(Depth.x - Device, 1e-8) : 1e8;
    float Units = RayLength / Limits.x;
    float Start = max(Limits.y * Units, Mid - Half);
    float End = min(SceneZ * Units, Mid + Half);
    clip(End - Start);

    float Near = I.Shape.x;
    // Keep the banks resolved while they still cover dozens of pixels.
    // Distant mines never run the near-field animation to get this detail.
    float Quality = saturate(I.Light.y / 3);
    float Detail = Near * Quality;
    float Diameter = I.Distance.z / Depth.w;
    float Budget = 8 + 8 * Quality * smoothstep(24, 66, Diameter);
    float Samples = lerp(Budget, 76, Detail * Detail);
    float Step = 2 / Samples;
    float First = ceil((Start - Mid) / Step);
    float Count = floor((End - Mid) / Step) - First + 1;
    float3 P = Closest + Ray * (First * Step);
    float MediumWeight = smoothstep(8, 14, Samples);
    float FineWeight = smoothstep(16, 52, Samples);
    float3 Air = Tint.rgb;
    float3 Ice = lerp(Air, 1, .66 - .12 * I.Distance.y);
    float Density = I.Shape.w * (12 + 3 * Near);
    float Flash = I.Light.y > 1.5 ? I.Light.x : 0;
    float3 Radiance = 0;
    float Tr = 1;
    float Occlusion = 1;
    [loop] for (int i = 0; i < Count; ++i)
    {
        // Fill more of the existing mine bounds, preserving the soft outer edge.
        float3 Q = P * .925;
        [branch] if (Near > 0)
        {
            float Eddy = tex3Dlod(Smoke, float4(P * .39 + I.Drift, 0)).a - .5;
            Q += Near * (.24 * Eddy * I.Curl + .085 * cross(P, I.Curl)) * saturate(3 * (1 - dot(P,P)));
        }
        // RP9 volumes have one mip each. Sample a second level only while
        // crossing between them. The 14-16 step range uses only the 32^3 map.
        float4 UV = float4(Q * .5 + .5, 0);
        float4 S;
        [branch] if (MediumWeight <= 0)
            S = tex3Dlod(Distant, UV);
        else if (FineWeight >= 1)
            S = tex3Dlod(Smoke, UV);
        else
        {
            S = tex3Dlod(Medium, UV);
            [branch] if (MediumWeight < 1)
                S = lerp(tex3Dlod(Distant, UV), S, MediumWeight);
            [branch] if (FineWeight > 0)
                S = lerp(S, tex3Dlod(Smoke, UV), FineWeight);
        }

        float Radius2 = dot(P,P);
        float Edge = saturate(5 * (1 - Radius2));
        float At = Mid + (First + i) * Step;
        Edge *= saturate((End - At) / Step) * saturate((At - Start) / Step);
        float Bank = max(0, S.r - .016) * 1.24;
        float A = 1 - exp2(-Density * Step * Bank * Edge);
        float Filament = 2 * S.b + 3.8 * max(0, S.b - .13);
        float3 Lit = Air * (.035 + 1.25 * S.g * S.g) + Ice * Filament;
        Lit += Air * (.23 * exp2(-9 * Radius2));
        Lit += Flash * Ice * (1.35 * exp2(-14 * (P.y*P.y + P.z*P.z) - 3 * Radius2));
        Radiance += Tr * A * Lit;
        Tr *= 1 - A;
        if (First + i < 0) Occlusion = Tr;
        P += Ray * Step;
    }

    [branch] if (Flash > 0 && I.Light.y > 2.5 && Mid > Start && Mid < End && Tr < .9)
    {
        float Phase = I.Light.z * 6.2831853;
        float Gap = 1, Fork = 1;
        [loop] for (int Branch = 0; Branch < 3; ++Branch)
        {
            float Side = Branch == 0 ? 1 : -1;
            if (Branch == 2) Side = I.Light.z < .5 ? .51 : -.51;
            float D = ArcDistance(I.Eye, Ray, Phase + (Branch == 2 ? 3.8 : 0), Side);
            if (Branch == 2) Fork = D;
            else Gap = min(Gap, D);
        }
        float Bolt = exp2(-260 * Gap) + .19 * exp2(-39 * Gap) + .54 * exp2(-280 * Fork);
        Radiance += Ice * (Flash * 2.8 * Bolt * Occlusion * smoothstep(.1, .53, 1 - Tr));
    }

    // Only the dense folds cast an extra shadow on gas behind them.
    // Keep the gaps open and roll off the more distant highlights.
    float Alpha = 1 - Tr;
    float Fold = smoothstep(.06, .48, Alpha);
    Alpha += Tr * Fold * (.19 + .28 * Near);
    Radiance *= 1 - .19 * I.Distance.y;
    float3 Hot = max(Radiance - .52, 0);
    Radiance = min(Radiance, .52) + Hot / (1 + 2.3 * Hot);
    float Haze = saturate((I.Distance.x - Tint.w) * Fog.w);
    return float4(lerp(Radiance, Fog.rgb * Alpha, Haze), Alpha);
}
