// Opaque asteroid study. View-space lighting, positions normalized before the preview camera.
// 0x252 COLOR0 holds accessibility, mineral/heat and edge weight.
row_major float4x4 WorldView : register(c0);
row_major float4x4 Projection : register(c4);
struct Vertex {
    float3 pos : POSITION;
    float3 normal : NORMAL;
    float4 surface : COLOR0;
    float2 uv : TEXCOORD0;
    float2 detail : TEXCOORD1;
};
struct Pixel {
    float4 pos : POSITION;
    float3 view : TEXCOORD0;
    float3 normal : TEXCOORD1;
    float2 uv : TEXCOORD2;
    float2 detail : TEXCOORD3;
    float3 surface : TEXCOORD4;
    float3 local : TEXCOORD5;
    float3 direction : TEXCOORD6;
};
Pixel VSMain(Vertex v) {
    Pixel p;
    p.view = mul(float4(v.pos,1),WorldView).xyz;
    p.normal = mul(v.normal,(float3x3)WorldView);
    p.pos = mul(float4(p.view,1),Projection);
    p.uv = v.uv;
    p.detail = v.detail;
    p.surface = v.surface.rgb;
    p.local = v.pos;
    p.direction = v.normal;
    return p;
}
sampler2D Diffuse : register(s0);
sampler2D Grain : register(s1);
sampler2D Layers : register(s13);
float4 Sun : register(c0);
float4 Params : register(c1); // time, pixel size U,V, ambient scale
float4 Mode : register(c2);   // 0 original, 1 new material, 2 clay, 3 edges

