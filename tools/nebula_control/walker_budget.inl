    for(int view=0;view<2;++view) {
        Require(fread(c,sizeof(c),1,stream)==1 && fread(p,sizeof(p),1,stream)==1,"camera");
        bool reuse=c[6][3]<0;
        c[6][3]=0;
        selectPass(view==0?1:0);
        for(unsigned cover:{0u,15u,50u}) {
            depthPattern(depth,cover);
            std::vector<double> times;
            for(int i=0;i<48;++i) {
                Check(d->BeginScene());
                Check(disjoint->Issue(D3DISSUE_BEGIN));
                Check(begin->Issue(D3DISSUE_END));
                if(reuse)renderPair(true);
                else {
                    Check(d->SetTexture(0,depth));
                    pass(true);pass(false);
                }
                Check(end->Issue(D3DISSUE_END));
                Check(disjoint->Issue(D3DISSUE_END));
                Check(freq->Issue(D3DISSUE_END));
                Check(d->EndScene());
                UINT64 a,b,hz;BOOL bad;
                Query(end,&b,8);Query(begin,&a,8);Query(freq,&hz,8);Query(disjoint,&bad,4);
                if(!bad && hz && i>=16)times.push_back((b-a)*1000./hz);
            }
            Require(times.size()>=16,"timestamps");
            std::sort(times.begin(),times.end());
            printf("result %d %u %.3f %.5f\n",view,cover,c[10][0],times[times.size()/2]);
        }
    }

    // Compare the same display pixels along both paths, outside the timing queries.
    FILE* pixels=fopen((std::string(argv[1])+".rgb").c_str(),"wb");
    Require(pixels!=nullptr,"samples");
    int frame=0;
    while(fread(c,sizeof(c),1,stream)==1) {
        Require(fread(p,sizeof(p),1,stream)==1,"flight constants");
        selectPass(c[6][3]<0?1:0);
        c[6][3]=0;
        // A field of moving silhouettes and two-pixel trusses. The background,
        // foreground and depth edges are all evaluated at the full display size.
        if(frame<12) {
            D3DLOCKED_RECT lock;
            Check(depth->LockRect(0,&lock,nullptr,0));
            for(unsigned y=0;y<H;++y) {
                float* row=(float*)((char*)lock.pBits+y*lock.Pitch);
                for(unsigned x=0;x<W;++x) {
                    int dx=(x+17*(y/80)+frame)%100-50;
                    int dy=y%80-40;
                    float z=800.f+float(((x+17*(y/80)+frame)/100+y/80)%6)*950.f;
                    bool opaque=dx*dx+dy*dy<33*33 || dx>=45 && dx<47;
                    row[x]=opaque?c[0][0]+c[0][1]/z:1.f;
                }
            }
            Check(depth->UnlockRect(0));
        }
        Check(d->SetTexture(0,frame<12?depth:sky));
        Check(d->BeginScene());
        pass(true);pass(false);
        ++frame;
        Check(d->EndScene());
        auto rgb=finalPixels();
        std::vector<unsigned char> samples;
        samples.reserve(W*H/4);
        for(unsigned y=0;y<H;y+=4)
            for(unsigned x=0;x<W;x+=4) {
                unsigned i=(y*W+x)*4;
                for(int channel=0;channel<3;++channel)samples.push_back(rgb[i+channel]);
            }
        Require(fwrite(samples.data(),1,samples.size(),pixels)==samples.size(),"write pixels");
    }
    fclose(pixels);
    fclose(stream);
    return 0;
}
