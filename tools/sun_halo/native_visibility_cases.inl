void Reset(){
 Before::GSolarNebulaStates.clear();After::GSolarNebulaStates.clear();
 Before::GSolarOpticalImmersion={};After::GSolarOpticalImmersion={};
 now=0;length=0;immersion=0;blocked=false;volumeScale=1;replaceOverlay=false;
 controllerPresent=true;burnEnabled=true;projected=true;events.clear();notes=0;lightNotes.clear();
 glow.Field48=reinterpret_cast<unsigned>(&glowShape);disc.Field48=reinterpret_cast<unsigned>(&discShape);
 glow.Scale=12;disc.Scale=2;glow.Field4C=disc.Field4C=0;
}
float Weight(Event const&e){return e.RGB[0]*(e.Src==5?e.Alpha:1);}
float Sum(std::vector<Event>const&v,bool disc,int pass){float a=0;for(auto&e:v)if(e.Disc==disc&&e.Phase==pass)a+=Weight(e);return a;}
template<class Sun,class Sorted>std::vector<Event> Frame(Sun&s,FSpaceCamera&cam,Sorted sorted){
 events.clear();lightNotes.clear();
 if(volumeScale>=0&&burnEnabled){phase=0;sorted(&s,&cam);}
 phase=1;s.DrawSimple(&cam);
 if(GetSpaceFieldEnclosure()!=0&&(!replaceOverlay||!burnEnabled)){phase=2;s.DrawBillboard(&cam,immersion*burn,haloSize);}
 assert(depth&&depthWrite&&cull&&cam.ZFar==20000&&cam.ZNear==1);return events;
}
int main(){
 setvbuf(stdout,nullptr,_IONBF,0);
 Before::FStarSphere oldSun;After::FStarSphere sun;FSpaceCamera cam;
 Before::SetSun(&oldSun);After::SetSun(&sun);
 FILE* output=fopen("blend_inputs.csv","w");assert(output);
 fprintf(output,"immersion,old_glow_rgb,new_glow_rgb,old_halo_rgb,old_halo_alpha,new_halo_rgb,new_halo_alpha\n");
 for(float i:{1.f,.8f,.5f,.2f,.05f,0.f}){
  Reset();immersion=i;length=15000;blocked=true;
  auto old=Frame(oldSun,cam,Before::StarSphereDrawNebulaBillboard);auto oldNotes=lightNotes;
  auto fresh=Frame(sun,cam,After::StarSphereDrawNebulaBillboard);auto newNotes=lightNotes;
  assert(Sum(fresh,true,0)==1&&Sum(fresh,false,0)==1);
  for(auto const&e:fresh)if(e.Phase==0)assert(!e.ObjectFog);
  assert(fogStates[0]==1&&fogStates[3]==0x123456);
  assert(Sum(old,true,0)==0&&Sum(old,false,0)==0);
  assert(Sum(fresh,true,2)==0); // no duplicate disc
  assert(oldNotes.size()==newNotes.size());
  for(size_t j=0;j<oldNotes.size();++j)assert(oldNotes[j].radius==newNotes[j].radius&&oldNotes[j].alpha==newNotes[j].alpha);
  assert(Before::SolarSunFade(&oldSun,&cam)==After::SolarSunFade(&sun,&cam));
  float expected=1-i;assert(Sum(fresh,true,0)*(1-i)==expected);
  phase=3;events.clear();Before::StarSphereDrawNebulaHalo(&cam);auto oldHalo=events;
  events.clear();After::StarSphereDrawNebulaHalo(&cam);auto newHalo=events;
  assert(oldHalo.size()==1);assert(Weight(oldHalo[0])==1); // previous alpha-only screen fade was ineffective
  if(i>0){assert(newHalo.size()==1&&!newHalo[0].Disc);assert(std::fabs(Weight(newHalo[0])-i)<1e-6f);}
  else assert(newHalo.empty());
  assert(depthMin==0&&depthMax==1&&depthFunc==4&&depth&&depthWrite&&fogStates[0]==1&&fogStates[3]==0x123456);
  float hr=newHalo.empty()?0:newHalo[0].RGB[0],ha=newHalo.empty()?0:newHalo[0].Alpha;
  fprintf(output,"%.8f,%.8f,%.8f,%.8f,%.8f,%.8f,%.8f\n",i,Sum(old,false,0),Sum(fresh,false,0),oldHalo[0].RGB[0],oldHalo[0].Alpha,hr,ha);
  printf("Long/tangent fog segment 15 km, immersion %.2f: base sun after native veil %.2f (old 0), halo RGB %.2f (old 1)\n",i,expected,hr);
 }
 fclose(output);
 for(int fps:{30,60,144}){
  Reset();immersion=1;length=15000;blocked=true;float previous=0;
  for(int f=0;f<=fps*5;++f){
   now=double(f)/fps;immersion=std::max(0.f,1-float(now)/4);
   // Remain on a shallow/tangent sightline to test independent camera/ray depths.
   length=now<4.5?15000:0;blocked=length>0;
   Before::SolarSunFade(&oldSun,&cam);After::SolarSunFade(&sun,&cam);
   auto fresh=Frame(sun,cam,After::StarSphereDrawNebulaBillboard);
   float visible=Sum(fresh,true,0)*(1-immersion);
   assert(visible>=previous-1e-6f&&visible-previous<=1.f/(4*fps)+1e-5f);previous=visible;
   assert(Before::SolarSunFade(&oldSun,&cam)==After::SolarSunFade(&sun,&cam));
  }assert(previous==1);
  // Loss of an active volume cannot reintroduce the old delayed extinction.
  volumeScale=-1;controllerPresent=false;auto clear=Frame(sun,cam,After::StarSphereDrawNebulaBillboard);
  assert(Sum(clear,true,1)==1&&Sum(clear,false,1)==1);
  printf("PASS %d FPS: continuous basic reveal despite tangent fog; optical rays keep previous response\n",fps);
 }
 // Both blend conventions fade once, not zero times (screen) or twice (alpha).
 for(int alphaMode:{0,1}){
  Reset();immersion=.2f;length=15000;blocked=true;glow.Field4C=alphaMode;
  phase=3;events.clear();After::StarSphereDrawNebulaHalo(&cam);
  assert(events.size()==1&&std::fabs(Weight(events[0])-.2f)<1e-6f);
 }
 // A clear sky retains the exact original colours and authored size.
 for(int mode=0;mode<4;++mode){
  Reset();if(mode==1)volumeScale=-1;if(mode==2)burnEnabled=false;if(mode==3)controllerPresent=false;
  auto old=Frame(oldSun,cam,Before::StarSphereDrawNebulaBillboard);
  auto fresh=Frame(sun,cam,After::StarSphereDrawNebulaBillboard);
  assert(old.size()==fresh.size());
  for(size_t j=0;j<old.size();++j)assert(old[j].Disc==fresh[j].Disc&&old[j].Phase==fresh[j].Phase&&
   old[j].Scale==fresh[j].Scale&&old[j].Alpha==fresh[j].Alpha&&std::equal(old[j].RGB,old[j].RGB+3,fresh[j].RGB));
 }
 Reset();immersion=.2f;length=15000;blocked=true;replaceOverlay=true;
 auto replaced=Frame(sun,cam,After::StarSphereDrawNebulaBillboard);
 assert(Sum(replaced,true,0)==1&&Sum(replaced,false,0)==1); // actual volume supplies extinction
 Reset();immersion=.2f;length=15000;blocked=true;sun.StarCenter=nullptr;
 auto noCentre=Frame(sun,cam,After::StarSphereDrawNebulaBillboard);
 assert(Sum(noCentre,true,0)==0&&Sum(noCentre,false,0)==1);sun.StarCenter=&disc;
 Reset();immersion=.2f;length=15000;blocked=true;projected=false;phase=3;
 events.clear();After::StarSphereDrawNebulaHalo(&cam);assert(events.empty());
 assert(!After::GbSolarBasicSpritePass&&!After::GbSolarPostBurnthrough);
 puts("PASS production billboard + sprite vertices: native glow present, screen/alpha halo fade, no late disc; clear sky and volume light inputs preserved");
}