float height(float3 rgb) { return dot(rgb,float3(.299,.587,.114)); }
float3 unit(float3 x) { return x*rsqrt(max(dot(x,x),1e-10)); }
float4 PSMain(Pixel p) : COLOR0 {
    float3 N=unit(p.normal), V=unit(-p.view), L=Sun.xyz;
    float3 d=tex2D(Diffuse,p.uv).rgb;
    float grain=tex2D(Grain,p.detail).r;
    float3 sky=float3(.155,.19,.25)*Params.w;
    float3 sun=float3(1,.954,.86)*Sun.w;
    float ao=p.surface.r, accent=p.surface.g, edge=p.surface.b;
    if(Mode.x==3) return float4(.31,.73,.85,1);
    if(Mode.x==2) return float4((sky+sun*saturate(dot(N,L)))*.74,1);
    if(Mode.x==0) {
#if !defined(FISSURE) && !defined(CALDERA) && !defined(OBSIDIAN)
        d *= tex2D(Grain,p.detail).rgb*2;
#endif
#if defined(CRUST)
        d *= p.surface.r;
#endif
        return float4(d*(sky+sun*saturate(dot(N,L))),1);
    }

#ifndef QUARRY_CUT
    float3 q=p.local*.76+float3(.37,.51,.28);
    float3 weights=abs(p.direction);
    weights*=weights;
    weights/=max(.0001,dot(weights,1));
    if(Mode.y<.5)
        d=tex2D(Diffuse,q.zy).rgb*weights.x+tex2D(Diffuse,q.xz).rgb*weights.y+tex2D(Diffuse,q.xy).rgb*weights.z;
#endif
    float3 a=cross(ddy(p.view),N), b=cross(N,ddx(p.view));
    float2 u=ddx(p.uv), v=ddy(p.uv);
    float3 T=unit(a*u.x+b*v.x), B=unit(a*u.y+b*v.y);
    float value=height(d)+grain*.16;
    float3 slope=(ddx(value)*a+ddy(value)*b)*sign(dot(ddx(p.view),a));
    slope/=max(abs(dot(ddx(p.view),a)),.000001);
    float fade=1-smoothstep(1,5,max(length(u/Params.yz),length(v/Params.yz)));
    float rough=1.85, shine=.14, power=19, frost=0;
    float3 albedo=d*(.42+1.14*grain);
    float3 glow=0;
#if defined(FISSURE) || defined(CALDERA)
    float heat=smoothstep(.39,.91,accent);
    float stone=saturate(.17+.49*height(d)+.21*grain);
#ifdef CALDERA
    albedo=stone*float3(1.09,.73,.60);
    heat*=.52+.46*saturate((grain-.41)*8)+.14*sin(q.x*51+4*sin(q.y*32));
#else
    albedo=stone*float3(.52,.54,.56);
    heat=smoothstep(.50,.96,accent)*(.55+.43*saturate((grain-.40)*7));
#endif
    float pulse=1+.075*sin(1.45*Params.x+9*p.uv.x+6*p.uv.y)+.04*sin(2.2*Params.x-18*p.uv.y);
    float temp=saturate((.71+.42*grain)*pulse*heat);
    glow=float3(1.53*temp,.17*temp+.50*temp*temp*temp,.016*temp+.095*pow(temp,6));
    glow+=float3(.38,.057,.006)*accent*accent;
#ifdef FISSURE
    // Fine, cooler veins come from the old colour map and follow the same
    // projection as the crust. Only the sculpted main rift reaches white heat.
    float veins=smoothstep(.075,.35,d.r-d.b);
    glow+=float3(.49,.118,.028)*veins*(1-heat);
#endif
    albedo*=1-.76*heat;
    rough=1.48*(1-.84*heat);
#elif defined(CRYSTAL)
    float2 offset=.066*float2(dot(V,T),dot(V,B))/max(.34,dot(N,V));
    float f=tex2D(Layers,p.uv-offset*.33).r*.74+tex2D(Layers,p.uv-offset*.88).g*.52;
    float3 core=lerp(float3(.06,.27,.54),float3(.56,.89,.98),saturate(f+.15));
    albedo=lerp(core,d,.27+.26*edge);
    glow=core*float3(.17,.33,.41)*(.36+f)*Sun.w;
    frost=.72;
    rough=.54; shine=.84; power=95;
#elif defined(BLOCK)
    albedo=saturate((d-.77)*.95+.77)*float3(.86,.95,1)*(.60+.5*grain);
    frost=.26; rough=1.2; shine=.30; power=40;
#elif defined(ICE)
    albedo=d*float3(.82,.93,1.03)*(.6+.75*grain);
    frost=.53; rough=1.85; shine=.4; power=55;
#elif defined(CARBON)
    albedo *= lerp(float3(.82,.92,1),float3(1.13,1.22,1.32),accent);
    frost=.19; shine=.31; power=41;
#elif defined(ORE) || defined(ORE2)
    albedo *= 1.05+accent*.29;
    power=lerp(17,52,accent); shine=.11+.35*accent;
#elif defined(URANIUM)
    albedo *= 1.15-.42*accent;
    power=31; shine=.23;
#elif defined(CRUST)
    albedo*=1.08; edge=0;
#elif defined(OBSIDIAN)
    albedo=d*.86; rough=.46; shine=.77; power=58;
#elif defined(SHELL) || defined(SHELL2)
    albedo*=float3(.97,1.01,1.13); rough=.68; shine=.58; power=53;
#elif defined(BERYL_SEAM)
    float ore=accent*(.36+.97*grain)+saturate((d.g-max(d.r,d.b))*2.4);
    ore=smoothstep(.25,.78,ore);
    albedo=albedo*1.14*lerp(1,float3(.66,1.14,.91),ore);
    albedo+=float3(.035,.10,.063)*ore*grain;
    power=lerp(17,58,ore); rough=lerp(2.0,1.18,ore); shine=lerp(.11,.44,ore);
#elif defined(QUARRY_CUT)
    float fresh=1-smoothstep(.365,.413,p.uv.y);
    albedo*=lerp(float3(1.05,1.03,1),float3(1.13,1.10,1.04),fresh);
    power=lerp(17,31,fresh); rough=lerp(1.8,.78,fresh); shine=lerp(.09,.24,fresh);
#elif defined(BERYL)
    float gem=smoothstep(.44,.61,accent);
    albedo=lerp(albedo*1.15,float3(.34,.55,.47)*(.62+.7*grain),gem);
    power=lerp(17,92,gem); rough=lerp(2.1,.38,gem);
    shine=lerp(.11,.89,gem); frost=gem*.33;
#elif defined(QUARRY)
    albedo*=float3(1.2,1.17,1.09);
#else
    albedo*=float3(1.05,1,.94);
#endif
    N=unit(N-clamp(slope,-34,34)*.0032*rough*fade);
    float nl=dot(N,L), rim=pow(1-saturate(dot(N,V)),3);
    float glint=pow(saturate(dot(N,unit(V+L))),power)*saturate(nl)*shine;
    float3 lit=albedo*(sky*ao+sun*saturate((nl+.08)/1.08)*(.32+.68*ao));
    lit+=sun*glint*ao;
    lit+=float3(.18,.48,.72)*frost*ao*(rim+.18)*(.42+.58*Sun.w);
    lit+=float3(.42,.54,.73)*(.058+.11*frost)*edge*ao;
    lit+=float3(.23,.36,.56)*rim*.17*ao;
#ifdef OBSIDIAN
    float reflection = saturate(.5+.5*reflect(-V,N).y);
    lit+=float3(.16,.23,.33)*(.08+.45*reflection*reflection+.49*rim)*ao;
#endif
    return float4(lit+glow,1);
}
