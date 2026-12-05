// Compare the actual instanced and native shaders at the handoff, including depth holes.
setvbuf(stdout,nullptr,_IONBF,0);
HMODULE preferences=LoadLibraryA(QUALITY_BRIDGE);R(preferences!=nullptr,"quality bridge");
auto quality=reinterpret_cast<void(__cdecl*)(int)>(GetProcAddress(preferences,"SetReliefQuality"));
R(quality!=nullptr,"quality callback");quality(3);p->ExRockNormalsPrepare();
R(e->RockDetail!=nullptr,"shared procedural detail texture");
std::vector<Rp9Startup::FJob> jobs;std::string manifestError;
R(Rp9Startup::Build(SHADER_ROOT,jobs,manifestError),manifestError.c_str());unsigned warmVariants=0;
for(auto const& job:jobs)if(job.Name=="surface_material.hlsl" &&
 (job.Text.find("#define SURFACE_ROCK 1")!=std::string::npos || job.Text.find("#define SURFACE_FOG_PAINT 1")!=std::string::npos)){
 printf("Compiling rock startup variant %u: %.140s\n",warmVariants,job.Text.c_str());
 std::vector<unsigned char> code;std::string messages;bool hit=false;
 HRESULT result=Rp9Startup::Compile(job,SHADER_ROOT,code,messages,hit);if(FAILED(result))puts(messages.c_str());C(result);
 IDirect3DPixelShader9* shader=nullptr;C(d->CreatePixelShader((DWORD*)code.data(),&shader));shader->Release();++warmVariants;
}
R(warmVariants>=8,"startup covers shadow/cube/coverage rock variants with the shared include");
printf("PASS %u startup rock variants\n",warmVariants);
FRPExProgram decoration={};decoration.Path="asteroid_simple.hlsl";
R(p->ExCompileShaderPair("asteroid_simple.hlsl",&decoration.Vs,&decoration.Ps,"VSLite","PSLite"),"production decoration shader");
IRPRockNormals* face=nullptr;C(p->QueryInterface(Iids::RPRockDecorations,(void**)&face));R(face!=nullptr,"versioned decoration interface");face->Release();
const DWORD background=0xff121923;
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> image(300*300);for(int y=0;y<300;++y)memcpy(image.data()+y*300,(char*)lock.pBits+y*lock.Pitch,1200);
 C(read->UnlockRect());return image;};
