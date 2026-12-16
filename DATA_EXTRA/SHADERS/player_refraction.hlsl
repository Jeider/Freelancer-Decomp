// One continuous inverse mapping over the visible hull AND the space right
// outside it. Sampling the old contour again would leave a stationary ship.
float4 State : register(c0);   // clock (96 s), cloak pulse, disc heat, near side of ship
float4 Hull : register(c1);    // centre and radii, pixels
float4 Depth : register(c2);   // near/far and viewport depth range
float4 Bounds : register(c3);  // first/last viewport pixel
float4 Target : register(c4);  // texel size, viewport height
sampler2D SceneDepth : register(s0);
sampler2D Scene : register(s1);

float4 VSMain(float3 P : POSITION0) : POSITION0
{
    return float4(P,1);
}

bool Foreground(float2 P)
{
    float d=tex2Dlod(SceneDepth,float4((P+.5)*Target.xy,0,0)).r;
    if(d>=.99999994) return false;
    float z=saturate((d-Depth.z)/max(Depth.w-Depth.z,.000001));
    float distance=Depth.x*Depth.y/max(Depth.y-z*(Depth.y-Depth.x),.001);
    return d>Depth.w+.00000012 || distance<State.w;
}

float4 PSMain(float2 P : VPOS) : COLOR0
{
    clip(float4(P-Bounds.xy,Bounds.zw-P));
    float2 q=(P-Hull.xy)/Hull.zw;
    float mask=1-smoothstep(.72,1.46,length(q));
    float2 edge=min(P-Bounds.xy,Bounds.zw-P);
    float scale=Target.z/1080;
    mask*=smoothstep(0,20*scale,min(edge.x,edge.y));
    clip(mask-.0001);
    if(Foreground(P)) discard;

    // Broad shear for cloaking, finer rising waves for the hot gas. Limit
    // the slope on distant ships so that the mapping cannot fold over.
    float t=frac(State.x/96)*6.283185307;
    float2 pulse=sin(float2(q.y*7+q.x*2-t*64,q.x*6-q.y*2+t*48));
    pulse+=.32*sin(float2(q.y*12+t*80,q.x*13-t*96));
    float2 air=sin(float2(q.y*17+q.x*4+t*104,q.x*12+q.y*7+t*72));
    air+=.35*sin(float2(q.y*28-q.x*3+t*144,q.y*14+q.x*22+t*128));
    float2 shift=(pulse*State.y*8+air*State.z*2.7)*scale;
    float radius=min(Hull.z,Hull.w);
    float slope=scale*(State.y*150+State.z*102);
    shift*=mask*min(1,radius/max(1,slope*1.35));
    float2 src=clamp(P+shift,Bounds.xy,Bounds.zw);

    // Reject the entire bilinear footprint near a foreground occluder.
    float2 lo=floor(src),hi=ceil(src);
    if(Foreground(lo)||Foreground(hi)||Foreground(float2(lo.x,hi.y))||Foreground(float2(hi.x,lo.y))) discard;
    return tex2Dlod(Scene,float4((src+.5)*Target.xy,0,0));
}
