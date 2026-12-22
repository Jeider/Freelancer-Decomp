// Standalone D3D9 comparison. Use the same projected mesh and depth buffer
// for the base shot, the original world wire, and the two selection styles.
#define NOMINMAX
#include <windows.h>
#include <d3dx9.h>
#include <io.h>
#include <fcntl.h>
#include <cassert>
#include <cstdio>
#include <cmath>
#include <vector>
#include <string>
#include <algorithm>

using Vec = D3DXVECTOR3;
struct FVector { float X,Y,Z; };
struct FPartCacheVertex { float X,Y,Z; unsigned color; };
#include "wire.inl"

constexpr int W=1280,H=720;
struct Vertex { Vec pos; DWORD color; float u,v; };
struct Batch { unsigned material,selected; std::vector<Vertex> vertices; };
std::vector<Batch> batches;
std::vector<Vec> wire;
std::vector<IDirect3DTexture9*> textures;
IDirect3DDevice9* device;
IDirect3DSurface9 *target,*maskTarget,*depth,*readback;
IDirect3DTexture9 *mask,*sceneDepth;
IDirect3DPixelShader9 *outline,*sky,*maskPS,*visiblePS;
IDirect3DVertexShader9 *maskVS,*outlineVS;

void check(HRESULT result){
    if(FAILED(result)){std::fprintf(stderr,"D3D9 error %08lx\n",result);std::exit(2);}
}

ID3DXBuffer* compile(char const* file,char const* entry,char const* profile){
    ID3DXBuffer *code=nullptr,*errors=nullptr;
    HRESULT hr=D3DXCompileShaderFromFileA(file,nullptr,nullptr,entry,profile,D3DXSHADER_OPTIMIZATION_LEVEL3,
                                        &code,&errors,nullptr);
    if(errors){std::fprintf(stderr,"%s",static_cast<char*>(errors->GetBufferPointer()));errors->Release();}
    check(hr);
    return code;
}

IDirect3DVertexShader9* vertexShader(char const* file,char const* entry){
    auto* code=compile(file,entry,"vs_3_0");
    IDirect3DVertexShader9* shader;
    check(device->CreateVertexShader(static_cast<DWORD*>(code->GetBufferPointer()),&shader));
    code->Release();
    return shader;
}

IDirect3DPixelShader9* pixelShader(char const* file,char const* entry){
    auto* code=compile(file,entry,"ps_3_0");
    IDirect3DPixelShader9* shader;
    check(device->CreatePixelShader(static_cast<DWORD*>(code->GetBufferPointer()),&shader));
    code->Release();
    return shader;
}

unsigned readCount(){
    unsigned n;
    assert(fread(&n,4,1,stdin)==1);
    return n;
}

void load(){
    wire.resize(readCount());
    assert(fread(wire.data(),sizeof(Vec),wire.size(),stdin)==wire.size());
    textures.resize(readCount());
    for(auto& texture:textures){
        unsigned w=readCount(),h=readCount();
        check(device->CreateTexture(w,h,0,D3DUSAGE_AUTOGENMIPMAP,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&texture,nullptr));
        D3DLOCKED_RECT lock;
        check(texture->LockRect(0,&lock,nullptr,0));
        for(unsigned y=0;y<h;++y)
            assert(fread(static_cast<char*>(lock.pBits)+lock.Pitch*y,4,w,stdin)==w);
        check(texture->UnlockRect(0));
        texture->GenerateMipSubLevels();
    }
    batches.resize(readCount());
    for(auto& b:batches){
        b.material=readCount();
        b.selected=readCount();
        b.vertices.resize(readCount());
        assert(fread(b.vertices.data(),sizeof(Vertex),b.vertices.size(),stdin)==b.vertices.size());
    }
}

