// Isolate relief from cast shadows. Uses the installed RP9 HLSL function, the
// native procedural map and the real VMesh data, with a single directional light.
#define NOMINMAX
#include <windows.h>
#include <d3dx9.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <vector>
#include "../../src/RP9/RP9SurfaceFade.h"
#include "rock_detail.inl"

static void Check(HRESULT hr)
{
    if (FAILED(hr)) { printf("HRESULT %08lx\n",hr); exit(2); }
}

static ID3DXBuffer* Compile(std::string const& src, const char* profile)
{
    ID3DXBuffer *code=nullptr,*log=nullptr;
    HRESULT result=D3DXCompileShader(src.c_str(),unsigned(src.size()),nullptr,nullptr,"main",
        profile,D3DXSHADER_OPTIMIZATION_LEVEL3,&code,&log,nullptr);
    if (log) { puts((char*)log->GetBufferPointer()); log->Release(); }
    Check(result);
    return code;
}

static unsigned Count(std::ifstream& input)
{
    unsigned n=0;
    input.read((char*)&n,4);
    if (!input || n>32000000) exit(3);
    return n;
}

static IDirect3DTexture9* ReadTexture(IDirect3DDevice9* d,std::ifstream& input)
{
    std::vector<char> dds(Count(input));
    if (dds.empty()) return nullptr;
    input.read(dds.data(),dds.size());
    IDirect3DTexture9* texture=nullptr;
    Check(D3DXCreateTextureFromFileInMemoryEx(d,dds.data(),unsigned(dds.size()),
        D3DX_DEFAULT,D3DX_DEFAULT,D3DX_DEFAULT,0,D3DFMT_UNKNOWN,D3DPOOL_MANAGED,
        D3DX_FILTER_NONE,D3DX_FILTER_NONE,0,nullptr,nullptr,&texture));
    return texture;
}

static void CheckProfiles(IDirect3DDevice9* d,const std::string& folder,bool benchmark=false)
{
    std::ifstream input(folder+"surface_material.hlsl");
    std::ostringstream src;
    src << input.rdbuf();
    std::string text=src.str();
    for (const char* name : {"rock_fog.hlsli","rock_relief.hlsli"})
    {
        std::ifstream file(folder+name);
        std::ostringstream include;
        include << file.rdbuf();
        std::string key=std::string("#include \"")+name+"\"";
        text.replace(text.find(key),key.size(),include.str());
    }
    unsigned count=0;
    for (int quality=0;quality<=3;++quality)
    for (int variant=0;variant<8;++variant)
    {
        if(benchmark && (quality!=3 || variant!=0)) continue;
        std::string prefix;
        if (variant&4) prefix+="#define SURFACE_FOG_PAINT 1\n";
        prefix+="#define SURFACE_ROCK 1\n";
        if (variant&1) prefix+="#define SURFACE_NO_SHADOW 1\n";
        if (variant&2) prefix+="#define SURFACE_ENV_CUBE 1\n";
        std::string source="#define SURFACE_RELIEF_QUALITY "+std::to_string(quality)+
            "\n#define SURFACE_HIGHLIGHT_QUALITY "+std::to_string(quality)+"\n"+prefix+text;
        std::vector<std::string> jobs={source};
        if (Rp9SurfaceFade::Variant(prefix))
        {
            jobs.push_back(Rp9SurfaceFade::Wrap(source));
            jobs.push_back(Rp9SurfaceFade::Composite(source));
        }
        for (auto& job : jobs)
        {
            ULONGLONG start=GetTickCount64();
            ID3DXBuffer *code=nullptr,*log=nullptr;
            HRESULT result=D3DXCompileShader(job.c_str(),unsigned(job.size()),nullptr,nullptr,"PSMain",
                "ps_3_0",0,&code,&log,nullptr);
            if (log) { if(FAILED(result)) puts((char*)log->GetBufferPointer()); log->Release(); }
            Check(result);
            IDirect3DPixelShader9* ps=nullptr;
            Check(d->CreatePixelShader((DWORD*)code->GetBufferPointer(),&ps));
            ps->Release();
            code->Release();
            ++count;
            printf("%u q%d v%d %llu ms\n",count,quality,variant,GetTickCount64()-start);
            fflush(stdout);
        }
    }
    printf("Rock PS compiled and created: %u\n",count);
}

