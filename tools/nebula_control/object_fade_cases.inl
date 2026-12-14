// Production opaque-native/decorative visibility and final composite checks.
HMODULE preferences=LoadLibraryA(QUALITY_BRIDGE);R(preferences!=nullptr,"quality bridge");
auto quality=reinterpret_cast<void(__cdecl*)(int)>(GetProcAddress(preferences,"SetReliefQuality"));
R(quality!=nullptr,"quality callback");quality(3);p->ExRockNormalsPrepare();
R(e->RockDetail!=nullptr,"shared procedural detail texture");
rs(D3DRS_COLORWRITEENABLE,15);
e->BackBufferWidth=900;e->BackBufferHeight=600;
IDirect3DTexture9* depthTexture=nullptr;
C(d->CreateTexture(900,600,1,D3DUSAGE_DEPTHSTENCIL,(D3DFORMAT)MAKEFOURCC('I','N','T','Z'),D3DPOOL_DEFAULT,&depthTexture,nullptr));
e->SceneDepth.Texture=depthTexture;e->SceneDepth.Width=900;e->SceneDepth.Height=600;
C(depthTexture->GetSurfaceLevel(0,&e->SceneDepth.Surface));C(d->SetDepthStencilSurface(e->SceneDepth.Surface));
FRPExTexture *mask=nullptr,*sky=nullptr;
FRPExRenderTargetDesc desc={900,600,1,RPExFormatG16R16F};C(p->CreateExRenderTarget(&desc,&mask));
desc.Format=RPExFormatA8R8G8B8;C(p->CreateExRenderTarget(&desc,&sky));
IRPObjectFade* face=nullptr;C(p->QueryInterface(Iids::RPObjectFade,(void**)&face));R(face!=nullptr,"optional fade interface");face->Release();
FRPExProgram copy={},composite={},decoration={};
R(p->ExCompileShaderPair("nebula_object_fade.hlsl",&copy.Vs,&copy.Ps,"VSMain","PSCopy"),"copy shader");
R(p->ExCompileShaderPair("nebula_object_fade.hlsl",&composite.Vs,&composite.Ps,"VSMain","PSMain"),"composite shader");
R(p->ExCompileShaderPair("asteroid_simple.hlsl",&decoration.Vs,&decoration.Ps,"VSLite","PSFogComposite"),"decoration composite shader");
// Every new runtime variant must fit SM3, including full-shadow rocks and cube envmaps.
std::vector<Rp9Startup::FJob> jobs;std::string manifestError;
#ifndef OBJECT_FADE_SKIP_WARMUP
R(Rp9Startup::Build(SHADER_ROOT,jobs,manifestError),manifestError.c_str());unsigned variants=0;
for(auto const& job:jobs)if(job.Text.find("out float4 Mask : COLOR1")!=std::string::npos){
 printf("Compiling composite variant %u\n",variants);
 std::vector<unsigned char> code;std::string messages;bool hit=false;
 HRESULT result=Rp9Startup::Compile(job,SHADER_ROOT,code,messages,hit);if(FAILED(result))puts(messages.c_str());C(result);
 IDirect3DPixelShader9* shader=nullptr;C(d->CreatePixelShader((DWORD*)code.data(),&shader));shader->Release();++variants;
}
R(variants>=10,"all ordinary, rock and painted variants warmed");
#endif
const FRPExSamplerState point={RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
const FRPExSamplerState linear={RPExFilterLinear,RPExMipLinear,RPExAddressWrap,RPExAddressWrap,RPExAddressWrap};
const DWORD background=0xffebd198;
const DWORD fogColour=0xff965a14;
Handle nebulaImage;
#ifndef OMEGA15_SURFACE_CHECK
C(D3DXCreateTextureFromFileA(d,(std::string(MESH_DIR)+"../timing/badlands_candidate.csv_camera0.png").c_str(),&nebulaImage.Texture));
#endif
bool preview=false;
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> image(300*300);for(int y=0;y<300;++y)memcpy(image.data()+y*300,(char*)lock.pBits+y*lock.Pitch,1200);
 C(read->UnlockRect());return image;};
