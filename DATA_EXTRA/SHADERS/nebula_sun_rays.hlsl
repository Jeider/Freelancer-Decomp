#include "common.hlsli"
sampler2D SceneDepth : register(s0);
sampler2D FilteredLight : register(s1); // coverage mask during rays, shafts during composite
sampler2D ObjectVisibility : register(s2);
float4 Sun : register(c0); // viewport UV, apparent source radius, strength
float4 Tint : register(c1); // RGB, width/height
float4 SourceDepth : register(c2); // sun depth, world max depth, sample count
float4 SceneSize : register(c3); // full depth width/height, reciprocal dimensions
float4 ObjectProjection : register(c4); // z scale, z offset, active visibility mask, unused
#include "object_fog_visibility.hlsli"

FFullscreenVertex VSMain(float3 Position : POSITION, float2 Uv : TEXCOORD0)
{ return RPExFullscreenVS(Position,Uv); }

float Visible(float2 Uv)
{
    if (any(Uv < 0) || any(Uv > 1)) return 1;
    float Depth = tex2Dlod(SceneDepth,float4(Uv,0,0)).r;
    if (Depth >= 0.99999994) return 1;
    if (Depth > SourceDepth.y + 0.00000012) return 0;
    return step(SourceDepth.x,Depth);
}

float4 PSMask(FFullscreenVertex In) : COLOR0
{
    // Rays only read the source's circular footprint. Keep a filter-width border.
    float Distance = length((In.TexCoord - Sun.xy) * float2(Tint.w,1));
    [branch] if (Distance > 0.35 + 3.0 * Sun.z + 16.0 * SceneSize.w) return 1;
    // Asteroid coverage uses an 8x8 ordered pattern. Average a whole cell before
    // radial sampling: sampling individual holes turns that pattern into large moire.
    float2 Origin = floor(In.TexCoord * SceneSize.xy - 3.5);
    float Coverage = 0;
    [loop] for (int Y = 0; Y < 8; ++Y)
        [unroll] for (int X = 0; X < 8; ++X)
        {
            float2 Uv = (Origin + float2(X,Y) + 0.5) * SceneSize.zw;
            float Depth = tex2Dlod(SceneDepth,float4(Uv,0,0)).r;
            float Visible = Depth >= 0.99999994 ||
                (Depth <= SourceDepth.y + 0.00000012 && Depth >= SourceDepth.x) ? 1 : 0;
            [branch] if(ObjectProjection.z>.5) {
                float2 Mask=tex2Dlod(ObjectVisibility,float4(Uv,0,0)).rg;
                float Match=ObjectFogDepthMatch(Depth,Mask.y,ObjectProjection.xy);
                Visible=lerp(Visible,1,(1-saturate(Mask.x))*Match);
            }
            Coverage += Visible;
        }
    Coverage *= 1.0 / 64.0;
    return float4(Coverage,Coverage,Coverage,1);
}

float4 PSRays(FFullscreenVertex In) : COLOR0
{
    float2 Delta = In.TexCoord - Sun.xy;
    float Distance = length(Delta * float2(Tint.w,1));
    float Reach = 0.35 + 3.0 * Sun.z;
    float Envelope = saturate(1 - Distance / Reach);
    if (Envelope <= 0) return 0;
    // Sample the intervening silhouettes, not an invented angular spoke pattern.
    // A rock casts its streak away from the source; rear planets do not block it.
    float Blocked = 0;
    [loop] for (int I = 0; I < (int)SourceDepth.z; ++I)
    {
        float T = (I + 0.5) / SourceDepth.z;
        float2 Uv = In.TexCoord - Delta * T;
        float Coverage = any(Uv < 0) || any(Uv > 1) ? 1 : tex2Dlod(FilteredLight,float4(Uv,0,0)).r;
        Blocked += 1 - Coverage;
    }
    // These are screen-space samples of the same silhouettes, not independent
    // layers of absorbing fog. Exponentiating them made a passing thin rock
    // extinguish a large sector. A bounded coverage curve keeps the streaks
    // without magnifying one sample's movement into a flash.
    float Visibility = saturate(1 - Blocked / SourceDepth.z);
    // Broad scattered light survives behind the screen-space shadows. The
    // directional part carries the stronger streaks; both use the same mask.
    // This is a soft scattering approximation, not hidden depth layers.
    float Diffuse = 0.6 * (0.75 + 0.25 * Visibility);
    float Directional = Visibility * Visibility;
    Directional *= Directional;
    // A continuous diffuse envelope joins the native halo. Cutting a hole with
    // the apparent disc radius created a detached ring around the real sun.
    float Light = (Diffuse + 0.4 * Directional) * Envelope * Envelope;
    return float4(Light,Light,Light,1);
}

float4 PSComposite(FFullscreenVertex In) : COLOR0
{
    // Test the full-resolution silhouette after filtering the inexpensive shafts.
    // Neither hulls nor cockpit pixels receive the background light.
    if (Visible(In.TexCoord) < 0.5) return 0;
    float Light = tex2D(FilteredLight,In.TexCoord).r;
    return float4(Tint.rgb * Light * Sun.w,0);
}