int main(int argc,char** argv)
{
    bool test=argc==2 && !strcmp(argv[1],"test");
    bool bench=argc==2 && !strcmp(argv[1],"bench");
    bool uv2=argc==2 && !strcmp(argv[1],"uv2");
    bool distance=uv2 || ((argc==2 || argc==3) && !strcmp(argv[1],"distance"));
    bool projection=uv2 || (distance && argc==3);
    bool preview=argc==2 && !strcmp(argv[1],"preview");
    const std::string folder=(test || preview || (distance && !projection) || bench) ? "D:/work/Freelancer-Decomp/DATA_EXTRA/SHADERS/" : "D:/Games/FL_MOD/DATA_EXTRA/SHADERS/";
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);
    if (!api) return 2;
    auto window=CreateWindowA("STATIC","rock probe",WS_POPUP,0,0,16,16,nullptr,nullptr,nullptr,nullptr);
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE; pp.SwapEffect=D3DSWAPEFFECT_DISCARD; pp.hDeviceWindow=window;
    pp.BackBufferWidth=1248; pp.BackBufferHeight=960;
    pp.EnableAutoDepthStencil=TRUE; pp.AutoDepthStencilFormat=D3DFMT_D24S8;
    IDirect3DDevice9* d=nullptr;
    Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&d));
    if(argc==2 && !strcmp(argv[1],"baseline")) {
        CheckProfiles(d,folder,true);
        return 0;
    }
    if(bench) {
        CheckProfiles(d,folder,true);
        CheckProfiles(d,"D:/Games/FL_MOD/DATA_EXTRA/SHADERS/",true);
        return 0;
    }
    std::string prefix=uv2 ? "#define ARCH_UV2 1\n" : "";
    auto vs=Compile(prefix+R"(
float4 camera:register(c0);
float4 clipZ:register(c1);
float4 main(float3 p:POSITION,float3 n:NORMAL,float2 uv:TEXCOORD0,
#ifdef ARCH_UV2
    float2 grain:TEXCOORD1,out float2 second:TEXCOORD3,
#endif
    out float3 pos:TEXCOORD0,out float3 normal:TEXCOORD1,out float2 tc:TEXCOORD2):POSITION
{
#ifdef ARCH_UV2
    second=grain;
#endif
    normal=n; pos=p; tc=uv;
    return float4(p.xy*camera.xy+p.z*camera.zw,p.z*clipZ.x+clipZ.y,p.z);
})","vs_3_0");
    if(test) CheckProfiles(d,folder);
    std::ifstream include(folder+"rock_relief.hlsli");
    std::ostringstream shader;
    shader << "#define SURFACE_ROCK 1\nsampler2D DiffuseMap:register(s0);\n" << include.rdbuf() << R"(
)";
    if(uv2)
    {
        std::ifstream surface(folder+"surface_material.hlsl");
        std::ostringstream src;
        src << surface.rdbuf();
        auto text=src.str();
        auto begin=text.rfind("sampler2D NomadDetail",text.find("float4 RockApplyDetail("));
        auto end=text.find("#endif",begin);
        if(begin==std::string::npos || end==std::string::npos) return 6;
        shader << "\n" << prefix << "struct SurfacePixel {float4 DetailUv;};\n" << text.substr(begin,end-begin);
    }
    shader << R"(
