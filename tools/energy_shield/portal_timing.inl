// Hidden-device GPU times. Keep all readback and query waits outside the frame.
template<class T> T ResultOf(IDirect3DQuery9* Query){
    T Value{};
    HRESULT Status;
    do {Status=Query->GetData(&Value,sizeof(Value),D3DGETDATA_FLUSH);} while(Status==S_FALSE);
    CHECK(Status);
    return Value;
}

// Compare the same camera and animation time, alternating which variant runs first.
enum class Comparison { Lighting, Exclusion, DistanceLod };
void MeasurePairs(IDirect3DQuery9* Freq,IDirect3DQuery9* Disjoint,Comparison Test){
    bool const Exclusion=Test==Comparison::Exclusion;
    bool const Lod=Test==Comparison::DistanceLod;
    auto Medium=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
        [](auto const& S){return S.Shader=="energy_medium.hlsl";});
    assert(Medium!=EffectSurface::Surfaces.end());
    float Period=Medium->Ribbons[0];
    if(Exclusion){
        // The temporary profile marks only the wall. The loader must include
        // its medium and every VisEffect, including all generator attachments.
        for(auto const& S:EffectSurface::Surfaces)assert(S.BenchmarkSkipExclusion);
    }
    // Keep every layer visible in both versions. Move the far threshold
    // beyond the camera range to retain the full mesh and shader detail.
    struct Range { float Start, End; };
    std::vector<Range> Ranges;
    if(Lod)for(auto const& S:EffectSurface::Surfaces){
        assert(!S.BenchmarkSkipExclusion && S.DistanceLod[1]>0);
        Ranges.push_back({S.DistanceLod[0],S.DistanceLod[1]});
    }
    std::ofstream Table(Output+"/pairs.csv");
    Table<<"view,pair,first,on_ms,off_ms,delta_ms";
    if(Lod && Prometheus)Table<<",generators_on_ms,generators_off_ms";
    Table<<"\n";
    int Views=Lod?4:Exclusion?5:3;
    for(int View=0;View<Views;View++){
        Vec Eye=Prometheus?ApproachEye(4800):Vec(0,.27f,-.96286f)*4800;
        int Mask=255|ShowShip;
        const char* Name="station";
        if(Lod){
            float const Distance[]={1600,4800,6500,7500};
            const char* const Names[]={"near_1600","station_4800","battle_6500","approach_7500"};
            Name=Names[View];
            Eye=Prometheus?ApproachEye(Distance[View]):Vec(0,.27f,-.96286f)*Distance[View];
        }else if(View==1){
            Name="fleet";
            Eye=AssaultCentre+Vec(0,200,-2100);
            Mask|=ShowAssault;
        }else if(View==2){
            Name="deck";
            Eye=OrbitEye(.5f);
            Mask|=Deck;
        }else if(View==3){
            Name="core";
            Eye=Vec(0,0,-200);
        }else if(View==4){
            Name="outside";
            Eye=Vec(0,0,-14000);
        }
        std::vector<double> On,Off,Delta;
        for(int I=0;I<76;I++){
            Timing::Now=6.+I/130.;
            double Ms[2]={};
            double Loops[2]={};
            for(int Pass=0;Pass<2;Pass++){
                int Lit=(I+Pass)%2;
                if(Lod){
                    for(size_t J=0;J<Ranges.size();++J){
                        auto& S=EffectSurface::Surfaces[J];
                        S.DistanceLod[0]=Lit?Ranges[J].Start:Camera.GetZFar();
                        S.DistanceLod[1]=Lit?Ranges[J].End:Camera.GetZFar()+1;
                    }
                }else if(Exclusion){
                    for(auto& S:EffectSurface::Surfaces)S.BenchmarkSkipExclusion=!Lit;
                }else Medium->Ribbons[0]=Lit?(Prometheus?1200.f:1440.f):0.f;
                unsigned Binds=GPU.Binds;
                int Copies=CaptureTest.Copies;
                Index=0;
                CHECK(Disjoint->Issue(D3DISSUE_BEGIN));
                Render(Eye,Mask);
                assert(Index==13);
                CHECK(Disjoint->Issue(D3DISSUE_END));
                CHECK(Freq->Issue(D3DISSUE_END));
                if(Exclusion){
                    assert((Local.Wall[3]>0)==(View!=4));
                    // Object fade stays active. Only the outside view adds
                    // two pairs of cloud march/composite programs.
                    unsigned Background=View==4?5:1;
                    if(!Lit){
                        assert(GPU.Binds-Binds==Background);
                        assert(CaptureTest.Copies==Copies);
                    }else{
                        assert(GPU.Binds-Binds>Background);
                        if(View==3 && !Prometheus)assert(CaptureTest.Copies==Copies+1);
                    }
                }
                UINT64 Hz=ResultOf<UINT64>(Freq);
                BOOL Bad=ResultOf<BOOL>(Disjoint);
                // The wall runs before and after the station. Include both
                // passes and any queued refraction when comparing exclusions.
                UINT64 Begin=ResultOf<UINT64>(Stamp[Test==Comparison::Lighting?9:0]);
                UINT64 End=ResultOf<UINT64>(Stamp[Test==Comparison::Lighting?10:12]);
                if(!Bad && Hz && End>Begin)Ms[Lit]=(End-Begin)*1000./Hz;
#ifdef PORTAL_DISTANCE_LOD
                if(Prometheus && Ms[Lit]){
                    UINT64 A=ResultOf<UINT64>(GeneratorStart);
                    UINT64 B=ResultOf<UINT64>(Stamp[11]);
                    assert(A>=Begin && B>=A && B<=End);
                    Loops[Lit]=(B-A)*1000./Hz;
                }
#endif
            }
            if(I<12 || !Ms[0] || !Ms[1])continue;
            On.push_back(Ms[1]);
            Off.push_back(Ms[0]);
            Delta.push_back(Ms[1]-Ms[0]);
            Table<<Name<<","<<I<<","<<(I%2?"on":"off")<<","<<Ms[1]<<","<<Ms[0]<<","<<Delta.back();
            if(Lod && Prometheus)Table<<","<<Loops[1]<<","<<Loops[0];
            Table<<"\n";
        }
        auto Median=[](std::vector<double>& Values){
            assert(Values.size()>=48);
            std::sort(Values.begin(),Values.end());
            return (Values[(Values.size()-1)/2]+Values[Values.size()/2])*.5;
        };
        printf("%s %zu pairs, on %.4f ms off %.4f ms paired delta %.4f ms\n",
               Name,On.size(),Median(On),Median(Off),Median(Delta));
    }
    Medium->Ribbons[0]=Period;
    for(size_t J=0;J<Ranges.size();++J){
        EffectSurface::Surfaces[J].DistanceLod[0]=Ranges[J].Start;
        EffectSurface::Surfaces[J].DistanceLod[1]=Ranges[J].End;
    }
    assert(Table.good());
}

