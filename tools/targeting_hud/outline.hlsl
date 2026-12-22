float4 Step : register(c0);

// Neutral, procedural backdrop for the standalone viewer.
float Hash(float2 P)
{
    float3 Q = frac(float3(P.xyx)*float3(.1031,.103,.0973));
    Q += dot(Q,Q.yzx+33.33);
    return frac((Q.x+Q.y)*Q.z);
}
float Noise(float2 P)
{
    float2 I=floor(P),F=frac(P);
    F=F*F*(3-2*F);
    return lerp(lerp(Hash(I),Hash(I+float2(1,0)),F.x),
                lerp(Hash(I+float2(0,1)),Hash(I+1),F.x),F.y);
}
float4 Sky(float2 UV : TEXCOORD0) : COLOR0
{
    float2 P=UV*float2(5,3);
    float V=0;
    float A=.55;
    [unroll] for(int I=0;I<5;I++){
        V+=A*Noise(P);
        P=float2(P.x*1.7+P.y*1.15,P.y*1.7-P.x*1.15);
        A*=.5;
    }
    float2 Cell=UV/Step.xy/8;
    float Star=saturate((Hash(floor(Cell))-.961)*23)*exp2(-dot(frac(Cell)-.5,frac(Cell)-.5)*130);
    return float4(float3(.025,.045,.099)+float3(.13,.21,.4)*V*V+Star*.74,1);
}
