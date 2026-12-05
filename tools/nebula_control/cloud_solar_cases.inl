// Ordinary station/gate/ship hulls, with and without normal maps and reflections.
setvbuf(stdout,nullptr,_IONBF,0);
std::vector<Rp9Startup::FJob> jobs;std::string manifestError;
R(Rp9Startup::Build(SHADER_ROOT,jobs,manifestError),manifestError.c_str());unsigned variants=0;
for(auto const& job:jobs)if(job.Name=="surface_material.hlsl" &&
 job.Text.find("#define SURFACE_PIXEL_COVERAGE 1")!=std::string::npos &&
 job.Text.find("#define SURFACE_ROCK 1")==std::string::npos &&
 job.Text.find("#define SURFACE_FOG_PAINT 1")==std::string::npos){
 printf("Compiling hull startup variant %u: %.140s\n",variants,job.Text.c_str());
 std::vector<unsigned char> code;std::string messages;bool hit=false;
 HRESULT result=Rp9Startup::Compile(job,SHADER_ROOT,code,messages,hit);if(FAILED(result))puts(messages.c_str());C(result);
 IDirect3DPixelShader9* shader=nullptr;C(d->CreatePixelShader((DWORD*)code.data(),&shader));shader->Release();++variants;
}
R(variants>=10,"startup covers all ordinary hull coverage variants");printf("PASS %u hull startup variants\n",variants);
const DWORD background=0xff112233;
for(auto& v:q){v.x*=1000;v.y*=1000;v.z*=1000;}
D3DXMATRIX projection;D3DXMatrixScaling(&projection,.001f,.001f,.001f);
memcpy(p->Transforms_.Projection.Values,&projection,64);C(d->SetTransform(D3DTS_PROJECTION,&projection));
mat.Diffuse.a=1;C(p->SetMaterial(&mat));
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> frame(900*600);for(int y=0;y<600;++y)memcpy(frame.data()+y*900,(char*)lock.pBits+y*lock.Pitch,3600);
 C(read->UnlockRect());return frame;};
auto draw=[&](unsigned scope){
 p->ExSurfaceRelease();C(p->SetLocalShadowReceiver(scope));C(d->SetFVF(fvf));C(d->SetTexture(0,base.Texture));
 rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,1);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
 C(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,background,1,0));C(d->BeginScene());
 R(p->ExSurfaceBegin(),"ordinary hull uses cloud material route");
 C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,q,sizeof(V)));p->ExSurfaceEnd();C(d->EndScene());return pixels();
};
auto count=[&](std::vector<DWORD> const& frame){unsigned n=0;for(auto c:frame)n+=c!=background;return n;};
auto mask=[&](std::vector<DWORD> const& a,std::vector<DWORD> const& b){
 for(size_t i=0;i<a.size();++i)R((a[i]==background)==(b[i]==background),"ordinary hull mask independent of detail tier");};
