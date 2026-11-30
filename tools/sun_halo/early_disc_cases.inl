void Reset(){
    Before::GSolarNebulaStates.clear();After::GSolarNebulaStates.clear();
    Before::GSolarOpticalImmersion={};After::GSolarOpticalImmersion={};
    now=0;length=40000;immersion=1;blocked=true;samples=0;
}
int main(int argc,char**){
    FStarSphere sun;ICamera camera;
    if(argc>1){
        // Config is intentionally cached at first use, as it is in the game.
        fadeSeconds=0;Reset();After::SolarBasicSunFade(&sun,&camera);
        length=0;blocked=false;immersion=0;now=.01;
        assert(After::SolarBasicSunFade(&sun,&camera)==1 && After::SolarSunFade(&sun,&camera)==1);
        puts("PASS zero-delay startup configuration");return 0;
    }
    assert(SolarDiscFogVisibility(0)==0 && SolarDiscFogVisibility(1)==1);
    assert(SolarDiscFogVisibility(-1)==0 && SolarDiscFogVisibility(2)==1);
    for(int fps:{30,60,144}){
        Reset();
        assert(Before::SolarSunFade(&sun,&camera)==0);
        assert(After::SolarBasicSunFade(&sun,&camera)==0);
        length=0;immersion=0;blocked=false;float previous=0;
        float quarter=0,half=0,threeQuarters=0,opticalAtThreeQuarters=0;
        for(int frame=1;frame<=fps*4;++frame){
            now=double(frame)/fps;
            float old=Before::SolarSunFade(&sun,&camera);
            unsigned start=samples;
            float disc=After::SolarBasicSunFade(&sun,&camera);
            float optical=After::SolarSunFade(&sun,&camera);
            assert(samples==start+1); // One segment sample for both channels.
            assert(After::SolarBasicSunFade(&sun,&camera)==disc && samples==start+1);
            assert(std::fabs(optical-old)<1e-7f);
            assert(std::fabs(After::SolarVisualImmersion()-Before::SolarVisualImmersion())<1e-7f);
            assert(disc>=previous-1e-6f && disc-previous<.05f);
            if(frame==int(std::ceil(fps*.25)))quarter=disc;
            if(frame==int(std::ceil(fps*.5)))half=disc;
            if(frame==int(std::ceil(fps*.75))){threeQuarters=disc;opticalAtThreeQuarters=optical;}
            previous=disc;
        }
        assert(quarter>.32f && half>.65f && threeQuarters>.999f);
        assert(opticalAtThreeQuarters<.15f);
        length=40000;immersion=1;blocked=true;
        for(int frame=1;frame<=fps;++frame){now=4+double(frame)/fps;
            float old=Before::SolarSunFade(&sun,&camera);
            assert(std::fabs(After::SolarSunFade(&sun,&camera)-old)<1e-7f);
            assert(std::fabs(After::SolarVisualImmersion()-Before::SolarVisualImmersion())<1e-7f);
            if(frame>=int(std::ceil(fps*.4)))assert(After::SolarBasicSunFade(&sun,&camera)<1e-6f);
        }
        printf("PASS %d FPS: disc %.3f/%.3f/%.3f at .25/.5/.75 s, old optics %.3f at .75 s; re-entry hidden\n",
            fps,quarter,half,threeQuarters,opticalAtThreeQuarters);
    }
    for(float metres:{0.f,1666.67f,3000.f,6000.f,10000.f,15000.f,40000.f}){
        Reset();length=metres;immersion=metres?1.f:0.f;blocked=metres>0;
        float optical=Before::SolarSunFade(&sun,&camera),disc=After::SolarBasicSunFade(&sun,&camera);
        assert(disc+1e-7f>=optical);
        if(metres>=15000)assert(disc==0);
        if(metres==6000)assert(disc>.10f && optical<.001f);
        printf("Depth %.0f m: basic disc %.5f, unchanged optical fade %.5f\n",metres,disc,optical);
    }
    Reset();After::SolarBasicSunFade(&sun,&camera);
    length=0;blocked=false;immersion=0;now=20;
    float afterGap=After::SolarBasicSunFade(&sun,&camera);
    assert(afterGap>0 && afterGap<.14f);
    FStarSphere second;assert(After::SolarBasicSunFade(&second,&camera)==1);
    now=0;assert(After::SolarBasicSunFade(&sun,&camera)==1);
    puts("PASS no hitch snap, independent suns, time reset, clear initial state");
}
