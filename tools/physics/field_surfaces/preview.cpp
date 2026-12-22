// Standalone D3D9 material study. Takes original indexed triangle corners
// and unmodified DDS blobs from study.py. No game process or shader cache.
#include <windows.h>
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <fcntl.h>
#include <io.h>

static void check(HRESULT result)
{
    if (FAILED(result)) {
        printf("D3D error %08lx\n",result);
        exit(2);
    }
}

static std::vector<unsigned char> readBlock()
{
    unsigned count = 0;
    if (fread(&count,4,1,stdin)!=1 || count > 32*1024*1024) exit(3);
    std::vector<unsigned char> data(count);
    if (count && fread(data.data(),1,count,stdin)!=count) exit(3);
    return data;
}

static IDirect3DTexture9* loadTexture(IDirect3DDevice9* device)
{
    auto data = readBlock();
    if (data.empty()) return nullptr;
    IDirect3DTexture9* texture = nullptr;
    check(D3DXCreateTextureFromFileInMemoryEx(device,data.data(),UINT(data.size()),
        D3DX_DEFAULT_NONPOW2,D3DX_DEFAULT_NONPOW2,D3DX_FROM_FILE,0,D3DFMT_FROM_FILE,
        D3DPOOL_MANAGED,D3DX_FILTER_NONE,D3DX_FILTER_NONE,0,nullptr,nullptr,&texture));
    return texture;
}

static ID3DXBuffer* compile(const char* file, const char* profile, const char* entry, const char* style)
{
    D3DXMACRO defines[] = {{style,"1"},{nullptr,nullptr}};
    ID3DXBuffer *code=nullptr, *messages=nullptr;
    auto result = D3DXCompileShaderFromFileA(file,defines,nullptr,entry,profile,
        D3DXSHADER_OPTIMIZATION_LEVEL3,&code,&messages,nullptr);
    if (messages) {
        printf("%s\n",static_cast<char*>(messages->GetBufferPointer()));
        messages->Release();
    }
    check(result);
    return code;
}