std::vector<DWORD> gallery(900*600,background);
D3DVIEWPORT9 vp={0,0,300,300,0,1};
auto clearMask=[&](){C(p->SetObjectFadeTarget(nullptr));FRPExPassDesc pass={mask,RPExPassClearColor,0xffff0000};
 C(p->BeginExPass(&pass));C(p->EndExPass());};
auto finish=[&](D3DXMATRIX const& projection){
 C(p->SetObjectFadeTarget(nullptr));
 FRPExPassDesc pass={nullptr,0,0};C(p->BeginExPass(&pass));C(p->BindExProgram(&composite));
 C(p->BindExTexture(0,sky,&point));C(p->BindExTexture(1,mask,&point));C(p->BindExTexture(2,&e->SceneDepth,&point));
 float proj[4]={-projection._33,projection._43,0,1};C(p->SetExPixelConstants(0,proj,1));
 C(p->SetRenderState(D3DRS_ALPHABLENDENABLE,1));C(p->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));
 C(p->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));C(p->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD));
 C(p->DrawFullscreenQuad());C(p->EndExPass());
};
struct Placement {float centre[4],rotation[4];DWORD colour;};
const std::string asset=
#ifdef OMEGA15_SURFACE_CHECK
 "om15";
#else
 "badlands";
#endif
for(int model=0;model<2;++model){
 std::string path=std::string(MESH_DIR)+asset+(model?"_lod2":"");unsigned count=0;
 std::ifstream file(path+".bin",std::ios::binary);file.read((char*)&count,4);
 std::vector<V> vertices(count);file.read((char*)vertices.data(),count*sizeof(V));R(file.good(),"asteroid mesh loaded");
 float radius=0;for(auto const& v:vertices)radius=(std::max)(radius,sqrtf(v.x*v.x+v.y*v.y+v.z*v.z));
 auto normalized=vertices;for(auto& v:normalized){v.x/=radius;v.y/=radius;v.z/=radius;}
 FRPExBuffer *geometry=nullptr,*instances=nullptr,*indices=nullptr;
 std::vector<unsigned long> sequential(count);for(unsigned i=0;i<count;++i)sequential[i]=i;
 C(p->CreateExVertexBuffer(count*sizeof(V),normalized.data(),&geometry));C(p->CreateExIndexBuffer(count,sequential.data(),&indices));
 Placement instance={{0,0,-1000,radius},{0,0,0,1},0xff80ff00};C(p->CreateExVertexBuffer(sizeof(instance),&instance,&instances));
 base.Texture->Release();C(D3DXCreateTextureFromFileA(d,(std::string(MESH_DIR)+asset+".texture").c_str(),&base.Texture));
 p->DeviceStates_.TextureBindings[0]={&base,1,{}};
 mat.Diffuse={1,1,1,1};mat.Ambient={1,1,1,1};C(p->SetMaterial(&mat));e->SurfaceShader=RPSurfaceRock;
#ifdef OBSIDIAN_CHECK
 e->SurfaceShader=RPSurfaceObsidian;
#endif
 float distance=1000,fogEnd=2000,sceneFar=50000,sceneNear=1;unsigned appearance=255;
 auto camera=[&](){D3DXMATRIX projection,world;
  D3DXMatrixPerspectiveFovRH(&projection,2*atanf(radius*1.3f/distance),1,sceneNear,sceneFar);D3DXMatrixTranslation(&world,0,0,-distance);
  memcpy(p->Transforms_.World.Values,&world,64);memcpy(p->Transforms_.Projection.Values,&projection,64);
  C(d->SetTransform(D3DTS_WORLD,&world));C(d->SetTransform(D3DTS_PROJECTION,&projection));C(d->SetViewport(&vp));
  p->ViewportCache_=vp;p->bViewportRectValid_=1;p->bDepthRangeValid_=1;return projection;};
 bool foreground=false;
 auto frame=[&](bool native,bool blend=true,bool occluder=false){
  p->ExSurfaceRelease();clearMask();auto projection=camera();
  C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,background,1,0));
  if(preview){
   C(d->BeginScene());FRPExPassDesc pass={nullptr,0,0};C(p->BeginExPass(&pass));
   C(p->BindExProgram(&copy));C(p->BindExPipelineTexture(0,&nebulaImage,&point));C(p->DrawFullscreenQuad());
   C(p->EndExPass());C(d->EndScene());
  }
  C(p->CaptureSceneColor(sky));
  C(p->SetObjectFadeTarget(mask));C(d->BeginScene());
  if(native){
   p->StreamCache_.SelectVertexStream(nullptr,fvf);p->FlushDrawState(d);C(d->SetTexture(0,base.Texture));
   rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,1);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
   rs(D3DRS_LIGHTING,1);rs(D3DRS_ALPHABLENDENABLE,0);rs(D3DRS_FOGENABLE,foreground?0:1);
   rs(D3DRS_FOGSTART,bits(0));rs(D3DRS_FOGEND,bits(fogEnd));
   rs(D3DRS_FOGCOLOR,preview?0xff0a071e:0xff965a14);
   C(p->SetRockNormalScope(RPRockAsteroid,radius));
   unsigned flags=4096u|512u|32768u;if(appearance<255)flags|=1024u|(appearance<<16);
   C(p->SetLocalShadowReceiver(flags));R(p->ExSurfaceBegin(),"native composite material");
