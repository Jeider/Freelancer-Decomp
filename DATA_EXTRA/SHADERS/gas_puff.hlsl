// mine_gas.3db. Use the original six intersecting sheets and their painted alpha.
float4 View[3] : register(c0);
float4 Cube : register(c3);       // native alpha, stable cube phase
float4 Projection[4] : register(c4);
float4 Remap : register(c8);
float4 Frame : register(c9);      // min depth, depth span, simulation seconds, detail

struct Puff
{
    float4 Position : POSITION;
    float2 UV : TEXCOORD0;
    float3 Local : TEXCOORD1;
    float3 Camera : TEXCOORD2;
    float4 Shape : TEXCOORD3;     // proximity, phase, seconds, alpha
    float3 Light : TEXCOORD4;     // discharge, detail, bolt shape
    float4 Bounds : TEXCOORD5;
};

float3 ToView(float3 P)
{
    float4 V = float4(P, 1);
    return float3(dot(V, View[0]), dot(V, View[1]), dot(V, View[2]));
}

Puff VSMain(float3 P : POSITION, float3 Centre : NORMAL, float2 UV : TEXCOORD0)
{
    Puff O;
    float4 V = float4(ToView(P), 1);
    float4 C = float4(dot(V, Projection[0]), dot(V, Projection[1]),
                      dot(V, Projection[2]), dot(V, Projection[3]));
    O.Bounds = C.w * 1.00001 + float4(C.xy, -C.xy);
    C.xy = C.xy * Remap.xy + C.w * Remap.zw;
    C.z = C.z * Frame.y + C.w * Frame.x;
    O.Position = C;
    O.Camera = V.xyz;
    O.Local = (P - Centre) / 50;
    O.UV = UV;

    // Phase is shared by all faces of a mine and does not change with the camera.
    float Seed = frac(Cube.y + dot(Centre, float3(.0217, .0363, .0179)));
    float Variation = frac(Seed * 37.61);
    float Distance = length(ToView(Centre));
    float Range = 270 + 145 * Frame.w;
    float Near = 1 - smoothstep(125, Range, Distance);
    float Time = Frame.z;
    O.Shape = float4(Near, Seed * 6.2831853, Time * (.24 + .17 * Variation), Cube.x);

    // Each mine has its own clock. One strike 20-60 s into each 80 s window
    // keeps consecutive strikes 40-120 s apart, even across window boundaries.
    float Offset = frac(Cube.y * .7548777 + dot(Centre, float3(.01823, .01139, .01357)));
    float LocalTime = Time + 80 * Offset;
    float Window = floor(LocalTime / 80);
    float3 Key = float3(Offset, Seed, frac(Window * .61803399));
    Key += dot(Key, Key.yzx + 9.19);
    float3 Roll = frac((Key.xxy + Key.yzz) * Key.zyx);

    float Age = LocalTime - 80 * Window - 20 - 40 * Roll.x;
    float Flash = saturate(1 - abs(Age) / .12);
    Flash += .46 * saturate(1 - abs(Age - .215) / .055);
    Flash *= .5 + .5 * Roll.y;
    O.Light = float3(Flash * Near, Frame.w, Roll.z);
    return O;
}

sampler2D Gas : register(s0);
float4 Tint : register(c0);       // field diffuse, fog start
float4 Fog : register(c1);        // fog colour, inverse linear range

float4 PSMain(Puff I) : COLOR0
{
    clip(I.Bounds);
    float2 U = I.UV;
    float2 Dx = ddx(U), Dy = ddy(U);
    float3 Face = cross(ddx(I.Camera), ddy(I.Camera));
    float4 Art = tex2D(Gas, U);
    float Near = I.Shape.x;
    float3 Colour = Art.rgb * Tint.rgb;
    [branch] if (Near > 0)
    {
        float3 P = I.Local;
        float Phase = I.Shape.y;
        float T = I.Shape.z;
        // A slow shared current, with a second layer moving across the first.
        // Pin the edge of each UV patch so the clamp never drags a seam.
        float2 Edge = saturate(6 * min(U, 1 - U));
        float2 Flow = sin(float2(P.y, P.z) * 3.1 + P.x * float2(1.7,-2.4) + Phase + float2(T,-T));
        float2 Drift = sin(4.6 * P.zx + 1.5 * Flow.yx + float2(-T,T) * 1.4);
        float2 Shift = (.039 * Flow + .024 * Drift) * Edge.x * Edge.y;
        float4 Front = tex2Dgrad(Gas, U + Shift, Dx, Dy);
        float4 Body = Front;
        [branch] if (I.Light.y > 1.5)
        {
            float2 BackUV = .5 + (U.yx - .5) * float2(-1.28, 1.28) - Shift.yx * 1.6;
            float4 Back = tex2Dgrad(Gas, BackUV, Dx.yx * float2(-1.28,1.28), Dy.yx * float2(-1.28,1.28));
            Body.rgb *= .78 + .46 * Back.r;
            Body.a *= .77 + .46 * Back.a;
        }
        float Facing = abs(dot(Face, I.Camera)) *
            rsqrt(max(dot(Face, Face) * dot(I.Camera, I.Camera), 1e-16));
        // Suppress edge-on cards and let a sheet dissolve as the eye crosses it.
        Body.a *= smoothstep(.015, .27, Facing) * smoothstep(1, 21, I.Camera.z);
        Art = lerp(Art, Body, Near);
        Colour = Art.rgb * Tint.rgb;
        float Crest = saturate((Front.a - .44) * 1.85);
        Colour += Near * Crest * (.12 + .12 * Drift.x) * lerp(Tint.rgb, 1, .34);

        [branch] if (I.Light.x > 0 && I.Light.y > 1.5)
        {
            // Both pulses follow the same path, with a new fork on the next strike.
            float Bolt = I.Light.z * 6.2831853;
            float X = P.x + .36 * P.z;
            float Y = P.y - .24 * P.z + (.55 - .17 * Bolt) * X;
            float Bend = .085 * sin(7 * X + Bolt) + .043 * sin(24 * X - Bolt)
                       + .019 * sin(55 * X + Bolt) + .008 * sin(113 * X - Bolt);
            float Gap = abs(Y - Bend);
            float Glow = saturate(1 - Gap * 4.3);
            float Arc = 0;
            if (I.Light.y > 2.5)
            {
                float Slope = lerp(.32, .67, frac(I.Light.z * 7.37));
                float Side = I.Light.z < .5 ? 1 : -1;
                float Fork = abs(Y - Bend + Slope * X + .027 * sin(37 * X));
                float Branch = saturate(1 - abs(X - .17 * Side) * 5);
                Arc = 1 - smoothstep(.001, .011, Gap);
                Arc += .72 * Branch * (1 - smoothstep(.001, .009, Fork));
            }
            float Pulse = I.Light.x * (1 - smoothstep(.2, .83, abs(X))) * saturate(Front.a * 2);
            Colour += lerp(Tint.rgb, 1, .55) * Pulse * (.10 + .62 * Glow * Glow + 1.2 * Arc);
        }
    }
    float Haze = saturate((I.Camera.z - Tint.w) * Fog.w);
    return float4(lerp(Colour, Fog.rgb, Haze), saturate(Art.a) * I.Shape.w);
}
