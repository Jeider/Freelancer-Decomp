// The box provides screen coverage. The exterior field fades inside it.
float4 ViewRow[3]:register(c0);
float4 ProjectionRow[4]:register(c3);
float4 Remap:register(c7);
float4 WorldRow[3]:register(c8);
float4 VertexDepth:register(c11);
float4 VertexState:register(c12);
float4 GrainScreen:register(c13); // pixel size, focal length in pixels, near LOD
float4 GrainEye:register(c14);
struct Vertex { float3 Position:POSITION0; float4 Color:COLOR0; float2 UV:TEXCOORD0; };
struct Interp { float4 Position:POSITION0; float3 Local:TEXCOORD0; float4 Bounds:TEXCOORD1; float3 View:TEXCOORD2; float3 Normal:TEXCOORD3; };
Interp VSMain(Vertex In)
{
    Interp Out;float4 P=float4(In.Position,1);
    float4 W=float4(dot(P,WorldRow[0]),dot(P,WorldRow[1]),dot(P,WorldRow[2]),1);
    float4 V=float4(dot(W,ViewRow[0]),dot(W,ViewRow[1]),-dot(W,ViewRow[2]),1);
    float4 C=float4(dot(V,ProjectionRow[0]),dot(V,ProjectionRow[1]),dot(V,ProjectionRow[2]),dot(V,ProjectionRow[3]));
    Out.Bounds=C.w*1.00001+float4(C.xy,-C.xy);
    C.xy=C.xy*Remap.xy+Remap.zw*C.w;
    // Proxy exit faces may lie beyond a nebula's far plane while visible cloud is nearer.
    // Geometry depth is unused: preserve coverage and clamp integration against scene depth.
    C.z=C.w*.5;
    Out.Position=C;Out.Local=In.Position;Out.View=V.xyz;
    Out.Normal=sign(In.Color.rgb-.5)*step(.4,abs(In.Color.rgb-.5));
    return Out;
}
float4 State:register(c0); // seconds modulo96, opening, ripple, gain
float4 Target:register(c1); // inverse dimensions, refraction strength
float4 CameraBounds:register(c2);
float4 Depth:register(c3);
float4 Eye:register(c4);
float4 Phases:register(c5); // activation envelope/age01, entry strength/age01
float4 Palette:register(c7); // body colour in space, original multiplier during ingress
float4 VortexColour:register(c8);
float4 IngressCamera:register(c6); // xy: ingress tan half FOV, zw: world cloud blend, lens fade
sampler2D SceneColor:register(s0);
sampler2D SceneDepth:register(s1);
sampler3D Noise:register(s2);
float SceneDistance(float2 UV)
{
    float D=tex2Dlod(SceneDepth,float4(UV,0,0)).r;
    if(D>=.99999994) return 1e8;
    if(D>Depth.w+.00000012) return 0;
    float Z=saturate((D-Depth.z)/max(Depth.w-Depth.z,.000001));
    return Depth.x*Depth.y/max(Depth.y-Z*(Depth.y-Depth.x),.001);
}
float SceneLimit(Interp In,float2 UV,out float3 Ray,out float ViewCos)
{
    clip(In.Bounds);
    // Exit faces give unique coverage outside and inside the proxy.
    clip(-dot(In.Normal,Eye.xyz-In.Local));
    float3 Delta=In.Local-Eye.xyz;float Length=max(length(Delta),.001);
    Ray=Delta/Length;ViewCos=max(In.View.z/Length,.0001);
    float Scene=SceneDistance(UV);
    // Nearby hull/cockpit pixels remain untouched, including inside the cloud.
    return Scene<200 ? 0 : (Scene-2)/ViewCos;
}
float4 Cloud(float3 P)
{
    float T=State.x/32; // triple speed; all drift frequencies still close at 96 seconds
    float3 Q=P/1100+T*float3(1,-1,1);
    float4 Broad=tex3Dlod(Noise,float4(Q,0));
    float4 WarpField=tex3Dlod(Noise,float4(Q*2+(Broad.bgr-.5)*.28,0));
    float3 Distorted=P+float3(Broad.g-.5,Broad.b-.5,Broad.r-.5)*220+(WarpField.gbr-.5)*85;
    Distorted.xy*=1+State.y*.16+Phases.z*.18;
    float4 Mid=tex3Dlod(Noise,float4(Distorted/500+T*float3(-2,1,2),0));
    float Fine=tex3Dlod(Noise,float4(Distorted/210+T*float3(3,2,-1),0)).a;
    float Detail=tex3Dlod(Noise,float4((Distorted+(Mid.gbr-.5)*32)/85+T*float3(-2,3,1),0)).r;
    float3 L0=(Distorted-float3(-120,65,-35))/float3(320,270,300);
    float3 L1=(Distorted-float3(175,-95,100))/float3(240,300,240);
    float3 L2=(Distorted-float3(45,210,-130))/float3(240,190,260);
    float Mass=exp2(-dot(L0,L0)*1.8)+exp2(-dot(L1,L1)*2.2)*.85+exp2(-dot(L2,L2)*2)*.6;
    float Boundary=1-smoothstep(.72,1,length(P/float3(550,490,490)));
    float Structure=smoothstep(.32,.63,Mid.r*.65+Broad.r*.35+(Fine-.5)*.13+(Detail-.5)*.10);
    float Density=saturate(Mass*.85-.08)*Structure*Boundary;
    // An irregular cleft breaks up the outer cloud as the channel activates.
    float Cleft=exp2(-pow((P.x+(Mid.g-.5)*170+P.y*.34)/65,2)-pow((P.y-25)/240,2));
    Density*=1-Cleft*State.y*.88;
    // Broad billows and diffuse internal illumination, not iso-surface filaments.
    float Fold=smoothstep(.25,.70,Mid.r*.50+Broad.g*.35+Detail*.15);
    float Spark=smoothstep(.34,.70,Mid.g*.50+Broad.b*.30+Fine*.12+Detail*.08);
    return float4(Density,Fold,Spark,Cleft);
}
// Two ragged mouths converge along the object's local Z axis into a deep narrow neck.
// Every sample is world anchored: orbiting the hole reveals the side of the channel.
// The scalar fields describe volumes, not an iris painted on the proxy surface.
float4 Vortex(float3 P,float4 CloudField)
{
    float Z=sqrt(P.z*P.z+25);
    float Along=saturate(Z/430);
    float2 Centre=float2(25*sin(P.z*.006),18*sin(P.z*.009+1.3));
    float2 Cross=P.xy-Centre;
    float Radius=length(Cross);
    float Angle=atan2(Cross.y,Cross.x+.0001);
    float Clock=State.x*(6.283185307/32);
    // Integer harmonics close both the angular seam and the 96-second clock wrap.
    // Increasing phase carries the spiral folds from each mouth towards the neck.
    float Swirl=sin(Angle+Z*.010+Clock*2);
    float Ragged=sin(Angle*2+P.z*.008)*25+(CloudField.y-.5)*80;
    float Channel=105+210*Along*Along+State.y*(10+Along*22)+(Ragged+Swirl*20)*Along;
    Channel*=1-Phases.z*.14;
    float SignedWall=Radius-Channel;
    float Axial=1-smoothstep(340,470,Z);
    float Width=58+CloudField.y*44;
    float Wall=exp2(-SignedWall*SignedWall/(Width*Width))*Axial;
    // The wide outer billows must not fill the inner passage with their Gaussian tail.
    Wall*=smoothstep(-62,-12,SignedWall);
    float Streams=.35+CloudField.y*.65;
    // Clear a continuous passage in the surrounding cloud. Its interior absorbs the
    // background most strongly at the far neck, while the sloping walls remain readable.
    float Hollow=(1-smoothstep(-24,52,SignedWall))*Axial;
    float Neck=exp2(-P.z*P.z/65000);
    float Core=(1-smoothstep(Channel*.38,Channel*.84,Radius))*Neck;
    return float4(Wall*(.35+Streams*.60),Streams,Hollow,Core);
}
float4 PSLens(Interp In,float2 Pixel:VPOS):COLOR0
{
    float2 UV=(Pixel+.5)*Target.xy;
    float3 Ray;float ViewCos;float Limit=SceneLimit(In,UV,Ray,ViewCos);
    float4 Base=tex2Dlod(SceneColor,float4(UV,0,0));
    if(Limit<=0 || State.w<=0) return Base;
    // Refraction shares the optics entrance cap; the side/back cloud is light only.
    float3 MouthEye=Eye.xyz-float3(0,0,136);
    float Front=smoothstep(.22,.91,-MouthEye.z/max(length(MouthEye),.001));
    float Hit=(136-Eye.z)/max(Ray.z,.00001);
    if(Front<=0 || Ray.z<=0 || Hit<=0 || Hit>Limit) return Base;
    float3 P=Eye.xyz+Ray*Hit;
    float3 Liquid=tex3Dlod(Noise,float4(P/180+State.x/32*float3(1,-2,1),0)).rgb-.5;
    float Aperture=1-smoothstep(.41,1.34,length(P.xy)/73+Liquid.r*.16);
    if(Aperture<=0) return Base;
    float4 N=tex3Dlod(Noise,float4(P/600+State.x/32*float3(1,-1,2),0));
    float Edge=min(min(UV.x-CameraBounds.x,CameraBounds.z-UV.x),min(UV.y-CameraBounds.y,CameraBounds.w-UV.y));
    float2 Offset=(N.gb-.5)*Target.z*(.6+State.y*.5)*State.w*Front*Aperture*smoothstep(0,.025,Edge);
    Offset*=1+Phases.x*1.4+Phases.z*3.5;
    Offset*=float2(Target.x/max(Target.y,.000001),1);
    float2 Candidate=clamp(UV+Offset,CameraBounds.xy,CameraBounds.zw);
    float ProtectedFront=max(200,Hit*ViewCos+2);
    float Source=min(SceneDistance(Candidate+Target.xy),SceneDistance(Candidate-Target.xy));
    Source=min(Source,SceneDistance(Candidate+float2(Target.x,-Target.y)));
    Source=min(Source,SceneDistance(Candidate+float2(-Target.x,Target.y)));
    if(Source<ProtectedFront) return Base;
    float4 Result=tex2Dlod(SceneColor,float4(Candidate,0,0));
    Result.rgb=Result.rgb*(.22+State.y*.18)+Palette.rgb*.015;
    return lerp(Base,Result,Front*Aperture*State.w);
}
float4 IntegrateCloud(float3 Ray,float2 Range,uniform bool Ingress)
{
    if(Range.y<=Range.x || State.w<=0) return 0;
    // Zero keeps compatibility with older clients which did not supply Target.w.
    int Steps=Target.w>0 ? (int)clamp(Target.w,8,64) : 64;
    float Step=(Range.y-Range.x)/Steps;
    float3 Light=0;float Transmission=1;
    [loop] for(int I=0;I<64;++I)
    {
        if(I>=Steps) break;
        float3 P=Eye.xyz+Ray*(Range.x+(I+.5)*Step);
        float4 F=Cloud(P);
        float4 Funnel=Vortex(P,F);
        // A broad irregular pressure front lives in the volume, never on a screen quad.
        float WaveDistance=length(P*float3(1,.88,.94))+(F.y-.5)*140;
        float WaveDelta=(WaveDistance-(35+Phases.y*600))/95;
        // The separate activation wave has already passed when the player enters.
        float Activation=Ingress ? 0 : exp2(-WaveDelta*WaveDelta)*Phases.x;
        // Entry travels through the actual local-Z passage, exposing a bright smoky wake.
        float JetZ=(P.z-(-450+Phases.w*1000))/165;
        float JetRadius=length(P.xy+float2(F.y-.5,F.z-.5)*95);
        float Jet=exp2(-JetZ*JetZ)*(1-smoothstep(70,230,JetRadius))*Phases.z;
        float CloudDensity=F.x*(1-Funnel.z*.98)*.70;
        float WallDensity=Funnel.x*(.80+State.y*.20);
        CloudDensity*=1+Activation*.9;
        WallDensity*=1+Activation*.65;
        float DarkDensity=Funnel.w*(.42+State.y*.35)*(1-Jet*.72);
        float JetDensity=Jet*(.18+F.z*.38);
        float Density=CloudDensity+WallDensity+DarkDensity+JetDensity;
        float Alpha=1-exp2(-Density*Step*.010);
        // Two light-side density probes approximate attenuation within a billow. The
        // soft fill is retained in shadow, while small folds catch ice-blue scattered light.
        float3 LightQ=P/500+State.x/32*float3(-2,1,2);
        float NearLight=tex3Dlod(Noise,float4(LightQ+float3(-.06,.09,-.07),0)).r;
        float FarLight=tex3Dlod(Noise,float4(LightQ+float3(-.16,.24,-.18),0)).r;
        float Shadow=exp2(-max(0,NearLight-F.y)*3.5-max(0,FarLight-F.y)*2.0);
        float Scattering=.30+Shadow*.90;
        float3 Colour=lerp(float3(.015,.040,.065),float3(.12,.28,.40),F.y);
        Colour+=F.z*float3(.08,.24,.34)*(.35+State.y*.35);
        Colour*=Scattering;
        Colour+=Activation*(.3+F.z)*float3(.35,.58,.75);
        // The cloud's sloping wall is brightly lit at its ragged mouth and falls into
        // blue shadow down the neck. Emission fills billows rather than tracing lines.
        float MouthLight=.35+.80*smoothstep(50,340,abs(P.z));
        float3 WallColour=lerp(float3(.055,.20,.31),float3(.55,.78,.96),Funnel.y);
        WallColour+=F.z*float3(.38,.45,.50)*(.55+State.y*.35);
        WallColour*=MouthLight*(1+State.y*.20);
        WallColour*=Scattering;
        WallColour+=State.z*F.y*float3(.23,.32,.40);
        WallColour+=Activation*(.7+F.z)*float3(.90,1.15,1.35);
        WallColour+=Jet*F.z*float3(.40,.75,1.0);
        // Pale ice-blue highlights retain detail instead of clipping into flat cyan fire.
        float Peak=max(WallColour.r,max(WallColour.g,WallColour.b));
        WallColour=lerp(WallColour,Peak*float3(.84,.94,1),smoothstep(.65,1.4,Peak)*.35);
        WallColour/=max(1,Peak/(1.30+Activation*1.7+Jet*.7));
        float3 DarkColour=float3(.002,.009,.018);
        float3 JetColour=lerp(float3(.10,.32,.56),float3(.85,1.12,1.35),F.z)*(1.6+Shadow*.70);
        Colour=(Colour*CloudDensity+WallColour*WallDensity+DarkColour*DarkDensity+JetColour*JetDensity)/max(Density,.0001);
        Light+=Transmission*Alpha*Colour;
        Transmission*=1-Alpha;
    }
    return float4(Light*(State.w*Palette.rgb),(1-Transmission)*State.w);
}
// Exterior only. U runs from the closed tip (+Z) to the flared mouth (-Z).
// Both the dust trajectories and the volume use the same local coordinates.
float Bell(float X) { return exp(-X*X); }
float WallRadius(float U,float Opening)
{
    float F=max(0,U);
    return (.181+.071*Opening)*(.58+.42*smoothstep(-.05,.32,U))+.12*F+.812*F*F*F;
}
float WallWidth(float U) { return .039+.098*U*U; }
float Whirl(float U,float T) { return 6.55*U-1.68*U*U+12.5663706*T; }
float VortexAngle(float U,float T) { return 7.47*U-1.02*U*U+18.8495559*T-1.6; }
float VortexGap(float U) { return 3.14159265*smoothstep(.285,.55,U); }
float2 Axis(float Angle)
{
    float S,C;
    sincos(Angle,S,C);
    return float2(C,S);
}
float2 Wind(float3 Q)
{
    return (tex3Dlod(Noise,float4(Q,0)).rg-.5)*1.45;
}