#ifdef OBSIDIAN_CHECK
   // This fixture bypasses FMaterial's sampler setup; use the same filtering
   // as the decoration before comparing material pixels.
   C(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR));
   C(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR));
   C(d->SetSamplerState(0,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR));
#endif
   R(e->bObjectFadeBound,"native MRT bound");C(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count/3,vertices.data(),sizeof(V)));
   p->ExSurfaceEnd();R(!e->bObjectFadeBound,"native MRT restored");
  }else{
   instance.centre[2]=-distance;instance.colour=(instance.colour&0xffff00ffu)|(appearance<<8);
   C(p->UpdateExVertexBuffer(instances,0,sizeof(instance),&instance));
   FRPExPassDesc pass={nullptr,RPExPassKeepDepth,0};C(p->BeginExPass(&pass));C(p->BindExProgram(&decoration));C(d->SetViewport(&vp));
   C(p->SetRenderState(D3DRS_ZENABLE,1));C(p->SetRenderState(D3DRS_ZWRITEENABLE,1));C(p->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
   C(p->BindRockDecorationMaterial(true));C(p->BindObjectFadeTarget(true));
   float v[60]={},ps[48]={};
   auto put=[](float* a,int i,float x,float y,float z,float w){a+=i*4;a[0]=x;a[1]=y;a[2]=z;a[3]=w;};
   put(v,1,1,0,0,0);put(v,2,0,1,0,0);put(v,3,0,0,1,0);
   put(v,4,projection._11,projection._22,-projection._33,projection._43);put(v,5,1,1,0,0);
   put(v,6,sceneFar,150*projection._22,.001f,1-1.f/4194304);put(v,7,0,1,4500,1.f/1500);
   put(v,9,0,fogEnd,foreground?4:3,0);put(v,10,0,1,1,0);put(v,11,80/255.f,40/255.f,0,0);
   put(v,12,light.Diffuse.r,light.Diffuse.g,light.Diffuse.b,0);
   put(v,13,-light.Direction.x,-light.Direction.y,-light.Direction.z,0);put(v,14,4500,1.f/1500,1,0);
   put(ps,0,1,1,1,1);memcpy(ps+20,v+44,12*4);put(ps,9,0,fogEnd,foreground?4:3,0);put(ps,10,150/255.f,90/255.f,20/255.f,0);put(ps,11,.8f,0,-.6f,0);
   C(p->SetExVertexConstants(0,v,15));C(p->SetExPixelConstants(0,ps,12));
   float world[12]={.006f,0,0,0,0,.006f,0,0,0,0,.006f,0};C(p->SetExPixelConstants(110,world,3));
   C(p->BindExPipelineTexture(0,&base,&linear));C(p->DrawExIndexedMeshInstances(geometry,indices,instances,count,count,0,1));
   C(p->EndExPass());R(!e->bObjectFadeBound,"Ex MRT restored");
  }
  if(occluder){ // A closer non-participating object must survive a stale farther mask.
   p->ExSurfaceRelease();C(d->SetVertexShader(nullptr));C(d->SetPixelShader(nullptr));C(d->SetTexture(0,nullptr));
   p->StreamCache_.SelectVertexStream(nullptr,D3DFVF_XYZRHW|D3DFVF_DIFFUSE);p->FlushDrawState(d);
   C(d->SetRenderState(D3DRS_FOGENABLE,FALSE));
   C(d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1));C(d->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE));
   struct O{float x,y,z,w;DWORD c;};O rect[]={{60,60,.5f,1,0xffd02080},{240,60,.5f,1,0xffd02080},{60,240,.5f,1,0xffd02080},{240,240,.5f,1,0xffd02080}};
   C(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,rect,sizeof(O)));
  }
  if(blend)finish(projection);else C(p->SetObjectFadeTarget(nullptr));
  C(d->EndScene());return pixels();
 };
