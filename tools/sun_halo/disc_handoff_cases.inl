void Reset(){
 Before::GSolarNebulaStates.clear();After::GSolarNebulaStates.clear();
 Before::GSolarOpticalImmersion={};After::GSolarOpticalImmersion={};
 now=0;length=0;immersion=0;blocked=false;volumeScale=1;
 replaceOverlay=false;controllerPresent=true;burnEnabled=true;events.clear();notes=0;
}
template<class Sun,class Sorted>std::vector<Event> Frame(Sun& s,FSpaceCamera& camera,Sorted sorted){
 events.clear();phase=0;sorted(&s,&camera);
 phase=1;s.DrawSimple(&camera); // the ordinary solar mesh callback must not repeat the disc
 if(GetSpaceFieldEnclosure()!=0 && (!replaceOverlay || !burnEnabled)){
  phase=2;s.DrawBillboard(&camera,immersion*burn,haloSize);
 }
 assert(depth&&depthWrite&&cull && camera.ZFar==20000 && camera.ZNear==1);
 return events;
}
float DiscWeight(std::vector<Event> const& e,bool afterVeil){
 float sum=0;for(auto const& v:e)if(v.Disc)
  sum+=v.Weight*(v.Phase==0 && !replaceOverlay && afterVeil ? 1-immersion:1);
 return sum;
}
int main(){
 setvbuf(stdout,nullptr,_IONBF,0);
 Before::FStarSphere oldSun;After::FStarSphere sun;FSpaceCamera camera;
 FILE* curve=fopen("handoff.csv","w");assert(curve);
 fprintf(curve,"immersion,old_early,old_late,new_early,new_late\n");
 for(float i:{1.f,.75f,.5f,.2f,.1f,.01f,0.f}){
  Reset();immersion=i;length=i*3200;blocked=i>0;
  auto old=Frame(oldSun,camera,Before::StarSphereDrawNebulaBillboard);
  auto fresh=Frame(sun,camera,After::StarSphereDrawNebulaBillboard);
  float a=DiscWeight(old,true),b=DiscWeight(fresh,true);
  if(i>0 && i<1){assert(b>a);unsigned count=0;
   for(auto const& e:fresh)if(e.Disc){++count;assert(e.Phase==0 && e.Scale==sun.Radius);}
   assert(count==1);
  }
  float early[2]={},late[2]={};
  for(auto const& e:old)if(e.Disc)(e.Phase==0?early[0]:late[0])+=e.Weight;
  for(auto const& e:fresh)if(e.Disc)(e.Phase==0?early[1]:late[1])+=e.Weight;
  fprintf(curve,"%.8f,%.8f,%.8f,%.8f,%.8f\n",i,early[0],late[0],early[1],late[1]);
  printf("Immersion %.2f, visible disc before/after veil: old %.5f -> new %.5f\n",i,a,b);
  // Native late glow values and cloud-light signals remain unchanged.
  std::vector<Event> aGlow,bGlow;
  for(auto const& e:old)if(!e.Disc)aGlow.push_back(e);
  for(auto const& e:fresh)if(!e.Disc)bGlow.push_back(e);
  assert(aGlow.size()==bGlow.size());
  for(size_t j=0;j<aGlow.size();++j)assert(aGlow[j].Weight==bGlow[j].Weight && aGlow[j].Scale==bGlow[j].Scale);
 }
 fclose(curve);
 for(int fps:{30,60,144}){
  Reset();immersion=1;length=15000;blocked=true;
  Frame(oldSun,camera,Before::StarSphereDrawNebulaBillboard);
  Frame(sun,camera,After::StarSphereDrawNebulaBillboard);
  float prev=0;
  for(int frame=1;frame<=fps*5;++frame){
   now=double(frame)/fps;immersion=std::fmax(0.f,1-float(now)/4);length=immersion*15000;blocked=immersion>0;
   auto old=Frame(oldSun,camera,Before::StarSphereDrawNebulaBillboard);
   auto fresh=Frame(sun,camera,After::StarSphereDrawNebulaBillboard);
   float v=DiscWeight(fresh,true);
   // The disc's retained 0.75 s response can rise by 1/(fps*0.75),
   // and the veil reveals up to another 1/(fps*4) each frame.
   const float maxStep=(1/.75f+1/4.f)/fps+1e-5f;
   if(!(v>=prev-1e-6f && v-prev<=maxStep && v<=1.00001f))
    printf("FAIL fps=%d frame=%d immersion=%f previous=%f current=%f maxStep=%f\n",fps,frame,immersion,prev,v,maxStep);
   assert(v>=prev-1e-6f && v-prev<=maxStep && v<=1.00001f);prev=v;
   assert(Before::SolarSunFade(&oldSun,&camera)==After::SolarSunFade(&sun,&camera));
   assert(Before::SolarVisualImmersion()==After::SolarVisualImmersion());
  }assert(prev>.999f);
  for(int frame=1;frame<=fps*5;++frame){
   now=5+double(frame)/fps;immersion=std::fmin(1.f,float(now-5)/4);length=immersion*15000;blocked=immersion>0;
   auto fresh=Frame(sun,camera,After::StarSphereDrawNebulaBillboard);
   float v=DiscWeight(fresh,true);assert(v<=prev+1e-6f);prev=v;
  }assert(prev==0);
  printf("PASS %d FPS continuous exit and entry, no boundary flash, optical response unchanged\n",fps);
 }
 // Fully replaced overlay, disabled extension, missing volume and clear space
 // retain the previous exact draw submissions (including their fallback route).
 for(int mode=0;mode<4;++mode){
  Reset();immersion=.2f;length=640;blocked=true;
  if(mode==0)replaceOverlay=true;
  if(mode==1)burnEnabled=false;
  if(mode==2)volumeScale=-1;
  if(mode==3){immersion=0;length=0;blocked=false;controllerPresent=false;}
  auto old=Frame(oldSun,camera,Before::StarSphereDrawNebulaBillboard);
  auto fresh=Frame(sun,camera,After::StarSphereDrawNebulaBillboard);
  assert(old.size()==fresh.size());
  for(size_t j=0;j<old.size();++j)assert(old[j].Disc==fresh[j].Disc && old[j].Phase==fresh[j].Phase &&
   old[j].Weight==fresh[j].Weight && old[j].Scale==fresh[j].Scale);
 }
 Reset();immersion=.2f;length=640;blocked=true;phase=3;
 Before::GbSolarPostBurnthrough=After::GbSolarPostBurnthrough=true;
 events.clear();oldSun.DrawBillboard(&camera,.4f,1.5f);auto oldHalo=events;
 events.clear();sun.DrawBillboard(&camera,.4f,1.5f);assert(events.size()==oldHalo.size());
 for(size_t j=0;j<events.size();++j)assert(!events[j].Disc && events[j].Weight==oldHalo[j].Weight);
 Before::GbSolarPostBurnthrough=After::GbSolarPostBurnthrough=false;
 Reset();immersion=.2f;length=640;sun.StarCenter=nullptr;
 auto noCentre=Frame(sun,camera,After::StarSphereDrawNebulaBillboard);
 for(auto const& e:noCentre)assert(!e.Disc);
 puts("PASS one sorted disc, no late duplicates, halo/light inputs, fallback/volume-off/clear-space preserved");
}
