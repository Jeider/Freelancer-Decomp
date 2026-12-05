// Real authored LOD0/LOD2, native and indexed decoration routes, same sun.
R(IsObsidianTexture("BAD_OBSIDIAN.TGA") && IsObsidianTexture("bad_obsidian.dds"),"obsidian identity");
R(!IsObsidianTexture("mat_o15_a.tga") && !IsObsidianTexture("bad_obsidian_extra.tga"),"other rocks excluded");
fogEnd=1.e7f;
auto originalLight=light;
std::vector<DWORD> finishGallery(900*600,background);
double largestDifference=0;unsigned brightPixels=0;
for(int angle=0;angle<3;++angle){
 float a=-.8f+angle*.65f;
 light.Direction={sinf(a),.2f,-sqrtf(.96f-sinf(a)*sinf(a))};
 light.Diffuse={1,.87f,.65f,1};C(p->SetLight(nullptr,&light));C(p->LightManager_.Flush(d));
 e->SurfaceShader=RPSurfaceObsidian;
 auto native=frame(true),again=frame(true);
 auto decor=frame(false);
 R(native==again,"stationary obsidian is deterministic");
 double difference=0;unsigned covered=0;
 for(size_t k=0;k<native.size();++k)if(native[k]!=background && decor[k]!=background){
  difference+=delta(native[k],decor[k]);++covered;
 }
 double mean=difference/(std::max)(covered,1u);largestDifference=(std::max)(largestDifference,mean);
 printf("Obsidian LOD%d sun%d native/decor mean delta %.3f\n",model?2:0,angle,mean);
 R(mean<4,"native and decoration share glass lighting");
 e->SurfaceShader=RPSurfaceRock;auto stone=frame(true);
 for(size_t k=0;k<native.size();++k)if(native[k]!=background && stone[k]!=background){
  unsigned n=(native[k]>>16)&255,s=(stone[k]>>16)&255;brightPixels+=n>s+25;
 }
 for(int y=0;y<300;++y){
  memcpy(finishGallery.data()+y*900+angle*300,stone.data()+y*300,1200);
  memcpy(finishGallery.data()+(y+300)*900+angle*300,native.data()+y*300,1200);
 }
}
printf("Obsidian LOD%d: %u bright highlight pixels; worst handoff mean %.3f\n",model?2:0,brightPixels,largestDifference);
R(brightPixels>20,"obsidian adds visible light-dependent gloss on actual asset");
C(read->LockRect(&lock,0,0));for(int y=0;y<600;++y)memcpy((char*)lock.pBits+y*lock.Pitch,finishGallery.data()+y*900,3600);C(read->UnlockRect());
C(D3DXSaveSurfaceToFileA((std::string(argv[1])+"_lod"+std::to_string(model?2:0)+"_finish.png").c_str(),D3DXIFF_PNG,read,nullptr,nullptr));
e->SurfaceShader=RPSurfaceObsidian;
light.Diffuse={0,0,0,1};C(p->SetLight(nullptr,&light));C(p->LightManager_.Flush(d));auto unlit=frame(true);
light.Direction={1,0,0};C(p->SetLight(nullptr,&light));C(p->LightManager_.Flush(d));auto unlitTurn=frame(true);
R(unlit==unlitTurn,"no invented illumination without a light");
auto highlights=reinterpret_cast<void(__cdecl*)(int)>(GetProcAddress(preferences,"SetHighlightQuality"));
R(highlights!=nullptr,"highlight quality callback");
light.Direction={-.3f,.2f,-sqrtf(.87f)};light.Diffuse={1,.87f,.65f,1};
C(p->SetLight(nullptr,&light));C(p->LightManager_.Flush(d));
for(int level=0;level<4;++level){
 quality(level);highlights(level);auto native=frame(true),decor=frame(false);
 double difference=0;unsigned covered=0;
 for(size_t k=0;k<native.size();++k)if(native[k]!=background && decor[k]!=background){
  difference+=delta(native[k],decor[k]);++covered;
 }
 double mean=difference/(std::max)(covered,1u);
 printf("Obsidian LOD%d quality%d native/decor mean %.3f\n",model?2:0,level,mean);
 R(mean<4,"quality presets keep material agreement");
 if(level==0){
  quality(3);auto smooth=frame(true);
  unsigned changed=0;for(size_t k=0;k<smooth.size();++k)changed+=delta(smooth[k],native[k])>16;
  R(changed<native.size()/5,"disabled highlights do not turn into bright relief");
 }
}
quality(3);highlights(3);
light=originalLight;C(p->SetLight(nullptr,&light));C(p->LightManager_.Flush(d));
fogEnd=2000;
