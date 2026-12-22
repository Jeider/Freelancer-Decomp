#include "energy_field.hlsli"
#include "energy_density.hlsli"

// Advect the folds at different rates across the layer. The small, bright
// ridges ride on the same currents as the absorbing cloud mass.
float4 Medium(float3 P)
{
    float DepthInWall = saturate((Wall.x - length(P)) / Wall.y);
    float Drift = EyeTime.w * Flow.w;
    float3 Rotated;
    float4 Eddy, Bank, Body, Fine;
    float Mass;
    float Absorption = EnergyDensity(P, DepthInWall, EyeTime.w, Noise, Flow, Density, Edge, Turbulence,
                                     Rotated, Eddy, Bank, Body, Fine, Mass);
    float Vein = Body.g - 0.5 + (Fine.b - 0.5) * Noise.w;
    float Ridge = exp2(-abs(Vein) * Turbulence.z) * Fine.r * Turbulence.w;
    float3 Tint = lerp(Glow.rgb * Glow.a, Accent.rgb * Accent.a, smoothstep(Edge.z,Edge.w,Eddy.b));
    float3 Light = Color.rgb * Color.a * (Mass + Density.z) + Tint * (Mass * Mass * Bank.g + Ridge * Body.b);
    // Thin currents near the outer face give a sense of motion as the
    // larger folds pass over the camera. Keep their wavelength in metres.
    float3 Strand = Rotated / max(Ribbons.x,1) + (Body.gbr - 0.5) * Ribbons.y;
    float4 Twist = tex3Dlod(NoiseMap,float4(Strand + float3(Drift,0,0),0));
    float4 Lace = tex3Dlod(NoiseMap,float4(Strand + (Twist.brg - 0.5) * Ribbons.y,0));
    float Filament = exp2(-abs(Lace.g - 0.5) * Ribbons.z);
    float3 Current = lerp(Accent.rgb * Accent.a,Glow.rgb * Glow.a,Twist.g);
    Light += Current * Ribbons.w * (Filament + Lace.b * Lace.b) * Twist.r * (1 - DepthInWall);
    return float4(Light, Absorption);
}

// A narrow luminous skin comes into focus at the first face. Resolve it
// separately so its filaments are not lost between volume samples.
float3 SurfaceLight(float3 P)
{
    float T = EyeTime.w;
    float S,C;
    sincos(Flow.y * T + Flow.z * P.y,S,C);
    P.xz = float2(C*P.x - S*P.z, S*P.x + C*P.z);
    P.y += Flow.x * T;
    float3 Q = P / Noise.x;
    float4 Bank = tex3Dlod(NoiseMap,float4(Q + float3(0,0,T*Flow.w),0));
    float3 Curl = Q + (Bank.gbr - 0.5) * Turbulence.y;
    float4 Fold = tex3Dlod(NoiseMap,float4(Curl - float3(T*Flow.w,0,0),0));
    float3 Detail = (Curl + (Fold.brg - 0.5) * Noise.z) * Noise.y;
    float4 Fine = tex3Dlod(NoiseMap,float4(Detail,0));
    float4 Lace = tex3Dlod(NoiseMap,float4(Detail * Noise.y + Fine.gbr,0));
    float Vein = Fold.g - 0.5 + (Fine.g - 0.5 + (Lace.g - 0.5)*Noise.w)*Noise.w;
    float Line = exp2(-abs(Vein) * Turbulence.z);
    float3 Tint = lerp(Glow.rgb * Glow.a,Accent.rgb * Accent.a,Bank.b);
    return Tint * (Line + Fine.b * Fine.b) * Lace.r * Fold.r * Ribbons.w;
}

// The open ray is independent of opaque depth. The visibility pass and
// the scene pass share it. A hull cutting the wall gets its own integral.
sampler2D OpenWall : register(s2);
float4 UseOpenWall : register(c14);