void quad(IDirect3DPixelShader9* shader){
    struct Corner { float x,y,z,u,v; };
    float x=1.f/W,y=1.f/H;
    Corner v[]={{-1-x,1+y,0,0,0},{1-x,1+y,0,1,0},{-1-x,-1+y,0,0,1},{1-x,-1+y,0,1,1}};
    check(device->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
    check(device->SetVertexShader(outlineVS));
    check(device->SetPixelShader(shader));
    check(device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,v,sizeof(Corner)));
    check(device->SetPixelShader(nullptr));
    check(device->SetVertexShader(nullptr));
}

void drawShip(bool selected){
    check(device->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE|D3DFVF_TEX1));
    device->SetTextureStageState(0,D3DTSS_COLOROP,selected?D3DTOP_SELECTARG1:D3DTOP_MODULATE2X);
    device->SetTextureStageState(0,D3DTSS_COLORARG1,selected?D3DTA_TFACTOR:D3DTA_TEXTURE);
    device->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_DIFFUSE);
    for(auto const& b:batches){
        if(selected && !b.selected)continue;
        check(device->SetTexture(0,selected?nullptr:textures[b.material]));
        check(device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,UINT(b.vertices.size()/3),b.vertices.data(),sizeof(Vertex)));
    }
    device->SetTexture(0,nullptr);
}

void drawMask(D3DXMATRIX const& view,D3DXMATRIX const& projection,bool sampleDepth){
    // The test camera is right-handed. The game flips view Z and uses
    // the corresponding positive-Z projection in the vertex shader.
    float v[36]={};
    for(int row=0;row<4;++row)for(int col=0;col<4;++col){
        if(row<3)v[4*row+col]=view(col,row);
        v[12+4*row+col]=projection(col,row)*(col==2?-1:1);
    }
    v[28]=v[29]=v[33]=1;
    check(device->SetVertexShaderConstantF(0,v,9));
    check(device->SetVertexShader(maskVS));
    check(device->SetPixelShader(sampleDepth?visiblePS:maskPS));
    if(sampleDepth){
        float ab[4]={v[22],v[23],0,0};
        check(device->SetPixelShaderConstantF(2,ab,1));
        check(device->SetDepthStencilSurface(nullptr));
        check(device->SetRenderState(D3DRS_ZENABLE,0));
        check(device->SetTexture(1,sceneDepth));
    }
    float bias=-std::ldexp(6.f,-24);
    DWORD bits;
    memcpy(&bits,&bias,sizeof(bits));
    check(device->SetRenderState(D3DRS_DEPTHBIAS,bits));
    drawShip(true);
    if(sampleDepth){
        check(device->SetTexture(1,nullptr));
        check(device->SetDepthStencilSurface(depth));
        check(device->SetRenderState(D3DRS_ZENABLE,1));
    }
    check(device->SetRenderState(D3DRS_DEPTHBIAS,0));
    check(device->SetVertexShader(nullptr));
    check(device->SetPixelShader(nullptr));
}

void drawWire(D3DXMATRIX const& view,D3DXMATRIX const& projection){
    auto toView=[&](Vec p){
        D3DXVec3TransformCoord(&p,&p,&view);
        return FVector{p.x,p.y,p.z};
    };
    D3DXMATRIX identity;
    D3DXMatrixIdentity(&identity);
    device->SetTransform(D3DTS_VIEW,&identity);
    device->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1);
    device->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE);
    device->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE);
    // RP9 maps the world wire's D3DRS_ZBIAS=1 to one depth step.
    float bias=-std::ldexp(1.f,-24);
    DWORD bits;
    memcpy(&bits,&bias,sizeof(bits));
    check(device->SetRenderState(D3DRS_DEPTHBIAS,bits));
    for(size_t i=0;i<wire.size();i+=2){
        FPartCacheVertex out[6];
        if(BuildWireQuad(toView(wire[i]),toView(wire[i+1]),1,W*.5f*projection._11,-H*.5f*projection._22,0xffb2592c,out))
            check(device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,2,out,sizeof(out[0])));
    }
    check(device->SetRenderState(D3DRS_DEPTHBIAS,0));
}

