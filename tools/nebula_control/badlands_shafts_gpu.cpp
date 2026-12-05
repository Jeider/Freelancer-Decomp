#include "RP9ShaderManifest.h"
#include <cassert>
#include <cmath>
#include <algorithm>
#include <fstream>
#include <iterator>

void CheckResult(HRESULT h,int line){if(FAILED(h)){printf("line %d HRESULT %08lx\n",line,h);exit(2);}}
#define Check(h) CheckResult(h,__LINE__)
void Query(IDirect3DQuery9* q,void* out,unsigned size){
    DWORD start=GetTickCount();HRESULT h;
    while((h=q->GetData(out,size,D3DGETDATA_FLUSH))==S_FALSE){assert(GetTickCount()-start<15000);Sleep(0);}Check(h);
}
int main(int argc,char** argv){
    assert(argc==2||argc==4);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    const unsigned W=argc==4?atoi(argv[2]):1360,H=argc==4?atoi(argv[3]):768;
    assert(W>=640&&H>=480);
    HWND window=CreateWindowA("STATIC","Nebula shafts offline",WS_POPUP,0,0,W,H,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3D9* api=Direct3DCreate9(D3D_SDK_VERSION);assert(api);IDirect3DDevice9* d=nullptr;
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=W;pp.BackBufferHeight=H;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    Rp9Startup::DirectoryInclude include(argv[1]);
    std::ifstream source(std::string(argv[1])+"nebula_sun_rays.hlsl",std::ios::binary);
    std::string shaderText((std::istreambuf_iterator<char>(source)),std::istreambuf_iterator<char>());
    assert(!shaderText.empty());
    IDirect3DVertexShader9* vs=nullptr;IDirect3DPixelShader9 *ray=nullptr,*composite=nullptr,*maskShader=nullptr;
    for(int stage=0;stage<4;++stage){
        ID3DXBuffer *code=nullptr,*errors=nullptr;
        HRESULT h=D3DXCompileShader(shaderText.data(),(UINT)shaderText.size(),nullptr,&include,
            stage==0?"VSMain":stage==1?"PSRays":stage==2?"PSComposite":"PSMask",stage==0?"vs_3_0":"ps_3_0",
            D3DXSHADER_OPTIMIZATION_LEVEL3,&code,&errors,nullptr);
        if(errors){puts((char*)errors->GetBufferPointer());errors->Release();}Check(h);
        if(stage==0)Check(d->CreateVertexShader((DWORD*)code->GetBufferPointer(),&vs));
        else Check(d->CreatePixelShader((DWORD*)code->GetBufferPointer(),stage==1?&ray:stage==2?&composite:&maskShader));
        code->Release();
    }
    IDirect3DPixelShader9* oldRay=nullptr;
    std::ifstream baseline("stability_before.hlsl",std::ios::binary);
    if(baseline){
        std::string text((std::istreambuf_iterator<char>(baseline)),std::istreambuf_iterator<char>());
        ID3DXBuffer *code=nullptr,*errors=nullptr;
        HRESULT h=D3DXCompileShader(text.data(),(UINT)text.size(),nullptr,&include,"PSRays","ps_3_0",
            D3DXSHADER_OPTIMIZATION_LEVEL3,&code,&errors,nullptr);
        if(errors){puts((char*)errors->GetBufferPointer());errors->Release();}Check(h);
        Check(d->CreatePixelShader((DWORD*)code->GetBufferPointer(),&oldRay));code->Release();
    }
    IDirect3DTexture9 *depth=nullptr,*low=nullptr,*maskTexture=nullptr,*objectVisibility=nullptr;
    IDirect3DSurface9 *back=nullptr,*lowSurface=nullptr,*read=nullptr,*maskSurface=nullptr,*maskRead=nullptr;
    Check(d->CreateTexture(W,H,1,0,D3DFMT_R32F,D3DPOOL_MANAGED,&depth,nullptr));
    Check(d->CreateTexture(W,H,1,0,D3DFMT_G32R32F,D3DPOOL_MANAGED,&objectVisibility,nullptr));
    Check(d->GetRenderTarget(0,&back));
    Check(d->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
    Check(d->CreateTexture(W/8,H/8,1,D3DUSAGE_RENDERTARGET,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,&maskTexture,nullptr));
    Check(maskTexture->GetSurfaceLevel(0,&maskSurface));
    Check(d->CreateOffscreenPlainSurface(W/8,H/8,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&maskRead,nullptr));
    Check(d->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));Check(d->SetRenderState(D3DRS_ZENABLE,FALSE));
    Check(d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE));Check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    Check(d->SetRenderState(D3DRS_LIGHTING,FALSE));
    for(unsigned s=0;s<3;++s){
        Check(d->SetSamplerState(s,D3DSAMP_MINFILTER,s==1?D3DTEXF_LINEAR:D3DTEXF_POINT));
        Check(d->SetSamplerState(s,D3DSAMP_MAGFILTER,s==1?D3DTEXF_LINEAR:D3DTEXF_POINT));
        Check(d->SetSamplerState(s,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP));
        Check(d->SetSamplerState(s,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP));
    }
    auto setDepth=[&](int mode,int shift=0){
        D3DLOCKED_RECT lock;Check(depth->LockRect(0,&lock,nullptr,0));
        for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
            float u=(x+.5f)/W,v=(y+.5f)/H,z=1;
            bool rock=u>.60f&&u<.63f&&v>.44f&&v<.56f;
            if(mode==2)rock=u>.60f&&u<.63f&&v>.62f&&v<.74f;
            if(mode==7)rock=std::abs(float(x)-W*.5f-shift)<3&&v>.3f&&v<.7f;
            if(mode==8||mode==9){
                rock=u>.51f&&u<.55f&&v>.44f&&v<.56f;
                if(mode==9)rock=rock||(u>.56f&&u<.63f&&v>.44f&&v<.56f);
            }
            if(mode==4||mode==6){
                // Many thin upright opaque rocks, including small far-decoration silhouettes.
                unsigned col=x/77,row=y/99;
                rock=(x%77)<(8+(row*13+col*7)%17)&&(y%99)>(col*13)%30&&(y%99)<75;
            }
            if(mode&&rock)z=mode==3?.85f:.3f;
            // Foreground cockpit partition must never be treated as cleared sky.
            if(mode==5&&rock)z=.95f;
            if(mode==6||mode>=10){
                // Same ordered coverage as asteroid_simple.hlsl, including shifted screen phase.
                unsigned px=x+(mode>=10&&mode%2?3:0),py=y+(mode>=10&&mode%2?5:0);
                auto level=[](unsigned a,unsigned b){return 2*(a^b)+b;};
                unsigned threshold=16*level(px&1,py&1)+4*level((px>>1)&1,(py>>1)&1)+level((px>>2)&1,(py>>2)&1);
                unsigned coverage=mode>=10?(4u<<((mode-10)/2)):32u;
                if(mode>=10)z=threshold<coverage?.3f:1.f;
                else if(threshold>=coverage)z=1;
            }
            ((float*)((char*)lock.pBits+y*lock.Pitch))[x]=z;
        }Check(depth->UnlockRect(0));
    };
    struct V{float x,y,z,u,v;};
    auto quad=[&](unsigned width,unsigned height){
        float dx=1.f/width,dy=1.f/height;
        V v[4]={{-1-dx,1+dy,0,0,0},{1-dx,1+dy,0,1,0},{-1-dx,-1+dy,0,0,1},{1-dx,-1+dy,0,1,1}};
        Check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,v,sizeof(V)));
    };
    float c[16]={.5f,.5f,.04f,.36f,1,.8f,.3f,float(W)/H,.7f,.9f,48,0,float(W),float(H),1.f/W,1.f/H};
    float objectProjection[4]={1,-1,0,0};
    auto setVisibility=[&](float opacity,float metres){
        D3DLOCKED_RECT lock;Check(objectVisibility->LockRect(0,&lock,nullptr,0));
        for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
            auto* pixel=(float*)((char*)lock.pBits+y*lock.Pitch)+2*x;
            pixel[0]=opacity;pixel[1]=metres;
        }Check(objectVisibility->UnlockRect(0));
    };
    unsigned lw=0,lh=0;
    auto draw=[&](){
        Check(d->SetTexture(1,nullptr));Check(d->SetRenderTarget(0,maskSurface));
        Check(d->SetVertexShader(vs));Check(d->SetPixelShader(maskShader));Check(d->SetPixelShaderConstantF(0,c,4));
        Check(d->SetPixelShaderConstantF(4,objectProjection,1));Check(d->SetTexture(2,objectVisibility));
        Check(d->SetTexture(0,depth));Check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE));quad(W/8,H/8);
        Check(d->SetRenderTarget(0,lowSurface));Check(d->SetPixelShader(ray));Check(d->SetTexture(1,maskTexture));quad(lw,lh);
        Check(d->SetRenderTarget(0,back));Check(d->SetPixelShader(composite));Check(d->SetTexture(1,low));
        Check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE));Check(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE));
        Check(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_ONE));Check(d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD));quad(W,H);
    };
    auto pixels=[&](){
        Check(d->SetRenderTarget(0,back));Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0,1,0));
        Check(d->BeginScene());draw();Check(d->EndScene());Check(d->GetRenderTargetData(back,read));
        D3DLOCKED_RECT lock;Check(read->LockRect(&lock,nullptr,D3DLOCK_READONLY));std::vector<DWORD> rgb(W*H);
        for(unsigned y=0;y<H;++y)memcpy(&rgb[y*W],(char*)lock.pBits+y*lock.Pitch,W*4);
        Check(read->UnlockRect());return rgb;
    };
    auto red=[&](std::vector<DWORD> const& rgb,float u,float v){return (rgb[unsigned(v*H)*W+unsigned(u*W)]>>16)&255;};
    IDirect3DQuery9 *start,*end,*frequency,*disjoint;
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&start));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));
    Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&frequency));Check(d->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&disjoint));
    double peak[2]={};FILE* timings=fopen("timings.csv","wb");assert(timings);
    fprintf(timings,"quality,radius,mask,median_ms,p95_ms\n");
    for(int quality=2;quality<=3;++quality){
        if(lowSurface)lowSurface->Release();if(low)low->Release();
        lw=unsigned(W*(quality==3?.33f:.25f));lh=unsigned(H*(quality==3?.33f:.25f));c[10]=quality==3?48.f:32.f;
        Check(d->SetTexture(1,nullptr));
        Check(d->CreateTexture(lw,lh,1,D3DUSAGE_RENDERTARGET,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,&low,nullptr));
        Check(low->GetSurfaceLevel(0,&lowSurface));
        // Check an away-from-source streak, moving blocker, rear planet and full-res opaque masking.
        setDepth(0);auto clear=pixels();
        // No annular hole: a clear source has a continuous, decreasing envelope.
        assert(red(clear,.5f,.5f)>=red(clear,.52f,.5f));
        assert(red(clear,.52f,.5f)>=red(clear,.56f,.5f));
        setDepth(1);auto blocked=pixels();
        assert(red(blocked,.615f,.5f)==0);
        // Use the brighter part of the streak: the outer tail has only a few RGBA8 levels.
        assert(red(blocked,.66f,.5f)<red(clear,.66f,.5f)*.8f);
        assert(std::abs(int(red(blocked,.53f,.5f))-int(red(clear,.53f,.5f)))<=1);
        char path[80];sprintf(path,"shafts_q%d.png",quality);Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,back,nullptr,nullptr));
        setDepth(2);auto moved=pixels();assert(red(moved,.70f,.5f)>=red(clear,.70f,.5f)-1);
        setDepth(3);auto rear=pixels();assert(red(rear,.70f,.5f)==red(clear,.70f,.5f));
        setDepth(5);auto cockpit=pixels();assert(red(cockpit,.615f,.5f)==0);
        // More intervening silhouettes deepen the streak, but leave the diffuse
        // background glow. Solid foreground pixels must still remain dark.
        setDepth(8);auto oneLayer=pixels();
        setDepth(9);auto twoLayers=pixels();
        assert(red(twoLayers,.66f,.5f)<red(oneLayer,.66f,.5f));
        assert(red(oneLayer,.66f,.5f)<red(clear,.66f,.5f));
        assert(red(twoLayers,.66f,.5f)>=red(clear,.66f,.5f)*.4f);
        assert(red(twoLayers,.53f,.5f)==0&&red(twoLayers,.59f,.5f)==0);
        // A disappearing model still writes opaque depth. Its shadow must fade
        // with its actual visibility, rather than switch on at first submission.
        setDepth(1);objectProjection[2]=1;
        auto energy=[&](std::vector<DWORD> const& image){double sum=0;
            for(unsigned y=unsigned(H*.44f);y<unsigned(H*.56f);++y)
                for(unsigned x=unsigned(W*.64f);x<unsigned(W*.78f);++x)sum+=(image[y*W+x]>>16)&255;
            return sum;
        };
        double previous=energy(clear),maxStep=0;
        for(int step=0;step<=20;++step){
            setVisibility(step/20.f,1.f/.7f);auto frame=pixels();double current=energy(frame);
            assert(current<=previous+1);
            if(step==0)assert(current==energy(clear));
            if(step==20)assert(current==energy(blocked));
            maxStep=std::max(maxStep,(previous-current)/energy(clear));previous=current;
        }
        assert(maxStep<.04);
        setVisibility(0,2);assert(pixels()==blocked); // stale mask behind another surface
        setVisibility(0,1.f/.7f);objectProjection[2]=0;
        assert(pixels()==blocked); // negative control: old path ignores hidden opacity
        printf("Q%d fog visibility: 21 monotonic shadow steps, max change %.6f; hidden shadow gone, stale mask rejected\n",quality,maxStep);
        // Move a narrow foreground rock across the source, one pixel per frame.
        // Read a background region, excluding the moving silhouette itself.
        double change[2]={},minimum[2]={1,1};
        IDirect3DPixelShader9* currentRay=ray;
        for(int variant=0;variant<(oldRay?2:1);++variant){
            if(variant)ray=oldRay;
            setDepth(0);auto reference=pixels();
            std::vector<DWORD> previous;
            double full=0;
            for(unsigned y=unsigned(H*.4f);y<unsigned(H*.6f);++y)
                for(unsigned x=unsigned(W*.6f);x<unsigned(W*.85f);++x)full+=(reference[y*W+x]>>16)&255;
            assert(full>0);
            for(int shift=-20;shift<=20;++shift){
                setDepth(7,shift);auto frame=pixels();double energy=0,delta=0;
                for(unsigned y=unsigned(H*.4f);y<unsigned(H*.6f);++y)
                    for(unsigned x=unsigned(W*.6f);x<unsigned(W*.85f);++x){
                        int value=(frame[y*W+x]>>16)&255;energy+=value;
                        if(!previous.empty())delta+=std::abs(value-int((previous[y*W+x]>>16)&255));
                    }
                change[variant]=std::max(change[variant],delta/full);
                minimum[variant]=std::min(minimum[variant],energy/full);
                previous.swap(frame);
            }
        }
        ray=currentRay;
        printf("Q%d motion: max frame change %.6f (before %.6f), minimum light %.6f (before %.6f)\n",
            quality,change[0],change[1],minimum[0],minimum[1]);
        assert(change[0]<.05&&minimum[0]>.7);
        if(oldRay)assert(change[0]<change[1]*.5);
        // Uniform dither must become uniform coverage, regardless of pixel phase.
        // Otherwise radial integration magnifies the tiny ordered grid into a large moire.
        for(int mode=10;mode<18;++mode){
            setDepth(mode);pixels();Check(d->GetRenderTargetData(maskSurface,maskRead));
            D3DLOCKED_RECT lock;Check(maskRead->LockRect(&lock,nullptr,D3DLOCK_READONLY));
            float expected=255.f*(1.f-float(4u<<((mode-10)/2))/64.f);
            for(unsigned y=0;y<H/8;++y)for(unsigned x=0;x<W/8;++x){
                float dx=((x+.5f)/(W/8)-c[0])*c[7],dy=(y+.5f)/(H/8)-c[1];
                if(std::sqrt(dx*dx+dy*dy)>.35f+3*c[2])continue;
                unsigned value=(((DWORD*)((char*)lock.pBits+y*lock.Pitch))[x]>>16)&255;
                assert(std::abs(float(value)-expected)<=1.f);
            }Check(maskRead->UnlockRect());
        }
        // Every source colour is passed through linearly; no purple or invented neutral core.
        setDepth(0);c[4]=0;c[5]=.8f;c[6]=0;auto green=pixels();
        assert(red(green,.56f,.5f)==0&&((green[(H/2)*W+unsigned(.56f*W)]>>8)&255)>0);c[4]=1;c[6]=.3f;
        for(float radius:{.012f,.04f,.12f})for(int mask:{0,1,4,6,100}){
            c[2]=radius;
            objectProjection[2]=mask==100?1.f:0.f;
            if(mask==100)setVisibility(.25f,1.f/.7f);
            setDepth(mask==100?4:mask);std::vector<double> times;
            for(int frame=0;frame<48;++frame){
                Check(d->BeginScene());Check(disjoint->Issue(D3DISSUE_BEGIN));Check(start->Issue(D3DISSUE_END));draw();
                Check(end->Issue(D3DISSUE_END));Check(disjoint->Issue(D3DISSUE_END));Check(frequency->Issue(D3DISSUE_END));Check(d->EndScene());
                UINT64 a,b,hz;BOOL bad;Query(end,&b,8);Query(start,&a,8);Query(frequency,&hz,8);Query(disjoint,&bad,4);
                if(frame>=8&&!bad&&hz)times.push_back(double(b-a)*1000/hz);
            }
            assert(times.size()>30);std::sort(times.begin(),times.end());double median=times[times.size()/2];
            peak[quality-2]=std::max(peak[quality-2],median);
            printf("Q%d radius %.3f mask%d: %.6f ms p95 %.6f\n",quality,radius,mask,median,times[(times.size()-1)*95/100]);
            fprintf(timings,"%d,%.3f,%d,%.9f,%.9f\n",quality,radius,mask,median,times[(times.size()-1)*95/100]);
        }
        c[2]=.04f;objectProjection[2]=0;
        setDepth(4);pixels();sprintf(path,"field_q%d.png",quality);Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,back,nullptr,nullptr));
        setDepth(6);pixels();sprintf(path,"dither_q%d.png",quality);Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,back,nullptr,nullptr));
    }
    fclose(timings);FILE* report=fopen("gpu.json","wb");assert(report);
    fprintf(report,"{\"medium_ms\":%.9f,\"high_ms\":%.9f}\n",peak[0],peak[1]);fclose(report);
    puts("PASS actual shaders: silhouette casts away from sun, follows moving blocker, ignores rear planet, masks foreground/cockpit, preserves source hue; Bayer coverage phase invariant; both quality levels");
}
