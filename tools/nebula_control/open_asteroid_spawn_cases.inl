// Actual RP9 surface route: alpha must retain the original textured material.
rs(D3DRS_FOGENABLE,0);rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,1);
rs(D3DRS_ALPHABLENDENABLE,0);rs(D3DRS_SRCBLEND,D3DBLEND_ONE);rs(D3DRS_DESTBLEND,D3DBLEND_ZERO);
rs(D3DRS_BLENDOP,D3DBLENDOP_ADD);rs(D3DRS_ALPHATESTENABLE,1);rs(D3DRS_ALPHAFUNC,D3DCMP_GREATEREQUAL);rs(D3DRS_ALPHAREF,128);
mat.Diffuse={1,1,1,1};mat.Ambient={1,1,1,1};C(p->SetMaterial(&mat));
C(base.Texture->LockRect(0,&lock,0,0));
for(int y=0;y<4;++y)for(int x=0;x<4;++x)((DWORD*)((char*)lock.pBits+y*lock.Pitch))[x]=0xff8090a0;
C(base.Texture->UnlockRect(0));
for(auto& v:q){v.nx=0;v.ny=0;v.nz=-1;}
auto alphaFrame=[&](unsigned opacity,bool alpha){
 p->ExSurfaceRelease();C(p->SetLocalShadowReceiver(1024u|(opacity<<16)|(alpha?16384u:0u)));
 C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff000000,1,0));C(d->BeginScene());
 R(p->ExSurfaceBegin(),"spawn material is active");DWORD state=0;
 C(d->GetRenderState(D3DRS_ALPHABLENDENABLE,&state));R(state==DWORD(alpha),"spawn blend mode follows medium");
 C(d->GetRenderState(D3DRS_ZWRITEENABLE,&state));R(state==DWORD(!alpha),"alpha spawn writes no invisible depth");
 C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,q,sizeof(V)));p->ExSurfaceEnd();C(d->EndScene());
 for(auto item:{std::pair<D3DRENDERSTATETYPE,DWORD>{D3DRS_ALPHABLENDENABLE,0},{D3DRS_ZWRITEENABLE,1},
               {D3DRS_SRCBLEND,D3DBLEND_ONE},{D3DRS_DESTBLEND,D3DBLEND_ZERO},{D3DRS_ALPHATESTENABLE,1}}){
  C(d->GetRenderState(item.first,&state));R(state==item.second,"temporary spawn states restored");
 }
 return framePixels();
};
for(bool enabled:{true,false}){
 e->bSurfaceEnabled=enabled;auto reference=alphaFrame(255,true);unsigned checked=0;
 for(unsigned opacity:{0u,32u,64u,128u,192u,254u}){
  auto frame=alphaFrame(opacity,true);
  for(int y=280;y<320;++y)for(int x=430;x<470;++x)for(int c=0;c<3;++c){
   unsigned ref=(reference[y*900+x]>>(c*8))&255,got=(frame[y*900+x]>>(c*8))&255;
   if(ref<20)continue;++checked;
   R(abs(int(got)-int(ref*opacity/255))<=2,"server spawn preserves per-pixel colour through continuous alpha");
  }
 }
 R(checked>1000,"native spawn alpha test has lit samples");
 auto grid=alphaFrame(128,false);unsigned holes=0,solid=0;
 for(int y=280;y<320;++y)for(int x=430;x<470;++x){
  auto a=grid[y*900+x]&0xffffffu,b=reference[y*900+x]&0xffffffu;
  if(!a)++holes;else {++solid;R(a==b,"nebula spawn preserves full surviving samples");}
 }
 R(holes==800&&solid==800,"nebula spawn retains exact 50% coverage after alpha route");
 printf("PASS native spawn alpha, no holes, state restoration and nebula mask; surface enhancements %s\n",enabled?"on":"off");
}
int object=0;ServerAsteroidFade::Begin(&object);ServerAsteroidFade::Tick(&object,.375f);
R((ServerAsteroidFade::SurfaceScope(&object,false)&16384u)!=0,"clear-space client spawn requests alpha");
R((ServerAsteroidFade::SurfaceScope(&object,true)&16384u)==0,"nebula client spawn requests coverage");
ServerAsteroidFade::Tick(&object,1);R(ServerAsteroidFade::SurfaceScope(&object,false)==0,"completed spawn clears alpha request");
ServerAsteroidFade::Forget(&object);C(p->SetLocalShadowReceiver(0));
R(!e->bSurfaceSpawnAlpha&&!e->bSurfaceSpawnAlphaActive&&e->SurfaceSpawnCoverage<0,"spawn state cleared for next object");
puts("PASS native server asteroid fade policy; no game launch");
