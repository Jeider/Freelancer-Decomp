 {
 // Straight alpha for surface; premultiplied alpha for both atmosphere routes.
 // Every interior pixel changes smoothly, never a coverage/dither mask.
 C(P->SetPlanetSunHalos(nullptr));
 DWORD Reference=PlanetDraw(8,false);
 int Previous=-1;
 for(float opacity:{0.f,.125f,.25f,.5f,.75f,1.f}){
  C(P->SetPlanetOpacity(opacity));DWORD pixel=PlanetDraw(8,false);
  int diff=Difference(pixel,Background);R(diff>=Previous,"surface alpha reveal monotonic");Previous=diff;
  for(int shift:{0,8,16}){
   int expected=int(((Background>>shift)&255)*(1-opacity)+((Reference>>shift)&255)*opacity+.5f);
   R(std::abs(int((pixel>>shift)&255)-expected)<=1,"true surface alpha blending");
  }
  DWORD restore=0;C(D->GetRenderState(D3DRS_ZWRITEENABLE,&restore));R(restore==0,"caller depth write restored");
  // Native surface route with depth writes requested: fading draws never write
  // an opaque silhouette, and End restores that request for the next object.
  State(D3DRS_ZWRITEENABLE,1);C(P->SetPlanetSurface(&Surface));P->FlushDrawState(D);
  R(P->ExPlanetSurfaceBegin(),"fading planet route");C(D->GetRenderState(D3DRS_ZWRITEENABLE,&restore));
  R(restore==(opacity==1?1u:0u),"no invisible/partial planet depth silhouette");
  P->ExPlanetSurfaceEnd();C(P->SetPlanetSurface(nullptr));C(D->GetRenderState(D3DRS_ZWRITEENABLE,&restore));R(restore==1,"depth write restore");
  printf("Surface opacity %.3f: %08lx\n",opacity,pixel);
 }
 C(P->SetPlanetOpacity(1));
 World=Id;World._43=8;memcpy(P->Transforms_.World.Values,&World,64);
 TestOpacity=1;DWORD AtmosphereReference=Render(12);
 for(float opacity:{0.f,.25f,.5f,.75f,1.f}){
  TestOpacity=opacity;DWORD pixel=Render(12);
  for(int shift:{0,8,16}){
   int expected=int(48*(1-opacity)+((AtmosphereReference>>shift)&255)*opacity+.5f);
   R(std::abs(int((pixel>>shift)&255)-expected)<=1,"deferred atmosphere keeps object alpha after scope reset");
  }
 }
 TestOpacity=1;
 for(float opacity:{0.f,.5f,1.f}){
  C(P->SetPlanetOpacity(opacity));E->bAtmosphereCollecting=false;C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;
  R(P->ExAtmosphereBegin()&&!E->bAtmosphereQueued,"immediate atmosphere route");float value[4];C(D->GetPixelShaderConstantF(67,value,1));R(value[0]==opacity,"immediate shell shares object alpha");
  P->ExAtmosphereEnd();C(P->SetPlanetAtmosphere(nullptr));
 }
 C(P->SetPlanetOpacity(1));R(PlanetDraw(8,false)==Reference,"scope reset restores clear-space surface exactly");
 puts("PASS alpha surface/queued and immediate atmosphere; no dither; depth/write and opacity scope restored");
 }
