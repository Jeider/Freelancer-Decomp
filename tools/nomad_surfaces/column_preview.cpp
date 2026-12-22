// Standalone RP9 preview, original mesh on the left and two shader views.
#include "RP9Ex.h"
#include "../../src/include/render/NomadEnergyPolicy.h"
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include <io.h>
#include <fcntl.h>

static void Need(bool ok,const char* label)
{
    if(!ok) { fprintf(stderr,"Failed %s\n",label); exit(2); }
}
static void Check(HRESULT hr)
{
    if(FAILED(hr)) { fprintf(stderr,"D3D error %08lx\n",hr); exit(3); }
}
struct Vertex { float xyz[3],normal[3],uv[6]; };
constexpr int Width=1440,Height=810;

int main(int argc,char** argv)
{
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    _setmode(_fileno(stdout),_O_BINARY);
    const unsigned profile=NomadEnergyProfile("lair_super_energy","toroid3.tga");
    Need(profile==RPSurfaceLairColumn,"column identity");
    Need(!NomadEnergyProfile("other","toroid3.tga") &&
         !NomadEnergyProfile("lair_super_energy","toroid.tga"),"exact material and texture");
    FILE* file=fopen("mesh.bin","rb");
    std::vector<Vertex> vertices(4800);
    Need(file && fread(vertices.data(),sizeof(Vertex),4800,file)==4800,"M08 mesh");
    fclose(file);
    HWND w=CreateWindowA("STATIC","Column",WS_POPUP,0,0,Width,Height,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);
    Need(api!=nullptr,"D3D9");
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE; pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=Width; pp.BackBufferHeight=Height;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.EnableAutoDepthStencil=TRUE; pp.AutoDepthStencilFormat=D3DFMT_D24S8;
    IDirect3DDevice9* d=nullptr;
    Check(api->CreateDevice(0,D3DDEVTYPE_HAL,w,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    auto* p=new FDirectX9();
    p->Device_=d; p->DeviceReady_=1;
    auto* e=p->Ex_;
    e->bNomadEnergyPrepared=true;
    Need(p->ExCompileShaderPair("lair_column.hlsl",&e->LairColumnVs,&e->LairColumnPs),"SM3 compile");
    IDirect3DTexture9* tex=nullptr;
    Check(D3DXCreateTextureFromFileExA(d,"toroid3.dds",D3DX_DEFAULT,D3DX_DEFAULT,D3DX_FROM_FILE,0,
          D3DFMT_UNKNOWN,D3DPOOL_MANAGED,D3DX_DEFAULT,D3DX_DEFAULT,0,nullptr,nullptr,&tex));
    Check(d->SetTexture(0,tex));
    D3DMATERIAL9 m={}; m.Diffuse=m.Ambient={1,1,1,1};
    Check(p->SetMaterial(&m));
    auto rs=[&](D3DRENDERSTATETYPE s,DWORD v) {
        p->RenderStates_.MarkDirty(s,v); Check(d->SetRenderState(s,v));
    };
    auto tss=[&](D3DTEXTURESTAGESTATETYPE s,DWORD v) {
        auto& state=p->DeviceStates_.TextureStates[0][s]; state.Value=v; state.bValid=1;
        Check(d->SetTextureStageState(0,s,v));
    };
    rs(D3DRS_LIGHTING,FALSE); rs(D3DRS_ZENABLE,TRUE); rs(D3DRS_ZWRITEENABLE,TRUE);
    rs(D3DRS_ZFUNC,D3DCMP_LESSEQUAL); rs(D3DRS_CULLMODE,D3DCULL_CCW);
    rs(D3DRS_ALPHABLENDENABLE,FALSE); rs(D3DRS_ALPHATESTENABLE,FALSE);
    rs(D3DRS_FOGENABLE,FALSE); rs(D3DRS_COLORWRITEENABLE,15);
    tss(D3DTSS_TEXCOORDINDEX,0); tss(D3DTSS_TEXTURETRANSFORMFLAGS,D3DTTFF_COUNT2);
    tss(D3DTSS_COLOROP,D3DTOP_SELECTARG1); tss(D3DTSS_COLORARG1,D3DTA_TEXTURE);
    tss(D3DTSS_ALPHAOP,D3DTOP_SELECTARG1); tss(D3DTSS_ALPHAARG1,D3DTA_TEXTURE);
    Check(d->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE));
    for(auto filter:{D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER,D3DSAMP_MIPFILTER})
        Check(d->SetSamplerState(0,filter,D3DTEXF_LINEAR));
    Check(d->SetFVF(0x312)); p->StreamCache_.Fvf=0x312;
    IDirect3DSurface9 *rt=nullptr,*read=nullptr;
    Check(d->GetRenderTarget(0,&rt));
    Check(d->CreateOffscreenPlainSurface(Width,Height,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
    auto draw=[&](float time,float angle,bool enabled) {
        D3DVIEWPORT9 full={0,0,Width,Height,0,1};
        Check(d->SetViewport(&full));
        Check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff080811,1,0));
        Check(d->BeginScene());
        D3DXMATRIX world,view,proj,uv;
        D3DXMatrixIdentity(&world);
        D3DXMatrixIdentity(&uv);
        uv._31=uv._32=time*0.4f;
        Check(d->SetTransform(D3DTS_TEXTURE0,&uv));
        memcpy(p->DeviceStates_.TextureTransforms[0].Values,&uv,64);
        memcpy(p->Transforms_.World.Values,&world,64);
        for(int i=0;i<3;i++) {
            D3DVIEWPORT9 viewport={DWORD(i*480+1),0,478,Height,0,1};
            Check(d->SetViewport(&viewport));
            Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff11111e,1,0));
            float radius=i==2 ? 152.f : 495.f;
            D3DXVECTOR3 eye(radius*sinf(angle),i==2 ? -39.f : -25.f,-radius*cosf(angle));
            D3DXVECTOR3 target(0,0,0),up(0,1,0);
            D3DXMatrixLookAtLH(&view,&eye,&target,&up);
            D3DXMatrixPerspectiveFovLH(&proj,0.82f,478.f/Height,1.f,2000.f);
            memcpy(p->Transforms_.View.Values,&view,64);
            memcpy(p->Transforms_.Projection.Values,&proj,64);
            Check(d->SetTransform(D3DTS_VIEW,&view));
            Check(d->SetTransform(D3DTS_PROJECTION,&proj));
            Check(p->SetSurfaceShader(profile,0,-1));
            e->NomadEnergyStrength=(i==0 || !enabled) ? 0.f : .7f;
            bool surface=p->ExSurfaceBegin();
            Need(surface==(i!=0 && enabled),"profile and native fallback");
            if(!surface) p->ExSurfaceRelease();
            Check(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,1600,vertices.data(),sizeof(Vertex)));
            if(surface) {
                p->ExSurfaceEnd();
                DWORD value=1;
                Check(d->GetRenderState(D3DRS_ALPHABLENDENABLE,&value));
                Need(!value,"blend restored");
            }
            Need(!p->ExNomadEnergyBegin(),"no second draw");
            Check(p->SetSurfaceShader(RPSurfaceAuto,0,-1));
        }
        Check(d->EndScene());
        Check(d->GetRenderTargetData(rt,read));
        D3DLOCKED_RECT l;
        Check(read->LockRect(&l,nullptr,D3DLOCK_READONLY));
        std::vector<DWORD> pixels(Width*Height);
        for(int y=0;y<Height;y++)
            memcpy(pixels.data()+y*Width,(char*)l.pBits+y*l.Pitch,Width*4);
        Check(read->UnlockRect());
        return pixels;
    };
    auto test=draw(0,.35f,true);
    Need(test==draw(0,.35f,true),"identical paused frame");
    auto wrap=draw(20,.35f,true);
    auto next=draw(.25f,.35f,true);
    auto base=draw(0,.35f,false);
    int affected=0;
    double loop=0,motion=0;
    for(int y=0;y<Height;y++) for(int x=480;x<Width;x++) {
        int j=y*Width+x;
        if(test[j]!=base[j]) affected++;
        loop+=abs(int(test[j]>>16&255)-int(wrap[j]>>16&255));
        motion+=abs(int(test[j]>>16&255)-int(next[j]>>16&255));
    }
    fprintf(stderr,"Column pixels %d, loop error %.4f, motion %.2f\n",affected,loop/affected,motion/affected);
    Need(affected>150000 && loop<affected*0.5 && motion>affected*5,"coverage and loop");
    int frames=argc>1 ? atoi(argv[1]) : 1;
    for(int j=0;j<frames;j++) {
        float time=j/30.f;
        auto pixels=draw(time,.35f+.16f*sinf(time*.78f),true);
        Need(fwrite(pixels.data(),4,pixels.size(),stdout)==pixels.size(),"frame output");
    }
    p->ExReleaseAllGpu();
    Need(!e->LairColumnVs && !e->LairColumnPs && !e->NomadEnergySaved,"release");
    p->Device_=nullptr; p->DeviceReady_=0;
    delete p;
    read->Release(); rt->Release(); d->SetTexture(0,nullptr);
    tex->Release(); d->Release(); api->Release(); DestroyWindow(w);
    fprintf(stderr,"PASS original mesh, paused frame, 20 s loop, fallback and release\n");
}
