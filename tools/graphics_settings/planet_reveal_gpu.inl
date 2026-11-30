// Included in the production RP9 atmosphere fixture, after its regression checks.
unsigned LastCount=0;
for(float Visibility : {0.f,.125f,.25f,.5f,.75f,1.f}) {
 TestVisibility=Visibility;Render(12);
 D3DLOCKED_RECT L;C(Read->LockRect(&L,0,D3DLOCK_READONLY));unsigned Changed=0;
 for(unsigned Y=0;Y<96;++Y)for(unsigned X=0;X<96;++X)
  Changed+=((DWORD*)((char*)L.pBits+Y*L.Pitch))[X]!=0xff303030;
 C(Read->UnlockRect());
 R(Visibility==0 ? Changed==0 : Changed>LastCount,"shell coverage grows, zero has no remaining rim");
 printf("Atmosphere visibility %.3f: %u pixels\n",Visibility,Changed);LastCount=Changed;
}
TestVisibility=1;
C(P->SetPlanetVisibility(0));C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;
R(P->ExAtmosphereBegin(),"immediate atmosphere with fog");
float Air[4];C(D->GetPixelShaderConstantF(3,Air,1));R(Air[3]==1,"immediate shell receives same concealment");
P->ExAtmosphereEnd();C(P->SetPlanetAtmosphere(nullptr));C(P->SetPlanetVisibility(1));
IRPPlanetVisibility* Face=nullptr;C(P->QueryInterface(Iids::RPPlanetVisibility,(void**)&Face));
C(Face->SetPlanetVisibility(.4f));R(E->PlanetVisibility==.4f,"optional visibility interface");
C(Face->SetPlanetVisibility(1));Face->Release();

// Render the full actual surface shader, including its material and fog path.
IDirect3DVertexShader9* Vs=nullptr;IDirect3DPixelShader9* Ps=nullptr;
R(P->ExCompileShaderPair("planet_surface.hlsl",&Vs,&Ps),"surface shader pair compiles");
IDirect3DTexture9* White=nullptr;C(D->CreateTexture(1,1,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&White,0));
D3DLOCKED_RECT L;C(White->LockRect(0,&L,0,0));*(DWORD*)L.pBits=0xffffffff;C(White->UnlockRect(0));
for(unsigned I=0;I<3;++I){C(D->SetTexture(I,White));C(D->SetSamplerState(I,D3DSAMP_MINFILTER,D3DTEXF_POINT));
 C(D->SetSamplerState(I,D3DSAMP_MAGFILTER,D3DTEXF_POINT));}
struct PV {float X,Y,Z,Nx,Ny,Nz,U,V;};
PV Quad[]={{-1,-1,.5f,0,0,-1,0,1},{-1,1,.5f,0,0,-1,0,0},{1,-1,.5f,0,0,-1,1,1},{1,1,.5f,0,0,-1,1,0}};
float Const[88]={};Const[2]=-1;Const[8]=.6f;Const[9]=.4f;Const[10]=.2f;
Const[12]=3;Const[14]=Const[15]=1;Const[17]=.3f;Const[18]=.04f;Const[22]=Const[23]=1;
C(D->SetVertexShader(Vs));C(D->SetPixelShader(Ps));C(D->SetVertexShaderConstantF(0,(float*)&Id,4));
C(D->SetVertexShaderConstantF(4,(float*)&Id,4));C(D->SetFVF(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1));
State(D3DRS_ZENABLE,0);State(D3DRS_ZWRITEENABLE,0);State(D3DRS_ALPHABLENDENABLE,0);
State(D3DRS_ALPHATESTENABLE,0);State(D3DRS_FOGENABLE,0);State(D3DRS_CULLMODE,D3DCULL_NONE);
LastCount=0;std::vector<DWORD> Reference(96*96);bool ReferenceReady=false;
for(float Visibility : {1.f,0.f,.125f,.25f,.5f,.75f,1.f}) {
 Const[11]=1-Visibility;C(D->SetPixelShaderConstantF(0,Const,22));
 C(D->Clear(0,nullptr,D3DCLEAR_TARGET,0xff303030,1,0));C(D->BeginScene());
 C(D->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,Quad,sizeof(PV)));C(D->EndScene());Sample(0,0);
 C(Read->LockRect(&L,0,D3DLOCK_READONLY));unsigned Changed=0;
 for(unsigned Y=0;Y<96;++Y)for(unsigned X=0;X<96;++X){
  DWORD Pixel=((DWORD*)((char*)L.pBits+Y*L.Pitch))[X];
  if(!ReferenceReady)Reference[Y*96+X]=Pixel;
  if(Pixel==0xff303030)continue;
  ++Changed;R(Pixel==Reference[Y*96+X],"surviving planet pixels retain clear-space material colour");
 }
 C(Read->UnlockRect());R(Changed==unsigned(96*96*Visibility),"exact pixel coverage, no flat fog disc");
 printf("Surface visibility %.3f: %u pixels\n",Visibility,Changed);LastCount=Changed;
 ReferenceReady=true;
}
for(unsigned I=0;I<3;++I)C(D->SetTexture(I,nullptr));
C(D->SetVertexShader(nullptr));C(D->SetPixelShader(nullptr));White->Release();Vs->Release();Ps->Release();
puts("PASS surface + immediate/deferred atmosphere coverage, scope reset, unchanged clear-space colour");
