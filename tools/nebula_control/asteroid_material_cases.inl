namespace Mat=ProceduralAsteroidMaterial;
float previous=0;
for(int distance=2500;distance>=0;--distance){float weight=Mat::Strength(float(distance),1);
 R(weight>=previous && weight-previous<.003f,"continuous, monotonic approach ramp");previous=weight;
 if(distance>=900)R(weight==0,"smooth normals at both physical activation radii");
 if(distance<=300)R(weight==1,"full nearby relief retained");
}
R(Mat::Strength(200,0)==0&&Mat::Strength(200,1)==1,"appearance endpoint envelope");
R(Mat::Strength(NAN,1)==0&&Mat::Strength(200,NAN)==0,"invalid input cannot amplify relief");
int object=0;ServerAsteroidFade::Begin(&object);previous=0;
for(int frame=0;frame<120;++frame){float weight=Mat::Strength(200,ServerAsteroidFade::Opacity(&object));
 R(weight>=previous&&weight-previous<.04f,"close arrivals have a temporal ramp");previous=weight;
 ServerAsteroidFade::Tick(&object,1.f/60);}
ServerAsteroidFade::Forget(&object);
p->ExRockNormalsPrepare();R(e->RockDetail&&e->bRockEnabled,"shared runtime relief map available");
const float relief=e->RockDetailStrength,macro=e->RockMacroStrength;
rs(D3DRS_ZENABLE,1);rs(D3DRS_ZWRITEENABLE,1);rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);rs(D3DRS_FOGENABLE,0);
mat.Diffuse={1,1,1,1};mat.Ambient={1,1,1,1};C(p->SetMaterial(&mat));e->SurfaceShader=RPSurfaceRock;
const DWORD bg=0xff101820;std::vector<DWORD> gallery(900*600,bg);
auto pixels=[&](){C(d->GetRenderTargetData(target,read));C(read->LockRect(&lock,0,D3DLOCK_READONLY));
 std::vector<DWORD> result(300*200);for(int y=0;y<200;++y)memcpy(result.data()+y*300,(char*)lock.pBits+y*lock.Pitch,1200);
 C(read->UnlockRect());return result;};
D3DVIEWPORT9 vp={0,0,300,200,0,1};C(d->SetViewport(&vp));
for(int model=0;model<3;++model){
 std::string path=std::string(MESH_DIR)+char('a'+model);unsigned count=0;
 std::ifstream f(path+".bin",std::ios::binary);f.read((char*)&count,4);
 std::vector<V> vertices(count);f.read((char*)vertices.data(),count*sizeof(V));R(f.good()&&count>500,"installed Ku geometry loaded");
 float radius=0;for(auto const& v:vertices)radius=(std::max)(radius,sqrtf(v.x*v.x+v.y*v.y+v.z*v.z));
 base.Texture->Release();C(D3DXCreateTextureFromFileA(d,(path+".texture").c_str(),&base.Texture));
 p->DeviceStates_.TextureBindings[0]={&base,1,{}};C(d->SetTexture(0,base.Texture));
 D3DXVECTOR3 eye(radius*1.6f,radius*.7f,-radius*3),centre(0,0,0),up(0,1,0);D3DXMATRIX view,projection;
 D3DXMatrixLookAtLH(&view,&eye,&centre,&up);D3DXMatrixPerspectiveFovLH(&projection,.85f,1.5f,1,10000);
 memcpy(p->Transforms_.View.Values,&view,64);memcpy(p->Transforms_.Projection.Values,&projection,64);
 C(d->SetTransform(D3DTS_VIEW,&view));C(d->SetTransform(D3DTS_PROJECTION,&projection));
 C(p->SetRockNormalScope(RPRockAsteroid,radius));
 auto draw=[&](unsigned flags){
  p->ExSurfaceRelease();C(p->SetLocalShadowReceiver(flags));C(d->SetFVF(fvf));
  C(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,bg,1,0));C(d->BeginScene());
  R(p->ExSurfaceBegin(),"native physical material selected");
  C(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count/3,vertices.data(),sizeof(V)));p->ExSurfaceEnd();C(d->EndScene());
  return pixels();
 };
 auto full=draw(0);R(e->ProceduralRockBlend==1&&e->SurfaceSpawnCoverage<0,"ordinary material remains unscoped");
 auto endpoint=draw(4096u|(255u<<24));R(full==endpoint,"full procedural relief equals original material pixel-for-pixel");
 auto smooth=draw(Mat::Scope(2000,1));
 R(e->ProceduralRockBlend==0&&e->SurfaceSpawnCoverage<0,"handoff does not fade object opacity");
 e->RockDetailStrength=e->RockMacroStrength=0;auto noRelief=draw(Mat::Scope(2000,1));
 R(smooth==noRelief,"zero transition suppresses normals and cavity completely");
 e->RockDetailStrength=relief;e->RockMacroStrength=macro;
 unsigned covered=0,changed=0;double total=0;
 for(size_t i=0;i<full.size();++i){if(smooth[i]!=bg){++covered;auto change=delta(full[i],smooth[i]);changed+=change>3;total+=change;}}
 R(covered>1000&&changed>covered/4,"nearby surface keeps visible relief");
 auto last=smooth;double worst=0;
 for(unsigned step=1;step<=255;++step){auto frame=draw(4096u|(step<<24));double diff=0;
  for(size_t i=0;i<frame.size();++i){R((frame[i]==bg)==(smooth[i]==bg),"coverage and depth silhouette stable");diff+=delta(frame[i],last[i]);}
  worst=(std::max)(worst,diff/covered);last.swap(frame);
 }
 R(last==full&&worst<1.0,"no full-material jump between adjacent transition steps");
 auto half=draw(4096u|(128u<<24));std::vector<DWORD> const* rows[]={&smooth,&half,&full};
 for(int row=0;row<3;++row)for(int y=0;y<200;++y)memcpy(gallery.data()+(row*200+y)*900+model*300,rows[row]->data()+y*300,1200);
 printf("PASS Ku model %c: %u covered, %u relief pixels, full delta %.2f; worst step %.4f/255\n",'a'+model,covered,changed,total/covered,worst);
 // Scope reset, fog bits and independent opacity encoding remain intact.
 draw(4096u|(128u<<24)|512u|2048u);float constants[4]={};C(d->GetPixelShaderConstantF(104,constants,1));
 R(fabsf(constants[1]-128.f/255)<1e-6f&&e->bNebulaFogShape&&e->bNebulaFogSolar,"relief and fog scopes coexist");
 C(p->SetLocalShadowReceiver(4096u|(64u<<24)|1024u|(128u<<16)));
 R(fabsf(e->ProceduralRockBlend-64.f/255)<1e-6f&&fabsf(e->SurfaceSpawnCoverage-128.f/255)<1e-6f,"independent opacity/relief bytes");
 draw(0);R(e->ProceduralRockBlend==1&&e->SurfaceSpawnCoverage<0,"next object retains full native relief");
 C(p->SetRockNormalScope(RPRockOff,0));
}
C(read->LockRect(&lock,0,0));for(int y=0;y<600;++y)memcpy((char*)lock.pBits+y*lock.Pitch,gallery.data()+y*900,3600);C(read->UnlockRect());
C(D3DXSaveSurfaceToFileA(argv[1],D3DXIFF_PNG,read,nullptr,nullptr));
puts("PASS distance/arrival ramps, actual RP9 shader endpoints and 255-step continuity, opaque silhouettes and scope isolation; no game launch");return 0;