float4 Integrate(WallVertex In, float Limit, bool SaveFront)
{
    float3 Ray = normalize(In.Ray);
    float3 Eye = EyeTime.xyz;
    float B = -dot(Eye,Ray);
    float Impact2 = max(0, dot(Eye,Eye) - B*B);
    float H = Wall.x*Wall.x - Impact2;
    // At grazing angles the surface also lights up the gas above it.
    float Limb = abs(sqrt(Impact2) - Wall.x);
    [branch] if (sqrt(Impact2) > Wall.x+Wall.y) return 0;
    float Outer = sqrt(max(H,0));
    float Inner = sqrt(max((Wall.x-Wall.y)*(Wall.x-Wall.y) - Impact2,0));
    float Start = max(B-Outer,0);
    float Stop = min(B+Outer,Limit);
    [branch] if (Stop < Start) return 0;
    float3 Radiance = 0;
    float Transmission = 1;
    float ThroughFront = 0;
    // Integrate the two material intervals separately. Never step through
    // the hollow centre or through a hull between the camera and the wall.
    [loop] for (int Side=0; Side<2; ++Side)
    {
        float A = Side==0 ? Start : max(Start,B+Inner);
        float D = Side==0 ? min(Stop,B-Inner) : Stop;
        if (D <= A || Transmission < 0.001) continue;
        float Incident = Transmission;
        // Keep the face being crossed at full detail, including the front
        // transmission used by the station. The opposite bank can stay cheap.
        float Lod = NearFade.z * smoothstep(0,Wall.y,A);
        float Samples = lerp(Wall.z,NearFade.w,Lod);
        float Step = (D-A) / Samples;
        [loop] for (int I=0; I<Samples; ++I)
        {
            // A fractional last step shrinks to zero instead of moving every
            // sample at once when the number of iterations changes.
            float Span = Step * saturate(Samples-I);
            float4 Sample = Medium(Eye + Ray * (A + I*Step + 0.5*Span));
            float Extinction = exp2(-Sample.a * Span * Density.w / Wall.y);
            Radiance += Sample.rgb * (Transmission * (1-Extinction));
            Transmission *= Extinction;
            if (Transmission < 0.001) break;
        }
        // A complete crossing blocks the background. Preserve partial
        // transmission at the silhouette and for objects inside the wall.
        Transmission *= 1 - smoothstep(1-Edge.x,1,(D-A)/Wall.y);
        // A ray entering the cavity has a completely opaque far wall.
        // Store the front transmission above 1 in the floating point alpha.
        if (SaveFront && Side==0 && Inner>0 && B>Inner && length(Eye)<=Wall.x)
            ThroughFront = Transmission;
        if (NearFade.y > NearFade.x && A > NearFade.x)
        {
            float VisibilityAtFace = smoothstep(NearFade.x,NearFade.y,A) * (Incident-Transmission);
            Radiance += SurfaceLight(Eye + Ray*A) * VisibilityAtFace;
        }
    }
    // Outside, the nebula is composited over this surface after the draw.
    float Alpha = 1 - Transmission;
    if (Limb < Wall.y && B > 0 && length(Eye) > Wall.x)
    {
        float Halo = exp2(-Limb / (Wall.y * Edge.x)) * (1-smoothstep(0,Wall.y,Limb));
        float3 Fringe = SurfaceLight(Eye + Ray*B);
        float Approach = smoothstep(NearFade.x,NearFade.y,Start);
        Radiance += (Glow.rgb*Glow.a*Density.z + Fringe) * Halo * Approach;
    }
    return float4(Radiance,Alpha + ThroughFront) * Visibility.x;
}

float4 PSOpen(WallVertex In) : COLOR0
{
    return Integrate(In,1.0e20,true);
}

float4 PSMain(WallVertex In) : COLOR0
{
    clip(1 - abs(In.Bounds));
    float Limit = SceneDistance(In);
    [branch] if (UseOpenWall.x > 0)
    {
        // A hull behind the entire sphere or its opaque near side must
        // receive the same filtered wall as the surrounding sky.
        float B = -dot(EyeTime.xyz,normalize(In.Ray));
        float Impact2 = max(0,dot(EyeTime.xyz,EyeTime.xyz)-B*B);
        float Inner = Wall.x-Wall.y;
        // A hull entirely inside the cavity ends the ray before the first bank.
        [branch] if (dot(EyeTime.xyz,EyeTime.xyz) < Inner*Inner &&
                     Limit <= B+sqrt(max(0,Inner*Inner-Impact2))) return 0;
        float End = B+sqrt(max(0,Wall.x*Wall.x-Impact2));
        if (Impact2 < Inner*Inner && length(EyeTime.xyz)>=Wall.x)
            End = B-sqrt(max(0,Inner*Inner-Impact2));
        [branch] if (Limit>=End)
        {
            float4 Layer = tex2Dlod(OpenWall,float4(In.UV,0,0));
            Layer.a = saturate(Layer.a);
            return Layer;
        }
    }
    return Integrate(In,Limit,false);
}
