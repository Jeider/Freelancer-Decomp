// Same-frame reuse must leave the entire FP16 volume unchanged, including
// the alpha channel consumed by the depth-aware composite.
{
    unsigned variants=0;
    for(auto const& job:jobs) {
        if(strcmp(job.Entry,"PSRaymarch") || job.Name.find("nebula_")!=0) continue;
        std::vector<unsigned char> code;
        std::string message;
        bool hit=false;
        HRESULT result=Rp9Startup::Compile(job,argv[2],code,message,hit);
        if(FAILED(result)) printf("%s: %s\n",job.Name.c_str(),message.c_str());
        Check(result);
        IDirect3DPixelShader9* shader=nullptr;
        Check(d->CreatePixelShader((DWORD*)code.data(),&shader));
        shader->Release();
        ++variants;
    }
    Require(variants>=6,"all nebula shader variants");
    printf("PASS %u production raymarch shaders on D3D9\n",variants);

    IDirect3DTexture9* sky=nullptr;
    Check(d->CreateTexture(W,H,1,0,D3DFMT_R32F,D3DPOOL_MANAGED,&sky,nullptr));
    auto depthPattern=[&](IDirect3DTexture9* surface,unsigned percent) {
        D3DLOCKED_RECT lock;
        Check(surface->LockRect(0,&lock,nullptr,0));
        for(unsigned y=0;y<H;++y) {
            float* row=(float*)((char*)lock.pBits+y*lock.Pitch);
            for(unsigned x=0;x<W;++x) {
                bool object=(x+17*(y/80))%100<percent;
                float z=800.f+float((x/100+y/80)%6)*950.f;
                row[x]=object?c[0][0]+c[0][1]/z:1.f;
            }
        }
        Check(surface->UnlockRect(0));
    };
    depthPattern(sky,0);
    auto renderPair=[&](bool reuse) {
        Check(d->SetTexture(0,sky));
        pass(true);pass(false);
        Check(d->SetTexture(0,depth));
        c[6][3]=reuse?-1.f:0.f;
        pass(true);pass(false);
        c[6][3]=0;
    };
    IDirect3DQuery9 *begin=nullptr,*end=nullptr,*freq=nullptr,*disjoint=nullptr;
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&begin));
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&freq));
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&disjoint));
    for(unsigned percent:{0u,15u,50u}) {
        depthPattern(depth,percent);
        Check(d->BeginScene());renderPair(false);Check(d->EndScene());
        auto reference=rawVolume();
        Check(d->BeginScene());renderPair(true);Check(d->EndScene());
        Require(reference==rawVolume(),"sky reuse matches complete FP16 march");
        std::vector<double> times[2];
        for(int frame=0;frame<48;++frame) {
            bool reuse=(frame%2)!=0;
            Check(d->BeginScene());
            Check(disjoint->Issue(D3DISSUE_BEGIN));
            Check(begin->Issue(D3DISSUE_END));
            renderPair(reuse);
            Check(end->Issue(D3DISSUE_END));
            Check(disjoint->Issue(D3DISSUE_END));
            Check(freq->Issue(D3DISSUE_END));
            Check(d->EndScene());
            UINT64 a,b,hz;BOOL bad;
            Query(end,&b,8);Query(begin,&a,8);Query(freq,&hz,8);Query(disjoint,&bad,4);
            if(!bad && hz && frame>=8)times[reuse].push_back((b-a)*1000./hz);
        }
        for(auto& run:times) {
            Require(!run.empty(),"GPU timestamps");
            std::sort(run.begin(),run.end());
        }
        printf("PASS identical FP16, %u%% geometry, two marches and composites: full %.4f ms, reuse %.4f ms (median)\n",
            percent,times[0][times[0].size()/2],times[1][times[1].size()/2]);
    }
    begin->Release();end->Release();freq->Release();disjoint->Release();sky->Release();

    // One-pixel structure wholly missed by the reduced depth samples. Use
    // known constant transmission over 10 km in a 40 km test sphere.
    auto clearTarget=[&](IDirect3DSurface9* rt,unsigned width,unsigned height,DWORD colour) {
        Check(d->SetTexture(1,nullptr));
        Check(d->SetRenderTarget(0,rt));
        D3DVIEWPORT9 vp={0,0,width,height,0,1};
        Check(d->SetViewport(&vp));
        Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,colour,1,0));
    };
    auto centre=[&]() {
        clearTarget(back,W,H,0xffffffff);
        Check(d->BeginScene());pass(false);Check(d->EndScene());
        return double(readPixels()[H/2*W+W/2]&255)/255.;
    };
    float saved[112][4];memcpy(saved,c,sizeof(c));
    depthPattern(depth,0);
    D3DLOCKED_RECT lock;
    Check(depth->LockRect(0,&lock,nullptr,0));
    ((float*)((char*)lock.pBits+H/2*lock.Pitch))[W/2]=c[0][0]+c[0][1]/7400;
    Check(depth->UnlockRect(0));
    c[10][1]=10000;c[17][3]=0;
    clearTarget(low,LW,LH,0x20000000);
    double finite=centre();
    c[17][3]=1;
    double tail=centre();
    Require(std::abs(finite-pow(32./255.,.74))<.012,"thin detail uses actual march cap");
    Require(tail>finite+.2,"extended tail remains distinct");
    printf("PASS subpixel surface at 7400 m: finite %.4f, extended %.4f\n",finite,tail);
    memcpy(c,saved,sizeof(c));

    // Tau-31, Edge. No spawn mask, material fog or light. Isolate the layer
    // using an empty ray, then check a ray already covered by dense gas.
    objectLayer[0]=200;
    objectLayer[1]=1.f/2500;
    objectColour[0]=30.f/255;
    objectColour[1]=55.f/255;
    objectColour[2]=40.f/255;
    clearTarget(low,LW,LH,0xff000000);
    for (float density : {0.f, .25f, 1.f}) {
        objectLayer[2]=density;
        double last=1;
        for (float distance : {50.f,200.f,600.f,1200.f,1900.f,5000.f}) {
            setDepth(distance,false);
            double blue=centre();
            float t=Clamp((distance-200)/1625,0,1);
            double opacity=.48*density*t*t*(3-2*t);
            Require(std::abs(blue-(1-opacity*(1-40./255)))<.006,"surface layer follows distance and local gas");
            Require(blue<=last+.004,"smooth monotone hull coverage");
            last=blue;
        }
        printf("PASS Edge, density %.2f: hull at 50-5000 m, final blue %.4f\n",density,last);
    }
    depthPattern(depth,0);
    Require(centre()==1,"no film on sky");
    setDepth(1900,false);
    clearTarget(low,LW,LH,0x40000000);
    double covered=centre();
    objectLayer[2]=0;
    Require(centre()==covered,"no second layer over dense gas");
    memset(objectColour,0,sizeof(objectColour));
    memset(objectLayer,0,sizeof(objectLayer));

    // Move the camera across the clear core toward the centre of om15_02.
    // Compare the analytical interval to the same medium marched in full.
    c[35][0]=1;c[37][3]=5;c[45][0]=c[53][1]=c[61][2]=1.f/4000;
    c[45][3]=FixtureExclusionScale-1;c[53][3]=4005;
    for(float distance:{3200.f,3100.f,3000.f,2880.f,2560.f,2000.f}) {
        c[37][2]=-distance;
        setDepth(distance,false);
        c[108][2]=c[108][3]=0;
        Check(d->BeginScene());pass(true);Check(d->EndScene());
        double marched=centre();
        float w=Clamp((3200-distance)/640.f,0,1);
        w=w*w*(3-2*w);
        c[108][2]=-distance*w;c[108][3]=3200*3200*w*w;
        Check(d->BeginScene());pass(true);Check(d->EndScene());
        double skipped=centre();
        Require(std::abs(marched-skipped)<.009,"exclusion skip agrees with full march");
        printf("PASS clear core %.0f m: full %.4f, skip %.4f\n",distance,marched,skipped);
    }
    memcpy(c,saved,sizeof(c));
}
