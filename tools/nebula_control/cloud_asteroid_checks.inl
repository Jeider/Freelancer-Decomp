// Real native/decorated Ku geometry, including the formerly untested reveal interval.
quality(3);detail=true;distance=1000;fog=0;
auto clearNative=native(),clearDecor=decor();
auto visibleCount=[&](std::vector<DWORD> const& frame){unsigned n=0;for(auto c:frame)n+=c!=background;return n;};
for(int mode:{2,3}) {
 fog=mode;fogEnd=1800;unsigned previous=0;
 std::vector<DWORD> last(clearNative.size(),background);
 for(unsigned step=0;step<=20;++step) {
  appearance=step*255/20;
  auto a=native(),b=decor();unsigned mismatch=0;
  for(size_t i=0;i<a.size();++i) {
   mismatch+=(a[i]==background)!=(b[i]==background);
   R(last[i]==background || a[i]!=background,"reveal never closes an already opened patch");
  }
  R(mismatch<12,"same cloud reveal on proxy and physical asteroid");
  unsigned visible=visibleCount(a);R(visible>=previous,"coverage increases monotonically");
  if(step==0)R(visible==0 && visibleCount(b)==0,"zero appearance writes no fragments");
  if(step==10)R(visible>100 && visible<visibleCount(clearNative)-100,"half reveal has cloud patches");
  if(step==20)R(visible==visibleCount(clearNative),"fully revealed silhouette is intact");
  R(a==native() && b==decor(),"cloud reveal is independent of frame/time");
  previous=visible;last=a;
 }
 printf("PASS Ku %c mode %d: 21 paired monotonic reveal steps, exact endpoints\n",'a'+model,mode);
}
appearance=255;fog=3;unsigned previous=visibleCount(clearNative);
for(float end:{1800.f,800.f,300.f,80.f}) {
 fogEnd=end;auto a=native(),b=decor();unsigned mismatch=0;
 for(size_t i=0;i<a.size();++i)mismatch+=(a[i]==background)!=(b[i]==background);
 R(mismatch<12 && visibleCount(a)<=previous,"painted fog mask follows native range on both routes");
 if(end==80)R(visibleCount(a)==0,"deep fog has no surviving fog-coloured silhouette");
 if(end==800)for(int y=0;y<300;++y){
  memcpy(gallery.data()+y*900+model*300,a.data()+y*300,1200);
  memcpy(gallery.data()+(y+300)*900+model*300,b.data()+y*300,1200);
 }
 previous=visibleCount(a);
}
fogEnd=800;auto detailed=native();quality(2);auto simple=native(256u);quality(3);
for(size_t i=0;i<simple.size();++i)R((simple[i]==background)==(detailed[i]==background),"simplified material retains identical cloud mask");
fog=0;R(native()==clearNative && decor()==clearDecor,"cloud scope resets in open space");
fog=3;D3DXMATRIX rotated,inverse;D3DXMatrixRotationYawPitchRoll(&rotated,.7f,-.2f,.15f);
rotated._41=-30000;rotated._42=17000;rotated._43=-9000;
memcpy(p->Transforms_.View.Values,&rotated,64);native();
float world[12];C(d->GetPixelShaderConstantF(110,world,3));
D3DXMatrixInverse(&inverse,nullptr,&rotated);
D3DXVECTOR4 viewPoint(12,-7,-1000,1),worldPoint;D3DXVec4Transform(&worldPoint,&viewPoint,&inverse);
for(int row=0;row<3;++row) {
 float actual=0;for(int column=0;column<4;++column)actual+=world[row*4+column]*viewPoint[column];
 R(fabsf(actual-worldPoint[row]*.006f)<.0001f,"cloud basis remains anchored in world coordinates");
}
memcpy(p->Transforms_.View.Values,&id,64);
