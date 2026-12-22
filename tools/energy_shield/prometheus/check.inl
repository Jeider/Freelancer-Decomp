// The same instant and camera with individual contributions removed.
void CheckPrometheus(){
    auto& Loop=Vis.at("dyson_lightning");
    System=3;
    EffectSurface::PrepareSystem();
    assert(!Loop.Surface);
    System=1;
    for(int Clouds=0;Clouds<4;++Clouds)for(int FX=0;FX<4;++FX){
        GraphicsSettings::Levels[0]=Clouds;
        GraphicsSettings::Levels[1]=FX;
        EffectSurface::PrepareSystem();
        assert(GPU.Programs==(Clouds?3:0)+(FX>=2?2:0));
        assert(GPU.Buffers==(FX>=2?2:0));
        assert(GPU.Textures==int(GPU.Programs>0)+int(Clouds>0));
        assert(Loop.Surface && !Loop.Surface->Program && !Loop.Surface->Buffer);
        assert(!EffectSurface::SuppressAttached(*Loop.Surface,&Owner));
        Station.Nickname.Id=CreateID("space_industriala");
        assert(EffectSurface::SuppressAttached(*Loop.Surface,&Owner));
        for(auto const& Pose:Generators)assert(!HardpointVisible(Loop,Pose,1,false));
        Station.Nickname.Id=2;
        for(auto const& Layer:EffectSurface::Surfaces){
            assert(!Layer.BenchmarkSkipExclusion);
            if(Layer.Suppress)continue;
            assert(Layer.DistanceLod[0]==1600 && Layer.DistanceLod[1]==4200);
            if(Layer.Shell)assert(Layer.DistanceLod[2]==3);
            else assert(bool(Layer.Boundary)==(Clouds>0));
        }
    }
    puts("PASS Prometheus LOD profile and all 16 quality combinations");
    Timing::Now=6;
    auto& Root=Vis.at("orderbase_out");
    auto& Jet=Vis.at("orderbase_flamer");
    assert(Root.Surface && Jet.Surface && !Vis.at("orderbase_shield").Surface);
    assert(Root.Surface->BillboardRadius>0 && Root.Surface->Boundary && !Root.Surface->Next);
    assert(Jet.Surface->Boundary && Jet.Surface->AlongZ && !Jet.Surface->Next);
    for(int D:{1600,2900,4200,6500}){
        for(int Mask:{16,32,64}){
            GPU.LastLod=-1;
            Render(Vec(0,0,-float(D)),Mask);
            float Expected=D==1600?0.f:D==2900?.5f:1.f;
            assert(std::abs(GPU.LastLod-Expected)<.001f);
        }
    }
    puts("PASS Prometheus glare and both jets use the same distance LOD");
    auto Difference=[](std::vector<DWORD> const& A,std::vector<DWORD> const& B){
        long long Total=0;
        for(int I=0;I<W*H;I++)for(int K=0;K<3;K++)
            Total+=std::abs(int(A[I]>>(K*8)&255)-int(B[I]>>(K*8)&255));
        return Total;
    };
    for(int D:{10000,8500,8200,8001,8000,7999,7750,7500,7412,7300,7000,6500}){
        Vec Eye=ApproachEye(float(D));
        Render(Eye,255|ShowFleet);
        auto Complete=Pixels();
        Render(Eye,255);
        auto Station=Pixels();
        Render(Eye,135);
        auto Hull=Pixels();
        Render(Eye,134);
        auto Sky=Pixels();
        auto FleetLight=Difference(Complete,Station);
        auto SurfaceLight=Difference(Station,Hull);
        auto HullLight=Difference(Hull,Sky);
        printf("Prometheus %d m: hull %lld attached %lld fleet %lld\n",D,HullLight,SurfaceLight,FleetLight);
        if(D==8500 || D==7500 || D==6500){
            Render(Eye,255|NoGenerators);
            auto NoLoops=Pixels();
            auto Flux=Difference(Station,NoLoops);
            printf("Generator light at %d m: %lld\n",D,Flux);
            assert(Flux==0);
            if(D==6500){
                Render(Eye,135|96);
                assert(Difference(NoLoops,Pixels())>0);
                assert(Difference(Hull,Pixels())>0);
            }
        }
        if(D>=8500){
            int MaxHull=0,MaxFleet=0;
            for(int I=0;I<W*H;I++)for(int K=0;K<3;K++){
                int A=Hull[I]>>(K*8)&255;
                int B=Complete[I]>>(K*8)&255;
                MaxHull=std::max(MaxHull,std::abs(A-int(Sky[I]>>(K*8)&255)));
                MaxFleet=std::max(MaxFleet,std::abs(B-int(Station[I]>>(K*8)&255)));
            }
            printf("Outer wall: peak change for hull %d/255, fleet %d/255\n",MaxHull,MaxFleet);
            assert(!SurfaceLight);
            // Same depth, different hulls. Separate colour leakage from
            // upsampling at a depth edge in the foreground clouds.
            for(auto& V:Base)V.Color^=0xffffff;
            for(auto& V:Assault)V.Color^=0xffffff;
            Render(Eye,255|ShowFleet);
            auto Leak=Difference(Complete,Pixels());
            printf("Outer wall: background colour leak %lld\n",Leak);
            for(auto& V:Base)V.Color^=0xffffff;
            for(auto& V:Assault)V.Color^=0xffffff;
            assert(!Leak);
        }
        if(D<8000)assert(FleetLight && SurfaceLight && HullLight);
    }
    Render(ApproachEye(7500),255|ShowFleet);
    assert(HardpointVisible(Root,Poses[1],.3125f,false));
    assert(!HardpointVisible(Root,Poses[1],.3125f,true));
    Station.Nickname.Id=3;
    assert(!HardpointVisible(Root,Poses[1],.3125f,false));
    Station.Nickname.Id=2;
    for(int D:{18200,12300,10000,8500,7750,7300,6500,4700}){
        char Name[32];sprintf_s(Name,"in_%d",D);
        Render(ApproachEye(float(D)),D<10000?255|ShowFleet:255,Name);
    }
    Render(Vec(0,1100,5950),255,"profile");
    Render(Vec(470,435,1760),255,"focus");
    Render(AssaultCentre+Vec(250,220,560),255|ShowAssault,"logos");
    Render(Vec(770,180,-3400),255|ShowFleet|ShowShip|CloseShip,"hull");
    Vec Close=GeneratorCentre+Vec(251,-86,493);
    Render(Close,255|FollowGenerator|NoGenerators,"bare");
    auto Bare=Pixels();
    Render(Close,255|FollowGenerator,"generator");
    auto Loops=Pixels();
    assert(Bare==Loops);
    Render(Close,255|FollowGenerator);
    assert(Pixels()==Loops);
    Timing::Now+=1.2;
    Render(Close,255|FollowGenerator|NoGenerators);
    auto LaterBare=Pixels();
    Render(Close,255|FollowGenerator,"pulse");
    auto Later=Pixels();
    assert(LaterBare==Later);
    puts("PASS all 72 generator attachments disabled, no ALE or replacement light");
    Render(GeneratorCentre+Vec(1580,730,180),255|FollowGenerator,"arm");
    puts("PASS M12 approach, full wall, hardpoints and owner");
}
