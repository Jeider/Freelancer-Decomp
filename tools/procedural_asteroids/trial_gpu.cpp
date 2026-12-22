// Standalone D3D9 asteroid trial. Takes the reopened 3DB triangle corners
// and unmodified DDS blobs from study.py. No game process or shader cache.
#include <windows.h>
#include <d3dx9.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <fcntl.h>
#include <io.h>

#define check(hr) checkResult(hr, __LINE__)
static void checkResult(HRESULT result, int line)
{
    if (FAILED(result)) {
        printf("D3D error %08lx on line %d\n",result,line);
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
    D3DXIMAGE_INFO info={};
    check(D3DXGetImageInfoFromFileInMemory(data.data(),UINT(data.size()),&info));
    D3DFORMAT format=info.Format==D3DFMT_P8 ? D3DFMT_A8R8G8B8 : D3DFMT_FROM_FILE;
    check(D3DXCreateTextureFromFileInMemoryEx(device,data.data(),UINT(data.size()),
        D3DX_DEFAULT_NONPOW2,D3DX_DEFAULT_NONPOW2,D3DX_FROM_FILE,0,format,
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
    const bool sharp=argc==3 && !strcmp(argv[2],"--sharp");
    if (argc!=2 && !sharp) return 1;
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    _setmode(_fileno(stdin),_O_BINARY);
    constexpr int size=1280, output=640;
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
    check(d->SetFVF(D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_DIFFUSE|D3DFVF_TEX2));
    check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_CW));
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
    D3DXMatrixOrthoLH(&projection,2.2f,2.2f,.1f,20);
    check(d->SetVertexShaderConstantF(4,&projection._11,4));
    for (;;) {
        auto header=readBlock();
        if (header.empty()) break;
        char id[48]={},style[32]={};
        if (sscanf((char*)header.data(),"%47s %31s",id,style)!=2) return 4;
        auto retail=readBlock(), current=readBlock(), trial=readBlock();
        auto* diffuse=loadTexture(d);
        auto* detail=loadTexture(d);
        check(d->SetTexture(0,diffuse));
        check(d->SetTexture(1,detail));
        D3DSURFACE_DESC info;
        check(diffuse->GetLevelDesc(0,&info));
        IDirect3DPixelShader9* shader=nullptr;
        auto* program=compile(argv[1],"ps_3_0","PSMain",style);
        check(d->CreatePixelShader((DWORD*)program->GetBufferPointer(),&shader));
        program->Release();
        check(d->SetPixelShader(shader));
        struct Frame {
            const char* name;
            const std::vector<unsigned char>& vertices;
            float mode,rotation,time,power;
        };
        Frame frames[]={
            {"retail",retail,sharp?1.f:0.f,0,0,1.08f}, {"current",current,sharp?1.f:0.f,0,0,1.08f},
            {"trial",trial,1,0,0,1.08f}, {"clay",trial,2,0,0,1.08f},
            {"wire",trial,3,0,0,1.08f}, {"side",trial,1,1.57f,0,1.08f},
            {"back",trial,1,3.14f,0,1.08f}, {"night",trial,1,0,0,0},
            {"later",trial,1,0,2.3f,0},
            {"old_clay",current,2,0,0,1.08f}, {"retail_clay",retail,2,0,0,1.08f},
            {"side_clay",trial,2,1.57f,0,1.08f}
        };
        for (auto& f:frames) {
            if (!sharp && strstr(f.name,"_clay")) continue;
            if(f.vertices.size()%132 || f.vertices.empty()) return 5;
            if(f.time && strncmp(id,"lava",4)) continue;
            D3DXMATRIX view;
            D3DXMatrixRotationY(&view,f.rotation);
            view._13*=-1; view._33*=-1; view._43=3.35f;
            check(d->SetVertexShaderConstantF(0,&view._11,4));
            float sun[4]={-.61f,.52f,-.598f,f.power};
            float params[8]={f.time,1.f/info.Width,1.f/info.Height,f.power?1.f:.38f,f.mode,sharp?1.f:0.f,0,0};
            check(d->SetPixelShaderConstantF(0,sun,1));
            check(d->SetPixelShaderConstantF(1,params,2));
            check(d->SetRenderState(D3DRS_FILLMODE,f.mode==3?D3DFILL_WIREFRAME:D3DFILL_SOLID));
            check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff0c1119,1,0));
            check(d->BeginScene());
            check(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,UINT(f.vertices.size()/132),f.vertices.data(),44));
            check(d->EndScene());
            check(d->StretchRect(rt,nullptr,resolved,nullptr,D3DTEXF_LINEAR));
            check(d->GetRenderTargetData(resolved,cpu));
            std::string file=std::string(id)+"_"+f.name+".png";
            check(D3DXSaveSurfaceToFileA(file.c_str(),D3DXIFF_PNG,cpu,nullptr,nullptr));
        }
        check(d->SetTexture(0,nullptr));
        check(d->SetTexture(1,nullptr));
        check(d->SetPixelShader(nullptr));
        shader->Release();
        diffuse->Release();
        detail->Release();
        printf("%s %s %zu triangles\n",id,style,trial.size()/132);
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
