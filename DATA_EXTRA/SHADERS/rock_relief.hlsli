// Shared by physical rocks and instanced decorations; identical UV-space relief tiers.
sampler2D RockDetail : register(s13); // RG slope, B height, A cavity (linear)
float4 RockStyle : register(c102);  // detail strength, fade start, fade end, tiling
float4 RockStyle2 : register(c103); // macro strength, rock (0) / scrap (1) / obsidian (2), radius, finish gain (obsidian: highlight quality)
float4 RockStyle3 : register(c104); // parallax shift (obsidian: highlight gain); relief blend; decoration detail enabled; decoration quality
float4 RockLod : register(c105); // quality limits in metres: full, no macro relief, large lumps only, simplest (RockStyle.y: out)
static const float3 RockLuma=float3(0.299,0.587,0.114);

// Volcanic glass stays opaque. Its highlight uses the actual light colour and
// direction, with a filtered lobe so small distant facets do not become sparks.
float ObsidianRoughness(float3 N,float3 Texel)
{
    float Roughness=lerp(.22,.34,saturate(dot(Texel,RockLuma)));
    float Variance=max(dot(ddx(N),ddx(N)),dot(ddy(N),ddy(N)));
    return max(Roughness*Roughness*Roughness*Roughness+Variance*.5,.001);
}

float ObsidianHighlight(float3 N,float3 V,float3 L,float A2,float Quality)
{
    float NoL=saturate(dot(N,L));
    float3 Sum=V+L;
    float3 H=Sum*rsqrt(max(dot(Sum,Sum),1.e-8));
    float NoH=saturate(dot(N,H));
    if(Quality<.5) return 0;
    if(Quality<1.5) return pow(NoH,32)*NoL*.45;
    float NoV=max(saturate(dot(N,V)),.001);
    float D=A2/(3.14159265*pow(NoH*NoH*(A2-1)+1,2));
    float F=.045+.955*pow(1-saturate(dot(V,H)),5);
    float G=(NoV/(NoV*.8+.2))*(NoL/(NoL*.8+.2));
    return D*F*G/max(4*NoV,.004);
}

float3 ObsidianFinish(float3 Colour,float3 Shine)
{
    float3 Room=max(.94-saturate(Colour),.015);
    return Colour+Room*(1-exp(-Shine/Room));
}

