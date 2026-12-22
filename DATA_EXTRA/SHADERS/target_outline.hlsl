// Mark all visible surfaces of one subsystem in a common mask.
float4 ModelView[3] : register(c0);
float4 Projection[4] : register(c3);
float4 Viewport : register(c7);
float4 DepthRange : register(c8);

struct Surface
{
    float4 Position : POSITION0;
    float ViewZ : TEXCOORD0;
    float4 Bounds : TEXCOORD1;
};

Surface VSMask(float3 Position : POSITION0)
{
    float4 P = float4(Position,1);
    float4 V = float4(dot(P,ModelView[0]),dot(P,ModelView[1]),-dot(P,ModelView[2]),1);
    float4 H = float4(dot(V,Projection[0]),dot(V,Projection[1]),dot(V,Projection[2]),dot(V,Projection[3]));
    Surface Out;
    Out.Bounds = H.w + float4(H.xy,-H.xy);
    H.xy = H.xy*Viewport.xy + H.w*Viewport.zw;
    H.z = H.z*DepthRange.y + H.w*DepthRange.x;
    Out.Position = H;
    Out.ViewZ = H.w;
    return Out;
}

float4 PSMask(Surface In) : COLOR0
{
    clip(In.Bounds);
    return 1;
}

sampler2D SceneDepth : register(s1);
float4 Step : register(c0); // texel size, line width in pixels, inner glow
float4 DepthProjection : register(c2); // A + B / view Z

// Require a real depth sample on this surface. Transparent cutouts and
// culled pieces can otherwise mark the empty area in front of the background.
float4 PSVisibleMask(Surface In, float2 Pixel : VPOS) : COLOR0
{
    clip(In.Bounds);
    float D = tex2Dlod(SceneDepth,float4((Pixel+.5)*Step.xy,0,0)).r;
    clip(.99999994-D);
    float Z = DepthProjection.x + DepthProjection.y/In.ViewZ;
    clip(6.0/16777216.0 - abs(D-Z));
    return 1;
}

void VSOutline(float3 P : POSITION0, float2 UV : TEXCOORD0,
               out float4 H : POSITION0, out float2 Coord : TEXCOORD0)
{
    H = float4(P,1);
    Coord = UV;
}

// Only pixels of the visible target may receive colour. An inward edge
// cannot spill across another gun, a wing, or the side of a station.
sampler2D Mask : register(s0);
float4 Tint : register(c1);

float Coverage(float2 UV)
{
    return tex2Dlod(Mask,float4(UV,0,0)).r;
}

float Border(float2 UV, float Width)
{
    float2 D = Step.xy*Width;
    float M = min(Coverage(UV+float2(D.x,0)),Coverage(UV-float2(D.x,0)));
    M = min(M,min(Coverage(UV+float2(0,D.y)),Coverage(UV-float2(0,D.y))));
    D *= .707107;
    M = min(M,min(Coverage(UV+D),Coverage(UV-D)));
    M = min(M,min(Coverage(UV+float2(D.x,-D.y)),Coverage(UV-float2(D.x,-D.y))));
    return 1-M;
}

float4 PSOutline(float2 UV : TEXCOORD0) : COLOR0
{
    float Here = Coverage(UV);
    [branch] if (Here < .5) return 0;
    float Line = Border(UV,Step.z);
    float Halo = .68*Border(UV,Step.z*1.9)+.32*Border(UV,Step.z*3.1);
    return float4(Tint.rgb,Here*Tint.a*saturate(Line+Step.w*Halo));
}
