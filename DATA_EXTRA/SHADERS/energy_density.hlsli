// Both the wall and the light seen through it use the same moving absorber.
float EnergyDensity(float3 P, float DepthInWall, float Time, float4 Scale, float4 Wind,
                    float4 Absorption, float4 Border, float4 Eddies,
                    out float3 Rotated, out float4 Eddy, out float4 Bank,
                    out float4 Body, out float4 Fine, out float Mass)
{
    float Soft = smoothstep(0, Border.x, min(DepthInWall, 1 - DepthInWall));
    float S,C;
    sincos(Wind.y * Time + Wind.z * P.y + DepthInWall * Border.y,S,C);
    P.xz = float2(C*P.x - S*P.z, S*P.x + C*P.z);
    P.y += Wind.x * Time;
    Rotated = P;
    float3 Q = P / Scale.x;
    float Drift = Time * Wind.w;
    Eddy = tex3Dlod(NoiseMap,float4(Q * Eddies.x + float3(0,Drift,0),0));
    float3 Curl = Q + (Eddy.gbr - 0.5) * Eddies.y;
    Bank = tex3Dlod(NoiseMap,float4(Curl - float3(Drift,0,0),0));
    float3 Fold = Curl + (Bank.brg - 0.5) * Scale.z;
    Body = tex3Dlod(NoiseMap,float4(Fold + float3(0,0,Drift),0));
    Fine = tex3Dlod(NoiseMap,float4(Fold.zxy * Scale.y + Body.gbr,0));
    Mass = smoothstep(Absorption.x,Absorption.y,lerp(Body.r,Fine.r,Scale.w));
    return lerp(Absorption.z,1,Mass) * Soft;
}