rs(D3DRS_FOGSTART,bits(0));rs(D3DRS_FOGEND,bits(450));
e->RockClass=0;e->SurfaceShader=RPSurfaceAuto;
FRp9ExState::ShipNormalMap normal;normal.Texture=base.Texture;e->ShipNormalCurrent=&normal;
e->bWeaponGlintReceiver=true;e->WeaponGlintReceiverMask=1;
for(int mode=0;mode<4;++mode){
 e->bShipNormalScope=(mode&1)!=0;e->ShadowReadyMask=(mode&2)?3:0;
 for(int reflection=0;reflection<2;++reflection){
  tss(1,D3DTSS_COLOROP,reflection?D3DTOP_MODULATE2X:D3DTOP_DISABLE);
  tss(1,D3DTSS_COLORARG1,D3DTA_TEXTURE);tss(1,D3DTSS_COLORARG2,D3DTA_CURRENT);
  tss(1,D3DTSS_TEXCOORDINDEX,D3DTSS_TCI_CAMERASPACEREFLECTIONVECTOR);tss(1,D3DTSS_TEXTURETRANSFORMFLAGS,D3DTTFF_COUNT2);
  p->DeviceStates_.TextureBindings[1]={&base,1,{}};C(d->SetTexture(1,base.Texture));
  auto nearPixels=draw(512|2048|1),farPixels=draw(512|2048|256);mask(nearPixels,farPixels);
  R(count(farPixels)>1000 && count(farPixels)<300000,"hull has partial cloud coverage");
  R(farPixels==draw(512|2048|256),"stationary cloud mask stable");
  printf("PASS hull normals/shadows %d reflection %d: %u fragments\n",mode,reflection,count(farPixels));
 }
}
e->bShipNormalScope=false;e->ShipNormalCurrent=nullptr;e->ShadowReadyMask=0;tss(1,D3DTSS_COLOROP,D3DTOP_DISABLE);
rs(D3DRS_FOGSTART,bits(10000));rs(D3DRS_FOGEND,bits(11000));auto clear=draw(512|2048|256);
R(count(clear)>300000,"fully revealed hull has no coverage holes");
auto unscoped=draw(1);mask(clear,unscoped);R(!e->bNebulaFogSolar,"next hull resets fog coverage scope");
rs(D3DRS_FOGSTART,bits(0));unsigned previous=count(clear);
for(float end:{1200.f,800.f,450.f,250.f,80.f}) {
 rs(D3DRS_FOGEND,bits(end));auto frame=draw(512|2048|256);unsigned visible=count(frame);
 R(visible<=previous,"authored fog range controls hull emergence");previous=visible;
 if(end==80)R(visible==0,"distant hull disappears completely");
}
// Authored cutout holes must never be filled by the fog colour.
C(base.Texture->LockRect(0,&lock,0,0));
for(int y=0;y<4;++y)for(int x=0;x<4;++x)((DWORD*)((char*)lock.pBits+y*lock.Pitch))[x]=((x+y)&1)?0xffa0c080:0x00a0c080;
C(base.Texture->UnlockRect(0));rs(D3DRS_ALPHATESTENABLE,1);rs(D3DRS_ALPHAREF,128);rs(D3DRS_ALPHAFUNC,D3DCMP_GREATER);
rs(D3DRS_FOGSTART,bits(10000));rs(D3DRS_FOGEND,bits(11000));auto cutout=draw(512|2048|256);
R(count(cutout)>50000 && count(cutout)<count(clear)-50000,"authored cutout visible in fixture");
rs(D3DRS_FOGSTART,bits(0));rs(D3DRS_FOGEND,bits(450));auto partial=draw(512|2048|256);
for(size_t i=0;i<cutout.size();++i)if(cutout[i]==background)R(partial[i]==background,"cloud reveal preserves texture holes");
// A later background must pass through both kinds of holes, never through hull.
p->ExSurfaceRelease();rs(D3DRS_FOGENABLE,0);rs(D3DRS_LIGHTING,0);rs(D3DRS_ZWRITEENABLE,0);rs(D3DRS_ALPHATESTENABLE,0);
C(d->SetTexture(0,nullptr));C(d->SetTexture(1,nullptr));C(d->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE));
tss(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1);tss(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE);
struct Screen{float x,y,z,w;DWORD colour;};
Screen plane[]={{-.5f,-.5f,.8f,1,0xffffff40},{899.5f,-.5f,.8f,1,0xffffff40},{-.5f,599.5f,.8f,1,0xffffff40},{899.5f,599.5f,.8f,1,0xffffff40}};
C(d->BeginScene());C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,plane,sizeof(Screen)));C(d->EndScene());auto behind=pixels();
for(size_t i=0;i<partial.size();++i)R(partial[i]==background?behind[i]==0xffffff40:behind[i]==partial[i],"cloud and texture colour/depth holes match");
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,target,nullptr,nullptr));
puts("PASS ordinary nebula hulls: range, detail tiers, alpha cutouts, depth holes and scope isolation");return 0;
