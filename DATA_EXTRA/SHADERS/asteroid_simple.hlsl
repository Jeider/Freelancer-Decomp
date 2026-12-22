// Instanced asteroid decorations. High shares native relief; other presets
// retain vertex lighting. Object fog must agree with the physical replacement.
// Nebula rocks use coverage; open-space rocks fade with ordinary alpha blending.
#include "rock_depth.hlsli"
float4 CamRel : register(c0);
float4 ViewRow[3] : register(c1);
float4 Proj : register(c4);
float4 Remap : register(c5);
float4 Lod : register(c6);
float4 Range : register(c7);
float4 RockPass : register(c8); // x: 0 opaque/coverage, 1 alpha fade. z: 2 enables the small exterior LOD
float4 FogCull : register(c9);
float4 MeshSpin : register(c10);
float4 Ambient : register(c11);
float4 Sun : register(c12);
float4 SunView : register(c13);
float4 Transition : register(c14); // start, inverse width, 0 legacy / 1 near / 2 far / 3 pending near

struct Vertex {
    float3 Position : POSITION0;
    float3 Normal : NORMAL0;
    float2 Uv : TEXCOORD0;
    float4 CentreRadius : TEXCOORD1;
    float4 Rotation : TEXCOORD2;
    float4 Colour : COLOR0;
};
struct Interp {
    float4 Position : POSITION0;
    float2 Uv : TEXCOORD0;
    float3 Light : TEXCOORD1;
    float4 Coverage : TEXCOORD2; // opacity, complementary mask, nebula, solid pass
    float3 ViewPosition : TEXCOORD3;
    float3 Normal : TEXCOORD4;
    float2 RadiusJitter : TEXCOORD5;
    float4 BufferDepth : TEXCOORD6; // clip z/w, projection A/B
};
float3 Rotate(float3 v,float4 q) { return v+2.0*cross(q.xyz,cross(q.xyz,v)+q.w*v); }
float ExteriorFade(float distance)
{
    float fade=smoothstep(0,1,saturate(1-(distance-Range.z)*Range.w));
    if(Transition.z<.5)fade*=smoothstep(0,1,saturate((distance-Range.x)*Range.y));
    else if(Transition.z>1.5 && Transition.z<2.5)
        fade*=smoothstep(0,1,saturate((distance-Transition.x)*Transition.y));
    return fade;
}
Interp VSLite(Vertex In)
{
    Interp Out;
    float4 Q=In.Rotation;
    if(In.Colour.b>.5){
        float s=MeshSpin.x,c=MeshSpin.y;
        Q=float4(Q.x*c-Q.z*s,Q.y*c+Q.w*s,Q.z*c+Q.x*s,Q.w*c-Q.y*s);
    }
    float3 centre=In.CentreRadius.xyz-CamRel.xyz;
    float distance=length(centre);
    float nearWeight=1-smoothstep(0,1,saturate((distance-Transition.x)*Transition.y));
    float fade=ExteriorFade(distance);
    if(Transition.z>.5 && Transition.z<1.5)fade=nearWeight*In.Colour.g;
    fade*=smoothstep(0,Lod.z,In.CentreRadius.w*Lod.y/max(distance,1));
    float centreDepth=-dot(centre,ViewRow[2].xyz);
    if(RockPass.z>1.5)
        fade*=smoothstep(3,4,In.CentreRadius.w*Lod.y/max(centreDepth,1));
    bool paint=FogCull.z>2.5;
    bool dither=!paint && (In.Colour.a>.5 || FogCull.z>1.5);
    bool solid=paint || dither || fade>=.999;
    Out.Coverage=float4(fade,Transition.z>1.5?1:0,dither?1:0,solid?1:0);
    float3 rel=centre+Rotate(In.Position*In.CentreRadius.w,Q);
    float3 v=float3(dot(rel,ViewRow[0].xyz),dot(rel,ViewRow[1].xyz),dot(rel,ViewRow[2].xyz));
    float depth=-v.z;
    Out.ViewPosition=v;
    Out.Position=float4(v.xy*Proj.xy,RockClipZ(depth,Proj,Lod),depth);
    // Perspective interpolation of clip z/w reconstructs the actual stored depth,
    // including the distant layer's remap beyond the scene's ordinary far plane.
    Out.BufferDepth=float4(Out.Position.z,depth,Proj.zw);
    Out.Position.xy=Out.Position.xy*Remap.xy+Remap.zw*depth;
    if(centreDepth+In.CentreRadius.w<1 || fade<1.0/256 ||
       (solid?0:1)!=RockPass.x)Out.Position=float4(0,0,-2,1);
    float3 n=Rotate(In.Normal,Q);
    n=float3(dot(n,ViewRow[0].xyz),dot(n,ViewRow[1].xyz),dot(n,ViewRow[2].xyz));
    float jitter=Transition.z>.5 && Transition.z<1.5 ? 1 : lerp(.85,1.1,In.Colour.r);
    Out.Light=(Ambient.rgb+Sun.rgb*saturate(dot(n,SunView.xyz)))*jitter;
    Out.Normal=n;
    Out.RadiusJitter=float2(In.CentreRadius.w,jitter);
    Out.Uv=In.Uv;
    return Out;
}
float4 TexTint : register(c0);
float4 PixelAmbient : register(c5);
float4 PixelSun : register(c6);
float4 PixelSunView : register(c7);
float4 Relief : register(c8); // y: scrap metal gloss
float4 MeshFog : register(c9);
float4 MeshFogColour : register(c10);
float4 MeshFogLight : register(c11);
sampler2D DiffuseMap : register(s0);