float4 PSGlow(Interp In,float2 Pixel:VPOS):COLOR0
{
    float2 UV=(Pixel+.5)*Target.xy;
    float3 Ray;float ViewCos;float Limit=SceneLimit(In,UV,Ray,ViewCos);
    if(Limit<=0 || State.w<=0) return 0;

    // Anchor the samples to the closest point on the ray. Grazing a flat
    // end cap used to slide the entire sample grid across the spiral.
    float Centre=-dot(Eye.xyz,Ray);
    float3 Closest=(Eye.xyz+Ray*Centre)/320;
    float SpanSq=1.67*1.67-dot(Closest,Closest);
    if(SpanSq<=0) return 0;
    float HalfSpan=sqrt(SpanSq);
    float2 Visible=float2(-Centre,Limit-Centre)/320;
    float Distant=IngressCamera.z;
    float Steps=Target.w>0 ? clamp(Target.w,8,64) : 64;
    Steps=lerp(Steps,min(Steps,16),Distant);
    float Stride=2/Steps;
    float Face=smoothstep(.22,.91,Ray.z);
    float Rear=smoothstep(-.26,.94,-Ray.z);
    float T=State.x/96;
    float Flash=pow(saturate(cos(131.946891*T+.35)),56);
    float3 Base=Palette.rgb;
    float3 Pulse=lerp(Base,1,.78)*(.16*Flash);
    float3 Light=0;
    float Transmission=1;
    float End=-HalfSpan;
    [loop] for(int I=0;I<64;++I)
    {
        if(I>=Steps || Transmission<.005 || End>=Visible.y) break;
        // Denser samples through the narrow throat. A foreground surface
        // truncates just its last cell without shifting the preceding ones.
        float X=min(1,(I+1)*Stride-1);
        float Begin=max(Visible.x,End);
        End=HalfSpan*X*(.50+.50*X*X);
        float Stop=min(Visible.y,End);
        if(Stop<=Begin) continue;
        float StepSize=Stop-Begin;
        float3 P=Closest+Ray*((Begin+Stop)*.5);
        float U=(.78-P.z)/1.48;
        if(U<=-.14 || U>=1.092) continue;
        float R=length(P.xy);
        float Delta=R-WallRadius(U,State.y);
        float Width=WallWidth(U);
        // Keep the integrated wall mass when a distant sample spans a thin fold.
        float Footprint=StepSize*(.35+U*U*.57);
        float Filter=sqrt(Width*Width+Footprint*Footprint);
        if(R>1.43 || (abs(Delta)>4*Filter && (U>.54 || R>.48))) continue;

        float2 Unit=P.xy/max(.06,R);
        float2 A=Axis(Whirl(U,T));
        float2 Dir=float2(dot(A,Unit),dot(float2(-A.y,A.x),Unit));
        // All advected coordinates wrap by whole cycles at the 96 second boundary.
        float3 Q=float3(Dir*(.278+.088*R),.64*U);
        float2 Broad=Wind(Q+float3(0,0,4*T));
        float2 Fine=Wind(Q*2.39+float3(Broad*.122,Delta*.35+9*T));
        float2 Mist=Wind(float3(Dir*(.082+.84*R)+Broad*.18,P.z*.85+7*T));
        float Field=.88*Broad.y+.38*Fine.x+.42*Mist.y;
        float H=(Delta-Width*(.69*Broad.x+.16*Fine.y+.44*Mist.x))/Filter;
        float Density=saturate(.49+Field);
        float Channel=saturate(.48+.48*dot(float2(Dir.x*Dir.x-Dir.y*Dir.y,2*Dir.x*Dir.y),float2(.73,.68)));
        float Rim=smoothstep(.43,.85,U);
        float Veins=pow(saturate(.47+.505*sin(14*Dir.x+8*Dir.y+4*Field+2.9*U)),4);
        Veins*=(Density+.14)*(Density+.14);
        float Plume=Bell(H*.88)*(.13+1.35*Density*Density);
        float Veil=Bell((H-.58)*.57)*(.24+.47*Density);
        float Lanes=Bell((H+.22)*1.6)*(.11+.58*Channel+Veins)*(.21+Density);
        float Outer=(Plume*1.92+Veil*.96)*.44*(.68+.54*Rim);
        float Powder=Lanes*1.56*(1.17-.99*Rim);
        float Axial=smoothstep(-.14,.11,U)*(1-smoothstep(.836,1.092,U));
        float Span=.105+.104*smoothstep(-.05,.32,U)+.044*Mist.y;
        float Knot=Bell(R/Span)*Bell((U-.066)/.182)*(.81+.47*Field)*(1-.96*Face)*Axial;
        float Reach=.075+.925*smoothstep(.17,.91,U);
        float Shade=(1.19-.38*smoothstep(-1.7,.45,H))*(.55+.45*saturate(.56+P.y*.63-P.x*.32));
        float Contour=Bell((U-.79)/.093)*(.11+.43*Channel);
        float3 Smoke=lerp(Base*Base,Base,.32+.68*Density*Density);
        float3 Colour=Smoke*(.27+1.18*Density*Density+Contour)*(1.18+.65*Rim);
        float3 Glitter=lerp(Base*Base,Base,.64)*(.94+.47*Channel);
        Glitter*=.28+1.07*Density*Density+.36*Channel+.47*Veins;
        Colour=lerp(Colour,Glitter,Powder/(Outer+Powder+.0001))*Shade*Reach;
        Colour+=lerp(Base,Smoke,Rim)*(.108+.22*State.y)*Bell((U-.54)/.24)*(.38+Density+Veins);
        Colour+=Base*(.29*Rear+.08*(1-Face))*Bell((U-.27)/.32)*(.35+.69*Density+.25*Channel);
        Colour=lerp(Colour,Base*(.065+.194*Rear)*(.67+.66*Density),saturate(Knot*1.25));

        // The extra pair meets at one crease. It never cuts holes in the base.
        float Bend=.22*Broad.x+.12*Fine.y+.08*Mist.x;
        float Angle=VortexAngle(U,T)-Bend;
        float Alignment=max(dot(Unit,Axis(Angle)),dot(Unit,Axis(Angle+VortexGap(U))));
        float Strand=exp(-max(0,1-Alignment)*21)*Bell((H+.62)*1.32);
        float Fade=smoothstep(.17,.43,U)*(1-smoothstep(.88,1.065,U));
        float Accent=Strand*Fade*1.766*(.88+2.35*Density);
        float Envelope=(1-smoothstep(1,1.43,R))*Width/Filter;
        float Mass=(Outer+Powder)*Axial*Envelope+3.1*Knot;
        Accent*=Envelope;
        Mass+=Accent;
        float3 Tint=lerp(VortexColour.rgb,1,.085*Veins)*(.73+.91*Density+.38*Veins);
        Colour=lerp(Colour,Tint,Accent/max(Mass,.00001));
        float Activation=Phases.x*Bell((length(P)-.11-Phases.y*1.875)/.30);
        // Pulse the filtered wall itself. A separate narrow shell resolves
        // into one bright stripe per ray step at the peak of the pulse.
        Colour+=Pulse*Bell((U-.79)/.15)+Base*(Activation+State.z*.26);
        float Alpha=1-exp(-Mass*StepSize*3.4);
        Light+=Transmission*Alpha*Colour;
        Transmission*=1-Alpha;
    }
    return float4(Light/(.98+.30*Light),1-Transmission)*State.w;
}

