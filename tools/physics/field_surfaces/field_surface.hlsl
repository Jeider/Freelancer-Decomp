// SM3 material study. The input is the original VMesh position, normal, UV0 and UV1.
// The live renderer supplies its own projection, lighting, tint, fog and cube fade.
row_major float4x4 WorldView : register(c0);
row_major float4x4 Projection : register(c4);

struct Vertex
{
    float3 Position : POSITION;
    float3 Normal : NORMAL;
    float2 Uv : TEXCOORD0;
    float2 Detail : TEXCOORD1;
};

struct Pixel
{
    float4 Position : POSITION;
    float3 View : TEXCOORD0;
    float3 Normal : TEXCOORD1;
    float2 Uv : TEXCOORD2;
    float2 Detail : TEXCOORD3;
#ifdef LAVA_PROJECTED
    float3 Local : TEXCOORD4;
    float3 ObjectNormal : TEXCOORD5;
#endif
};

Pixel VSMain(Vertex v)
{
    Pixel p;
    p.View = mul(float4(v.Position,1), WorldView).xyz;
    p.Normal = mul(v.Normal, (float3x3)WorldView);
    p.Position = mul(float4(p.View,1), Projection);
    p.Uv = v.Uv;
    p.Detail = v.Detail;
#ifdef LAVA_PROJECTED
    p.Local = v.Position;
    p.ObjectNormal = v.Normal;
#endif
    return p;
}

sampler2D Diffuse : register(s0);
sampler2D Second : register(s1);   // authored Bt grain or Et emission
sampler2D IceLayers : register(s13);
float4 Light : register(c0);      // view direction to sun, incident power
float4 Style : register(c1);      // seconds, 1/width, 1/height, ambient multiplier
float4 Control : register(c2);    // 0 DcDt, 1 DcDtBt, 2 DcDtEt

float luminance(float3 value) { return dot(value, float3(.299,.587,.114)); }
float3 unit(float3 v) { return v * rsqrt(max(dot(v,v),1.e-12)); }

// Reconstruct the derivative frame on each actual UV island. On degenerate
// triangles both the height perturbation and the view offset fall back to zero.
void frame(Pixel p, float3 N, out float3 T, out float3 B)
{
    float3 a = cross(ddy(p.View), N);
    float3 b = cross(N, ddx(p.View));
    float2 x = ddx(p.Uv), y = ddy(p.Uv);
    T = a*x.x + b*y.x;
    B = a*x.y + b*y.y;
    float s = rsqrt(max(max(dot(T,T),dot(B,B)),1.e-12));
    T *= s;
    B *= s;
}

float3 perturb(Pixel p, float3 N, float3 T, float3 B, float value, float strength)
{
    float2 d = Style.yz;
    float x = luminance(tex2D(Diffuse,p.Uv+float2(d.x,0)).rgb);
    float y = luminance(tex2D(Diffuse,p.Uv+float2(0,d.y)).rgb);
    float fade = 1-smoothstep(1,5,max(length(ddx(p.Uv)/d),length(ddy(p.Uv)/d)));
    return unit(N + ((value-x)*T + (value-y)*B)*strength*fade);
}

float3 daylight(float intensity)
{
    return float3(.155,.19,.25)*Style.w + float3(1,.954,.86)*Light.w*intensity;
}

// Simplified MAT control for the same camera. No extra RP9 materials.
float4 PSBase(Pixel p) : COLOR0
{
    float3 albedo = tex2D(Diffuse,p.Uv).rgb;
    if (Control.x == 1) albedo *= 2*tex2D(Second,p.Detail).rgb;
    float3 c = albedo*daylight(saturate(dot(unit(p.Normal),Light.xyz)));
    if (Control.x == 2) c += tex2D(Second,p.Uv).rgb;
    return float4(c,1);
}