#ifndef ARCH_UV2
sampler2D Detail:register(s1);
#endif
float4 sun:register(c0);
float4 mode:register(c1);
float4 main(
#ifdef ARCH_UV2
    float2 second:TEXCOORD3,
#endif
    float3 pos:TEXCOORD0,float3 n:TEXCOORD1,float2 uv:TEXCOORD2):COLOR0
{
    float4 t=tex2D(DiffuseMap,uv);
    float cavity;
    float3 N=RockReliefNormalAt(pos,uv,normalize(n),t,ddx(uv),ddy(uv),
        RockStyle,RockStyle2,RockStyle3,RockLod,3,cavity);
    float direct=saturate(dot(N,sun.xyz));
    if(mode.y>0.5) return float4(direct.xxx,1);
    float3 base=t.rgb;
#ifdef ARCH_UV2
    SurfacePixel input;
    input.DetailUv=float4(second,0,0);
    base=RockApplyDetail(input,t,uv,ddx(uv),ddy(uv),ddx(input.DetailUv),ddy(input.DetailUv)).rgb;
#else
    if(mode.x>0.5) base*=2*tex2D(Detail,uv*(mode.w>0?mode.w:8)).rgb;
#endif
    float3 light=(float3(12,10,10)+direct*float3(255,245,225))/255;
    return float4(base*cavity*light*mode.z,1);
})";
    auto ps=Compile(shader.str(),"ps_3_0");
    IDirect3DVertexShader9* vert=nullptr;
    IDirect3DPixelShader9* pixel=nullptr;
    Check(d->CreateVertexShader((DWORD*)vs->GetBufferPointer(),&vert));
    Check(d->CreatePixelShader((DWORD*)ps->GetBufferPointer(),&pixel));
    vs->Release(); ps->Release();
    Check(d->SetVertexShader(vert)); Check(d->SetPixelShader(pixel));
    Check(d->SetFVF(D3DFVF_XYZ|D3DFVF_NORMAL|(uv2 ? D3DFVF_TEX2 : D3DFVF_TEX1)));
    Check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    Check(d->SetRenderState(D3DRS_ZENABLE,TRUE));
    for (unsigned s : {0,1,13})
    {
        Check(d->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR));
        Check(d->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_ANISOTROPIC));
        Check(d->SetSamplerState(s,D3DSAMP_MAXANISOTROPY,8));
        Check(d->SetSamplerState(s,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR));
    }
    auto rock=MakeDetail(d);
    Check(d->SetTexture(13,rock));
    IDirect3DSurface9* target=nullptr;
    Check(d->GetRenderTarget(0,&target));
    std::ifstream input(distance?"distance.bin":"scene.bin",std::ios::binary);
    float camera[4],sun[4];
    input.read((char*)camera,sizeof(camera)); input.read((char*)sun,sizeof(sun));
    Check(d->SetVertexShaderConstantF(0,camera,1));
    Check(d->SetPixelShaderConstantF(0,sun,1));
    for (unsigned i=Count(input); i; --i)
    {
        std::string name(Count(input),' ');
        input.read(name.data(),name.size());
        if(test) name="fix_"+name;
        if(preview) name="preview_"+name;
        float z[4]={1,-100,0,0};
        if(distance)
        {
            bool depth=name.find("_off")==std::string::npos;
            if(projection)
            {
                if(name.find("series_near_")==std::string::npos)
                {
                    // Match FDirectX9::SetPerspective at the distant solar far plane.
                    float nearPlane=uv2 ? 3.6f : std::stof(argv[2]);
                    float farPlane=250000;
                    if(uv2) input.read((char*)&farPlane,4);
                    if(!(nearPlane>0 && nearPlane<farPlane)) return 5;
                    float inv=float(1.0/(double(farPlane)-nearPlane));
                    z[0]=float(double(farPlane)*inv);
                    z[1]=float(-double(farPlane)*nearPlane*inv);
                }
                if(!uv2) name="depth_"+std::string(argv[2])+"_"+name;
            }
            Check(d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
            Check(d->SetRenderState(D3DRS_ZENABLE,depth));
            Check(d->SetRenderState(D3DRS_ZWRITEENABLE,depth));
            Check(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_CW));
        }
        Check(d->SetVertexShaderConstantF(1,z,1));
        Check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff121925,1,0));
        Check(d->BeginScene());
        for (unsigned j=Count(input); j; --j)
        {
            float style[16],mode[4];
            input.read((char*)style,sizeof(style));
            input.read((char*)mode,sizeof(mode));
            Check(d->SetPixelShaderConstantF(102,style,4));
            Check(d->SetPixelShaderConstantF(1,mode,1));
            auto diffuse=ReadTexture(d,input);
            auto detail=ReadTexture(d,input);
            Check(d->SetTexture(0,diffuse));
            Check(d->SetTexture(1,detail));
            unsigned count=Count(input);
            if(uv2)
            {
                float rate=mode[3];
                float flags[4]={5,rate<0 ? 1.f : 0.f,rate>0 ? 1.f : 0.f,mode[0]};
                float matrix[16]={rate,0,0,0,0,rate,0,0,0,0,1,0,0,0,0,1};
                Check(d->SetPixelShaderConstantF(97,flags,1));
                Check(d->SetPixelShaderConstantF(98,matrix,4));
            }
            unsigned stride=uv2 ? 10 : 8;
            std::vector<float> mesh(count*3*stride);
            input.read((char*)mesh.data(),mesh.size()*4);
            if(!input) return 4;
            Check(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST,count,mesh.data(),stride*4));
            diffuse->Release();
            if(detail) detail->Release();
        }
        Check(d->EndScene());
        if(projection) Check(d->Clear(0,nullptr,D3DCLEAR_ZBUFFER,0,1,0));
        Check(D3DXSaveSurfaceToFileA(name.c_str(),D3DXIFF_PNG,target,nullptr,nullptr));
        puts(name.c_str());
    }
    target->Release(); rock->Release(); pixel->Release(); vert->Release();
    d->Release(); api->Release(); DestroyWindow(window);
}

