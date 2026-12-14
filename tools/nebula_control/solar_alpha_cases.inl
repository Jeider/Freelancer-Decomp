// Actual shipyard DXT5 alpha mask through the production RP9 draw route.
const bool expectBug=getenv("SOLAR_ALPHA_EXPECT_BUG")!=nullptr;
const DWORD background=0xff102030;
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> out(900*600);for(int y=0;y<600;++y)memcpy(out.data()+y*900,(char*)lock.pBits+y*lock.Pitch,900*4);
 read->UnlockRect();return out;};
auto count=[&](const std::vector<DWORD>&v){unsigned n=0;for(DWORD c:v)n+=(c&0xffffff)!=(background&0xffffff);return n;};
auto draw=[&](unsigned scope,bool activeExpected){
 p->ExSurfaceRelease();C(p->SetLocalShadowReceiver(scope));C(d->SetFVF(fvf));
 C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,background,1,0));C(d->BeginScene());
 bool active=p->ExSurfaceBegin();R(active==activeExpected,"alpha hull material route");
 C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,q,sizeof(V)));if(active)p->ExSurfaceEnd();C(d->EndScene());return pixels();};
base.Texture->Release();base.Texture=nullptr;
C(D3DXCreateTextureFromFileExA(d,"shipyard.dds",D3DX_DEFAULT,D3DX_DEFAULT,D3DX_DEFAULT,0,
 D3DFMT_FROM_FILE,D3DPOOL_MANAGED,D3DX_DEFAULT,D3DX_DEFAULT,0,nullptr,nullptr,&base.Texture));
