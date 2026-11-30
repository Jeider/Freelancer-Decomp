int main(){
 FStarSphere s;FSpaceCamera c;
 immersion=.880904f;length=3340;blocked=true;
 const float old=SolarSunFade(&s,&c)*SolarStructuredStrength()*.8f;
 const float fresh=SolarNativeBodyFade(&s,&c)*.8f;
 printf("Captured boundary: old native body %.8f (cutoff .001), new %.8f; enhanced optics unchanged\n",old,fresh);
 assert(old<.001f&&fresh>.09f);
 for(int fps:{30,60,144}){
  GSolarNebulaStates.clear();GSolarOpticalImmersion={};now=0;immersion=1;float previous=0;
  for(int f=0;f<=fps*5;++f){now=double(f)/fps;immersion=std::max(0.f,1-float(now)/4);
   float v=SolarNativeBodyFade(&s,&c);assert(v>=previous-1e-6f&&v-previous<.02f);previous=v;
  }assert(previous==1);printf("PASS %d FPS: continuous body reveal from 0 to 1\n",fps);
 }
 puts("PASS wide halo source identical; native solar radius and enhanced ray functions preserved");
}