// Below a few pixels, individual mesh triangles and specular highlights
// flicker. Keep the instance's position, size, tint and lighting, integrating
// its edge over one pixel. The mesh fades in over the soft footprint.
struct SmallInterp
{
    float4 Position : POSITION0;
    float3 ViewPosition : TEXCOORD0;
    float4 Disc : TEXCOORD1; // offset in pixels, radius in pixels, distance fade
    float4 Light : TEXCOORD2; // per-instance brightness, pass, local axes
};
SmallInterp VSSmall(Vertex In)
{
    SmallInterp Out;
    float3 centre=In.CentreRadius.xyz-CamRel.xyz;
    float3 v=float3(dot(centre,ViewRow[0].xyz),dot(centre,ViewRow[1].xyz),dot(centre,ViewRow[2].xyz));
    float depth=-v.z;
    float radius=In.CentreRadius.w*Lod.y/max(depth,1);
    float alpha=ExteriorFade(length(centre))*(1-smoothstep(4,5,radius));
    // Keep the integrated area of subpixel rocks while widening the filter.
    // The projected silhouette fills less area than the mesh bounding sphere.
    float footprint=.635*radius;
    float size=max(footprint,.75);
    alpha*=footprint*footprint/(size*size);
    float2 offset=In.Position.xy*(size+.6);
    v.xy+=offset*depth/Lod.y;
    Out.Position=float4(v.xy*Proj.xy,RockClipZ(depth,Proj,Lod),depth);
    Out.Position.xy=Out.Position.xy*Remap.xy+Remap.zw*depth;
    if(depth<1 || alpha<1.0/255 || (RockPass.x<.5 && alpha<.999))
        Out.Position=float4(0,0,-2,1);
    Out.ViewPosition=v;
    Out.Disc=float4(offset,size,alpha);
    Out.Light=float4(lerp(.85,1.1,In.Colour.r),RockPass.x,In.Rotation.xy);
    return Out;
}
float4 PSSmall(SmallInterp In) : COLOR0
{
    ClipRock(In.ViewPosition);
    float2 p=In.Disc.xy;
    float radius=In.Disc.z;
    // Low-frequency asymmetry follows the rock's fixed rotation.
    p+=In.Light.zw*p.yx*.12;
    float alpha=In.Disc.w*saturate(radius+.5-length(p));
    if ((alpha>=.999) != (In.Light.y<.5)) discard;
    float2 xy=p/(radius+.25);
    float3 n=float3(xy,sqrt(saturate(1-dot(xy,xy))));
    float diffuse=saturate(dot(n,PixelSunView.xyz));
    float3 colour=tex2Dlod(DiffuseMap,float4(.5+.25*In.Light.zw,0,8)).rgb*TexTint.rgb;
    return float4(colour*In.Light.x*(PixelAmbient.rgb+PixelSun.rgb*diffuse),alpha);
}

