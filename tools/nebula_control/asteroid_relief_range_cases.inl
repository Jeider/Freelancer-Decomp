HMODULE preferences=LoadLibraryA(QUALITY_BRIDGE);
R(preferences!=nullptr,"offline quality bridge loaded");
auto quality=reinterpret_cast<void(__cdecl*)(int)>(GetProcAddress(preferences,"SetReliefQuality"));
R(quality!=nullptr,"quality callback available");quality(3);
p->ExRockNormalsPrepare();R(e->RockDetail&&e->bRockEnabled,"real rock relief initialized");
const float originalLods[5]={e->RockLod[0],e->RockLod[1],e->RockLod[2],e->RockLod[3],e->RockLod[4]};
R(originalLods[1]==350&&originalLods[2]==500&&originalLods[3]==2500&&originalLods[4]==4500,"installed tier boundaries");
rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,1);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);rs(D3DRS_FOGENABLE,0);
mat.Diffuse={1,1,1,1};mat.Ambient={1,1,1,1};C(p->SetMaterial(&mat));e->SurfaceShader=RPSurfaceRock;
const DWORD bg=0xff101820;std::vector<DWORD> gallery(900*600,bg);
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> image(300*300);for(int y=0;y<300;++y)memcpy(image.data()+y*300,(char*)lock.pBits+y*lock.Pitch,1200);
 C(read->UnlockRect());return image;};
D3DVIEWPORT9 vp={0,0,300,300,0,1};C(d->SetViewport(&vp));
for(int model=0;model<3;++model){
 std::string path=std::string(MESH_DIR)+char('a'+model);unsigned count=0;
 std::ifstream f(path+".bin",std::ios::binary);f.read((char*)&count,4);
 std::vector<V> vertices(count);f.read((char*)vertices.data(),count*sizeof(V));R(f.good()&&count>500,"installed Ku model");
 float radius=0;for(auto const& v:vertices)radius=(std::max)(radius,sqrtf(v.x*v.x+v.y*v.y+v.z*v.z));
 base.Texture->Release();C(D3DXCreateTextureFromFileA(d,(path+".texture").c_str(),&base.Texture));
 p->DeviceStates_.TextureBindings[0]={&base,1,{}};C(d->SetTexture(0,base.Texture));
 D3DXVECTOR3 eye(180,90,-402.49224f),centre(0,0,0),up(0,1,0);D3DXMATRIX view,projection;
 D3DXMatrixLookAtLH(&view,&eye,&centre,&up);D3DXMatrixPerspectiveFovLH(&projection,2*atanf(radius*1.3f/450),1,1,10000);
 memcpy(p->Transforms_.View.Values,&view,64);memcpy(p->Transforms_.Projection.Values,&projection,64);
 C(d->SetTransform(D3DTS_VIEW,&view));C(d->SetTransform(D3DTS_PROJECTION,&projection));
 auto draw=[&](unsigned flags,bool baseline=false){
  p->ExSurfaceRelease();C(p->SetLocalShadowReceiver(flags));
  // The old renderer had no scoped tier promotion. Keep all other constants equal.
  if(baseline)e->bProceduralRockScope=false;
  C(d->SetFVF(fvf));C(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,bg,1,0));C(d->BeginScene());
  R(p->ExSurfaceBegin(),"real surface route");
  C(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count/3,vertices.data(),sizeof(V)));p->ExSurfaceEnd();C(d->EndScene());
  return pixels();
 };
 for(int ql=0;ql<=3;++ql){quality(ql);C(p->SetRockNormalScope(RPRockAsteroid,radius));
  unsigned flags=ProceduralAsteroidMaterial::Scope(450,1);
  auto before=draw(flags,true),after=draw(flags);float lod[4],style[12];
  C(d->GetPixelShaderConstantF(105,lod,1));C(d->GetPixelShaderConstantF(102,style,3));
  float scale=(std::min)(8.f,(std::max)(1.f,radius/250));
  R(lod[0]==originalLods[0]*scale,"reserved first boundary unchanged");
  for(int tier=1;tier<4;++tier)
   R(lod[tier]==originalLods[tier+(ql==3?1:0)]*scale,"only high shifts every relief tier by one existing boundary");
  R(style[1]==originalLods[4]*scale&&fabsf(style[2]-originalLods[4]*scale*1.3f)<.001f,"outer fade unchanged");
  R(fabsf(style[9]-(ql==3?1.f:float(flags>>24)/255.f))<1e-6f,"high retains proxy relief; lower presets keep handoff blend");
  if(ql<3)R(before==after,"lower presets pixel-identical");
  else{
   unsigned changed=0,covered=0;for(size_t i=0;i<after.size();++i){
    R((before[i]==bg)==(after[i]==bg),"opaque silhouette unchanged");
    if(after[i]!=bg){++covered;changed+=delta(before[i],after[i])>1;}
   }
   R(covered>1000&&changed>100,"high relief visibly extends into next tier");
   for(int y=0;y<300;++y){memcpy(gallery.data()+y*900+model*300,before.data()+y*300,1200);
    memcpy(gallery.data()+(y+300)*900+model*300,after.data()+y*300,1200);}
   printf("PASS Ku %c high: %u/%u pixels changed at 450 m\n",'a'+model,changed,covered);
  }
 }
 quality(3);
 for(unsigned scope:{0u,4096u|(255u<<24),4096u|(128u<<24),4096u|512u|2048u}){
  auto before=draw(scope,true),after=draw(scope);
  if(!scope)R(before==after,"ordinary scope unchanged");
 }
 C(p->SetRockNormalScope(RPRockDebris,radius));
 auto debris=draw(4096u|(255u<<24),true);R(debris==draw(4096u|(255u<<24)),"debris unchanged on high");
 C(p->SetRockNormalScope(RPRockAsteroid,750));draw(4096u|(255u<<24));
 float lod[4];C(d->GetPixelShaderConstantF(105,lod,1));R(lod[1]==1500&&lod[2]==7500&&lod[3]==13500,"all shifted tiers retain large-rock radius scaling");
 draw(0);R(!e->bProceduralRockScope&&e->ProceduralRockBlend==1,"next object resets scope");
 C(d->GetPixelShaderConstantF(105,lod,1));R(lod[1]==1050,"static rock keeps old tier");
 R(!memcmp(originalLods,e->RockLod,sizeof(originalLods)),"authored configuration unmodified");
 C(p->SetRockNormalScope(RPRockOff,0));
}
C(read->LockRect(&lock,0,0));for(int y=0;y<600;++y)memcpy((char*)lock.pBits+y*lock.Pitch,gallery.data()+y*900,3600);C(read->UnlockRect());
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,read,nullptr,nullptr));
puts("PASS high-only full tier shift (350/500/2500 -> 500/2500/4500); low/medium/off and static/debris unchanged; radius, fade, continuous high relief and scope reset; no game launch");return 0;
