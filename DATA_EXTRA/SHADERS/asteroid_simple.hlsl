// Opaque procedural decorations: native albedo, vertex Lambert lighting.
// Nebula rocks use coverage; open-space rocks fade with ordinary alpha blending.
float4 CamRel : register(c0);
float4 ViewRow[3] : register(c1);
float4 Proj : register(c4);
float4 Remap : register(c5);
float4 Lod : register(c6);
float4 Range : register(c7);
float4 RockPass : register(c8); // x: 0 opaque/coverage, 1 alpha fade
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
};
float3 Rotate(float3 v,float4 q) { return v+2.0*cross(q.xyz,cross(q.xyz,v)+q.w*v); }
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
    float fade=smoothstep(0,1,saturate(1-(distance-Range.z)*Range.w));
    if(Transition.z<.5)fade*=smoothstep(0,1,saturate((distance-Range.x)*Range.y));
    else if(Transition.z<1.5)fade=nearWeight*In.Colour.g;
    else if(Transition.z<2.5)fade*=1-nearWeight;
    fade*=smoothstep(0,Lod.z,In.CentreRadius.w*Lod.y/max(distance,1));
    bool dither=In.Colour.a>.5;
    bool solid=dither || fade>=.999;
    Out.Coverage=float4(fade,Transition.z>1.5?1:0,dither?1:0,solid?1:0);
    float3 rel=centre+Rotate(In.Position*In.CentreRadius.w,Q);
    float3 v=float3(dot(rel,ViewRow[0].xyz),dot(rel,ViewRow[1].xyz),dot(rel,ViewRow[2].xyz));
    float depth=-v.z;
    Out.Position=float4(v.xy*Proj.xy,Proj.z*depth+Proj.w,depth);
    if(depth>Lod.x)Out.Position.z=depth*Lod.w;
    Out.Position.xy=Out.Position.xy*Remap.xy+Remap.zw*depth;
    if(-dot(centre,ViewRow[2].xyz)+In.CentreRadius.w<1 || fade<1.0/256 ||
       (solid?0:1)!=RockPass.x)Out.Position=float4(0,0,-2,1);
    float3 n=Rotate(In.Normal,Q);
    n=float3(dot(n,ViewRow[0].xyz),dot(n,ViewRow[1].xyz),dot(n,ViewRow[2].xyz));
    Out.Light=(Ambient.rgb+Sun.rgb*saturate(dot(n,SunView.xyz)))*lerp(.85,1.1,In.Colour.r);
    Out.Uv=In.Uv;
    return Out;
}
float4 TexTint : register(c0);
sampler2D Albedo : register(s0);
float CoverageThreshold(float2 Pixel)
{
    float2 P=floor(Pixel),a=fmod(P,2),b=fmod(floor(P*.5),2),c=fmod(floor(P*.25),2);
    return (16*(2*abs(a.x-a.y)+a.y)+4*(2*abs(b.x-b.y)+b.y)+2*abs(c.x-c.y)+c.y+.5)/64;
}
float4 PSLite(Interp In,float2 Pixel : VPOS) : COLOR0
{
    float4 sample=tex2D(Albedo,In.Uv);
    float alpha=In.Coverage.x*sample.a;
    if(In.Coverage.z>.5){
        float threshold=CoverageThreshold(Pixel);
        if(In.Coverage.y>.5)threshold=1-threshold;
        clip(alpha-threshold);
        return float4(sample.rgb*TexTint.rgb*In.Light,1);
    }
    if(In.Coverage.w>.5)clip(sample.a-.5);
    return float4(sample.rgb*TexTint.rgb*In.Light,alpha);
}
