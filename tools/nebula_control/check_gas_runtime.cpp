// Production vertex layout, batch sort, texture levels and shader on a hidden D3D9 device.
#include <windows.h>
#include <d3dx9.h>
#include <cstdio>
#include <cmath>
#include <random>
#include <io.h>
#include <fcntl.h>
#include "../../src/freelancer/Client/gas_puff_geometry.h"

#define CHECK(call) do { HRESULT hr = (call); if (FAILED(hr)) { \
    fprintf(stderr,"GPU failure at %d: %08lx\n",__LINE__,hr); return 1; } } while(0)

int main(int argc, char** argv)
{
    bool movie = argc == 4;
    bool brightMovie = movie && !strcmp(argv[3],"bright");
    bool approach = movie && !strcmp(argv[3],"approach");
    _setmode(_fileno(stdout), _O_BINARY);
    constexpr int W=960, H=540;
    auto api=Direct3DCreate9(D3D_SDK_VERSION);
    if (!api) return 1;
    HWND wnd=CreateWindowA("STATIC","Gas overlap",WS_POPUP,0,0,W,H,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3DDevice9* d=nullptr;
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=W;
    pp.BackBufferHeight=H;
    pp.BackBufferFormat=D3DFMT_X8R8G8B8;
    CHECK(api->CreateDevice(0,D3DDEVTYPE_HAL,wnd,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    D3DADAPTER_IDENTIFIER9 adapter;
    CHECK(api->GetAdapterIdentifier(0,0,&adapter));
    fprintf(stderr,"GPU %s\n",adapter.Description);
    for (bool vs : {true,false})
    {
        ID3DXBuffer *code=nullptr,*errors=nullptr;
        HRESULT result=D3DXCompileShaderFromFileA(argv[1],nullptr,nullptr,vs?"VSMain":"PSMain",
                                             vs?"vs_3_0":"ps_3_0",0,&code,&errors,nullptr);
        if (errors) fprintf(stderr,"%s\n",(char*)errors->GetBufferPointer());
        CHECK(result);
        if (vs)
        {
            IDirect3DVertexShader9* shader;
            CHECK(d->CreateVertexShader((DWORD*)code->GetBufferPointer(),&shader));
            CHECK(d->SetVertexShader(shader));
        }
        else
        {
            IDirect3DPixelShader9* shader;
            CHECK(d->CreatePixelShader((DWORD*)code->GetBufferPointer(),&shader));
            CHECK(d->SetPixelShader(shader));
        }
    }

    FILE* file=fopen(argv[2],"rb");
    unsigned header[4];
    if (!file || fread(header,4,4,file)!=4 || header[0]!=0x31534147) return 2;
    for (int i=1;i<=3;++i)
    {
        int n=header[i];
        IDirect3DVolumeTexture9* cloud;
        CHECK(d->CreateVolumeTexture(n,n,n,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&cloud,nullptr));
        D3DLOCKED_BOX box;
        CHECK(cloud->LockBox(0,&box,nullptr,0));
        for (int z=0;z<n;++z)
            for (int y=0;y<n;++y)
                if (fread((char*)box.pBits+box.SlicePitch*z+box.RowPitch*y,4,n,file)!=n) return 3;
        CHECK(cloud->UnlockBox(0));
        CHECK(d->SetTexture(i,cloud));
        for (auto s : {D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DSAMP_ADDRESSW})
            CHECK(d->SetSamplerState(i,s,D3DTADDRESS_MIRROR));
        for (auto s : {D3DSAMP_MAGFILTER,D3DSAMP_MINFILTER})
            CHECK(d->SetSamplerState(i,s,D3DTEXF_LINEAR));
    }
    if (fgetc(file)!=EOF) return 4;
    fclose(file);
    IDirect3DTexture9* depth;
    CHECK(d->CreateTexture(W,H,1,0,D3DFMT_R32F,D3DPOOL_MANAGED,&depth,nullptr));
    CHECK(d->SetFVF(GasPuff::Fvf));
    CHECK(d->SetRenderState(D3DRS_ZENABLE,0));
    CHECK(d->SetRenderState(D3DRS_ZWRITEENABLE,0));
    CHECK(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    CHECK(d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE));
    CHECK(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE));
    CHECK(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));
    IDirect3DSurface9 *target,*copy;
    CHECK(d->GetRenderTarget(0,&target));
    CHECK(d->CreateOffscreenPlainSurface(W,H,pp.BackBufferFormat,D3DPOOL_SYSTEMMEM,&copy,nullptr));
    // Also test against a bright mottled blue/cyan sky as in Sigma-13.
    IDirect3DSurface9* sky;
    CHECK(d->CreateOffscreenPlainSurface(W,H,pp.BackBufferFormat,D3DPOOL_SYSTEMMEM,&sky,nullptr));
    D3DLOCKED_RECT background;
    CHECK(sky->LockRect(&background,nullptr,0));
    for (int y=0;y<H;++y)
    {
        DWORD* row=(DWORD*)((char*)background.pBits+background.Pitch*y);
        for (int x=0;x<W;++x)
        {
            float u=x/float(W), v=y/float(H);
            float w=sin(21*u+9*v)+.45f*sin(42*v-36*u)+.18f*sin(83*v+98*u);
            float bank=.5f+.25f*cos(7*u+4*v+w)+.15f*sin(12*v-7*u+w)+.08f*w;
            int r=int(48+110*bank);
            int g=int(121+55*u+58*bank);
            int b=int(182+58*bank);
            row[x]=D3DCOLOR_XRGB(r,g,b);
        }
    }
    CHECK(sky->UnlockRect());
    D3DXMATRIX projection;
    D3DXMatrixPerspectiveFovLH(&projection,.92f,float(W)/H,1.f,2000.f);
    const char* names[]={"overlap","reverse","paused","front","back","clip","flash","medium","low",
                         "field","inside","behind","amber","green","far","fog","empty","aligned",
                         "bright","bright_field","bright_far","sky","bright_flash","bright_medium","bright_low"};
    constexpr int brightCases[]={0,9,14,16,6,7,8};
    for (int i=0;i<(movie?300:_countof(names));++i)
    {
        bool bright = movie ? brightMovie || approach : i >= 18;
        int test=movie?0:bright?brightCases[i-18]:i;
        float t=movie?i/30.f:0;
        float time=movie?.654f+t:test==6?5.654f:0;
        float quality=test==7?2.f:test==8?1.f:3.f;
        float v[8]={projection._11,projection._22,time,quality,1,1,0,0};
        float p[16]={100.f/255,150.f/255,1,0,0,0,0,0,projection._33,projection._43,
                     1.f/W,1.f/H,GasPuff::Radius,1};
        if (test==12) {p[0]=1;p[1]=.55f;p[2]=.12f;}
        if (test==13) {p[1]=200.f/255;p[2]=100.f/255;}
        if (test==15) {p[3]=70;p[4]=.08f;p[5]=.16f;p[6]=.34f;p[7]=1.f/275;}
        CHECK(d->SetVertexShaderConstantF(0,v,2));
        CHECK(d->SetPixelShaderConstantF(0,p,4));
        if (i==0 || test==5 || test==6)
        {
            D3DLOCKED_RECT lock;
            CHECK(depth->LockRect(0,&lock,nullptr,0));
            for (int y=0;y<H;++y)
            {
                float* row=(float*)((char*)lock.pBits+lock.Pitch*y);
                for (int x=0;x<W;++x)
                    row[x]=test==5 && x<W/2 ? p[8]+p[9]/30 : 1;
            }
            CHECK(depth->UnlockRect(0));
            CHECK(d->SetTexture(0,depth));
        }
        std::vector<GasPuff::Mine> mines;
        std::vector<GasPuff::Vertex> verts;
        auto add=[&](float x,float y,float z,float phase,float angle) {
            GasPuff::Mine m={};
            m.Centre[0]=x;
            m.Centre[1]=y;
            m.Centre[2]=z;
            D3DXMATRIX rot;
            D3DXMatrixRotationYawPitchRoll(&rot,angle,.27f,.15f+angle*.25f);
            for (int r=0;r<3;r++) for (int c=0;c<3;c++) m.Axes[r][c]=rot(c,r);
            m.Phase=phase;
            m.Offset=phase*.7548777f;
            m.Alpha=test==12?.3f:.4f;
            mines.push_back(m);
        };
        float shift=movie?60.f-12.f*t:0;
        if (approach)
        {
            float distance = 1240 * powf(110.f/1240.f, i / 299.f);
            add(0,0,distance,.52f,.37f);
        }
        else if (test==9)
        {
            std::mt19937 rng(13);
            std::uniform_real_distribution<float> rand(-1,1);
            for (int j=0;j<100;j++)
            {
                float z=160+1230*powf(j/99.f,.55f);
                add(.78f*z*rand(rng),.42f*z*rand(rng),z,rand(rng)*75,rand(rng)*3);
            }
        }
        else if (test==10) add(0,0,12,.52f,.37f);
        else if (test==11) add(0,0,-80,.52f,.37f);
        else if (test==14) add(0,0,780,.52f,.37f);
        else if (test==17)
        {
            add(0,0,320,.27f,1.3f);
            add(0,0,115,.52f,.37f);
            add(0,0,225,.03f,2.1f);
        }
        else if (test!=16)
        {
            if (test!=4) add(shift-13,-5,121,.52f,.37f);
            if (test!=3)
            {
                add(shift+26,6,240,.12f,2.27f);
                add(shift-13,24,365,.31f,-.5f);
                add(shift+103,-24,460,.72f,1.1f);
                add(shift-125,-39,520,.06f,2.3f);
            }
        }
        if (test==1) std::reverse(mines.begin(),mines.end());
        GasPuff::BuildQuads(mines,verts);
        for (size_t j=1;j<mines.size();j++)
            if (mines[j].DistanceSquared()>mines[j-1].DistanceSquared()) return 6;
        if (bright) CHECK(d->UpdateSurface(sky,nullptr,target,nullptr));
        else CHECK(d->Clear(0,nullptr,D3DCLEAR_TARGET,test==12?0x271326:test==13?0x092725:0x132856,1,0));
        CHECK(d->BeginScene());
        if (!verts.empty())
            CHECK(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,UINT(verts.size()/3),verts.data(),sizeof(verts[0])));
        CHECK(d->EndScene());
        CHECK(d->GetRenderTargetData(target,copy));
        if (movie)
        {
            D3DLOCKED_RECT lock;
            CHECK(copy->LockRect(&lock,nullptr,D3DLOCK_READONLY));
            for (int y=0;y<H;y++) fwrite((char*)lock.pBits+y*lock.Pitch,4,W,stdout);
            CHECK(copy->UnlockRect());
        }
        else
        {
            char path[80];
            sprintf(path,"%s.png",names[i]);
            CHECK(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,copy,nullptr,nullptr));
        }
    }
    return 0;
}