float4 PSIce(Pixel p) : COLOR0
{
    float3 V = unit(-p.View), N = unit(p.Normal), L = Light.xyz;
    float3 T,B;
    frame(p,N,T,B);
    float3 base = tex2D(Diffuse,p.Uv).rgb;
    float value = luminance(base);
    float grain = tex2D(Second,p.Detail).r;
    float3 albedo;
    float transmission;
    float frost;
    float facets = 0;
#if defined(ICE_BLOCK)
    // The block uses the original ice_block diffuse, with no crystal pattern.
    // Keep broad chalk-white flats and a thin band of blue at the terminator.
    frost = saturate(.68 + (grain-.35)*1.5 + (value-.8)*.9);
    float3 surface = saturate((base-.8)*1.45+.8);
    albedo = surface * lerp(float3(.55,.74,.92),float3(1,1,1),frost);
    albedo *= .81 + grain*.35;
    transmission = .14;
    N = perturb(p,N,T,B,value,1.25);
#elif defined(ICE_CRYSTAL)
    // Three buried fracture planes, independent of the surface frost.
    float2 uv = p.Uv;
    float2 shift = .065*float2(dot(V,T),dot(V,B))/max(.36,dot(N,V));
    float4 skin = tex2D(IceLayers,uv);
    float a = tex2D(IceLayers,uv-shift*.30).r;
    float b = tex2D(IceLayers,uv-shift*.68).g;
    float c = tex2D(IceLayers,uv-shift).b;
    facets = saturate(a*.68+b*.38+c*.23);
    frost = smoothstep(.5,.7,skin.a)*.44;
    float3 interior = lerp(float3(.013,.105,.21),base*float3(.65,1,1.12),.65);
    albedo = lerp(interior,float3(.5,.84,.96),facets);
    albedo = lerp(albedo,float3(.63,.78,.88),frost);
    transmission = .45;
    N = perturb(p,N,T,B,value,1.2);
#elif defined(ICE_CARBON)
    // Carbon inclusions remain dark under grazing illumination.
    frost = smoothstep(.38,.84,value);
    albedo = base*lerp(float3(.21,.23,.27),float3(.93,.99,1),frost);
    albedo *= .76 + .65*grain;
    transmission = frost*.09;
    N = perturb(p,N,T,B,value,2.1);
#else
    frost = saturate(.35+value*.65+(grain-.35)*2);
    albedo = base*lerp(float3(.37,.63,.82),float3(.94,1,1),frost);
    albedo *= .76 + .71*grain;
    transmission = .16;
    N = perturb(p,N,T,B,value,1.95);
#endif
    float nl = dot(N,L);
    float rim = pow(1-saturate(dot(N,V)),4);
    float3 colour = albedo*daylight(saturate((nl+.14)/1.14));
    float glint = pow(saturate(dot(N,unit(L+V))),lerp(94,16,frost));
    colour += Light.w*glint*saturate(nl)*lerp(.72,.12,frost);
    float back = saturate(dot(-L,V))*.8 + .2;
    float form = saturate(.55+.45*nl);
    float scatter = back*form*(.36+facets+rim*1.35);
    colour += float3(.14,.66,.97)*transmission*scatter*Light.w;
    colour += float3(.37,.67,.95)*rim*(1-.82*frost)*(.13+.51*form*Light.w);
    return float4(colour,1);
}

#ifdef LAVA_PROJECTED
float3 projectMap(sampler2D image, float3 coordinate, float3 weights)
{
    float3 a = tex2D(image,coordinate.zy).rgb;
    float3 b = tex2D(image,coordinate.xz).rgb;
    float3 c = tex2D(image,coordinate.xy).rgb;
    return a*weights.x + b*weights.y + c*weights.z;
}
#endif

float4 PSLava(Pixel p) : COLOR0
{
    float3 N = unit(p.Normal), V = unit(-p.View), T,B;
#ifdef LAVA_PROJECTED
    // Sample both maps in the same fixed frame. No camera or time offset.
    float3 coord = p.Local*.56 + float3(.46,.51,.28);
    float3 weights = abs(p.ObjectNormal);
    weights *= weights;
    weights /= max(.0001, dot(weights,1));
    float3 base = projectMap(Diffuse,coord,weights);
    float3 emission = projectMap(Second,coord,weights);
    float2 pulseUv = coord.xz+coord.y*float2(.45,-.66);
    float3 dx = ddx(p.View), dy = ddy(p.View);
    float height = luminance(base);
    float3 a = cross(dy,N), b = cross(N,dx);
    float3 slope = (ddx(height)*a + ddy(height)*b)*sign(dot(dx,a));
    N = unit(N*max(abs(dot(dx,a)),.000001) - .009*slope);
#else
    frame(p,N,T,B);
    float3 base = tex2D(Diffuse,p.Uv).rgb;
    float3 emission = tex2D(Second,p.Uv).rgb;
    float2 pulseUv = p.Uv;
    N = perturb(p,N,T,B,luminance(base),3.8*(1-smoothstep(.035,.22,emission.r)));
#endif
    float heat = emission.r;
    float mask = smoothstep(.035,.22,heat);
    float nl = saturate(dot(N,Light.xyz));
    // The old diffuse includes coloured highlights. Keep their brightness
    // but let the emission map determine the hue of incandescent areas.
    float3 crust = lerp(base,luminance(base)*float3(1,.87,.78),mask)*daylight(nl);
    float highlight = pow(saturate(dot(N,unit(V+Light.xyz))),24);
    crust += Light.w*nl*highlight*.12*(1-mask);
    // Only the temperature of the existing fissures varies.
    float phase = Style.x*1.05 + sin(pulseUv.x*12.566)*1.8 + cos(pulseUv.y*18.85);
    float energy = heat*(1+.11*sin(phase)+.055*sin(phase*1.91));
    float hot = smoothstep(.28,.92,energy);
    float3 embers = float3(1.0,.185,.022)*energy*1.45;
    embers += float3(.46,.69,.21)*hot*hot;
    embers += emission*float3(.32,.68,.44);
    return float4(crust*(1-.42*mask) + embers*mask,1);
}