float3 RockReliefNormalAt(float3 Position,float2 Uv,float3 N,float4 Texel,float2 Ux,float2 Uy,
    float4 Style,float4 Style2,float4 Style3,float4 Tiers,float Quality,out float Cavity)
{
    Cavity=1;
    float Distance=length(Position);
    float Fade=(1.0-smoothstep(Style.y,Style.z,Distance))*Style3.y;
    float3 Dx=ddx(Position),Dy=ddy(Position);
    // Gradients are taken outside the branch; samples inside it use explicit ones.
    // A negative strength (and macro strength) turns the relief inside out: pits instead of ridges.
    [branch] if(Fade<=0.0 || Style.x==0.0) return N;
    float Det=Ux.x*Uy.y-Ux.y*Uy.x;
    float Sign=Det<0 ? -1.0 : 1.0;
    float3 Tu=(Dx*Uy.y-Dy*Ux.y)*Sign;      // world metres per unit of U (before the divide below)
    float3 Tv=(Dy*Ux.x-Dx*Uy.x)*Sign;
    // Up close the derivative frame is tiny (centimetres per pixel, UV in millionths), so these limits are
    // relative: an absolute 1e-12 threw the whole relief away near the surface.
    float InvDet=1.0/max(abs(Det),1.e-30);
    float LenU=max(length(Tu)*InvDet,1.e-4),LenV=max(length(Tv)*InvDet,1.e-4);
    float3 T=Tu-N*dot(Tu,N);
    if(abs(Det)<1.e-30 || dot(T,T)<1.e-4*dot(Tu,Tu)) return N;
    T=normalize(T);
    float3 B=normalize(cross(N,T))*Sign;
    [branch] if(Style2.y>0.5)
    {
        // Painted scrap and obsidian follow the authored diffuse. Both bypass
        // the stone height map, including the coarse tiers and cavity shading.
        bool Obsidian=Style2.y>1.5;
        if(Quality<(Obsidian ? 2.5 : 1.5)) return N;
        float E=1.0/384.0;
        float L0=dot(Texel.rgb,RockLuma);
        float Lu=dot(tex2Dgrad(DiffuseMap,Uv+float2(E,0),Ux,Uy).rgb,RockLuma)-L0;
        float Lv=dot(tex2Dgrad(DiffuseMap,Uv+float2(0,E),Ux,Uy).rgb,RockLuma)-L0;
        if(Obsidian) return normalize(N-(T*Lu+B*Lv)*(.65*Fade));
        // Keep panel seams subtle even across black/white markings.
        float Macro=1.0-smoothstep(Tiers.y*.6,Tiers.y*1.4,Distance);
        float2 Edge=clamp(float2(Lu,Lv)*Style2.x*.6,-.18,.18);
        return normalize(N-(T*Edge.x+B*Edge.y)*(saturate(abs(Style.x))*Macro*Fade));
    }
#ifdef SURFACE_ROCK
    // On kilometre cliffs the field-rock slope can turn a whole sunlit ledge away
    // from the sun. Merged station meshes have no rock radius. Identify their
    // broad charts by metres per UV tile and keep the noise frequency constant
    // across triangles. Varying the frequency per pixel would warp the pattern.
    bool LargeChart = min(LenU,LenV)>400.0;
    if(LargeChart && (Style2.z==0.0 || Style2.z>500.0))
    {
        if(Style2.z==0.0) Style.w=320.0;
        Style.x*=0.15;
        Style2.x*=0.15;
    }
#endif
    // Quality by distance (Tiers, metres, scaled up for big rocks). The look up close is the one the
    // second tier used to have (one scale of detail plus the texture's own relief; the two-scale first tier
    // is gone); past rock_lod_macro the texture's relief stops, past rock_lod_coarse only large lumps
    // remain, then the simplest normals out to the far limit, then nothing. Every tier crossfades into the
    // next, so no line shows where they meet. (Tiers.x is kept for the config key; it changes nothing.)
    float wCoarse=smoothstep(Tiers.z*0.6,Tiers.z*1.4,Distance)*(1.0-smoothstep(Tiers.w*0.6,Tiers.w*1.4,Distance));
    float wFar=smoothstep(Tiers.w*0.6,Tiers.w*1.4,Distance);
    float wMid=saturate(1.0-wCoarse-wFar);
    float wMacro=1.0-smoothstep(Tiers.y*0.6,Tiers.y*1.4,Distance);
    float2 Slope=0;
    float CavityMap=0;
    [branch] if(wMid>0.002)
    {
        float Scale=Style.w*0.35;
        float4 D=tex2Dgrad(RockDetail,Uv*Scale+float2(0.57,0.11),Ux*Scale,Uy*Scale);
        Slope+=wMid*(D.rg*2.0-1.0)*(0.9*Style.x);
        CavityMap+=wMid*D.a;
    }
    [branch] if(wCoarse>0.002)
    {
        float Scale=Style.w*0.08;
        float4 D=tex2Dgrad(RockDetail,Uv*Scale+float2(0.23,0.71),Ux*Scale,Uy*Scale);
        Slope+=wCoarse*(D.rg*2.0-1.0)*(0.8*Style.x);
        CavityMap+=wCoarse*D.a;
    }
    // The last tier, out to the far limit: the simplest normals, one sample of the very large lumps.
    [branch] if(wFar>0.002)
    {
        float Scale=Style.w*0.025;
        float4 D=tex2Dgrad(RockDetail,Uv*Scale+float2(0.83,0.37),Ux*Scale,Uy*Scale);
        Slope+=wFar*(D.rg*2.0-1.0)*(0.7*Style.x);
        CavityMap+=wFar*D.a;
    }
    float L0=dot(Texel.rgb,RockLuma);
    // Macro relief from the authored texture: the slope of its luminance over the surface, in the
    // texture's own contrast per texel (one step E of the UV chart), the same on a boulder and on a
    // mountain-sized rock. Per axis, with no correction for how the chart is stretched: a squeezed axis
    // (a steep face) must not be amplified into noise. Only near: it needs two more reads.
    float2 Macro=0;
    [branch] if(wMacro>0.002 && Style2.x!=0 && Quality>1.5)
    {
        float E=1.0/384.0;
        float Lu=dot(tex2Dgrad(DiffuseMap,Uv+float2(E,0),Ux,Uy).rgb,RockLuma)-L0;
        float Lv=dot(tex2Dgrad(DiffuseMap,Uv+float2(0,E),Ux,Uy).rgb,RockLuma)-L0;
        Macro=float2(Lu,Lv)*(3.0*Style2.x)*wMacro;
        Macro*=min(1.0,1.4/max(length(Macro),1.e-4));
    }
    float Aniso=min(LenU,LenV)/max(max(LenU,LenV),1.e-4);
    // A light safety net only: a chart squeezed below about a tenth of its other axis fades the relief.
    float Guard=smoothstep(0.03,0.15,Aniso);
    Slope+=Macro;
    Slope*=Fade*Guard;
    // Up to ~67 degrees: steep and readable, not a wall of noise.
    Slope*=min(1.0,2.4/max(length(Slope),1.e-4));
    // Crevices take less light: the map's cavity channel and the texture's own dark spots.
    Cavity=lerp(1.0,lerp(0.50,1.0,CavityMap)*lerp(0.72,1.0,saturate(L0*1.8)),Fade*Guard*(1.0-0.6*wCoarse-0.9*wFar));
    return normalize(N-(T*Slope.x+B*Slope.y));
}
