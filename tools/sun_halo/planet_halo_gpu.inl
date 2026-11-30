 struct TextureHandle{IDirect3DTexture9* Texture;unsigned long Extra;};
 TextureHandle HaloArt={},White={};
 C(D3DXCreateTextureFromFileA(D,"glow2.tga",&HaloArt.Texture));
 C(D->CreateTexture(2,2,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&White.Texture,nullptr));
 D3DLOCKED_RECT Lock;C(White.Texture->LockRect(0,&Lock,nullptr,0));
 for(int y=0;y<2;++y)for(int x=0;x<2;++x)((DWORD*)((char*)Lock.pBits+y*Lock.Pitch))[x]=0xffffffff;C(White.Texture->UnlockRect(0));
 FRPPlanetSunHalos Halos={};Halos.Count=1;Halos.View12[0]=Halos.View12[4]=1;Halos.View12[8]=-1;
 Halos.Suns[0].Position[2]=4;Halos.Suns[0].Radius=8;Halos.Suns[0].Opacity=.880904f;
 Halos.Suns[0].Uv[2]=Halos.Suns[0].Uv[3]=1;Halos.Suns[0].Texture=&HaloArt;
 C(P->SetPlanetSunHalos(&Halos));R(std::abs(E->PlanetSunHalos[2]-4)<1.e-6,"game/view halo transform");
 E->bPlanetConfigRead=true;E->bPlanetEnabled=true;E->PlanetRelief=E->PlanetDetailRelief=E->PlanetShadows=E->PlanetGlint=0;
 E->bSurfaceMaterialValid=true;E->SurfaceMaterial={};E->SurfaceMaterial.Emissive={1,1,1,1};
 FRPPlanetSurface Surface={"halo_probe",3,"rock","rock",1,1,2};
 struct PlanetVertex{float x,y,z,nx,ny,nz,u,v;};
 PlanetVertex Quad[]={{-1,-1,-2,0,0,-1,0,1},{1,-1,-2,0,0,-1,1,1},{-1,1,-2,0,0,-1,0,0},{1,1,-2,0,0,-1,1,0}};
 const DWORD Background=0xff305080;
 auto PlanetDraw=[&](float z,bool mask){
  C(P->SetPlanetSunHalos(mask?&Halos:nullptr));C(P->SetPlanetAtmosphere(nullptr));
  World=Id;World._43=z+2;memcpy(P->Transforms_.World.Values,&World,64);
  C(D->SetDepthStencilSurface(E->SceneDepth.Surface));C(D->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,Background,1,0));
  State(D3DRS_ZENABLE,0);State(D3DRS_ZWRITEENABLE,0);State(D3DRS_ALPHABLENDENABLE,0);State(D3DRS_CULLMODE,D3DCULL_NONE);
  P->StreamCache_.Fvf=D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1;C(D->SetFVF(P->StreamCache_.Fvf));
  for(int st=0;st<3;++st){P->DeviceStates_.TextureBindings[st]={&White,1,{}};C(Rp9SetTexture(D,st,White.Texture));}
  C(P->SetPlanetSurface(&Surface));C(D->BeginScene());P->FlushDrawState(D);R(P->ExPlanetSurfaceBegin(),"production planet shader");
  C(D->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,Quad,sizeof(PlanetVertex)));P->ExPlanetSurfaceEnd();C(P->SetPlanetSurface(nullptr));C(D->EndScene());
  DWORD V=Sample(48,48);return V;
 };
 auto Difference=[](DWORD a,DWORD b){return std::abs(int(a&255)-int(b&255))+std::abs(int((a>>8)&255)-int((b>>8)&255))+std::abs(int((a>>16)&255)-int((b>>16)&255));};
 DWORD Plain=PlanetDraw(8,false),Covered=PlanetDraw(8,true);
 printf("Planet behind halo: clear %08lx masked %08lx background %08lx\n",Plain,Covered,Background);
 R(Difference(Plain,Background)>100,"visible unmasked planet");R(Difference(Covered,Background)<6,"planet behind dense halo disappears into original sky");
 DWORD NearPlain=PlanetDraw(2,false),NearMasked=PlanetDraw(2,true);R(NearPlain==NearMasked,"foreground planet remains exact");
 Halos.Suns[0].Position[0]=100;R(PlanetDraw(8,true)==Plain,"planet outside halo remains exact");Halos.Suns[0].Position[0]=0;
 int previous=-1;
 for(int i=0;i<=20;++i){Halos.Suns[0].Opacity=1-i/20.f;int diff=Difference(PlanetDraw(8,true),Background);R(diff>=previous,"continuous planet reveal as halo thins");previous=diff;}
 R(PlanetDraw(8,true)==Plain,"zero halo restores planet exactly");
 Halos.Suns[0].Opacity=.880904f;
 // Real captured rh_mnh angular positions: both far planets lie behind the sun.
 for(float x:{-.15f,.469f}){
  Halos.Suns[0].Position[0]=-x*4;Halos.Suns[0].Radius=4*54000.f/26720.56f;
  DWORD v=PlanetDraw(8,true);printf("Captured halo offset %.3f: remaining contrast %d / %d\n",x,Difference(v,Background),Difference(Plain,Background));
  R(Difference(v,Background)<Difference(Plain,Background)/10,"captured distant planet strongly obscured by wide halo");
 }
 Halos.Suns[0].Position[0]=0;Halos.Suns[0].Radius=8;
 World=Id;World._43=8;memcpy(P->Transforms_.World.Values,&World,64);
 C(P->SetPlanetSunHalos(nullptr));DWORD AirPlain=Render(12);C(P->SetPlanetSunHalos(&Halos));DWORD AirHidden=Render(12);
 printf("Atmosphere behind halo: clear %08lx masked %08lx background ff303030\n",AirPlain,AirHidden);
 R(Difference(AirHidden,0xff303030)<Difference(AirPlain,0xff303030)/4,"atmosphere follows hidden planet");
 C(P->SetPlanetSunHalos(nullptr));
 R(Render(12)==AirPlain,"halo scope resets without persistent atmosphere change");
 puts("PASS actual RP9 surface + atmosphere: behind/front/off-axis/clear sky, native glow art and smooth transparency; no dithering");
