void Reset(){
 Before::GSolarNebulaStates.clear();After::GSolarNebulaStates.clear();
 Before::GSolarOpticalImmersion={};After::GSolarOpticalImmersion={};
 now=0;length=0;immersion=0;blocked=false;volumeScale=1;replaceOverlay=false;
 controllerPresent=true;burnEnabled=true;projected=true;events.clear();vertices.clear();lightNotes.clear();
 glow.Field48=reinterpret_cast<unsigned>(&glowShape);disc.Field48=reinterpret_cast<unsigned>(&discShape);
 glow.Scale=8;disc.Scale=2;glow.Field4C=disc.Field4C=1;
}
float Weight(Event const&e){return e.RGB[0]*(e.Src==5?e.Alpha:1);}
template<class Sun,class Sorted>void Frame(Sun&s,FSpaceCamera&cam,Sorted sorted){
 events.clear();vertices.clear();lightNotes.clear();
 if(volumeScale>=0&&burnEnabled){phase=0;sorted(&s,&cam);}
 phase=1;s.DrawSimple(&cam);
 if(GetSpaceFieldEnclosure()!=0&&(!replaceOverlay||!burnEnabled)){phase=2;s.DrawBillboard(&cam,immersion*burn,haloSize);}
 assert(depth&&depthWrite&&cull&&cam.ZFar==20000&&cam.ZNear==1);
}
void Export(char const*name){
 FILE*f=fopen(name,"wb");assert(f);unsigned n=unsigned(events.size());fwrite(&n,4,1,f);
 // Production StarGlowDrawBillboard emits a 10-vertex fan.
 assert(vertices.size()==n*10);
 for(unsigned i=0;i<n;++i){auto&e=events[i];int h[4]={e.Phase,int(e.Disc),e.Src,e.Dst};
  fwrite(h,sizeof(h),1,f);fwrite(vertices.data()+i*10,sizeof(Vertex)*10,1,f);}
 fclose(f);
}
int main(){
 setvbuf(stdout,nullptr,_IONBF,0);Before::FStarSphere oldSun;After::FStarSphere sun;FSpaceCamera cam;
 Before::SetSun(&oldSun);After::SetSun(&sun);
 Reset();Captured(cam);Frame(oldSun,cam,Before::StarSphereDrawNebulaBillboard);
 auto oldNotes=lightNotes;phase=3;Before::StarSphereDrawNebulaHalo(&cam);Export("before.bin");
 Reset();Captured(cam);Frame(sun,cam,After::StarSphereDrawNebulaBillboard);
 auto newNotes=lightNotes;assert(newNotes.size()==oldNotes.size());
 for(size_t j=0;j<newNotes.size();++j){assert(oldNotes[j].radius==newNotes[j].radius&&oldNotes[j].alpha==newNotes[j].alpha);}
 for(auto&e:events)assert(e.Phase!=2);
 phase=3;After::StarSphereDrawNebulaHalo(&cam);Export("after.bin");
 assert(events.size()==4&&events.back().Disc&&events.back().Phase==3);
 assert(std::fabs(events.back().Alpha-immersion*immersion*.25f)<1e-6f);
 printf("Captured rh_mnh immersion %.6f: late native core alpha %.6f, no pre-volume duplicate; cloud lighting note identical\n",immersion,events.back().Alpha);
 for(int mode:{0,1})for(float i:{1.f,.880904f,.5f,.1f,.01f,0.f}){
  Reset();immersion=i;blocked=true;length=15000;glow.Field4C=disc.Field4C=mode;
  Frame(sun,cam,After::StarSphereDrawNebulaBillboard);events.clear();vertices.clear();phase=3;
  After::StarSphereDrawNebulaHalo(&cam);
  if(i>0){assert(events.size()==2);assert(!events[0].Disc&&events[1].Disc);
   assert(std::fabs(Weight(events[1])-i*i*.25f)<1e-6f);
   assert(std::fabs(events[1].Scale-3000*1.5f*2*std::sqrt(2.f))<.02f);
  }else assert(events.empty());
  assert(depthMin==0&&depthMax==1&&depthFunc==4&&depth&&depthWrite&&fogStates[0]==1&&fogStates[3]==0x123456);
 }
 // No changes to normal skies, disabled enhancement, or full-overlay replacement.
 for(int mode=0;mode<4;++mode){
  Reset();if(mode==1)volumeScale=-1;if(mode==2)burnEnabled=false;if(mode==3)replaceOverlay=true;
  immersion=.4f;length=3000;blocked=true;
  Frame(oldSun,cam,Before::StarSphereDrawNebulaBillboard);phase=3;Before::StarSphereDrawNebulaHalo(&cam);auto old=events;
  Frame(sun,cam,After::StarSphereDrawNebulaBillboard);phase=3;After::StarSphereDrawNebulaHalo(&cam);auto fresh=events;
  if(mode==0)continue;
  assert(old.size()==fresh.size());
  for(size_t j=0;j<old.size();++j)assert(old[j].Disc==fresh[j].Disc&&old[j].Scale==fresh[j].Scale&&old[j].Alpha==fresh[j].Alpha);
 }
 for(int fps:{30,60,144}){
  Reset();float previous=.25f;
  for(int f=0;f<=fps*4;++f){now=double(f)/fps;immersion=std::max(0.f,1-float(now)/4);length=15000;blocked=true;
   assert(Before::SolarSunFade(&oldSun,&cam)==After::SolarSunFade(&sun,&cam));
   Frame(sun,cam,After::StarSphereDrawNebulaBillboard);events.clear();vertices.clear();phase=3;After::StarSphereDrawNebulaHalo(&cam);
   float a=events.empty()?0:Weight(events.back());assert(a<=previous+1e-6f&&previous-a<.01f);previous=a;
  }assert(previous==0);printf("PASS %d FPS: native burn-through fades out continuously; enhanced optics unchanged\n",fps);
 }
 Reset();Captured(cam);projected=false;phase=3;After::StarSphereDrawNebulaHalo(&cam);assert(events.empty());
 Reset();Captured(cam);sun.StarCenter=nullptr;phase=3;After::StarSphereDrawNebulaHalo(&cam);assert(events.size()==1);
 assert(!After::GbSolarPostNativeBurnthrough&&!After::GbSolarPostBurnthrough);
 puts("PASS retained-veil routing, native alpha/screen blending, render state, missing centre and compatibility");
}
