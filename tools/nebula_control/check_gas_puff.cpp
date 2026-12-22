// Standalone D3D9 comparison. Optional volume mode compares the two prototypes.
#include <windows.h>
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <fcntl.h>
#include <io.h>
#include <random>
#include <vector>

#define CHECK(call) do { HRESULT hr = (call); if (FAILED(hr)) { \
    fprintf(stderr, "D3D9 failure at %d: %08lx\n", __LINE__, hr); exit(1); } } while (0)

struct Vertex { D3DXVECTOR3 pos, centre; float u,v; };
constexpr int W = 640, H = 480;
constexpr DWORD Fvf = D3DFVF_XYZ | D3DFVF_NORMAL | D3DFVF_TEX1;

int main(int argc, char** argv)
{
    bool volume = argc > 1 && !strcmp(argv[1], "volume");
    bool flyby = volume && argc > 2 && !strcmp(argv[2], "field");
    bool movie = flyby || (argc > 1 && !strcmp(argv[argc-1], "movie"));
    _setmode(_fileno(stdout), _O_BINARY);
    auto api = Direct3DCreate9(D3D_SDK_VERSION);
    if (!api) return 1;
    HWND window = CreateWindowA("STATIC", "Gas shader check", WS_POPUP, 0,0,2*W,H,
                                nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3DDevice9* d = nullptr;
    D3DPRESENT_PARAMETERS pp = {};
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth = 2*W;
    pp.BackBufferHeight = H;
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.EnableAutoDepthStencil = TRUE;
    pp.AutoDepthStencilFormat = D3DFMT_D24S8;
    CHECK(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    D3DADAPTER_IDENTIFIER9 adapter;
    CHECK(api->GetAdapterIdentifier(0,0,&adapter));
    fprintf(stderr,"GPU %s\n",adapter.Description);

    auto code = [](const char* path) {
        FILE* file = fopen(path,"rb");
        if (!file) exit(2);
        std::vector<DWORD> words(8192);
        if (!fread(words.data(),sizeof(DWORD),words.size(),file) || !feof(file)) exit(2);
        fclose(file);
        return words;
    };
    IDirect3DVertexShader9* vs;
    IDirect3DPixelShader9* ps;
    CHECK(d->CreateVertexShader(code("vs.bin").data(),&vs));
    CHECK(d->CreatePixelShader(code("ps.bin").data(),&ps));
    IDirect3DVertexShader9* cloudVS = nullptr;
    IDirect3DPixelShader9* cloudPS = nullptr;
    if (volume)
    {
        CHECK(d->CreateVertexShader(code("vs_cloud.bin").data(),&cloudVS));
        CHECK(d->CreatePixelShader(code("ps_cloud.bin").data(),&cloudPS));
        IDirect3DVolumeTexture9* cloud;
        CHECK(d->CreateVolumeTexture(128,128,128,0,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&cloud,nullptr));
        D3DLOCKED_BOX box;
        CHECK(cloud->LockBox(0,&box,nullptr,0));
        FILE* file = fopen("cloud.bgra","rb");
        if (!file) return 2;
        for (int z=0;z<128;++z)
            for (int y=0;y<128;++y)
            {
                char* row = (char*)box.pBits + box.SlicePitch*z + box.RowPitch*y;
                if (fread(row,4,128,file) != 128) return 2;
            }
        fclose(file);
        CHECK(cloud->UnlockBox(0));
        CHECK(D3DXFilterTexture(cloud,nullptr,0,D3DX_FILTER_BOX));
        CHECK(d->SetTexture(1,cloud));
        for (auto s : {D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV,D3DSAMP_ADDRESSW})
            CHECK(d->SetSamplerState(1,s,D3DTADDRESS_MIRROR));
        for (auto s : {D3DSAMP_MAGFILTER,D3DSAMP_MINFILTER,D3DSAMP_MIPFILTER})
            CHECK(d->SetSamplerState(1,s,D3DTEXF_LINEAR));
    }
    IDirect3DTexture9* gas;
    CHECK(D3DXCreateTextureFromFileA(d,"gas.tga",&gas));
    FILE* file = fopen("gas.mesh","rb");
    Vertex vertices[72];
    if (!file || fread(vertices,sizeof(Vertex),72,file) != 72) return 2;
    fclose(file);
    IDirect3DVertexBuffer9* vb;
    CHECK(d->CreateVertexBuffer(sizeof(vertices),D3DUSAGE_WRITEONLY,Fvf,D3DPOOL_MANAGED,&vb,nullptr));
    void* bits = nullptr;
    CHECK(vb->Lock(0,0,&bits,0));
    memcpy(bits,vertices,sizeof(vertices));
    CHECK(vb->Unlock());
    CHECK(d->SetFVF(Fvf));
    CHECK(d->SetStreamSource(0,vb,0,sizeof(Vertex)));
    CHECK(d->SetTexture(0,gas));
    for (auto s : {D3DSAMP_ADDRESSU,D3DSAMP_ADDRESSV}) d->SetSamplerState(0,s,D3DTADDRESS_CLAMP);
    for (auto s : {D3DSAMP_MAGFILTER,D3DSAMP_MINFILTER,D3DSAMP_MIPFILTER})
        d->SetSamplerState(0,s,D3DTEXF_LINEAR);
    d->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);
    d->SetRenderState(D3DRS_CULLMODE,D3DCULL_CCW);
    d->SetRenderState(D3DRS_LIGHTING,FALSE);
    d->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
    d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
    d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
    d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_MODULATE);
    d->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_TFACTOR);
    d->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_MODULATE);
    d->SetTextureStageState(0,D3DTSS_ALPHAARG2,D3DTA_TFACTOR);
    D3DXMATRIX projection;
    D3DXMatrixPerspectiveFovLH(&projection,.92f,float(W)/H,1.f,2000.f);
    CHECK(d->SetTransform(D3DTS_PROJECTION,&projection));
    IDirect3DSurface9 *target,*copy;
    CHECK(d->GetRenderTarget(0,&target));
    CHECK(d->CreateOffscreenPlainSurface(2*W,H,pp.BackBufferFormat,D3DPOOL_SYSTEMMEM,&copy,nullptr));
    // At cube phase .52 and centre zero the first two peaks are 84.30 s apart.
    constexpr float strike = 5.654f;
    constexpr float times[] = {0, 0, 3, strike, 0, 0, strike, strike, strike, 0,
                               strike + .215f, strike + .4f, 89.950f, 15.532f, 0};
    int peakGain[_countof(times)] = {};
    std::vector<unsigned char> last,flash,low;
    int cases = volume ? _countof(times) : _countof(times) - 1;
    for (int i=0; i<(movie ? 300 : cases); ++i)
    {
        bool field = flyby || (!movie && i == 14);
        float elapsed = movie ? i / 30.f : 0;
        float time = movie ? strike - 5.f + elapsed : times[i];
        float angle = movie ? elapsed * .328f + .37f : .37f;
        float distance = movie ? 118 + 55 * (1 + cosf(elapsed*.84f)) : i == 0 ? 780 : 121;
        D3DXMATRIX rot,move,model,transposed;
        D3DXMatrixRotationYawPitchRoll(&rot,angle,.27f,.15f);
        D3DXMatrixTranslation(&move,-4,-1,distance);
        model = rot * move;
        DWORD tint = !movie && i == 9 ? D3DCOLOR_ARGB(102,125,125,125) :
                     !movie && i == 4 ? D3DCOLOR_ARGB(76,255,140,30) :
                     !movie && i == 5 ? D3DCOLOR_ARGB(102,100,200,100) : D3DCOLOR_ARGB(102,100,150,255);
        DWORD sky = !movie && i == 4 ? 0x271326 : !movie && i == 5 ? 0x092725 : 0x132856;
        D3DVIEWPORT9 full = {0,0,2*W,H,0,1};
        CHECK(d->SetViewport(&full));
        CHECK(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,sky,1.f,0));
        CHECK(d->BeginScene());
        D3DVIEWPORT9 vp = {0,0,W,H,0,1};
        CHECK(d->SetViewport(&vp));
        CHECK(d->SetStreamSource(0,vb,0,sizeof(Vertex)));
        CHECK(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));
        CHECK(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_CCW));
        if (!volume)
        {
            CHECK(d->SetVertexShader(nullptr));
            CHECK(d->SetPixelShader(nullptr));
            CHECK(d->SetTransform(D3DTS_WORLD,&model));
            CHECK(d->SetRenderState(D3DRS_TEXTUREFACTOR,tint));
            CHECK(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,24));
            vp.X = W;
            CHECK(d->SetViewport(&vp));
        }
        CHECK(d->SetVertexShader(vs));
        CHECK(d->SetPixelShader(ps));
        D3DXMatrixTranspose(&transposed,&projection);
        CHECK(d->SetVertexShaderConstantF(4,(float*)&transposed,4));
        float quality = movie ? 3.f : i == 7 ? 1.f : i == 8 ? 2.f : 3.f;
        float frame[8] = {1,1,0,0,0,1,time,quality};
        CHECK(d->SetVertexShaderConstantF(8,frame,2));
        float pixel[8] = {float((tint>>16)&255)/255,float((tint>>8)&255)/255,float(tint&255)/255};
        CHECK(d->SetPixelShaderConstantF(0,pixel,2));
        auto drawMines = [&](bool cloud) {
            // Same synthetic field for both halves. Stable poses, far to near.
            std::mt19937 rng(13);
            std::uniform_real_distribution<float> random(-1,1);
            for (int j = field ? 99 : 0; j >= 0; --j)
            {
                float phase = .52f;
                if (field)
                {
                    float z = 180 + 1210 * powf(j / 99.f, .59f);
                    float x = random(rng) * .59f * z;
                    float y = random(rng) * .44f * z;
                    phase = random(rng) * 150;
                    float yaw = random(rng) * 3.14f;
                    float pitch = random(rng) * 1.57f;
                    float roll = random(rng) * 3.14f;
                    D3DXMatrixRotationYawPitchRoll(&rot,yaw,pitch,roll);
                    D3DXMatrixTranslation(&move,x+90-elapsed*18,y,z+75-elapsed*15);
                    model = rot * move;
                }
                D3DXMatrixTranspose(&transposed,&model);
                CHECK(d->SetVertexShaderConstantF(0,(float*)&transposed,3));
                float cube[4] = {float(tint >> 24)/255.f,phase,0,0};
                CHECK(d->SetVertexShaderConstantF(3,cube,1));
                if (cloud)
                {
                    float quad[4][8] = {{-1,1},{1,1},{-1,-1},{1,-1}};
                    CHECK(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(quad[0])));
                }
                else CHECK(d->DrawPrimitive(D3DPT_TRIANGLELIST,0,24));
            }
        };
        drawMines(false);
        if (volume)
        {
            vp.X = W;
            CHECK(d->SetViewport(&vp));
            CHECK(d->SetVertexShader(cloudVS));
            CHECK(d->SetPixelShader(cloudPS));
            CHECK(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
            CHECK(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE));
            drawMines(true);
        }
        CHECK(d->EndScene());
        CHECK(d->GetRenderTargetData(target,copy));
        if (!movie)
        {
            const char* names[] = {"far.png","near.png","motion.png","flash.png","amber.png",
                                   "green.png","paused.png","low.png","medium.png","grey.png",
                                   "echo.png","quiet.png","next.png","old_peak.png","field.png"};
            static_assert(_countof(names) == _countof(times));
            CHECK(D3DXSaveSurfaceToFileA(names[i],D3DXIFF_PNG,copy,nullptr,nullptr));
        }
        D3DLOCKED_RECT lock;
        CHECK(copy->LockRect(&lock,nullptr,D3DLOCK_READONLY));
        double delta = 0;
        int changed = 0;
        std::vector<unsigned char> current;
        for (int y=0;y<H;++y)
        {
            auto* row = (unsigned char*)lock.pBits + lock.Pitch*y;
            if (movie) fwrite(row,4,2*W,stdout);
            else for (int x=0;x<W;++x)
            {
                int diff = 0;
                for (int k=0;k<3;++k)
                {
                    int v = row[4*(x+W)+k];
                    current.push_back((unsigned char)v);
                    int gain = v - row[4*x+k];
                    if (gain > peakGain[i]) peakGain[i] = gain;
                    diff += abs(gain);
                }
                delta += diff;
                if (diff >= 8) ++changed;
            }
        }
        CHECK(copy->UnlockRect());
        if (!movie)
        {
            double mean = delta/(3*W*H);
            fprintf(stderr,"case %d mean difference %.4f, changed pixels %d\n",i,mean,changed);
            if (!volume && !i && mean > .1) return 3;
            if (((i || volume) && changed < 200) || (i==6 && flash != current)) return 3;
            if (i==1) last.swap(current);
            if (i==2 && current==last) return 4;
            if (i==3) flash.swap(current);
            if (i==7) low.swap(current);
            if (i==8 && (current==low || current==flash || low==flash)) return 5;
        }
    }
    if (!movie && !volume)
    {
        // The echo is weaker than both peaks. The old 15.53 s peak must be quiet.
        int echo = peakGain[10];
        if (peakGain[3] <= echo || peakGain[12] <= echo ||
            peakGain[11] >= echo || peakGain[13] >= echo) return 6;
    }
    return 0;
}