struct Grain
{
    float4 Position:POSITION0;
    float2 UV:TEXCOORD0;
    float4 Light:TEXCOORD1; // gain, accent, white glint, view depth
};
Grain OrbitFlare(Vertex In)
{
    float Open=VertexState.y;
    float Arm=In.Color.a;
    // Sample the same path a little earlier for each particle in the wake.
    // Both clocks make whole turns over the 96 second animation cycle.
    float Phase=VertexState.x*(6.2831853/96)*36-In.Position.y;
    float Swing=Phase*(15.0/36.0)+Arm*2.35;
    float Angle=Phase+Arm*3.14159265+.31*sin(Swing)+Open*.85;
    float U=.30+Open*(.34+.115*cos(Phase+Arm*2.68)+.037*sin(Swing));
    float2 Spread=(In.Color.gb-128.0/255.0)*.058;
    float Radius=WallRadius(U,Open)-WallWidth(U)*.82+Spread.x;
    float2 Radial=Axis(Angle);
    float Size=-In.Position.x;
    float Power=In.Position.z;
    In.Position=float3(Radial*Radius,.78-1.48*U+Spread.y)*320;
    Interp Centre=VSMain(In);
    float Pixels=Size*GrainScreen.z/max(1,Centre.View.z);
    float Coverage=saturate(Pixels/1.5);
    // Let the near wall veil the opposite arc when seen from the side.
    float3 EyeDir=GrainEye.xyz/max(length(GrainEye.xyz),1);
    float Clear=smoothstep(-.84,.26,dot(EyeDir.xy,Radial)-EyeDir.z*.58);
    Power*=Open*GrainScreen.w*(.18+.82*Clear)*Coverage*Coverage;
    Power*=smoothstep(10,95,Centre.View.z);
    Grain Out;
    Out.Position=Centre.Position;
    Out.Position.xy+=In.UV*2*GrainScreen.xy*max(1.5,Pixels)*Centre.Position.w;
    Out.UV=In.UV*1.2;
    Out.Light=float4(Power,Arm,In.Color.r,Centre.View.z);
    return Out;
}
Grain VSGrains(Vertex In)
{
    [branch] if(In.Position.x<0) return OrbitFlare(In);
    float T=VertexState.x/96;
    float Speed=In.Position.y;
    float Age=frac(In.Position.x-floor(5+6*Speed)*T-.2*VertexState.y);
    float U=Age*1.155-.065;
    float Z=.78-1.48*U;
    float K=In.Color.r;
    float Seed=In.Color.g;
    float Rare=pow(saturate(In.Color.b),12);
    float Accent=step(.25,In.Color.a);
    float Radius=WallRadius(U,VertexState.y);
    float Turn,Wave,Winding;
    if(Accent>0)
    {
        float Spread=In.Position.z+Seed-1;
        float Arm=step(.75,In.Color.a);
        Turn=VortexAngle(U,T)+Arm*VortexGap(U)+Spread*.54+.063*sin(U*8+Seed*21);
        float Join=saturate((U-.285)/.265);
        Winding=7.47-2.04*U+Arm*(6*3.14159265/.265)*Join*(1-Join);
        Radius+=WallWidth(U)*(-.64+1.04*(K-.5));
        Wave=Bell(Spread/.45);
    }
    else
    {
        float Azimuth=In.Position.z*6.2831853;
        Turn=Whirl(U,T)+Azimuth+.071*sin(Azimuth*4+Age*8)+.082*sin(U*8+Seed*21);
        Winding=6.55-3.36*U;
        Wave=saturate(.48+.51*cos(3*Azimuth+.85*sin(5*Azimuth)-.43));
        Wave*=Wave;
        Radius+=(.054+.172*U*U)*(K-.42)*lerp(1,.51,Wave);
        Radius*=.05+.95*smoothstep(-.04,.245,U);
        if(Seed<.25)
        {
            Radius+=.38*K*Age;
            Z+=.13*In.Color.b*Age;
        }
    }
    float2 Radial=Axis(Turn);
    In.Position=float3(Radius*Radial,Z)*320;
    Interp Centre=VSMain(In);
    float3 ToEye=GrainEye.xyz-In.Position;
    float Face=smoothstep(.24,.89,-ToEye.z/max(1,length(ToEye)));
    float Fade=smoothstep(-.055,.265,U)*(1-smoothstep(.844,1.081,U));
    Fade*=1-Face*(1-smoothstep(.115,.36,U));
    Fade*=1-smoothstep(1.07,1.48,Radius);
    // Approximate intervening dust on the far wall per grain, without
    // fetching another colour or depth target for the particle pass.
    float EyeDistance=max(1,length(ToEye));
    float3 Ray=ToEye/EyeDistance;
    float Cover=0;
    [loop] for(int I=0;I<5;++I)
    {
        float Distance=.12+.31*I;
        if(Distance*320>EyeDistance) break;
        float3 Q=In.Position/320+Ray*Distance;
        float Along=(.78-Q.z)/1.48;
        if(Along<-.11 || Along>1.10) break;
        float Gap=(length(Q.xy)-WallRadius(Along,VertexState.y))/(.051+.138*Along*Along);
        float Envelope=smoothstep(-.11,.16,Along)*(1-smoothstep(.88,1.10,Along));
        Cover+=Bell(Gap)*Envelope;
    }
    Fade*=exp(-.90*Cover);
    float Peak=Bell((.67-Age)/.108);
    float Power=Fade*1.56*(.11+.26*Wave)*(.13+.21*K+.92*Rare);
    Power*=Accent>0 ? smoothstep(.20,.48,U)*1.23 : 1.85-.86*smoothstep(.59,.87,U);
    float Pixels=GrainScreen.z*3.1/max(1,Centre.View.z);
    float Size=clamp(Pixels*(.91+1.12*Rare),1.25,5.5);
    float Stretch=1+1.45*Speed*Speed*Speed+1.6*Rare;
    float2 Offset=In.UV;
    Offset.x*=Stretch;
    // Project the helix tangent so that streaks follow the wall on side views too.
    float2 Tangent=Radial*(.12+2.436*U*U)+float2(-Radial.y,Radial.x)*(Winding*Radius);
    In.Position+=float3(Tangent,-1.48)*16;
    float3 Direction=VSMain(In).View-Centre.View;
    float2 Screen=Direction.xy-Centre.View.xy*(Direction.z/max(1,Centre.View.z));
    Screen*=rsqrt(max(.000001,dot(Screen,Screen)));
    float2 Shift=Offset.x*Screen+Offset.y*float2(-Screen.y,Screen.x);
    Grain Out;
    Out.Position=Centre.Position;
    Out.Position.xy+=Shift*2*GrainScreen.xy*Size*Centre.Position.w;
    Out.UV=In.UV;
    float Coverage=saturate(Pixels/1.25);
    Out.Light=float4(Power*GrainScreen.w*Coverage*Coverage*rsqrt(Stretch),Accent,
                     Peak*.22+Rare*.39,Centre.View.z);
    return Out;
}
float4 PSGrains(Grain In,float2 Pixel:VPOS):COLOR0
{
    float2 UV=(Pixel+.5)*Target.xy;
    clip(float4(UV-CameraBounds.xy,CameraBounds.zw-UV));
    clip(SceneDistance(UV)-max(200,In.Light.w+2));
    float3 Colour=lerp(Palette.rgb,VortexColour.rgb,In.Light.y);
    Colour=lerp(Colour,1,In.Light.z);
    return float4(Colour*(In.Light.x*State.w*exp(-dot(In.UV,In.UV)*14)),0);
}

