// Actual TLR DXT5 X-brace: material classification, MRT fade and depth holes.
rs(D3DRS_COLORWRITEENABLE,15);
base.Texture->Release();base.Texture=nullptr;
C(D3DXCreateTextureFromFileExA(d,"brace.dds",D3DX_DEFAULT,D3DX_DEFAULT,D3DX_DEFAULT,0,
 D3DFMT_FROM_FILE,D3DPOOL_MANAGED,D3DX_DEFAULT,D3DX_DEFAULT,0,nullptr,nullptr,&base.Texture));
D3DSURFACE_DESC textureDesc={};C(base.Texture->GetLevelDesc(0,&textureDesc));R(textureDesc.Format==D3DFMT_DXT5,"actual TLR DXT5 texture");
p->DeviceStates_.TextureBindings[0]={&base,1,{}};
auto material=new FMaterial("DcDtOcOtTwo","SinglePassTwoMaterial",BindDcDt,SubmitDcDtTwo);
FTexBlock block={};block.Handle=(unsigned long)&base;block.Name="x_pnl_a.tga";
material->Pipeline=p;material->TexBlocks=&block;material->TexCount=1;
for(auto name:{"TLR_mat5","alpha_mask_x_pnl_a2sideG","ordinary_brace"}){
 material->SetName(name);material->Opacity=1;material->ApplyOcFlag();
 R(material->bAlphatest && !material->bAlphablend,"shared brace is a solid cutout regardless of material alias");
 material->Opacity=.3f;material->ApplyOcFlag();
 R(material->bAlphablend && !material->bAlphatest,"explicit object opacity remains translucent");
}
block.Name="other_glass.tga";material->SetName("ordinary_alpha");material->Opacity=1;material->ApplyOcFlag();
R(material->bAlphablend && !material->bAlphatest,"unrelated DXT5 glass keeps blending");
material->SetName("alpha_mask_custom");material->ApplyOcFlag();R(material->bAlphatest,"existing named masks preserved");
block.Name="X_PNL_A.TGA";material->SetName("TLR_mat5");material->ApplyOcFlag();R(material->bAlphatest,"texture identity ignores case");
unsigned long flags=0;C(material->GetRenderFlags(&flags));R(flags==1,"two-sided brace enters solid queue");
e->BackBufferWidth=900;e->BackBufferHeight=600;
IDirect3DTexture9* depthTexture=nullptr;
C(d->CreateTexture(900,600,1,D3DUSAGE_DEPTHSTENCIL,(D3DFORMAT)MAKEFOURCC('I','N','T','Z'),D3DPOOL_DEFAULT,&depthTexture,nullptr));
e->SceneDepth.Texture=depthTexture;
e->SceneDepth.Width=900;e->SceneDepth.Height=600;
C(depthTexture->GetSurfaceLevel(0,&e->SceneDepth.Surface));C(d->SetDepthStencilSurface(e->SceneDepth.Surface));
FRPExTexture *mask=nullptr,*sky=nullptr;
FRPExRenderTargetDesc desc={900,600,1,RPExFormatG16R16F};C(p->CreateExRenderTarget(&desc,&mask));
desc.Format=RPExFormatA8R8G8B8;C(p->CreateExRenderTarget(&desc,&sky));
FRPExProgram composite={};R(p->ExCompileShaderPair("nebula_object_fade.hlsl",&composite.Vs,&composite.Ps,"VSMain","PSMain"),"installed composite shader");
const FRPExSamplerState point={RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
const DWORD background=0xff4a355d;
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> frame(300*300);for(int y=0;y<300;++y)memcpy(frame.data()+y*300,(char*)lock.pBits+y*lock.Pitch,1200);
 C(read->UnlockRect());return frame;};
