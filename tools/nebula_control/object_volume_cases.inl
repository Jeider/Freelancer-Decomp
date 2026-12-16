// Included by the production-shader probe after device, pass and readback setup.
// The coloured spheres/depth map are controlled test geometry, not a game capture.
IDirect3DSurface9 *readColor=nullptr,*upload=nullptr;
Check(d->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&readColor,nullptr));
Check(d->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&upload,nullptr));
auto readPixels=[&](){
    Check(d->GetRenderTargetData(back,readColor));D3DLOCKED_RECT l;
    Check(readColor->LockRect(&l,nullptr,D3DLOCK_READONLY));std::vector<DWORD> pixels(W*H);
    for(unsigned y=0;y<H;++y)memcpy(pixels.data()+y*W,(char*)l.pBits+y*l.Pitch,W*4);
    Check(readColor->UnlockRect());return pixels;
};
auto rawVolume=[&](){
    Check(d->GetRenderTargetData(low,read));D3DLOCKED_RECT l;
    Check(read->LockRect(&l,nullptr,D3DLOCK_READONLY));std::vector<unsigned char> pixels(LW*LH*8);
    for(unsigned y=0;y<LH;++y)memcpy(pixels.data()+y*LW*8,(char*)l.pBits+y*l.Pitch,LW*8);
    Check(read->UnlockRect());return pixels;
};
auto pack=[](float const* rgb){DWORD color=0xff000000;
    for(int k=0;k<3;++k)color|=DWORD(Clamp(rgb[k],0,1)*255+.5f)<<(16-8*k);
    return color;
};
#ifdef CHECK_FOREGROUND_FOG
#include "foreground_volume_cases.inl"
#endif
std::vector<unsigned char> mask(W*H);
auto scene=[&](bool legacy){
    D3DLOCKED_RECT dep,col;Check(depth->LockRect(0,&dep,nullptr,0));Check(upload->LockRect(&col,nullptr,0));
    for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
        float z=100000.f,rgb[3]={.035f,.045f,.06f};unsigned char object=0;
        for(unsigned j=0;j<3;++j){
            float dx=(float(x)-W*(.2f+.3f*j))/135.f,dy=(float(y)-H*.5f)/135.f;
            float r2=dx*dx+dy*dy;if(r2>=1)continue;
            float n=sqrtf(1-r2);float distances[]={600,1800,3600};z=distances[j]*(1-.12f*n);
            float light=.2f+.8f*Clamp(-.4f*dx-.5f*dy+.7f*n,0,1);
            bool check=(int((dx+1)*8)+int((dy+1)*8))%2!=0;
            float paint[3]={check?.38f:.12f,check?.35f:.17f,check?.28f:.2f};
            for(int k=0;k<3;++k)rgb[k]=paint[k]*light;
            if(legacy){
                // Existing linear surface fog, including the previous artistic form trial.
                float keep=Clamp((FixtureFogEnd-z)/(FixtureFogEnd-FixtureFogStart),0,1);
                float facing=Clamp((-dy+.35f)/1.35f,0,1),rim=powf(1-n,3)*facing;
                float shape=4*keep*(1-keep),tint=1+shape*(.55f*(2*facing-1)+.12f*rim);
                for(int k=0;k<3;++k)rgb[k]=rgb[k]*keep+FixtureFogRgb[k]*tint*(1-keep);
            }
            object=(unsigned char)(j+1);break;
        }
        mask[y*W+x]=object;
        ((float*)((char*)dep.pBits+y*dep.Pitch))[x]=object?c[0][0]+c[0][1]/z:1.f;
        ((DWORD*)((char*)col.pBits+y*col.Pitch))[x]=pack(rgb);
    }
    Check(depth->UnlockRect(0));Check(upload->UnlockRect());Check(d->UpdateSurface(upload,nullptr,back,nullptr));
    Check(d->BeginScene());pass(true);pass(false);Check(d->EndScene());return readPixels();
};
for(float distance:{50.f,600.f,1800.f,3600.f,10000.f}){
    setDepth(distance,false);Check(d->BeginScene());pass(true);Check(d->EndScene());auto t=transmission();
    printf("Walker profile, depth %.0f: T %.6f, variance %.6f\n",distance,t.first,t.second);
    if(distance==50)Require(t.first>.98,"near object remains clear");
}
// Surface detail at the native fog end must survive according to the existing volume,
// instead of being erased before the volume is composited.
setDepth(FixtureFogEnd+200,false);Check(d->BeginScene());pass(true);Check(d->EndScene());auto surfaceT=transmission();
#ifdef CHECK_FOREGROUND_FOG
// Check the base contrast separately from the foreground adjustment below.
repairDepth=false;
#endif
std::vector<DWORD> black;
for(int white=0;white<2;++white){
    Check(d->SetRenderTarget(0,back));D3DVIEWPORT9 vp={0,0,W,H,0,1};Check(d->SetViewport(&vp));
    Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,white?0xffffffff:0xff000000,1,0));
    Check(d->BeginScene());pass(false);Check(d->EndScene());auto color=readPixels();
    if(!white)black=std::move(color);
    else{double contrast=0;
        for(size_t i=0;i<color.size();++i)for(int s:{0,8,16})contrast+=int((color[i]>>s)&255)-int((black[i]>>s)&255);
        contrast/=W*H*3.*255.;Require(std::abs(contrast-surfaceT.first)<.03,"object contrast matches existing fog transmission");
        Require(contrast>.005,"object detail survives beyond flat-fog boundary");
        printf("PASS surface contrast %.6f, ray transmission %.6f; native pre-fog contrast here is zero\n",contrast,surfaceT.first);
    }
}
#ifdef CHECK_FOREGROUND_FOG
// Measure the final contribution of the material, including depth-aware reconstruction.
// Keep the identical FP16 volume for both draws. A black/white pair subtracts gas light.
auto contrast=[&](bool foreground){
    repairDepth=foreground;
    double sum=0;
    for(int white=0;white<2;++white){
        Check(d->SetRenderTarget(0,back));D3DVIEWPORT9 vp={0,0,W,H,0,1};Check(d->SetViewport(&vp));
        Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,white?0xffffffff:0xff000000,1,0));
        Check(d->BeginScene());pass(false);Check(d->EndScene());auto color=readPixels();
        for(unsigned y=H/4;y<3*H/4;++y)for(unsigned x=W/4;x<3*W/4;++x)
            for(int s:{0,8,16})sum+=(white?1:-1)*int((color[y*W+x]>>s)&255);
    }
    return sum/(W*H*.25*3*255.);
};
for(float distance:{50.f,600.f,1200.f,1800.f,2700.f,3600.f,5000.f}){
    setDepth(distance,false);
    Check(d->BeginScene());pass(true);Check(d->EndScene());
    double before=contrast(false),after=contrast(true);
    printf("Surface %.0f m: contrast %.5f -> %.5f\n",distance,before,after);
    if(distance==50 || distance>=5000)Require(std::abs(before-after)<.00001,"near and far unchanged");
    if(distance>=600 && distance<=1800)Require(after<before-.02 && after>before*.70,"gentle object wrap");
    if(distance>=2700)Require(after>=before*.80,"distant silhouette remains");
}
repairDepth=true;
objectLayer[0]=FixtureFogStart;
objectLayer[1]=1.f/(FixtureFogEnd-FixtureFogStart);
memcpy(objectColour,FixtureFogRgb,sizeof(FixtureFogRgb));
#endif
for(int exclusion=0;exclusion<2;++exclusion){
#ifdef CHECK_FOREGROUND_FOG
    objectLayer[2]=exclusion?FixtureExclusionScale:1.f;
#endif
    float saved[112][4];memcpy(saved,c,sizeof(c));
    if(exclusion){
        // Controlled spherical exclusion; its interior haze multiplier comes from
        // the installed fog_far and exclusion_density_scale. No profile edits.
        c[35][0]=1;c[37][3]=5;c[45][0]=c[53][1]=c[61][2]=1.f/5000;
        c[45][3]=FixtureExclusionScale-1;c[53][3]=5006;
    }
#ifdef COMPARE_INSTALLED_COMPOSITE
    // Keep the material, volume and depth repair identical for the comparison.
    auto candidate=composite;
    composite=originalComposite;
    auto before=scene(false);auto fogBefore=rawVolume();
    composite=candidate;
#else
    auto before=scene(true);auto fogBefore=rawVolume();
#endif
    char path[1024];sprintf_s(path,"%s_before_%d.png",argv[4],exclusion);
    Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,back,nullptr,nullptr));
    auto after=scene(false);auto fogAfter=rawVolume();
    Require(fogBefore==fogAfter,"unchanged volume RGBA for identical geometry");
    unsigned background=0,changed=0;double difference[3]={};unsigned count[3]={};
    for(unsigned i=0;i<W*H;++i){
        if(!mask[i]){Require(before[i]==after[i],"background pixels unchanged");++background;}
        else{changed+=before[i]!=after[i];unsigned j=mask[i]-1;++count[j];
            for(int s:{0,8,16})difference[j]+=abs(int((before[i]>>s)&255)-int((after[i]>>s)&255));}
    }