#ifdef OBJECT_FADE_EDGE_CHECK
 #include "object_fade_edge_cases.inl"
#endif
#ifdef OBSIDIAN_CHECK
 #include "obsidian_checks.inl"
#endif
#ifdef OMEGA15_SURFACE_CHECK
 for(bool native:{true,false}){
  appearance=255;fogEnd=100;foreground=false;auto legacy=frame(native);
  foreground=true;auto surface=frame(native);fogEnd=6000;
  R(surface==frame(native),"foreground colour independent of material fog end");
  unsigned shape=0,changed=0;
  for(size_t k=0;k<surface.size();++k){
   R((legacy[k]==background)==(surface[k]==background),"opaque silhouette preserved");
   if(surface[k]!=background){++shape;changed+=delta(legacy[k],surface[k])>4;}
  }
  R(shape>100 && changed>shape*.85,"old solid fog tint removed from model");
  appearance=128;auto half=frame(native);appearance=0;auto gone=frame(native);
  unsigned partial=0;
  for(size_t k=0;k<surface.size();++k){
   R(gone[k]==background,"handoff completes without residual silhouette");
   partial+=half[k]!=surface[k] && half[k]!=background;
  }
  R(partial>shape*.85,"gradual handoff over the visible silhouette");
  for(int y=0;y<300;++y)for(int x=0;x<300;++x){
   const auto k=y*300+x;
   gallery[(model*300+y)*900+(native?0:300)+x]=surface[k];
   gallery[(model*300+y)*900+600+x]=legacy[k];
  }
  printf("PASS Omega-15 LOD%d %s: %u surface pixels, %u changed, %u fractional\n",model?2:0,native?"physical":"decoration",shape,changed,partial);
 }