std::vector<DWORD> pixels(IDirect3DSurface9* source){
    check(device->GetRenderTargetData(source,readback));
    D3DLOCKED_RECT rect;
    check(readback->LockRect(&rect,nullptr,D3DLOCK_READONLY));
    std::vector<DWORD> result(W*H);
    for(int y=0;y<H;++y)memcpy(result.data()+y*W,static_cast<char*>(rect.pBits)+rect.Pitch*y,W*4);
    check(readback->UnlockRect());
    return result;
}

void compare(std::string name,Vec eye,Vec focus){
    D3DXMATRIX view,projection;
    Vec up(0,1,0);
    D3DXMatrixLookAtRH(&view,&eye,&focus,&up);
    D3DXMatrixPerspectiveFovRH(&projection,.79f,float(W)/H,1,10000);
    std::vector<DWORD> base,reference;
    for(std::string mode:{"base","wire","thin","soft"}){
        check(device->BeginScene());
        device->SetTransform(D3DTS_VIEW,&view);
        device->SetTransform(D3DTS_PROJECTION,&projection);
        device->SetRenderState(D3DRS_ZENABLE,0);
        device->SetRenderState(D3DRS_ZWRITEENABLE,1);
        device->SetRenderState(D3DRS_ALPHABLENDENABLE,0);
        check(device->Clear(0,nullptr,D3DCLEAR_ZBUFFER|D3DCLEAR_TARGET,0xff000000,1,0));
        float params[]={1.f/W,1.f/H,mode=="soft"?2.45f:1.55f,mode=="soft"?.32f:0.f,1,.53f,.13f,1};
        check(device->SetPixelShaderConstantF(0,params,2));
        quad(sky);
        device->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_WRAP);
        device->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_WRAP);
        device->SetRenderState(D3DRS_ZENABLE,1);
        drawShip(false);
        device->SetRenderState(D3DRS_ZWRITEENABLE,0);
        if(mode=="base"){
            // Independent, fixed-function silhouette using the original geometry.
            check(device->SetRenderTarget(0,maskTarget));
            check(device->Clear(0,nullptr,D3DCLEAR_TARGET,0,1,0));
            drawShip(true);
            check(device->SetRenderTarget(0,target));
        }
        if(mode=="wire")drawWire(view,projection);
        if(mode=="thin" || mode=="soft"){
            // Same depth and projection. The selected surfaces may only
            // mark pixels where they survived the main pass.
            check(device->SetRenderTarget(0,maskTarget));
            check(device->Clear(0,nullptr,D3DCLEAR_TARGET,0,1,0));
            // Validate both depth paths against the independent reference.
            drawMask(view,projection,mode=="soft");
            check(device->SetRenderTarget(0,target));
            device->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
            device->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
            device->SetRenderState(D3DRS_ZENABLE,0);
            device->SetRenderState(D3DRS_ALPHABLENDENABLE,1);
            check(device->SetTexture(0,mask));
            quad(outline);
            check(device->SetTexture(0,nullptr));
        }
        check(device->EndScene());
        check(D3DXSaveSurfaceToFileA((name+"_"+mode+".png").c_str(),D3DXIFF_PNG,target,nullptr,nullptr));
        if(mode=="base"){base=pixels(target);reference=pixels(maskTarget);}
        if(mode=="thin" || mode=="soft"){
            auto visible=pixels(maskTarget),frame=pixels(target);
            int area=0,lit=0,miss=0,extra=0;
            for(int i=0;i<W*H;++i){
                bool hit=(visible[i]&255)!=0;
                bool changed=((frame[i]^base[i])&0xffffff)!=0;
                assert(!changed || hit);
                bool expected=(reference[i]&255)!=0;
                miss+=expected && !hit;
                extra+=hit && !expected;
                area+=hit;lit+=changed;
            }
            printf("%s %s: %d visible, %d outlined, 0 outside, FFP -%d +%d\n",
                   name.c_str(),mode.c_str(),area,lit,miss,extra);
            fflush(stdout);
            assert(miss==0 && extra==0);
            if(name=="hidden")assert(area==0 && lit==0);
            else assert(lit>0 && lit<area);
        }
    }
    // Drop an entire part from the opaque pass. It must not be reconstructed on clear depth.
    for(bool sample:{false,true}){
        check(device->BeginScene());
        check(device->SetRenderTarget(0,maskTarget));
        check(device->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0,1,0));
        device->SetRenderState(D3DRS_ALPHABLENDENABLE,0);
        device->SetRenderState(D3DRS_ZENABLE,1);
        drawMask(view,projection,sample);
        check(device->SetRenderTarget(0,target));
        check(device->EndScene());
        auto image=pixels(maskTarget);
        bool hit=std::any_of(image.begin(),image.end(),[](DWORD c){return (c&255)!=0;});
        assert(hit!=sample);
    }
}

