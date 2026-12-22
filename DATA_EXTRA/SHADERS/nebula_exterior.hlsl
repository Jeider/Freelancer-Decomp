// Ordinary [Exterior]. Original UV, alpha, tint, order and fog on the native sheets.
float4 View[3] : register(c0);        // xyz world to view, w zone centre minus eye
float4 Projection[4] : register(c3);
float4 Remap : register(c7);

struct Cloud
{
    float4 Position : POSITION;
    float4 Tint : COLOR0;
    float2 Atlas : TEXCOORD0;
    float Depth : TEXCOORD1;
    float4 Bounds : TEXCOORD2;
};

Cloud VSMain(float3 P : POSITION, float4 Tint : COLOR0, float2 UV : TEXCOORD0)
{
    Cloud O;
    float3 R = P + float3(View[0].w, View[1].w, View[2].w);
    float4 V = float4(dot(R, View[0].xyz), dot(R, View[1].xyz), dot(R, View[2].xyz), 1);
    float4 C = float4(dot(V, Projection[0]), dot(V, Projection[1]),
                      dot(V, Projection[2]), dot(V, Projection[3]));
    O.Bounds = C.w * 1.00001 + float4(C.xy, -C.xy);
    C.xy = C.xy * Remap.xy + C.w * Remap.zw;
    O.Position = C;
    O.Atlas = UV;
    O.Tint = Tint;
    O.Depth = V.z;
    return O;
}

sampler2D Shapes : register(s0);
float4 Clock : register(c0);          // w simulation seconds
float4 Sheet : register(c1);          // w 1 for fill, 0 for cloud atlas
float4 Control : register(c2);        // x local tint, y contour, zw linear fog
float4 Fog : register(c3);            // rgb fog, w proximity

float4 Curve : register(c4);          // scale, bend and speed
float4 MainBand : register(c5);       // RGB and inverse width
float4 SideBand : register(c6);

