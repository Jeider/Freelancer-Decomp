// Additional optics for the scoped jumphole. All colour comes from the current
// scene; the mirror is a screen-space environment approximation, not a cubemap.
float4 Remap:register(c7);
struct Vertex { float3 Position:POSITION0; float4 Color:COLOR0; float2 UV:TEXCOORD0; };
struct Interp { float4 Position:POSITION0; float4 Bounds:TEXCOORD0; };
Interp VSOpticsScreen(Vertex In)
{
    Interp Out;
    Out.Position=float4(In.Position.xy*Remap.xy+Remap.zw,0,1);
    Out.Bounds=1.00001+float4(In.Position.xy,-In.Position.xy);
    return Out;
}
Interp VSOpticsWorld(Vertex In) { return VSOpticsScreen(In); }
float4 State:register(c0); // time96, opening, activation, entry
float4 Target:register(c1); // inverse width/height, refraction, gain
float4 Bounds:register(c2);
float4 Depth:register(c3); // near, far, depth partition min/max
float4 Eye:register(c4); // local eye, mirror radius
float4 Camera:register(c5); // tan half FOV x/y, optics bound radius (600), mirror strength
float4 LocalRow[3]:register(c6); // camera(+Z forward) to local rotation
float4 ShipBounds:register(c9); // UV centre, ellipse radii
float4 Palette:register(c11); // linear RGB multiplier for the subtle mirror glint
float4 Ship:register(c10); // view depth, radius, projected bow direction times pull
sampler2D Scene:register(s0);
sampler2D SceneDepth:register(s1);
sampler3D Noise:register(s2);
float DistanceAt(float2 UV)
{
    float D=tex2Dlod(SceneDepth,float4(UV,0,0)).r;
    if(D>=.99999994) return 1e8;
    if(D>Depth.w+.00000012) return 0;
    float Z=saturate((D-Depth.z)/max(Depth.w-Depth.z,.000001));
    return Depth.x*Depth.y/max(Depth.y-Z*(Depth.y-Depth.x),.001);
}
float FootprintMin(float2 UV)
{
    return min(min(DistanceAt(UV+Target.xy),DistanceAt(UV-Target.xy)),
        min(DistanceAt(UV+float2(Target.x,-Target.y)),DistanceAt(UV+float2(-Target.x,Target.y))));
}
float EdgeFade(float2 UV)
{
    return smoothstep(0,.025,min(min(UV.x-Bounds.x,Bounds.z-UV.x),min(UV.y-Bounds.y,Bounds.w-UV.y)));
}
float2 Sphere(float3 Ray,float Radius)
{
    float B=dot(Eye.xyz,Ray);
    float D=B*B-dot(Eye.xyz,Eye.xyz)+Radius*Radius;
    float Root=sqrt(max(0,D));
    return D>0 ? float2(max(0,-B-Root),max(0,-B+Root)) : 0;
}
// The world pass sees the completed funnel, including the dust and orbiting lights.
// Inverse projection pulls them towards the throat as the docking ship advances.
float3 DockRefraction(float3 Base,float2 UV,float3 ViewRay,float Hit,float2 Cap,float2 Liquid,float Strength)
{
    float Radius=length(Cap);
    float Falloff=saturate(1-dot(Cap,Cap)/6.25);
    float Crest=(Radius-lerp(1.6,.68,State.w))*1.65;
    float Bend=.32+.27*exp2(-Crest*Crest);
    float2 Shift=Cap*Bend+float2(Cap.y,-Cap.x)*.46+Liquid*.19;
    Shift*=Eye.w*Strength*Falloff*Falloff;

    // Work in the mouth's XY plane even for an off-axis docking camera.
    float3 Delta=Shift.x*LocalRow[0].xyz+Shift.y*LocalRow[1].xyz;
    float ViewZ=Hit*ViewRay.z;
    float2 Slope=(Delta.xy-Delta.z*ViewRay.xy/ViewRay.z)/max(1,ViewZ+Delta.z);
    float2 Offset=Slope*float2(.5,-.5)*(Bounds.zw-Bounds.xy+Target.xy)/Camera.xy;
    // Compress the displacement near a screen edge instead of stretching its last texel.
    float2 Room=max(Target.xy,min(UV-Bounds.xy,Bounds.zw-UV));
    Offset*=rsqrt(1+dot(Offset/Room,Offset/Room));
    float2 Source=UV+Offset;

    // Protect all four texels of the bilinear colour sample at the displaced position.
    float2 A=(floor(Source/Target.xy-.5)+.5)*Target.xy;
    float Nearest=min(DistanceAt(A),DistanceAt(A+Target.xy));
    Nearest=min(Nearest,min(DistanceAt(A+float2(Target.x,0)),DistanceAt(A+float2(0,Target.y))));
    if(Nearest<max(200,ViewZ+max(0,Delta.z)+2)) return Base;
    return tex2Dlod(Scene,float4(Source,0,0)).rgb;
}
float4 PSOpticsWorld(Interp In,float2 Pixel:VPOS):COLOR0
{
    clip(In.Bounds);
    float2 UV=(Pixel+.5)*Target.xy;
    float4 Base=tex2Dlod(Scene,float4(UV,0,0));
    if(Target.w<=0) return Base;
    float SceneZ=DistanceAt(UV);
    if(SceneZ<200) return Base;
    // Bounds are texel centres. Restore the full D3D9 viewport span for
    // unprojection so the mirror and the volume proxy share pixel centres.
    float2 Screen=(UV-Bounds.xy)/(Bounds.zw-Bounds.xy+Target.xy)*2-1;
    float3 ViewRay=normalize(float3(Screen.x*Camera.x,-Screen.y*Camera.y,1));
    float3 Ray=float3(dot(ViewRay,LocalRow[0].xyz),dot(ViewRay,LocalRow[1].xyz),dot(ViewRay,LocalRow[2].xyz));
    float2 Span=Sphere(Ray,max(1,Camera.z));
    Span.y=min(Span.y,max(0,SceneZ-2)/max(ViewRay.z,.0001));
    if(Span.y<=Span.x) return Base;
    float3 Result=Base.rgb;
    // A curved optical surface belongs to the entrance throat, not a mirror ball.
    // Only the local -Z approach can see it; its visibility dies before a side view.
    float3 MouthEye=Eye.xyz-float3(0,0,136);
    float Front=smoothstep(.22,.91,-MouthEye.z/max(length(MouthEye),.001));
    float Hit=(136-Eye.z)/max(Ray.z,.00001);
    if(Front>0 && Ray.z>0 && Hit>0 && Hit*ViewRay.z+2<SceneZ)
    {
        float3 P=Eye.xyz+Ray*Hit;
        float2 Cap=P.xy/max(1,Eye.w);
        float Radius=length(Cap);
        float3 Liquid=tex3Dlod(Noise,float4(P/180+State.x/32*float3(1,-2,1),0)).rgb-.5;
        // The recessed mirror can remain visible from the side. Keep the
        // wider bend on the approach side of the actual docking mount.
        [branch] if(State.w>0 && Radius<2.5 && Eye.z<0)
        {
            float Approach=smoothstep(.05,.52,-Eye.z/max(1,length(Eye.xyz)));
            float Strength=State.w*Approach*Front*saturate(Target.w)*EdgeFade(UV);
            Result=DockRefraction(Result,UV,ViewRay,Hit,Cap,Liquid.gb,Strength);
        }
        float Aperture=1-smoothstep(.41,1.34,Radius+Liquid.r*.16);
        float3 N=normalize(float3(Cap*.78,-sqrt(max(.12,1-dot(Cap,Cap)*.60))));
        N=normalize(N+Liquid*(.20+State.z*.16));
        float3 NCam=N.x*LocalRow[0].xyz+N.y*LocalRow[1].xyz+N.z*LocalRow[2].xyz;
        float3 Reflected=reflect(ViewRay,NCam);
        // Fold the rear hemisphere into the available screen environment. Liquid
        // facets are sampled in object space, so camera orbit cannot drag the field.
        float2 Mirror=Reflected.xy/(1+abs(Reflected.z));
        float2 Centre=(Bounds.xy+Bounds.zw)*.5;
        float2 Candidate=Centre+float2(Mirror.x,-Mirror.y)*(Bounds.zw-Bounds.xy)*.46;
        Candidate+=Liquid.gb*Target.z*(1+State.z);
        Candidate=clamp(Candidate,Bounds.xy+Target.xy,Bounds.zw-Target.xy);
        float Protect=max(200,Hit*ViewRay.z);
        if(Aperture>0 && FootprintMin(Candidate)>=Protect)
        {
            float3 Reflection=tex2Dlod(Scene,float4(Candidate,0,0)).rgb;
            float Facing=saturate(abs(dot(N,Ray)));
            float Fresnel=pow(1-Facing,3);
            float Mask=Aperture*Front*smoothstep(0,.16,Facing)*saturate(Camera.w*Target.w)*EdgeFade(UV);
            Reflection=Reflection+float3(.018,.035,.052)*Palette.rgb*(1+Fresnel*2);
            Result=lerp(Result,Reflection,Mask);
        }
    }
    return float4(Result,Base.a);
}
// Run once on the completed ship, both outside and in the first tunnel frames.
// Switching UVs at the old silhouette cut a ship-shaped patch out of the sky.
// Instead, ease the displacement itself back to zero around the hull.
float4 PSOpticsShip(Interp In,float2 Pixel:VPOS):COLOR0
{
    clip(In.Bounds);
    float2 UV=(Pixel+.5)*Target.xy;
    float4 Base=tex2Dlod(Scene,float4(UV,0,0));
    float Pull=length(Ship.zw);
    if(Pull<=0 || Ship.x<=0 || Target.w<=0) return Base;
    float2 Relative=(UV-ShipBounds.xy)/ShipBounds.zw;
    float2 Axis=Ship.zw/Pull;
    float2 Side=float2(-Axis.y,Axis.x);
    float Along=dot(Relative,Axis);
    float Across=dot(Relative,Side);
    float Window=smoothstep(-1.32,-.86,Along)*(1-smoothstep(2.16,3.12,Along));
    Window*=1-smoothstep(.78,1.61,abs(Across));
    [branch] if(Window<=0) return Base;

    float Nearest=max(.001,Ship.x-Ship.y);
    if(DistanceAt(UV)<Nearest) return Base;
    // Test the ship as a whole. Never use its old pixel contour as a blend mask.
    float2 Wing=Side*ShipBounds.zw*.28;
    float HullZ=abs(DistanceAt(ShipBounds.xy)-Ship.x);
    HullZ=min(HullZ,abs(DistanceAt(ShipBounds.xy+Wing)-Ship.x));
    HullZ=min(HullZ,abs(DistanceAt(ShipBounds.xy-Wing)-Ship.x));
    if(HullZ>Ship.y) return Base;

    float Reach=clamp(Along+.55,0,2.8);
    float Stretch=.56*Reach*Reach/(Reach+.12);
    float Phase=State.x*3.92699082;
    float Bend=.24*sin(3.9*Along-Phase)+.055*sin(7*Along+2*Across+Phase);
    float Pinch=smoothstep(-.55,.48,Along);
    float Drift=Bend*(.35+.65*Pinch)-.53*clamp(Across,-.68,.68)*Pinch;
    float2 Shift=Axis*Stretch+Side*Drift;
    // Let a stretched bow leave the screen. Fading the shift at the output
    // edge compressed the entire field into the last few rows of the viewport.
    float2 Offset=-Shift*ShipBounds.zw*(Pull*Window);
    float2 Room=lerp(UV-Bounds.xy,Bounds.zw-UV,step(0,Offset));
    float2 Excess=max(0,abs(Offset)/max(Room,Target.xy)-.5);
    float2 Source=clamp(UV+Offset/(1+Excess),Bounds.xy,Bounds.zw);
    [branch] if(DistanceAt(Source)<Nearest || FootprintMin(Source)<Nearest)
    {
        // A foreground object can hide the bent sample. Try the same
        // longitudinal stretch without the side bend before giving up.
        Source=clamp(UV-Axis*Stretch*ShipBounds.zw*(Pull*Window),Bounds.xy,Bounds.zw);
        float2 Lo=(floor(Source/Target.xy-.5)+.5)*Target.xy;
        float2 Hi=(ceil(Source/Target.xy-.5)+.5)*Target.xy;
        float Z=min(DistanceAt(Lo),DistanceAt(Hi));
        Z=min(Z,min(DistanceAt(float2(Lo.x,Hi.y)),DistanceAt(float2(Hi.x,Lo.y))));
        if(Z<Nearest) return Base;
    }
    return tex2Dlod(Scene,float4(Source,0,0));
}