D3DSURFACE_DESC textureDesc={};C(base.Texture->GetLevelDesc(0,&textureDesc));R(textureDesc.Format==D3DFMT_DXT5,"native DXT5 container retained");
p->DeviceStates_.TextureBindings[0]={&base,1,{}};C(d->SetTexture(0,base.Texture));
auto material=new FMaterial("DcDtOcOtTwo","SinglePassTwoMaterial",BindDcDt,SubmitDcDtTwo);
FTexBlock block={};block.Handle=(unsigned long)&base;
material->Pipeline=p;material->TexBlocks=&block;material->TexCount=1;
for(auto name:{"ordinary_alpha","alpha_mask_x_pnl_a2sideG"}){
 material->SetName(name);material->Opacity=1;material->ApplyOcFlag();
 const bool masked=name[0]=='a' && name[1]=='l';
 R(material->bAlphatest==(masked&&!expectBug),"production material cutout classification");
 R(material->bAlphablend==(!masked||expectBug),"ordinary translucency preserved");
 material->Opacity=.3f;material->ApplyOcFlag();R(material->bAlphablend && !material->bAlphatest,"explicit opacity remains translucent");
}
material->Opacity=1;material->ApplyOcFlag();unsigned long renderFlags=0;C(material->GetRenderFlags(&renderFlags));
R(renderFlags==(expectBug?3u:1u),"mask enters solid object queue with depth writes");
rs(D3DRS_ALPHABLENDENABLE,material->bAlphablend);rs(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);rs(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
rs(D3DRS_ALPHATESTENABLE,material->bAlphatest);rs(D3DRS_ALPHAREF,128);rs(D3DRS_ALPHAFUNC,D3DCMP_GREATER);
rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,expectBug?0:1);
mat.Diffuse={.666667f,.705882f,.666667f,1};mat.Ambient=mat.Diffuse;C(p->SetMaterial(&mat));
rs(D3DRS_FOGENABLE,0);auto native=draw(0,false);R(count(native)>10000,"actual shipyard alpha fixture visible");
rs(D3DRS_FOGENABLE,1);rs(D3DRS_FOGSTART,bits(10));rs(D3DRS_FOGEND,bits(11));
auto clear=draw(512|2048|256,!expectBug);
if(!expectBug)for(size_t i=0;i<clear.size();++i)R(delta(native[i],clear[i])<=2,"native alpha and lighting in clear fog range");
const unsigned solidSamples=count(clear);
for(float path:{.5f,1.f,2.f,4.f,8.f}){
 rs(D3DRS_FOGSTART,bits(0));rs(D3DRS_FOGEND,bits(.5f/path));auto distant=draw(512|2048|256,!expectBug);
 unsigned n=count(distant);printf("fog path %.1f: %u alpha samples\n",path,n);
 if(!expectBug){R(n==solidSamples,"material fog preserves grating coverage");
  for(size_t i=0;i<distant.size();++i)if((native[i]&0xffffff)==(background&0xffffff))R(delta(distant[i],background)<=2,"texture holes never become fog-coloured");
  R(distant==draw(512|2048|256,true),"stationary alpha coverage stable");}
 if(path==8&&!expectBug)for(size_t i=0;i<distant.size();++i)
  if((native[i]&0xffffff)!=(background&0xffffff))R(delta(distant[i],0xff965a14)<=2,"distant grating takes the fog colour");
}
// Shadow receiving: a large opaque occluder blocks the sun behind the grating.
rs(D3DRS_FOGENABLE,0);e->ShadowReadyMask=3;e->ShadowStrength=1;
e->ShadowMaxLength=100;e->ShadowSunDirection[0]=light.Direction.x;
e->ShadowSunDirection[1]=light.Direction.y;e->ShadowSunDirection[2]=light.Direction.z;
e->ShadowPlanetCount=0;auto sunlit=draw(1,!expectBug);
e->ShadowPlanetCount=1;e->ShadowPlanets[0][0]=8;e->ShadowPlanets[0][1]=0;e->ShadowPlanets[0][2]=-5.5f;e->ShadowPlanets[0][3]=5;
auto shadow=draw(1,!expectBug);double litSum=0,shadeSum=0;
for(size_t i=0;i<shadow.size();++i){litSum+=(sunlit[i]>>16)&255;shadeSum+=(shadow[i]>>16)&255;}
printf("sun/shadow red totals: %.0f / %.0f\n",litSum,shadeSum);
R(expectBug?sunlit==shadow:shadeSum<litSum*.8,"alpha structure receives solar shadow");
e->ShadowPlanetCount=0;e->ShadowReadyMask=0;
R(draw(0,false)==native,"scope reset restores exact native draw");
// A bright solar background drawn later must be blocked by the solid texels,
// while the texture holes expose it. This reads the actual GPU depth writes.
p->ExSurfaceRelease();rs(D3DRS_FOGENABLE,0);rs(D3DRS_LIGHTING,0);rs(D3DRS_ZWRITEENABLE,0);
rs(D3DRS_ALPHATESTENABLE,0);rs(D3DRS_ALPHABLENDENABLE,0);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
C(d->SetTexture(0,nullptr));C(d->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE));
tss(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1);tss(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE);
struct Screen{float x,y,z,w;DWORD colour;};
Screen plane[]={{-.5f,-.5f,.8f,1,0xffffffff},{899.5f,-.5f,.8f,1,0xffffffff},{-.5f,599.5f,.8f,1,0xffffffff},{899.5f,599.5f,.8f,1,0xffffffff}};
C(d->BeginScene());C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,plane,sizeof(Screen)));C(d->EndScene());auto sunlight=pixels();
unsigned blocked=0;
for(size_t i=0;i<native.size();++i){const bool hole=(native[i]&0xffffff)==(background&0xffffff);
 if(expectBug || hole)R(sunlight[i]==0xffffffff,"sun visible through actual holes");
 else{R(sunlight[i]==native[i],"opaque grating blocks late solar light");++blocked;}}
R(expectBug?blocked==0:blocked>10000,"solar occluder has actual grating depth");
printf("PASS solar depth: %u solid samples block background light\n",blocked);
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,target,nullptr,nullptr));
puts(expectBug?"PASS reproduced unfaded alpha hull and missing shadow/depth":"PASS shipyard material policy, fog colour, holes, shadows, solar depth and scope isolation");
return 0;