void MeasurePortal(){
    // Upload once. DrawPrimitiveUP would stall the queue on the CPU copy
    // of every station vertex and charge that pause against the GPU budget.
    unsigned Bytes=unsigned(Base.size()*sizeof(Vertex3D));
    CHECK(Device->CreateVertexBuffer(Bytes,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&StaticStation,nullptr));
    void* Data;
    CHECK(StaticStation->Lock(0,0,&Data,0));
    memcpy(Data,Base.data(),Bytes);
    CHECK(StaticStation->Unlock());
    IDirect3DQuery9 *Freq,*Disjoint;
    CHECK(Device->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&Freq));
    CHECK(Device->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&Disjoint));
    for(auto& Q:Stamp)CHECK(Device->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&Q));
#if defined(PORTAL_DISTANCE_LOD)
    if(Prometheus)CHECK(Device->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&GeneratorStart));
    MeasurePairs(Freq,Disjoint,Comparison::DistanceLod);
    if(Prometheus)GeneratorStart->Release();
#elif defined(PORTAL_EXCLUSION)
    MeasurePairs(Freq,Disjoint,Comparison::Exclusion);
#elif defined(PORTAL_LIGHTING)
    MeasurePairs(Freq,Disjoint,Comparison::Lighting);
#else
    auto Wall=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
        [](auto const& S){return S.VolumeBoundary;});
    assert(Wall!=EffectSurface::Surfaces.end() && Wall->OpenWall);
    auto* Cache=Wall->OpenWall;
    std::ofstream Table(Output+"/passes.csv");
    const char* Header="direction,distance,scale,sky_wall,sky_clouds,hulls,scene_wall,scene_clouds,fade,medium_funnel,attached,liquid,total,p95,mean_rgb_delta,p99_rgb_delta";
    Table<<Header<<"\n";
    puts(Header);
    std::vector<int> Distances={18000,12000,10000,9200,7500,4800,1600,400,300,120,
                                -9200,-10000,-12000};
    if(Prometheus)
        Distances={18000,12000,10000,8500,8200,7750,7500,7300,7100,7000,6500,4800,1600,
                   -7100,-7750,-8200,-10000,0};
    for(int D : Distances){
        LookingOut=D<0;
        Vec Eye=Vec(0,.27f,-.96286f)*float(D);
        int Mask=255|ShowShip;
        if(Prometheus){
            if(D==0){
                Eye=GeneratorCentre+Vec(251,-86,493);
                Mask=255|FollowGenerator;
            }else Eye=ApproachEye(float(abs(D)));
        }
        std::vector<DWORD> Reference;
        for(bool Fast : {false,true}){
            Wall->OpenWall=Fast ? Cache : nullptr;
            Wall->OpenReady=false;
            std::vector<double> Samples[10];
            for(int I=0;I<36;I++){
                Timing::Now=6.+I/130.;
                Index=0;
                CHECK(Disjoint->Issue(D3DISSUE_BEGIN));
                int Copies=CaptureTest.Copies;
                Render(Eye,Mask);
                assert(Index==13);
                assert(CaptureTest.Copies==Copies+int(!Prometheus && abs(D)<321.24f));
                CHECK(Disjoint->Issue(D3DISSUE_END));
                CHECK(Freq->Issue(D3DISSUE_END));
                UINT64 Hz=ResultOf<UINT64>(Freq);
                BOOL Bad=ResultOf<BOOL>(Disjoint);
                UINT64 T[13];
                for(int J=0;J<Index;J++)T[J]=ResultOf<UINT64>(Stamp[J]);
                if(Bad || !Hz || I<10)continue;
                auto Ms=[&](int K){return (T[K]-T[K-1])*1000./Hz;};
                double Times[]={Ms(1)+Ms(3),Ms(2),Ms(5),Ms(6)+Ms(8),Ms(7),Ms(4)+Ms(9),Ms(10),Ms(11),Ms(12),(T[12]-T[0])*1000./Hz};
                for(int J=0;J<10;J++)Samples[J].push_back(Times[J]);
            }
            auto Image=Pixels();
            if(!Fast)Reference=Image;
            long long Delta=0;
            int Histogram[256]={};
            for(int I=0;I<W*H;I++)for(int K=0;K<3;K++){
                int V=std::abs(int(Image[I]>>(K*8)&255)-int(Reference[I]>>(K*8)&255));
                Delta+=V;
                Histogram[V]++;
            }
            double Mean=Delta/(3.*W*H);
            int Quantile=0,Count=Histogram[0];
            while(Count<.99*3*W*H)Count+=Histogram[++Quantile];
            const char* View=D==0?"generator":LookingOut?"out":"in";
            int Distance=D==0?int(D3DXVec3Length(&Eye)):abs(D);
            float Scale=Fast?Wall->WallResolution:1;
            Table<<View<<","<<Distance<<","<<Scale;
            printf("%s,%d,%.2f",View,Distance,Scale);
            for(auto& A:Samples){
                assert(A.size()>=16);
                std::sort(A.begin(),A.end());
                double Median=A[A.size()/2];
                Table<<","<<Median;
                printf(",%.4f",Median);
            }
            auto& Whole=Samples[9];
            double Tail=Whole[(Whole.size()-1)*95/100];
            Table<<","<<Tail<<","<<Mean<<","<<Quantile<<std::endl;
            printf(",%.4f,%.2f,%d\n",Tail,Mean,Quantile);
        }
    }
#endif
    StaticStation->Release();
    for(auto* Q:Stamp)Q->Release();
    Disjoint->Release();
    Freq->Release();
}
