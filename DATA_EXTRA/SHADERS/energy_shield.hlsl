// Station shield, SM3. Unit sphere centred on the effect hardpoint.
// Both faces, depth test on, depth writes off, additive ONE/ONE.
// s0 = BuildTradeLaneNoise, linear filtering and wrap on all three axes.
float4 ViewRow[3] : register(c0); // local metres to camera-relative +Z view
float4 ProjectionRow[4] : register(c3);
float4 Remap : register(c7);
float4 Size : register(c8); // radius in metres, min depth, depth span
struct Surface
{
    float4 Position : POSITION;
    float3 Local : TEXCOORD0;
    float4 Bounds : TEXCOORD1;
};
Surface VSMain(float3 P : POSITION)
{
    Surface Out;
    float4 M = float4(P * Size.x, 1);
    float4 View = float4(dot(M, ViewRow[0]), dot(M, ViewRow[1]), dot(M, ViewRow[2]), 1);
    Out.Position = float4(dot(View, ProjectionRow[0]), dot(View, ProjectionRow[1]),
                          dot(View, ProjectionRow[2]), dot(View, ProjectionRow[3]));
    Out.Bounds = Out.Position.w * 1.00001 + float4(Out.Position.xy, -Out.Position.xy);
    Out.Position.xy = Out.Position.xy * Remap.xy + Out.Position.w * Remap.zw;
    Out.Position.z = Out.Position.z * Size.z + Out.Position.w * Size.y;
    Out.Local = P;
    return Out;
}

sampler3D Noise : register(s0);
float4 Eye : register(c0);   // camera in local coordinates divided by radius
float4 State : register(c1); // seconds, opacity, shutdown 0..1, positive beam power
float4 Tint : register(c2);  // RGB
float4 Axis : register(c3);  // local feed axis, negative beam power

float4 Field(float3 P)
{
    return tex3D(Noise, P) - 0.5;
}

// A narrow current with a softer corona. Filter the core over its pixel footprint.
float Filament(float D, float Width)
{
    float W = max(Width, 0.65 * fwidth(D));
    float X = D / W;
    return exp2(-X * X) * (Width / W);
}

float4 PSMain(Surface In) : COLOR0
{
    clip(In.Bounds);
    float3 N = normalize(In.Local);
    float Facing = dot(N, normalize(Eye.xyz - N));
    float Mu = abs(Facing);
    float T = State.x;

    // Transport the pattern on the sphere in the station's frame. Sampling
    // volume noise directly on the normal keeps both poles and the seam continuous.
    float3 Drift = float3(0.013, -0.024, 0.009) * T;
    float4 A = Field(N * 0.84 + Drift);
    float3 P = N + 0.26 * A.gbr;
    float4 B = Field(P * 1.8 - Drift * 1.4);
    P += 0.095 * B.brg;
    float4 C = Field(P * 4.7 + Drift * 1.9);
    float4 D = Field(P * 11.6 + C.gbr * 0.38 - Drift * 2.8);
    float4 E = Field(P * 26.0 + D.brg * 0.42 + Drift * 3.2);

    float3 Blue = Tint.rgb * float3(0.30, 0.52, 0.94);
    float3 Ice = lerp(Tint.rgb, float3(0.85, 1.0, 1.0), 0.52);
    float Edge = exp2(-Mu * 5.2);
    float Density = saturate(0.45 + 1.75 * A.r + 1.25 * B.r + 0.65 * C.r);
    float Sheet = A.b + 0.44 * B.g + 0.14 * C.b + 0.042 * D.g;
    float Silk = exp2(-abs(Sheet) * 14) + 0.6 * exp2(-abs(Sheet + 0.084) * 34);
    float3 Light = Blue * (0.014 + 0.32 * Edge + 0.056 * Density);
    Light += (0.055 + 0.47 * Edge) * Density * (0.35 + Silk) * Tint.rgb;
    Light += Ice * exp2(-Mu * 26) * (0.32 + Density * 0.6);

    // Forks share the same root. Short-lived patches of charge illuminate
    // portions of the network independently of the slower plasma underneath.
    float Bolt = A.g + B.r * 0.62 + C.g * 0.24 + D.b * 0.104 + E.g * 0.046;
    float Fork = Bolt + (C.r + D.g * 0.48 + E.r * 0.23) * 0.32;
    float Charge = Field(N * 1.16 + T * float3(0.10, 0.17, -0.074)).g;
    float Flash = smoothstep(0.045, 0.29, Charge + 0.29 * B.b);
    float Current = Filament(Bolt, 0.009) + 0.40 * Filament(Fork, 0.006);
    float Glow = exp2(-abs(Bolt) * 23) + 0.38 * exp2(-abs(Fork) * 31);
    Light += (0.028 + 1.26 * Flash) * (Ice * Current + Blue * Glow * 0.48);

    // Great-circle distance from the two beam contacts, in radians.
    float Pole = dot(N, Axis.xyz);
    float Power = Pole >= 0 ? State.w : Axis.w;
    float Angle = acos(saturate(abs(Pole)));
    float Phase = Angle - T * 0.42 + 0.055 * Sheet;
    float Crest = frac(Phase / 0.78 + 0.5) - 0.5;
    float Ripple = exp2(-abs(Crest) * 39) + 0.20 * exp2(-abs(Crest) * 7);
    float Feed = exp2(-Angle * 3) * Power;
    float3 Amber = float3(1.0, 0.74, 0.38);
    float3 Wave = lerp(Tint.rgb, Amber, exp2(-Angle * 5));
    Light += Feed * (Wave * Ripple * (1.3 + Density) + Blue * 0.22);
    Light += Power * Amber * (exp2(-Angle * 19) * 2.3 + 0.46 * exp2(-abs(Angle-0.085) * 95));

    // The station releases the field separately from the two beam contacts.
    float Gap = Angle + 0.26 * Sheet + 0.052 * E.r + 0.35 - State.z * 2.5;
    Light += Ice * (0.25 + 1.5 * Density) * exp2(-abs(Gap) * 18) * saturate(State.z * 12);
    Light *= smoothstep(-0.15, 0.12, Gap) * (1 - smoothstep(0.89, 1, State.z));
    float Side = Facing < 0 ? 0.32 : 1.0;
    return float4(Light * Side * State.y, 0);
}

// Optional second pass on the same sphere with Size.x = radius * 1.12.
// The distance from the view ray to the centre gives a soft halo outside
// the silhouette without a screen copy. Each face contributes half.
float4 PSHalo(Surface In) : COLOR0
{
    clip(In.Bounds);
    float3 Ray = normalize(In.Local * 1.12 - Eye.xyz);
    float3 Closest = Eye.xyz - Ray * dot(Eye.xyz, Ray);
    float Distance = length(Closest);
    float Delta = abs(Distance - 1);
    float Glow = 0.24 * exp2(-Delta * 98) + 0.13 * exp2(-Delta * 27);
    float Angle = acos(saturate(abs(dot(Closest, Axis.xyz)) / max(0.01, Distance)));
    float On = smoothstep(-0.17, 0.24, Angle + 0.35 - State.z * 2.5);
    float3 Colour = Tint.rgb * float3(0.40, 0.66, 1);
    return float4(Colour * Glow * 0.5 * State.y * On, 0);
}
