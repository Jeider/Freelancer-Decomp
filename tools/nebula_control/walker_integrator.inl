    // Alternate original and candidate on one device, including the sky reuse pass.
    IDirect3DPixelShader9* marched[2]={ps,nullptr};
    IDirect3DPixelShader9* combined[2]={composite,nullptr};
    jobs.clear();
    Require(Rp9Startup::Build(argv[4],jobs,err),"candidate manifest");
    for (const auto& job:jobs) {
        if (job.Profile[0]!='p' || (job.Name!="nebula_volume_four.hlsl" && job.Name!="nebula_composite.hlsl"))
            continue;
        std::vector<unsigned char> code;
        std::string message;
        bool hit=false;
        HRESULT result=Rp9Startup::Compile(job,argv[4],code,message,hit);
        if (!message.empty()) puts(message.c_str());
        Check(result);
        Check(d->CreatePixelShader((DWORD*)code.data(),job.Name=="nebula_volume_four.hlsl"?&marched[1]:&combined[1]));
    }
    Require(marched[1] && combined[1],"candidate shaders");
    D3DSURFACE_DESC desc;
    Check(back->GetDesc(&desc));
    IDirect3DSurface9* screen=nullptr;
    Check(d->CreateOffscreenPlainSurface(W,H,desc.Format,D3DPOOL_SYSTEMMEM,&screen,nullptr));
    auto finalPixels=[&]() {
        Check(d->GetRenderTargetData(back,screen));
        D3DLOCKED_RECT lock;
        Check(screen->LockRect(&lock,nullptr,D3DLOCK_READONLY));
        std::vector<unsigned char> data(W*H*4);
        for(unsigned y=0;y<H;++y)
            memcpy(data.data()+y*W*4,(char*)lock.pBits+y*lock.Pitch,W*4);
        Check(screen->UnlockRect());
        return data;
    };
    auto selectPass=[&](int variant) {
        ps=marched[variant];
        composite=combined[variant];
        Check(d->SetRenderTarget(0,back));
        D3DVIEWPORT9 vp={0,0,W,H,0,1};
        Check(d->SetViewport(&vp));
        Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff5a3621,1,0));
    };
    FILE* stream=fopen(argv[1],"rb");
    Require(stream!=nullptr,"capture");
    int camera=0;
    while (fread(c,sizeof(c),1,stream)==1) {
        Require(fread(p,sizeof(p),1,stream)==1,"composite constants");
        for(unsigned percent:{0u,15u,50u}) {
            depthPattern(depth,percent);
            std::vector<unsigned char> ref,display;
            for(int i=0;i<2;++i) {
                selectPass(i);
                Check(d->BeginScene());renderPair(true);Check(d->EndScene());
                if(i==0) {
                    ref=rawVolume();
                    display=finalPixels();
                    bool varied=false;
                    for(size_t j=4;j<display.size();++j)
                        if(display[j]!=display[j%4]) {varied=true;break;}
                    Require(varied,"empty frame");
                    continue;
                }
                auto fp16=rawVolume(), pixels=finalPixels();
                unsigned different=0, changed=0, peak=0;
                for(size_t j=0;j<ref.size();j+=2) {
                    int oldValue=ref[j]+256*ref[j+1], newValue=fp16[j]+256*fp16[j+1];
                    Require(abs(oldValue-newValue)<=1,"volume changed by more than one FP16 step");
                    different+=(oldValue!=newValue);
                }
                for(size_t j=0;j<display.size();++j) {
                    unsigned delta=abs(int(display[j])-int(pixels[j]));
                    changed+=delta!=0;
                    peak=std::max(peak,delta);
                }
                printf("diff %d %u %u %u %u\n",camera,percent,different,changed,peak);
            }
            if(camera>=2)continue;
            // Separate single full-screen march, composite and actual two-pass sum.
            int first=percent?2:0;
#ifdef MEASURE_LINES_SHADOWS
            // Mode -1 isolates the cost of the original shader's four shadow lookups.
            if(!percent)first=-1;
#endif
            float weights[4];
            for(int s=0;s<4;++s)weights[s]=c[29+s][1];
            for(int mode=first;mode<=2;++mode) {
                std::vector<double> times[2];
                for(int n=0;n<96;++n) {
                    int i=(n^(n>>1))&1;
                    if(mode==-1)
                        for(int s=0;s<4;++s)c[29+s][1]=i?0.f:weights[s];
                    selectPass(mode==-1?0:i);
                    Check(d->SetTexture(0,sky));
                    Check(d->BeginScene());
                    Check(disjoint->Issue(D3DISSUE_BEGIN));
                    Check(begin->Issue(D3DISSUE_END));
                    if(mode==2)renderPair(true);
                    else pass(mode<=0);
                    Check(end->Issue(D3DISSUE_END));
                    Check(disjoint->Issue(D3DISSUE_END));
                    Check(freq->Issue(D3DISSUE_END));
                    Check(d->EndScene());
                    UINT64 a,b,hz;BOOL bad;
                    Query(end,&b,8);Query(begin,&a,8);Query(freq,&hz,8);Query(disjoint,&bad,4);
                    if(!bad && hz && n>=16)times[i].push_back((b-a)*1000./hz);
                }
                for(int s=0;s<4;++s)c[29+s][1]=weights[s];
                printf("%s %d %u %d",mode==-1?"shadows":"time",camera,percent,mode);
                for(auto& run:times) {
                    Require(!run.empty(),"timestamps");
                    std::sort(run.begin(),run.end());
                    printf(" %.6f %.6f",run[run.size()/4],run[run.size()/2]);
                }
                puts("");
            }
        }
        ++camera;
    }
    fclose(stream);
    return 0;
}
