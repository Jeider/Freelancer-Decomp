// Planets behind a solar fog halo lose contrast. Sky and foreground planets do not.
float4 HaloSun[3] : register(c60); // view-space centre, authored glow half-size
float4 HaloUv[3] : register(c63);
float4 HaloWeight : register(c66);
float4 PlanetReveal : register(c67); // common object opacity, including deferred atmosphere
sampler2D HaloTexture0 : register(s3);
sampler2D HaloTexture1 : register(s4);
sampler2D HaloTexture2 : register(s5);

float HaloTransmission(float3 P, float4 Body, float4 Sun, float4 Uv, float Weight, sampler2D Tex)
{
    if (Weight == 0.0 || Sun.w <= 0.0) return 1.0;
    float D = length(Sun.xyz);
    float3 Axis = Sun.xyz / max(D, 0.001);
    float3 Ray = normalize(P);
    float Along = dot(Ray, Axis);
    if (Along <= 0.0) return 1.0;
    // Order the whole planet, including its atmosphere, against the halo.
    // A per-fragment front/back test cuts a hard circle across a large sphere
    // when it intersects the sun's billboard plane. Blend over a body radius
    // as its centre moves behind that plane; foreground bodies stay intact.
    float Behind = smoothstep(0.0, max(Body.w, 1.0), dot(Body.xyz - Sun.xyz, Axis));
    if (Behind <= 0.0) return 1.0;
    float3 R = cross(Axis, float3(0, 1, 0));
    if (dot(R,R) < 0.00001) R = float3(1,0,0);
    R = normalize(R);
    float3 U = cross(R, Axis);
    float3 Offset = Ray * (D / Along) - Sun.xyz;
    float2 Q = float2(dot(Offset,R), -dot(Offset,U)) / (2.0 * Sun.w) + 0.5;
    if (any(Q < 0.0) || any(Q > 1.0)) return 1.0;
    float4 Art = tex2Dlod(Tex, float4(lerp(Uv.xy, Uv.zw, Q),0,0));
    float A = Weight>0.0 ? Art.a : max(Art.r,max(Art.g,Art.b));
    // Emissive radiance is not opacity: use stronger contrast extinction under
    // its scattering footprint, with the original art's continuous edges.
    float T = 1.0 - saturate(A * abs(Weight));
    T *= T;
    T *= T;
    return lerp(1.0, T*T, Behind);
}
float PlanetHaloVisibility(float3 P, float4 Body)
{
    return HaloTransmission(P,Body,HaloSun[0],HaloUv[0],HaloWeight.x,HaloTexture0) *
           HaloTransmission(P,Body,HaloSun[1],HaloUv[1],HaloWeight.y,HaloTexture1) *
           HaloTransmission(P,Body,HaloSun[2],HaloUv[2],HaloWeight.z,HaloTexture2);
}