std::vector<DWORD> gallery(900*600,background);
D3DVIEWPORT9 vp={0,0,300,300,0,1};
struct Placement {float centre[4],rotation[4];DWORD colour;};
for(int model=0;model<3;++model){
 std::string path=std::string(MESH_DIR)+char('a'+model);unsigned count=0;
 std::ifstream file(path+".bin",std::ios::binary);file.read((char*)&count,4);
 std::vector<V> vertices(count);file.read((char*)vertices.data(),count*sizeof(V));R(file.good(),"Ku mesh loaded");
 float radius=0;for(auto const& v:vertices)radius=(std::max)(radius,sqrtf(v.x*v.x+v.y*v.y+v.z*v.z));
 auto normalized=vertices;for(auto& v:normalized){v.x/=radius;v.y/=radius;v.z/=radius;}
 FRPExBuffer *geometry=nullptr,*instances=nullptr,*indices=nullptr;
 std::vector<unsigned long> sequential(count);for(unsigned i=0;i<count;++i)sequential[i]=i;
 C(p->CreateExVertexBuffer(count*sizeof(V),normalized.data(),&geometry));
 C(p->CreateExIndexBuffer(count,sequential.data(),&indices));
 Placement instance={{0,0,-1000,radius},{0,0,0,1},0xff80ff00};
 C(p->CreateExVertexBuffer(sizeof(instance),&instance,&instances));
 base.Texture->Release();C(D3DXCreateTextureFromFileA(d,(path+".texture").c_str(),&base.Texture));
 p->DeviceStates_.TextureBindings[0]={&base,1,{}};
 mat.Diffuse={1,1,1,1};mat.Ambient={1,1,1,1};C(p->SetMaterial(&mat));
 e->SurfaceShader=RPSurfaceRock;
 float distance=1000,fogEnd=800,eyeZ=0;int fog=2;bool detail=true;
 unsigned appearance=255;
 auto camera=[&](){
  D3DXMATRIX projection,world;D3DXMatrixPerspectiveFovRH(&projection,2*atanf(radius*1.3f/distance),1,1,50000);
  D3DXMatrixTranslation(&world,0,0,-distance+eyeZ);
  memcpy(p->Transforms_.World.Values,&world,64);memcpy(p->Transforms_.Projection.Values,&projection,64);
  C(d->SetTransform(D3DTS_WORLD,&world));C(d->SetTransform(D3DTS_PROJECTION,&projection));C(d->SetViewport(&vp));
  return projection;
 };
 auto native=[&](unsigned extra=0u){
  p->ExSurfaceRelease();camera();p->StreamCache_.Fvf=fvf;C(d->SetFVF(fvf));C(d->SetTexture(0,base.Texture));
  rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,1);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
  rs(D3DRS_LIGHTING,1);rs(D3DRS_ALPHABLENDENABLE,0);rs(D3DRS_FOGENABLE,fog!=0);
  rs(D3DRS_FOGSTART,bits(0));rs(D3DRS_FOGEND,bits(fogEnd));
  C(p->SetRockNormalScope(RPRockAsteroid,radius));
  if(appearance<255)extra|=1024u|(appearance<<16);
  C(p->SetLocalShadowReceiver(4096u|(fog>=2?512u:0u)|(fog==3?32768u:0u)|extra));
  C(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,background,1,0));C(d->BeginScene());
  R(p->ExSurfaceBegin(),"native rock shader");C(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count/3,vertices.data(),sizeof(V)));
  p->ExSurfaceEnd();C(d->EndScene());return pixels();
 };
 auto decor=[&](){
  p->ExSurfaceRelease();auto projection=camera();instance.centre[2]=-distance+eyeZ;
  instance.colour=(instance.colour&0xffff00ffu)|(appearance<<8);
  C(p->UpdateExVertexBuffer(instances,0,sizeof(instance),&instance));
  C(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,background,1,0));C(d->BeginScene());
  FRPExPassDesc pass={nullptr,RPExPassKeepDepth,0};C(p->BeginExPass(&pass));C(p->BindExProgram(&decoration));C(d->SetViewport(&vp));
  C(p->SetRenderState(D3DRS_ZENABLE,1));C(p->SetRenderState(D3DRS_ZWRITEENABLE,1));C(p->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
  C(p->BindRockDecorationMaterial(detail));
  float v[60]={},ps[48]={};
  auto put=[](float* a,int i,float x,float y,float z,float w){a+=i*4;a[0]=x;a[1]=y;a[2]=z;a[3]=w;};
  put(v,0,0,0,eyeZ,0);put(v,1,1,0,0,0);put(v,2,0,1,0,0);put(v,3,0,0,1,0);
  put(v,4,projection._11,projection._22,-projection._33,projection._43);put(v,5,1,1,0,0);
  put(v,6,50000,150*projection._22,.001f,1-1.f/4194304);put(v,7,0,1,4500,1.f/1500);
  put(v,9,0,fogEnd,float(fog),.55f);put(v,10,0,1,1,0);put(v,11,80/255.f,40/255.f,0,0);
  put(v,12,1,.47f,.2f,0);put(v,13,.8f,0,-.6f,0);put(v,14,4500,1.f/1500,1,0);
  put(ps,0,1,1,1,1);memcpy(ps+20,v+44,12*4);
  put(ps,9,0,fogEnd,float(fog),fog==2?.55f:0);put(ps,10,150/255.f,90/255.f,20/255.f,fog==2?.12f:0);
  put(ps,11,.8f,0,-.6f,0);
  C(p->SetExVertexConstants(0,v,15));C(p->SetExPixelConstants(0,ps,12));
  if(fog>=2) {
   float world[12]={.006f,0,0,0,0,.006f,0,0,0,0,.006f,eyeZ*.006f};
   C(p->SetExPixelConstants(110,world,3));
  }
  FRPExSamplerState sampler={RPExFilterLinear,RPExMipLinear,RPExAddressWrap,RPExAddressWrap,RPExAddressWrap};
  C(p->BindExPipelineTexture(0,&base,&sampler));
  C(p->DrawExIndexedMeshInstances(geometry,indices,instances,count,count,0,1));
  C(p->EndExPass());C(d->EndScene());return pixels();
 };
 for(int ql=0;ql<4;++ql){quality(ql);fog=0;distance=450;
  auto enhanced=decor();float constants[16];C(d->GetPixelShaderConstantF(102,constants,4));
  R(constants[10]==(ql==3?1.f:0.f),"only high decor enables relief");
  R(constants[13]==(ql==3?500.f:350.f)&&constants[14]==(ql==3?2500.f:500.f)&&constants[15]==(ql==3?4500.f:2500.f),"all decor tiers follow quality shift");
  detail=false;auto plain=decor();detail=true;
  if(ql<3)R(plain==enhanced,"lower presets retain cheap lighting");
  else {unsigned changed=0;for(size_t i=0;i<plain.size();++i)changed+=delta(plain[i],enhanced[i])>1;
   R(changed>100,"decoration relief actually drawn");printf("PASS Ku %c: %u relief pixels\n",'a'+model,changed);}
 }
 quality(3);distance=1000;fog=2;
 for(float end:{1800.f,800.f,300.f}){
  fogEnd=end;auto before=decor(),after=native();unsigned covered=0,mismatch=0;
  for(size_t i=0;i<before.size();++i){covered+=before[i]!=background;mismatch+=(before[i]==background)!=(after[i]==background);}
  printf("Ku %c fog %.0f: coverage %u; handoff mask differences %u\n",'a'+model,end,covered,mismatch);
  R(mismatch<12,"proxy/native fog and depth coverage agree");
  R(before==decor()&&after==native(),"repeat frames stable on both routes");
  C(p->SetLightEnable(nullptr,0));C(p->LightManager_.Flush(d));auto unlit=native();
  for(size_t i=0;i<after.size();++i)R((after[i]==background)==(unlit[i]==background),"fog extinction independent of sun lighting");
  C(p->SetLightEnable(nullptr,1));C(p->LightManager_.Flush(d));
  auto distant=native(256u);R(distant==after,"native simplification does not reset high asteroid relief");
  if(end==800){for(int y=0;y<300;++y){memcpy(gallery.data()+y*900+model*300,before.data()+y*300,1200);
    memcpy(gallery.data()+(y+300)*900+model*300,after.data()+y*300,1200);}}
 }
 // Move the camera across the handoff while leaving the rock at one world
 // position. Moving the mesh through stationary clouds is a different test.
 auto moveEye=[&](float z){eyeZ=z;D3DXMATRIX view=id;view._43=-z;
  memcpy(p->Transforms_.View.Values,&view,64);C(d->SetTransform(D3DTS_VIEW,&view));};
 fogEnd=800;distance=1001;moveEye(1);auto approach=decor();
 distance=999;moveEye(-1);auto physical=native();unsigned changes=0;
 for(size_t i=0;i<approach.size();++i)changes+=(approach[i]==background)!=(physical[i]==background);
 printf("Ku %c: %u coverage changes across 1001 -> 999 m\n",'a'+model,changes);
 R(changes<150,"two-metre approach has no whole-object visibility flash");moveEye(0);