int main(int argc,char** argv){
    assert(argc==4);
    _setmode(_fileno(stdin),_O_BINARY);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    HWND window=CreateWindowA("STATIC","outline",WS_POPUP,0,0,64,64,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);
    assert(api && window);
    D3DADAPTER_IDENTIFIER9 adapter;
    check(api->GetAdapterIdentifier(0,0,&adapter));
    puts(adapter.Description);
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferWidth=pp.BackBufferHeight=64;
    pp.BackBufferFormat=D3DFMT_X8R8G8B8;
    check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device));
    check(device->CreateRenderTarget(W,H,D3DFMT_X8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&target,nullptr));
    check(device->CreateOffscreenPlainSurface(W,H,D3DFMT_X8R8G8B8,D3DPOOL_SYSTEMMEM,&readback,nullptr));
    check(device->CreateTexture(W,H,1,D3DUSAGE_RENDERTARGET,D3DFMT_X8R8G8B8,D3DPOOL_DEFAULT,&mask,nullptr));
    check(mask->GetSurfaceLevel(0,&maskTarget));
    check(device->CreateTexture(W,H,1,D3DUSAGE_DEPTHSTENCIL,D3DFORMAT(MAKEFOURCC('I','N','T','Z')),
                                D3DPOOL_DEFAULT,&sceneDepth,nullptr));
    check(sceneDepth->GetSurfaceLevel(0,&depth));
    check(device->SetRenderTarget(0,target));
    check(device->SetDepthStencilSurface(depth));
    sky=pixelShader(argv[1],"Sky");
    maskVS=vertexShader(argv[2],"VSMask");
    maskPS=pixelShader(argv[2],"PSMask");
    visiblePS=pixelShader(argv[2],"PSVisibleMask");
    outlineVS=vertexShader(argv[2],"VSOutline");
    outline=pixelShader(argv[2],"PSOutline");
    load();
    device->SetRenderState(D3DRS_LIGHTING,0);
    device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
    device->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
    device->SetRenderState(D3DRS_TEXTUREFACTOR,0xffffffff);
    device->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
    device->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
    device->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
    device->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
    device->SetSamplerState(0,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR);
    std::string scene=argv[3];
    if(scene=="ship"){
        compare("near",Vec(-132,77,380),Vec(-10,16,260));
        compare("rear",Vec(-38,38,558),Vec(0,0,235));
        compare("side",Vec(180,92,330),Vec(-10,16,254));
        compare("far",Vec(-620,260,630),Vec(0,0,12));
        compare("hidden",Vec(160,-5,75),Vec(-20,25,253));
    }else{
        compare(scene,Vec(32,16,-32),Vec(6,3,-1));
        if(scene=="raised")compare("overlap",Vec(45,5,-12),Vec(5,3,0));
    }
    for(auto* tex:textures)tex->Release();
    maskVS->Release();maskPS->Release();visiblePS->Release();outlineVS->Release();sceneDepth->Release();
    outline->Release();sky->Release();mask->Release();maskTarget->Release();
    readback->Release();target->Release();depth->Release();
    device->Release();api->Release();DestroyWindow(window);
}