// A brief transition through the actual volumetric passage, composited over the already
// running hyperspace tunnel. It uses the same smoke field and lighting as the world anomaly.
Interp VSIngress(Vertex In)
{
    Interp Out;
    Out.Position=float4(In.Position.xy*Remap.xy+Remap.zw,0,1);
    Out.Bounds=1.00001+float4(In.Position.xy,-In.Position.xy);
    Out.Local=0;Out.View=0;Out.Normal=0;
    return Out;
}
float IngressProtected(float2 UV,float NearThreshold)
{
    float D=tex2Dlod(SceneDepth,float4(UV,0,0)).r;
    // Only a near-depth predicate is needed for this virtual interior. Avoid four
    // full perspective reconstructions while retaining cockpit-partition protection.
    return (D<NearThreshold || (D>Depth.w+.00000012 && D<.99999994)) ? 1 : 0;
}
float4 PSIngress(Interp In,float2 Pixel:VPOS):COLOR0
{
    clip(In.Bounds);
    float2 UV=(Pixel+.5)*Target.xy;
    float4 Base=tex2Dlod(SceneColor,float4(UV,0,0));
    float NearThreshold=Depth.z+(Depth.w-Depth.z)*(Depth.y-Depth.x*Depth.y/200)/max(Depth.y-Depth.x,.001);
    if(Phases.z<=0 || State.w<=0 || IngressProtected(UV,NearThreshold)>0) return Base;
    // Runtime rejects empty viewport dimensions before drawing this program.
    float2 Screen=(UV-CameraBounds.xy)/(CameraBounds.zw-CameraBounds.xy)*2-1;
    float3 Ray=normalize(float3(Screen.x*IngressCamera.x,-Screen.y*IngressCamera.y,1));
    // Ingress eye is on the channel axis, z=-360..400, and rays always face +Z.
    float3 Exit=float3(560,500,500-Eye.z)/max(abs(Ray),.00001);
    float2 Range=float2(0,max(0,min(min(Exit.x,Exit.y),Exit.z)));
    float4 Volume=IntegrateCloud(Ray,Range,true);
    float3 Sample=Eye.xyz+Ray*lerp(Range.x,Range.y,.45);
    float4 N=tex3Dlod(Noise,float4(Sample/480+State.x/32*float3(1,-1,2),0));
    float Edge=min(min(UV.x-CameraBounds.x,CameraBounds.z-UV.x),min(UV.y-CameraBounds.y,CameraBounds.w-UV.y));
    float2 Offset=(N.gb-.5)*Target.z*Phases.z*3.5*State.w*smoothstep(0,.035,Edge);
    Offset*=float2(Target.x/max(Target.y,.000001),1);
    float2 Candidate=clamp(UV+Offset,CameraBounds.xy,CameraBounds.zw);
    float Protected=IngressProtected(Candidate+Target.xy,NearThreshold)+IngressProtected(Candidate-Target.xy,NearThreshold);
    Protected+=IngressProtected(Candidate+float2(Target.x,-Target.y),NearThreshold);
    Protected+=IngressProtected(Candidate+float2(-Target.x,Target.y),NearThreshold);
    if(Protected>0) return Base;
    float4 Refracted=tex2Dlod(SceneColor,float4(Candidate,0,0));
    float Envelope=saturate(Phases.z);
    float3 Composite=Volume.rgb+Refracted.rgb*(1-saturate(Volume.a));
    return float4(lerp(Base.rgb,Composite,Envelope),Base.a);
}