#ifdef ASTEROID_FOG_PAINT_CHECK
 quality(3);detail=true;distance=1000;fog=0;
 auto clearNative=native(),clearDecor=decor();
 for(float end:{1800.f,800.f,300.f}) {
  fogEnd=end;fog=3;auto paintedNative=native(),paintedDecor=decor();
  R(paintedDecor==decor(),"paint is stable without a time/frame seed");
  unsigned holesNative=0,holesDecor=0,visible=0;double difference=0;
  for(size_t i=0;i<clearNative.size();++i) {
   holesNative+=clearNative[i]!=background && paintedNative[i]==background;
   holesDecor+=clearDecor[i]!=background && paintedDecor[i]==background;
   if(clearNative[i]!=background && clearDecor[i]!=background) {
    ++visible;difference+=delta(paintedNative[i],paintedDecor[i]);
   }
  }
  R(visible>1000 && holesNative==0 && holesDecor==0,"opaque fog has no coverage holes");
  R(difference/visible<10,"native and decoration coating agree");
  printf("PASS Ku %c painted fog end %.0f: holes %u/%u, native/decor mean delta %.3f\n",'a'+model,end,holesNative,holesDecor,difference/visible);
  if(end==800)for(int y=0;y<300;++y)for(int x=0;x<300;++x){
   gallery[y*900+model*300+x]=paintedNative[y*300+x];
   gallery[(y+300)*900+model*300+x]=paintedDecor[y*300+x];
  }
 }
 // The receiver scope must not leak into the next object or into open space.
 fog=0;R(native()==clearNative && decor()==clearDecor,"paint scope clears for the following draw");
 quality(2);fog=3;auto simple=native(256u);unsigned holes=0;
 for(size_t i=0;i<clearNative.size();++i)holes+=clearNative[i]!=background && simple[i]==background;
 R(holes==0,"simplified physical material also keeps opaque fog coverage");quality(3);
 // Check the production view-to-world upload against D3DX's inverse, with
 // rotation and a remote camera. Identity alone would miss a transposed basis.
 D3DXMATRIX rotated,inverse;D3DXMatrixRotationYawPitchRoll(&rotated,.7f,-.2f,.15f);
 rotated._41=-30000;rotated._42=17000;rotated._43=-9000;
 memcpy(p->Transforms_.View.Values,&rotated,64);native();
 float world[12];C(d->GetPixelShaderConstantF(110,world,3));
 D3DXMatrixInverse(&inverse,nullptr,&rotated);
 D3DXVECTOR4 viewPoint(12,-7,-1000,1),worldPoint;D3DXVec4Transform(&worldPoint,&viewPoint,&inverse);
 for(int row=0;row<3;++row) {
  float actual=0;for(int column=0;column<4;++column)actual+=world[row*4+column]*viewPoint[column];
  R(fabsf(actual-worldPoint[row]*.006f)<.0001f,"fog field stays in world coordinates");
 }
 memcpy(p->Transforms_.View.Values,&id,64);
 puts("PASS opaque coating keeps full geometry coverage and restores the clear-space route");
#endif
#ifdef ASTEROID_FOG_CLOUD_CHECK
 #include "cloud_asteroid_checks.inl"
#endif
 // Missing/special detail never inherits the preceding stone's map.
 detail=false;decor();float control[4];C(d->GetPixelShaderConstantF(104,control,1));R(control[2]==0,"special material resets relief");
 C(p->DestroyExVertexBuffer(geometry));C(p->DestroyExVertexBuffer(instances));C(p->DestroyExVertexBuffer(indices));
}
C(read->LockRect(&lock,0,0));for(int y=0;y<600;++y)memcpy((char*)lock.pBits+y*lock.Pitch,gallery.data()+y*900,3600);C(read->UnlockRect());
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,read,nullptr,nullptr));
puts("PASS paired instanced/native fog masks, stable repeat frames, quality tiers and scoped detail; no game launch");return 0;