#ifdef COMPARE_INSTALLED_COMPOSITE
    if(exclusion)Require(difference[1] < 3*count[1],"clear core remains clear at 1800 m");
    else Require(difference[1] > 3*count[1],"foreground changes on the medium-distance surface");
#else
    Require(changed>1000,"surface fog visibly changes object pixels");
#endif
    sprintf_s(path,"%s_after_%d.png",argv[4],exclusion);
    Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,back,nullptr,nullptr));
    Require(scene(false)==after,"stationary frame is deterministic");
#ifdef COMPARE_INSTALLED_COMPOSITE
    if(!exclusion){
        IDirect3DQuery9 *start=nullptr,*end=nullptr,*freq=nullptr,*disjoint=nullptr;
        Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&start));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));
        Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&freq));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&disjoint));
        std::vector<double> times[2];
        for(int frame=0;frame<48;++frame)for(int mode=0;mode<2;++mode){
            composite=mode?candidate:originalComposite;
            Check(d->BeginScene());Check(disjoint->Issue(D3DISSUE_BEGIN));Check(start->Issue(D3DISSUE_END));
            pass(false);
            Check(end->Issue(D3DISSUE_END));Check(disjoint->Issue(D3DISSUE_END));Check(freq->Issue(D3DISSUE_END));Check(d->EndScene());
            UINT64 a,b,hz;BOOL bad;
            Query(end,&b,8);Query(start,&a,8);Query(freq,&hz,8);Query(disjoint,&bad,4);
            if(frame>=16&&!bad&&hz)times[mode].push_back((b-a)*1000./hz);
        }
        for(auto& run:times){Require(run.size()>=16,"composite timestamps");std::sort(run.begin(),run.end());}
        printf("Composite GPU median %.5f -> %.5f ms\n",times[0][times[0].size()/2],times[1][times[1].size()/2]);
        start->Release();end->Release();freq->Release();disjoint->Release();
    }