#include "rock_relief.hlsli"
#include "rock_fog.hlsli"
float CoverageThreshold(float2 Pixel)
{
    float2 P=floor(Pixel),a=fmod(P,2),b=fmod(floor(P*.5),2),c=fmod(floor(P*.25),2);
    return (16*(2*abs(a.x-a.y)+a.y)+4*(2*abs(b.x-b.y)+b.y)+2*abs(c.x-c.y)+c.y+.5)/64;
}
float4 PSLite(Interp In,float2 Pixel : VPOS) : COLOR0
{
    ClipRock(In.ViewPosition);
    float4 sample=tex2D(DiffuseMap,In.Uv);
    float3 N=normalize(In.Normal);
    float3 V=normalize(-In.ViewPosition);
    float3 colour=sample.rgb*TexTint.rgb*In.Light;
    float2 Ux=ddx(In.Uv),Uy=ddy(In.Uv);
    float alpha=In.Coverage.x*sample.a;
    float keep=1;
    bool paint=MeshFog.z>2.5;
    bool materialFog=MeshFog.z>.5 && MeshFog.z<3.5;
    if(materialFog) {
        keep=saturate((MeshFog.y-abs(In.ViewPosition.z))/max(MeshFog.y-MeshFog.x,.0001));
        if(paint) {
            keep=RockFogTransmission(In.ViewPosition,MeshFog.xy);
        }
        else if(MeshFog.z>1.5) {
            keep=ObjectMaterialTransmission(In.ViewPosition,MeshFog.xy);
        }
    }
    // Without an MRT the solid pass can still transition at its spawn/LOD edge.
    // PSFogComposite passes unit appearance and resolves that edge against the sky.
    bool dither=In.Coverage.z>.5 || (MeshFog.z>1.5 && In.Coverage.x<1);
    if(paint)clip(sample.a-.5);
    if(dither) {
        float threshold=CoverageThreshold(Pixel);
        if(In.Coverage.y>.5)threshold=1-threshold;
        clip((paint?In.Coverage.x:alpha)-threshold);
    }
    else if(!paint && In.Coverage.w>.5)clip(sample.a-.5);
    [branch] if(RockStyle3.z>.5) {
        float radius=In.RadiusJitter.x;
        float scale=clamp(radius/250,1,8);
        float4 style=RockStyle;
        style.yz*=scale;
        style.w=clamp(radius*.1,2,400);
        float4 style2=RockStyle2;style2.z=radius;
        float cavity;
        N=RockReliefNormalAt(In.ViewPosition,In.Uv,N,sample,Ux,Uy,
            style,style2,RockStyle3,RockLod*scale,RockStyle3.w,cavity);
        float3 light=PixelAmbient.rgb+PixelSun.rgb*saturate(dot(N,PixelSunView.xyz));
        colour=sample.rgb*TexTint.rgb*light*cavity*In.RadiusJitter.y;
    }
    [branch] if(Relief.y>0) {
        float3 H=V+PixelSunView.xyz;
        float nh=saturate(dot(N,H)*rsqrt(max(dot(H,H),.0001)));
        float plate=saturate(dot(sample.rgb*TexTint.rgb,float3(.3,.6,.1)));
        float shine=Relief.y*saturate(dot(N,PixelSunView.xyz))*pow(nh,16)*(.07+.22*plate);
        colour+=PixelSun.rgb*shine;
    }
    float ObsidianA2=ObsidianRoughness(N,sample.rgb);
    [branch] if(RockStyle2.y>1.5) {
        // Same finish as the physical replacement, before all nebula/range fades.
        float3 light=PixelAmbient.rgb+PixelSun.rgb*saturate(dot(N,PixelSunView.xyz));
        colour=sample.rgb*TexTint.rgb*light*(.55*In.RadiusJitter.y);
        float shine=ObsidianHighlight(N,V,PixelSunView.xyz,ObsidianA2,RockStyle2.w)*RockStyle3.x;
        colour=ObsidianFinish(colour,PixelSun.rgb*shine);
    }
    if(materialFog) {
        float facing=saturate((dot(N,MeshFogLight.xyz)+.35)/1.35);
        float rim=1-saturate(dot(N,V));rim=rim*rim*rim*facing;
        float form=sqrt(keep);
        float3 fog=MeshFogColour.rgb*(1+4*form*(1-form)*(MeshFog.w*(2*facing-1)+MeshFogColour.w*rim));
        if(paint)fog=RockFogColour(MeshFogColour.rgb,N,MeshFogLight.xyz,keep);
        colour=lerp(fog,colour,keep);
    }
    return float4(colour,dither?1:alpha);
}

// Whole opaque silhouette, same visibility law as the native physical object.
// Mode 3 already preserves authored alpha holes and has no screen-door fade.
struct FogCompositePixel { float4 Colour : COLOR0; float4 Mask : COLOR1; };
FogCompositePixel PSFogComposite(Interp In,float2 Pixel : VPOS)
{
    FogCompositePixel Out;
    // Appearance fades belong in the composite, not in the material's fog tint.
    Interp Surface=In; Surface.Coverage.x=1;
    Out.Colour=PSLite(Surface,Pixel);
    float Depth=In.BufferDepth.w/(In.BufferDepth.x/In.BufferDepth.y-In.BufferDepth.z);
    Out.Mask=float4(saturate(In.Coverage.x),Depth,0,1);
    return Out;
}