float4 Ribbons(Cloud I, bool Low)
{
    clip(I.Bounds);
    float4 Art = tex2D(Shapes, I.Atlas);
    float4 Result = Art * I.Tint;
    // The full-size circle is the painted backdrop. Only the cloud atlas
    // below carries ribbons. Keep the sheet's original alpha, including its rim.
    [branch] if (Sheet.w > .5)
        return Result;
    clip(Result.a - .002);

    // Follow the painted cloud's large folds. The offset lookups only
    // determine the light streaks. They never displace the painted layer.
    const float Tile = .5;
    float2 Q = frac(I.Atlas * 2.) - .5;
    float2 Mid = I.Atlas - Q * Tile;
    float2 Drift = sin(Clock.w * Curve.w * float2(.135, .091) + Mid * float2(9., 15.));
    const float Mip = 3.8;
    float4 Bank = Low ? Art : tex2Dlod(Shapes, float4(I.Atlas, 0, Mip));
    float2 Stroke = Q * Curve.xy;
    Stroke += float2(.046, .085) * Drift;
    Stroke.x += .13 * Q.y + (Low ? 0. : Curve.z * (Bank.a - .55));
    float2 UV = Mid + Tile * clamp(Stroke, -.46, .46);
    float4 Fold = tex2Dlod(Shapes, float4(UV, 0, Mip));
    float Mask = smoothstep(.20, .73, Bank.a);
    // Fade close detail per cloud. The far side of the same field stays quiet.
    float Near = 1. - smoothstep(5500., 26500., I.Depth);
    // Let the local cool tint drive curls and the amber component drive ridges.
    float Cool = saturate(16. * Control.x * (MainBand.g - MainBand.r));
    float Warm = saturate(6. * (MainBand.r - MainBand.b));

    float3 Ribbon;
    if (Low)
    {
        float Lip = Fold.a - .59;
        float Sweep = Stroke.x + .18 * (Fold.a - .5) - .064;
        float Band = saturate(1. - abs(lerp(Sweep, Lip, Control.y)) * MainBand.w);
        Ribbon = MainBand.rgb * (Band * Band * .66);
        Ribbon *= 1. + Near * lerp(Warm, Cool, Control.y) * saturate(5. * (Art.g - .24));
    }
    else if (Control.y > .5)
    {
        // Rheinland. Catch the folded edge of a bank, then a thinner strand
        // on its transparent side. Most of the dust stays unlit.
        float Lip = Fold.a + .16 * (Bank.a - .5);
        float2 Gold = saturate(1. - abs(Lip - float2(.59, .39)) * float2(MainBand.w, SideBand.w));
        Gold *= Gold;
        Ribbon = Gold.x * MainBand.rgb + Gold.y * SideBand.rgb;
        Ribbon *= saturate(.53 + 4.3 * (Fold.g - .64));
        // Crow. Light breaks into short arcs on the shoulders of the dust.
        // The moving fold lights one side, with a fainter curl in the gap.
        [branch] if (Cool > 0.)
        {
            float Curl = Fold.a + .38 * (Bank.a - .5) + .58 * (Fold.g - Bank.g);
            float Shoulder = .32 + 3.2 * Bank.a * (1. - Bank.a);
            float Paint = Art.g + .55 * (Art.g - Bank.g);
            float Crest = smoothstep(.36, .55, lerp(Paint, Fold.g, .3));
            float2 Arcs = saturate(1. - abs(Curl - float2(.61, .36)) * float2(4.6, 6.7));
            Arcs *= Arcs;
            float3 Rim = MainBand.rgb * Arcs.x + SideBand.rgb * Arcs.y;
            Ribbon = lerp(Ribbon, Rim * Shoulder * (.12 + 1.94 * Crest), Near * Cool);
        }
    }
    else
    {
        // Edge. A much broader, frayed green stroke and a cyan fringe.
        float Sweep = Stroke.x + .18 * (Fold.a - .5);
        float2 Veil = saturate(1. - abs(Sweep - float2(.064, -.107)) * float2(MainBand.w, SideBand.w));
        Veil *= Veil;
        Ribbon = Veil.x * MainBand.rgb + Veil.y * SideBand.rgb;
        Ribbon *= saturate(5.2 * (Fold.g - .33) + 2.45 * (Art.g - Bank.g));
        // Walker. Split the amber stroke along the painted ridges. A broader
        // reflected glow travels through the dust below the brightest folds.
        [branch] if (Warm > 0.)
        {
            float Seam = Fold.a + .56 * (Fold.g - Bank.g) + .31 * (Bank.a - .5);
            float2 Ridges = saturate(1. - abs(Seam - float2(.54, .73)) * float2(6.5, 9.));
            float Glint = smoothstep(.20, .47, Art.g + .48 * (Fold.g - Bank.g));
            float Dust = saturate(1. - 2.4 * abs(Sweep));
            float3 Amber = MainBand.rgb * Ridges.x + SideBand.rgb * Ridges.y;
            float3 Lit = Amber * (.12 + 1.38 * Glint) + SideBand.rgb * Dust * Glint;
            Ribbon = lerp(Ribbon, Lit, Near * Warm);
        }
    }
    // Generic and Crow share atlases across several local palettes.
    float Peak = max(.01, max(I.Tint.r, max(I.Tint.g, I.Tint.b)));
    Ribbon *= lerp(1., .15 + .85 * I.Tint.rgb / Peak, Control.x);
    Result.rgb += Ribbon * (Fog.w * Mask);
    Result.rgb = lerp(Result.rgb, Fog.rgb, saturate((I.Depth - Control.z) * Control.w));
    return Result;
}

float4 PSMain(Cloud I) : COLOR0
{
    return Ribbons(I, false);
}

float4 PSLow(Cloud I) : COLOR0
{
    return Ribbons(I, true);
}
