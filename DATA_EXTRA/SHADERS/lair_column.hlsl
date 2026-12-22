// M08 toroid_lair_energy. Use the authored 20 second MaterialAnim loop.
row_major float4x4 WorldView : register(c0);
row_major float4x4 Projection : register(c4);
row_major float4x4 NormalView : register(c8);
row_major float4x4 TextureMatrix : register(c12);
float4 VertexOptions : register(c16);

struct Input { float4 p:POSITION; float3 n:NORMAL; float2 uv:TEXCOORD0; float4 colour:COLOR0; };
struct Output {
    float4 p:POSITION;
    float3 view:TEXCOORD0;
    float3 normal:TEXCOORD1;
    float3 tangent:TEXCOORD2;
    float4 flow:TEXCOORD3;
};

Output VSMain(Input i)
{
    Output o;
    float4 p=mul(float4(i.p.xyz,1),WorldView);
    o.p=mul(p,Projection);
    o.view=p.xyz;
    o.normal=mul(float4(i.n,0),NormalView).xyz;
    o.tangent=mul(float4(-i.n.z,0,i.n.x,0),WorldView).xyz;
    // Two UV islands around the waist. The repeating shift is 0.4 * 20 = 8.
    o.flow=float4(i.uv,TextureMatrix[2].x*0.125,VertexOptions.y>0.5 ? i.colour.a : 1);
    return o;
}

sampler2D Authored : register(s0);
float4 Effect : register(c0);
float4 FogColour : register(c1);
float4 Fog : register(c2);
float4 Options : register(c3);

// Sample the red channel of toroid3 at different depths in the flow.
float current(float2 uv,float bias)
{
    return tex2Dbias(Authored,float4(uv,0,bias)).r-0.60;
}

float4 PSMain(Output i):COLOR0
{
    const float tau=6.2831853;
    float3 n=normalize(i.normal),eye=normalize(-i.view);
    float face=saturate(abs(dot(n,eye)));
    float rim=1-face;
    float t=i.flow.z;
    float u=i.flow.x, v=i.flow.y;
    float slip=dot(normalize(i.tangent),eye);
    float2 deep=float2(u-0.075*slip,v);

    // A broad surge and its smaller echo travel along the length of the vessel.
    float wave=tau*(v*1.52+t*13+0.07*sin(tau*(u+v-t*2)));
    float surge=pow(saturate(0.5+0.5*cos(wave)),7);
    surge+=0.36*pow(saturate(0.5+0.5*cos(wave-1.42)),16);
    float bend=0.042*sin(tau*(v*1.2+t*2))+0.019*sin(tau*(u+v*2.7-t*3));
    float eddy=current(deep*float2(1,0.83)+float2(t,4*t),3);
    float2 flow=float2(u+bend+eddy*0.10,v+0.08*eddy);
    float body=current(flow*float2(2,1.3)+float2(-t,5*t),1.25);
    float strands=current(flow*float2(5,1.9)+float2(t,8*t),0.35);
    float blood=saturate(0.36+body*1.30+eddy*0.88+strands*0.65);

    // The displaced contour of a second layer forms branching incandescent veins.
    float2 veinUV=float2(deep.x+bend+0.035*body,deep.y+0.065*eddy);
    float vein=current(veinUV*float2(2,1.1)+float2(-t,3*t),3.2);
    float ridge=abs(vein+0.045+strands*0.056);
    float width=max(fwidth(ridge),0.005);
    float filament=saturate(0.016/width)*(1-smoothstep(0.003,0.016+width,ridge));
    float aura=exp2(-ridge*30);
    float charge=saturate(0.38+0.76*eddy+0.72*body+0.47*surge);

    float3 colour=lerp(float3(0.068,0.003,0.027),float3(0.72,0.018,0.054),blood*blood);
    float core=face*face*(0.09+0.43*surge)*(0.46+0.82*blood);
    colour+=float3(1,0.026,0.062)*core;
    colour+=float3(0.95,0.06,0.07)*aura*charge;
    colour+=float3(1.1,0.49,0.32)*filament*(0.38+surge)*charge;
    colour+=float3(1,0.06,0.11)*rim*rim*(0.16+0.47*blood+0.30*surge);
    colour+=float3(0.60,0.24,0.18)*pow(blood,8)*surge;

    // Thin hot strands twist through the larger currents. Widen subpixel
    // filaments by their footprint and conserve their integrated brightness.
    float along=v*2.8+6*t;
    float twist=0.11*sin(tau*(along+0.12*sin(tau*(u+v*1.6-t))));
    twist+=0.038*sin(tau*(along*2.5-u-t*3))+0.012*sin(tau*(v*22+t*32));
    float lane=deep.x*3+v*0.68+twist+0.12*eddy+0.031*body;
    float d=abs(frac(lane+0.5)-0.5);
    float pixel=max(fwidth(lane),0.002);
    float thread=saturate(0.011/pixel)*(1-smoothstep(0.003,0.011+pixel,d));
    float spark=0.5+0.5*sin(tau*(v*3.1+u+t*19)+3*eddy);
    float power=saturate(0.1+0.60*spark+0.62*surge+0.38*body);
    colour+=power*(float3(1,0.075,0.037)*exp2(-d*19)+float3(1.3,0.93,0.70)*thread);
    colour*=0.68+0.48*Effect.y;

    float distance=Options.x>0.5 ? length(i.view) : abs(i.view.z);
    float visibility=1;
    if(Fog.w>2.5) visibility=saturate((Fog.y-distance)/max(Fog.y-Fog.x,0.001));
    else if(Fog.w>1.5) visibility=exp(-pow(distance*Fog.z,2));
    else if(Fog.w>0.5) visibility=exp(-distance*Fog.z);
    return float4(lerp(FogColour.rgb,colour,visibility),Effect.w*saturate(i.flow.w));
}