auto count=[&](std::vector<DWORD> const& frame){unsigned n=0;for(auto c:frame)n+=delta(c,background)>0;return n;};
for(auto& v:q){v.x*=1000;v.y*=1000;v.z=-1000;}
D3DXMATRIX projection;D3DXMatrixPerspectiveFovRH(&projection,1.570796327f,1,1,50000);
memcpy(p->Transforms_.Projection.Values,&projection,64);C(d->SetTransform(D3DTS_PROJECTION,&projection));
mat.Diffuse={1,1,1,1};mat.Ambient=mat.Diffuse;C(p->SetMaterial(&mat));
auto draw=[&](float fogEnd,bool legacy=false,bool resolve=true){
 p->ExSurfaceRelease();C(p->SetObjectFadeTarget(nullptr));
 FRPExPassDesc clear={mask,RPExPassClearColor,0xffff0000};C(p->BeginExPass(&clear));C(p->EndExPass());
 D3DVIEWPORT9 vp={0,0,300,300,0,1};C(d->SetViewport(&vp));p->ViewportCache_=vp;p->bViewportRectValid_=p->bDepthRangeValid_=1;
 C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,background,1,0));C(p->CaptureSceneColor(sky));
 C(p->SetObjectFadeTarget(mask));C(p->SetLocalShadowReceiver(512|2048|256));
 rs(D3DRS_ALPHABLENDENABLE,legacy);rs(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);rs(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
 rs(D3DRS_ALPHATESTENABLE,!legacy);rs(D3DRS_ALPHAREF,128);rs(D3DRS_ALPHAFUNC,D3DCMP_GREATER);
 rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,!legacy);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
 // The volume background differs from the native constant fog colour in flight.
 rs(D3DRS_LIGHTING,1);rs(D3DRS_FOGENABLE,1);rs(D3DRS_FOGSTART,bits(0));rs(D3DRS_FOGEND,bits(fogEnd));rs(D3DRS_FOGCOLOR,0xff0a071e);
 p->StreamCache_.SelectVertexStream(nullptr,fvf);p->FlushDrawState(d);C(d->SetTexture(0,base.Texture));
 C(d->BeginScene());bool active=p->ExSurfaceBegin();R(active==!legacy,"brace material selects appropriate route");
 R(e->bObjectFadeBound==!legacy,"only solid alpha texels participate in MRT");
 C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,q,sizeof(V)));if(active)p->ExSurfaceEnd();
 C(p->SetObjectFadeTarget(nullptr));
 if(resolve){
  FRPExPassDesc pass={nullptr,0,0};C(p->BeginExPass(&pass));C(p->BindExProgram(&composite));
  C(p->BindExTexture(0,sky,&point));C(p->BindExTexture(1,mask,&point));C(p->BindExTexture(2,&e->SceneDepth,&point));
  float proj[4]={-projection._33,projection._43,0,1};C(p->SetExPixelConstants(0,proj,1));
  C(p->SetRenderState(D3DRS_ALPHABLENDENABLE,1));C(p->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));
  C(p->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));C(p->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD));
  C(p->DrawFullscreenQuad());C(p->EndExPass());
 }
 C(d->EndScene());return pixels();
};
draw(10000);auto full=draw(10000,false,false),close=draw(10000);
for(size_t i=0;i<full.size();++i)R(delta(full[i],close[i])==0,"near brace image preserved by composite");
R(count(full)>10000 && count(full)<50000,"real texture has both solid braces and open holes");
std::vector<DWORD> gallery(900*300,background);
double previous=1e20;
for(float fogEnd:{10000.f,2400.f,1800.f,1400.f,1200.f,1000.f,800.f}){
 auto frame=draw(fogEnd),again=draw(fogEnd);R(frame==again,"stationary grating fade is stable");double contrast=0;
 for(size_t i=0;i<full.size();++i){
  if(delta(full[i],background)==0)R(delta(frame[i],background)==0,"alpha holes stay open through MRT composite");
  else contrast+=delta(frame[i],0xff0a071e);
 }
 printf("X-brace fog %.0f: contrast %.0f, visible pixels %u\n",fogEnd,contrast,count(frame));
 R(count(frame)==count(full),"cutout coverage survives material fog");
 R(contrast<=previous+count(full),"brace loses material contrast with fog range");previous=contrast;
 if(fogEnd==10000 || fogEnd==1400 || fogEnd==800){int col=fogEnd==10000?0:fogEnd==1400?1:2;
  for(int y=0;y<300;++y)memcpy(gallery.data()+y*900+col*300,frame.data()+y*300,1200);}
}
R(previous<=count(full),"deep-fog grating matches the authored fog colour");
auto legacy=draw(800,true);R(count(legacy)>10000,"old blended route reproduces unfaded floating rails");
printf("Old blend route leaves %u pixels at the same hidden distance\n",count(legacy));
// Test depth with a later bright background: only genuine texture holes admit it.
auto native=draw(800,false,false);p->ExSurfaceRelease();
rs(D3DRS_FOGENABLE,0);rs(D3DRS_LIGHTING,0);rs(D3DRS_ZWRITEENABLE,0);rs(D3DRS_ALPHABLENDENABLE,0);rs(D3DRS_ALPHATESTENABLE,0);
p->StreamCache_.SelectVertexStream(nullptr,D3DFVF_XYZRHW|D3DFVF_DIFFUSE);p->FlushDrawState(d);C(d->SetTexture(0,nullptr));
tss(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1);tss(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE);
struct Screen{float x,y,z,w;DWORD colour;};float z=-projection._33+projection._43/2000;
Screen plane[]={{-.5f,-.5f,z,1,0xffffffff},{299.5f,-.5f,z,1,0xffffffff},{-.5f,299.5f,z,1,0xffffffff},{299.5f,299.5f,z,1,0xffffffff}};
C(d->BeginScene());C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,plane,sizeof(Screen)));C(d->EndScene());auto behind=pixels();
for(size_t i=0;i<native.size();++i)R(delta(native[i],background)==0?behind[i]==0xffffffff:behind[i]==native[i],"depth follows solid metal and authored holes");
C(read->LockRect(&lock,0,0));for(int y=0;y<300;++y)memcpy((char*)lock.pBits+y*lock.Pitch,gallery.data()+y*900,3600);C(read->UnlockRect());
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,read,nullptr,nullptr));
puts("PASS TLR X-brace classification, opaque fog silhouette, open alpha holes, stable frames and solar depth");
return 0;