#endif
    printf("PASS exclusion %d: %u background pixels identical; %u changed object pixels; object RGB differences %.3f / %.3f / %.3f\n",
        exclusion,background,changed,difference[0]/(3*count[0]),difference[1]/(3*count[1]),difference[2]/(3*count[2]));
    memcpy(c,saved,sizeof(c));
}
setDepth(1800,false);Check(d->BeginScene());pass(true);Check(d->EndScene());auto dense=transmission();
c[35][0]=1;c[37][3]=5;c[45][0]=c[53][1]=c[61][2]=1.f/5000;c[45][3]=FixtureExclusionScale-1;c[53][3]=5006;
Check(d->BeginScene());pass(true);Check(d->EndScene());auto clear=transmission();
Require(clear.first>dense.first+.05,"exclusion reduces fog on geometry");
printf("PASS exclusion object transmission %.6f -> %.6f\n",dense.first,clear.first);
#ifdef CHECK_VOLUME_PALETTE
// All pixels at this depth are inside the test core. Test optical depth, not opacity.
auto core=[&](float density) {
    c[45][3]=density-1;
    c[36][3]=density;
    Check(d->BeginScene());pass(true);Check(d->EndScene());
    return rawVolume();
};
auto full=core(1),empty=core(0),quarter=core(.25f);
double total=0;
float peak=0;
for(size_t i=6;i<full.size();i+=8){
    float a,b,z;
    D3DXFloat16To32Array(&a,(D3DXFLOAT16*)&full[i],1);
    D3DXFloat16To32Array(&b,(D3DXFLOAT16*)&quarter[i],1);
    D3DXFloat16To32Array(&z,(D3DXFLOAT16*)&empty[i],1);
    Require(a>0 && a<=1 && z==1.f,"full and empty core");
    peak=std::max(peak,std::abs(b-std::sqrt(std::sqrt(a))));
    total+=b;
}
Require(peak<.004f,"quarter density follows optical depth");
c[35][0]=2;
for(int row:{37,45,53,61})memcpy(c[row+1],c[row],16);
Require(core(.25f)==quarter,"overlap preserves the quarter-density floor");
printf("PASS 25%% density with overlapping cores: T %.6f, max error %.6f\n",total/(LW*LH),peak);
#endif
puts("PASS production volume/composite with Walker fixture. No game launch.");
return 0;