int main(int argc, char** argv)
{
    if (argc!=2) return 1;
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    _setmode(_fileno(stdin),_O_BINARY);
    constexpr int size=1152, output=576;
    HWND window=CreateWindowA("STATIC","Field materials",WS_POPUP,0,0,size,size,
                              nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);
    if (!api || !window) return 1;
    D3DADAPTER_IDENTIFIER9 adapter;
    check(api->GetAdapterIdentifier(0,0,&adapter));
    printf("D3D9 HAL %s\n",adapter.Description);
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=pp.BackBufferHeight=size;
    pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.EnableAutoDepthStencil=TRUE;
    pp.AutoDepthStencilFormat=D3DFMT_D24S8;
    IDirect3DDevice9* d=nullptr;
    check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    auto* code=compile(argv[1],"vs_3_0","VSMain",nullptr);
    IDirect3DVertexShader9* vs=nullptr;
    check(d->CreateVertexShader((DWORD*)code->GetBufferPointer(),&vs));
    code->Release();
    check(d->SetVertexShader(vs));
    check(d->SetFVF(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX2));
    check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    check(d->SetRenderState(D3DRS_ZENABLE,TRUE));
    check(d->SetRenderState(D3DRS_ZWRITEENABLE,TRUE));
    for (unsigned sampler : {0,1,13}) {
        for (auto filter : {D3DSAMP_MINFILTER,D3DSAMP_MAGFILTER,D3DSAMP_MIPFILTER})
            check(d->SetSamplerState(sampler,filter,D3DTEXF_LINEAR));
    }
    IDirect3DTexture9* layers=loadTexture(d);
    check(d->SetTexture(13,layers));
    IDirect3DSurface9 *rt=nullptr,*resolved=nullptr,*cpu=nullptr;
    check(d->GetRenderTarget(0,&rt));
    check(d->CreateRenderTarget(output,output,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&resolved,nullptr));
    check(d->CreateOffscreenPlainSurface(output,output,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&cpu,nullptr));
    D3DXMATRIX projection;
    D3DXMatrixPerspectiveFovLH(&projection,.68f,1,.1f,20);
    check(d->SetVertexShaderConstantF(4,&projection._11,4));
    for (;;) {
        auto header=readBlock();
        if (header.empty()) break;
        char id[48]={},style[32]={};
        float control,yaw,pitch,roll;
        if (sscanf((char*)header.data(),"%47s %31s %f %f %f %f",id,style,&control,&yaw,&pitch,&roll)!=6)
            return 4;
        auto vertices=readBlock();
        if (vertices.empty() || vertices.size()%120) return 4;
        auto* diffuse=loadTexture(d);
        auto* detail=loadTexture(d);
        auto* replacement=loadTexture(d);
        D3DXMATRIX world;
        D3DXMatrixRotationYawPitchRoll(&world,yaw,pitch,roll);
        world._43=3.35f;
        check(d->SetVertexShaderConstantF(0,&world._11,4));
        const bool lava=strcmp(style,"LAVA")==0;
        auto pixel=[&](const char* entry,const char* profile) {
            IDirect3DPixelShader9* shader=nullptr;
            auto* program=compile(argv[1],"ps_3_0",entry,profile);
            check(d->CreatePixelShader((DWORD*)program->GetBufferPointer(),&shader));
            program->Release();
            return shader;
        };
        auto* reference=pixel("PSBase",style);
        auto* candidate=pixel(lava ? "PSLava" : "PSIce",style);
        check(d->SetTexture(1,detail));
        for (int pass=0; pass<(lava ? 13 : 4); ++pass) {
            if (pass==7) {
                candidate->Release();
                candidate=pixel("PSLava","LAVA_PROJECTED");
                auto* program=compile(argv[1],"vs_3_0","VSMain","LAVA_PROJECTED");
                IDirect3DVertexShader9* projected=nullptr;
                check(d->CreateVertexShader((DWORD*)program->GetBufferPointer(),&projected));
                program->Release();
                check(d->SetVertexShader(projected));
                projected->Release();
            }
            int frame=pass>6 ? pass-6 : pass;
            const char* labels[]={"base","day","rim","night","time1","time2","time3"};
            float sun[4]={-.61f,.52f,-.598f,1.08f};
            if (frame==2) {
                sun[0]=.6f;
                sun[1]=.42f;
                sun[2]=.681f;
                sun[3]=1.34f;
            }
            if (frame>=3) sun[3]=0;
            auto* base=(pass && replacement) ? replacement : diffuse;
            D3DSURFACE_DESC info;
            check(base->GetLevelDesc(0,&info));
            float constants[8]={frame>=4 ? 1.5f*(frame-3) : 0,1.f/info.Width,1.f/info.Height,
                                frame>=3 ? .38f : 1,control,0,0,0};
            check(d->SetTexture(0,base));
            check(d->SetPixelShader(pass ? candidate : reference));
            check(d->SetPixelShaderConstantF(0,sun,1));
            check(d->SetPixelShaderConstantF(1,constants,2));
            check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff080d17,1,0));
            check(d->BeginScene());
            check(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,UINT(vertices.size()/120),vertices.data(),40));
            check(d->EndScene());
            check(d->StretchRect(rt,nullptr,resolved,nullptr,D3DTEXF_LINEAR));
            check(d->GetRenderTargetData(resolved,cpu));
            std::string file=std::string(id)+(pass>6 ? "_projected_" : "_")+labels[frame]+".png";
            check(D3DXSaveSurfaceToFileA(file.c_str(),D3DXIFF_PNG,cpu,nullptr,nullptr));
        }
        check(d->SetVertexShader(vs));
        check(d->SetTexture(0,nullptr));
        check(d->SetTexture(1,nullptr));
        check(d->SetPixelShader(nullptr));
        reference->Release();
        candidate->Release();
        if(replacement) replacement->Release();
        diffuse->Release();
        detail->Release();
        printf("%s %s %zu triangles\n",id,style,vertices.size()/120);
    }
    resolved->Release();
    rt->Release();
    cpu->Release();
    layers->Release();
    vs->Release();
    d->Release();
    api->Release();
    DestroyWindow(window);
}