#else
 double previousMaterial=-1;
 frame(true);frame(false); // material and frame-quality lazy initialization
 frame(true,false);C(D3DXSaveSurfaceToFileA((std::string(argv[1])+"_raw.png").c_str(),D3DXIFF_PNG,target,nullptr,nullptr));
 for(int i=0;i<13;++i){
  fogEnd=3000.f-i*180.f;
  auto visible=frame(true);
  if(i==0){C(D3DXSaveSurfaceToFileA((std::string(argv[1])+"_first.png").c_str(),D3DXIFF_PNG,target,nullptr,nullptr));
   C(D3DXSaveSurfaceToFileA((std::string(argv[1])+"_mask.png").c_str(),D3DXIFF_PNG,mask->Surface,nullptr,nullptr));}
  auto again=frame(true);
  if(i==0)C(D3DXSaveSurfaceToFileA((std::string(argv[1])+"_second.png").c_str(),D3DXIFF_PNG,target,nullptr,nullptr));
  auto decor=frame(false);
  if(visible!=again){unsigned changed=0;int maximum=0;for(size_t k=0;k<visible.size();++k){changed+=visible[k]!=again[k];maximum=(std::max)(maximum,delta(visible[k],again[k]));}
   printf("Repeat differences %u max %d\n",changed,maximum);}
  R(visible==again,"repeat frame is stable");
  double material=0;unsigned touched=0,mismatch=0;
  for(size_t k=0;k<visible.size();++k){
   if(visible[k]!=background){material+=delta(visible[k],fogColour);++touched;}
   mismatch+=(visible[k]==background)!=(decor[k]==background);
  }
  R(mismatch<24,"native/decor agree on revealed silhouette");
  printf("Badlands LOD%d fog %.0f: material contrast %.0f, silhouette %u pixels\n",model?2:0,fogEnd,material,touched);
  R(touched>100,"settled shape occludes a bright sky throughout the fog range");
  if(i==0)R(material>touched*5,"nearby surface retains material detail");
  if(previousMaterial>=0)R(material<=previousMaterial+touched,"material approaches fog colour");
  previousMaterial=material;
 }
 fogEnd=100;
 for(bool native:{true,false}){
  auto settled=frame(native);
  R(settled==frame(native,false),"settled distant hull receives no background substitution");
  unsigned solid=0;
  for(auto pixel:settled)if(pixel!=background){R(delta(pixel,fogColour)<=1,"deep hull takes the fog colour");++solid;}
  R(solid>100,"silhouette survives beyond material fog end");
 }
 sceneFar=500;fogEnd=4000;auto distant=frame(false,false);unsigned distantPixels=0;
 for(auto pixel:distant)distantPixels+=pixel!=background;
 R(distantPixels>100,"decoration renders beyond the camera far plane");
 fogEnd=840;appearance=0;auto hiddenDistant=frame(false);
 for(auto pixel:hiddenDistant)R(pixel==background,"completed decoration handoff leaves no silhouette");
 appearance=128;auto partialDistant=frame(false);appearance=255;auto settledDistant=frame(false);
 unsigned fading=0;for(size_t k=0;k<settledDistant.size();++k)
  fading+=partialDistant[k]!=background && delta(partialDistant[k],background)<delta(settledDistant[k],background);
 R(fading>100,"remapped distant depth resolves fractional appearance");
 sceneFar=50000;
 fogEnd=4000;auto opaque=frame(true,false),full=frame(true);R(opaque==full,"near silhouette and authored holes preserved");
 appearance=128;auto half=frame(true);appearance=64;auto quarter=frame(true);
 unsigned fractional=0;for(size_t k=0;k<full.size();++k)if(delta(full[k],background)>8){
  fractional+=half[k]!=background && quarter[k]!=background;
  R(delta(half[k],background)<=delta(full[k],background)+1,"half arrival cannot brighten");}
 R(fractional>100,"fractional colour across intact shape, no binary cutout");appearance=255;
 fogEnd=500;auto front=frame(true,true,true);R(front[150*300+150]==0xffd02080,"closer unscoped geometry survives stale mask");
 tss(0,D3DTSS_COLOROP,D3DTOP_MODULATE);tss(0,D3DTSS_COLORARG1,D3DTA_TEXTURE);
 preview=true;
 for(int col=0;col<3;++col){fogEnd=col==0?4000.f:col==1?1450.f:700.f;auto image=frame(true);
  for(int y=0;y<300;++y)memcpy(gallery.data()+(model*300+y)*900+col*300,image.data()+y*300,1200);}
 preview=false;
#endif
 C(p->SetObjectFadeTarget(nullptr));C(p->DestroyExVertexBuffer(geometry));C(p->DestroyExVertexBuffer(indices));C(p->DestroyExVertexBuffer(instances));
}
C(read->LockRect(&lock,0,0));for(int y=0;y<600;++y)memcpy((char*)lock.pBits+y*lock.Pitch,gallery.data()+y*900,900*4);C(read->UnlockRect());
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,read,nullptr,nullptr));
R(p->SetObjectFadeTarget(sky)!=GR_OK,"wrong mask format rejected");
C(p->SetObjectFadeTarget(mask));C(p->DestroyExTexture(mask));R(e->ObjectFadeTarget==nullptr,"destroyed target leaves no dangling scope");
puts("PASS native/decorative model and object fade target lifetime");
return 0;
