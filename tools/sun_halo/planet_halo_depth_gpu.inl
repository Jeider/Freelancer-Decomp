 // Regression for TurretZoom rh_mnh: bucket 0 planets write depth even when
 // the actual production surface shader has faded them out behind the sun.
 // Compare with bucket 2 (no depth), and require an opaque foreground to stay.
 D3DXMATRIX SavedProjection=Projection;
 auto HaloOverPlanet=[&](float sunZ,float objectZ,float farZ,bool writeDepth,bool oldDepth,
                        float minDepth=0,float maxDepth=1){
  Halos.Suns[0].Position[0]=0;Halos.Suns[0].Position[2]=sunZ;
  Halos.Suns[0].Radius=sunZ*2;Halos.Suns[0].Opacity=.8982135f;
  C(P->SetPlanetSunHalos(&Halos));C(P->SetPlanetAtmosphere(nullptr));
  D3DXMatrixPerspectiveFovLH(&Projection,D3DX_PI/2,1,3,farZ);
  memcpy(P->Transforms_.Projection.Values,&Projection,64);
  World=Id;World._43=objectZ+2;memcpy(P->Transforms_.World.Values,&World,64);
  D3DVIEWPORT9 vp={0,0,96,96,minDepth,maxDepth};
  C(P->SetDepthRange(minDepth,maxDepth));
  C(D->SetDepthStencilSurface(E->SceneDepth.Surface));
  C(D->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,Background,maxDepth,0));
  State(D3DRS_ZENABLE,writeDepth);State(D3DRS_ZWRITEENABLE,writeDepth);
  State(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);State(D3DRS_ALPHABLENDENABLE,0);
  P->StreamCache_.Fvf=D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1;C(Rp9SetFvf(D,P->StreamCache_.Fvf));
  for(int st=0;st<3;++st){P->DeviceStates_.TextureBindings[st]={&White,1,{}};C(Rp9SetTexture(D,st,White.Texture));}
  PlanetVertex planet[4];memcpy(planet,Quad,sizeof(planet));
  for(auto& v:planet){v.x*=objectZ*.25f;v.y*=objectZ*.25f;}
  C(P->SetPlanetSurface(&Surface));C(D->BeginScene());P->FlushDrawState(D);
  R(P->ExPlanetSurfaceBegin(),"actual depth-writing planet shader");
  C(D->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,planet,sizeof(PlanetVertex)));
  P->ExPlanetSurfaceEnd();C(P->SetPlanetSurface(nullptr));
  // Same projection change as DrawBillboard, without changing its authored art.
  D3DXMATRIX Billboard;D3DXMatrixPerspectiveFovLH(&Billboard,D3DX_PI/2,1,3,250000);
  C(D->SetTransform(D3DTS_WORLD,&Id));C(D->SetTransform(D3DTS_VIEW,&Id));C(D->SetTransform(D3DTS_PROJECTION,&Billboard));
  float depth=oldDepth?maxDepth:SolarHaloSceneDepth(sunZ,3,farZ,minDepth,maxDepth);
  C(P->SetDepthRange(depth,depth));
  State(D3DRS_ZENABLE,1);State(D3DRS_ZWRITEENABLE,0);State(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
  State(D3DRS_LIGHTING,0);State(D3DRS_FOGENABLE,0);State(D3DRS_ALPHABLENDENABLE,1);
  State(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);State(D3DRS_DESTBLEND,D3DBLEND_ONE);
  C(Rp9SetVertexShader(D,nullptr));C(Rp9SetPixelShader(D,nullptr));
  C(Rp9SetTexture(D,0,HaloArt.Texture));
  C(D->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_MODULATE));
  C(D->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_TEXTURE));C(D->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_DIFFUSE));
  C(D->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_MODULATE));
  C(D->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_TEXTURE));C(D->SetTextureStageState(0,D3DTSS_ALPHAARG2,D3DTA_DIFFUSE));
  C(D->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE));
  C(D->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR));C(D->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR));
  struct GlowVertex{float x,y,z;DWORD color;float u,v;};
  float radius=sunZ*2;
  GlowVertex glow[]={{-radius,-radius,sunZ,0xe5b09050,0,1},{radius,-radius,sunZ,0xe5b09050,1,1},
                     {-radius,radius,sunZ,0xe5b09050,0,0},{radius,radius,sunZ,0xe5b09050,1,0}};
  C(Rp9SetFvf(D,D3DFVF_XYZ|D3DFVF_DIFFUSE|D3DFVF_TEX1));
  C(D->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,glow,sizeof(GlowVertex)));
  C(P->SetDepthRange(minDepth,maxDepth));C(D->GetViewport(&vp));
  R(vp.MinZ==minDepth&&vp.MaxZ==maxDepth,"halo restores viewport depth range");
  C(D->EndScene());return Sample(48,48);
 };
 for(float objectZ:{44145.27f,54517.74f,60237.07f}){
  DWORD old=HaloOverPlanet(26560.81f,objectZ,100000,true,true);
  DWORD fixed=HaloOverPlanet(26560.81f,objectZ,100000,true,false);
  DWORD depthless=HaloOverPlanet(26560.81f,objectZ,100000,false,false);
  printf("Turret depth %.2f: old %08lx fixed %08lx depthless %08lx\n",objectZ,old,fixed,depthless);
  R(Difference(old,Background)<6,"old dark hole reproduced with actual transparent planet");
  R(Difference(fixed,old)>100,"sun illuminates the hole behind its depth plane");
  R(fixed==depthless,"no brightness jump when planet changes depth bucket");
 }
 for(float z:{100.f,10000.f,26000.f}){
  DWORD old=HaloOverPlanet(26560.81f,z,100000,true,true);
  R(HaloOverPlanet(26560.81f,z,100000,true,false)==old,"foreground still masks halo");
 }
 DWORD farFront=HaloOverPlanet(150000,50000,100000,true,false);
 R(farFront==HaloOverPlanet(150000,50000,100000,true,true),"sun beyond scene far keeps foreground masking");
 R(HaloOverPlanet(150000,200000,100000,false,false)==HaloOverPlanet(150000,200000,100000,false,true),"sun beyond scene far remains on clear sky");
 R(HaloOverPlanet(26560.81f,54517.74f,100000,true,false,.1f,.9f)==
   HaloOverPlanet(26560.81f,54517.74f,100000,false,false,.1f,.9f),"nondefault depth range");
 // Camera motion across the captured interval: depth remains ordered without
 // using the ship position or the billboard's temporary far plane.
 for(int i=0;i<=20;++i){float dz=i*500.f;
  R(HaloOverPlanet(26560.81f-dz,54517.74f-dz,100000,true,false)==
    HaloOverPlanet(26560.81f-dz,54517.74f-dz,100000,false,false),"detached camera travel stays continuous");
 }
 R(SolarHaloSceneDepth(2,3,100000,0,1)==0&&SolarHaloSceneDepth(200000,3,100000,0,1)==1,"clip endpoints");
 C(P->SetPlanetSunHalos(nullptr));C(P->SetDepthRange(0,1));
 Projection=SavedProjection;memcpy(P->Transforms_.Projection.Values,&Projection,64);
 puts("PASS depth-writing / depthless planets, foreground, beyond-far sun, viewport restoration and camera travel");
