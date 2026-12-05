#include <windows.h>
#include <d3dx9.h>
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>
#include "star_sphere.h"

void Check(HRESULT h){if(FAILED(h)){printf("HRESULT %08lx\n",h);exit(2);}}
float Clamp(float x,float a,float b){return std::fmax(a,std::fmin(b,x));}
bool available=true,GbProgramFailed=false,GbSolarPostBurnthrough=true;
float immersion=1;
float SolarVisualImmersion(){return immersion;}
namespace RenderEx {bool IsAvailable(){return available;}}
struct Settings {float Enabled=1,SunScatterStrength=.9f,SunScatterCoreScale=.14f;
                 float SunScatterColour[3]={.62f,.45f,1};} GSettings;
struct FVolumeEntry {Settings Settings;float Strength=1;bool bInside=true;} GEntries[2];
int GFrameLightingCount=1;
namespace NebulaVolume {bool SunScatter(float*,float*,float*);}

struct Draw {FStarGlowDesc desc;float size,alpha;};
std::vector<Draw> draws;
IDirect3DDevice9* device=nullptr;
IDirect3DTexture9* glow=nullptr;
const unsigned W=1360,H=768;
bool record=true;
struct Vertex {float x,y,z,rhw;DWORD colour;float u,v;};
DWORD Rgb(float const* c,float gain,float alpha){return D3DCOLOR_COLORVALUE(Clamp(c[0]*gain,0,1),Clamp(c[1]*gain,0,1),Clamp(c[2]*gain,0,1),alpha);}
void StarGlowDrawBillboard(FStarGlowDesc* desc,float const*,float scale,float const*,float const*,float alpha,bool=true){
    if(record)draws.push_back({*desc,scale,alpha});
    if(!device)return;
    float r=desc->Scale*scale;
    const float xy[10][2]={{0,0},{-1,-1},{0,-1},{1,-1},{1,0},{1,1},{0,1},{-1,1},{-1,0},{-1,-1}};
    Vertex v[10];
    for(int i=0;i<10;++i)v[i]={W*.5f+xy[i][0]*r-.5f,H*.5f+xy[i][1]*r-.5f,.8f,1,
        Rgb(i?desc->OuterColor:desc->InnerColor,desc->Field4C?1:alpha,desc->Field4C?alpha:1),.5f+.5f*xy[i][0],.5f+.5f*xy[i][1]};
    Check(device->SetTexture(0,glow));
    Check(device->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE));
    Check(device->SetRenderState(D3DRS_SRCBLEND,desc->Field4C?D3DBLEND_SRCALPHA:D3DBLEND_ONE));
    Check(device->SetRenderState(D3DRS_DESTBLEND,desc->Field4C?D3DBLEND_INVSRCALPHA:D3DBLEND_INVSRCCOLOR));
    Check(device->DrawPrimitiveUP(D3DPT_TRIANGLEFAN,8,v,sizeof(Vertex)));
}
#include "scatter_production.inl"

void Query(IDirect3DQuery9* q,void* value,unsigned size){
    DWORD start=GetTickCount();HRESULT h;
    while((h=q->GetData(value,size,D3DGETDATA_FLUSH))==S_FALSE){assert(GetTickCount()-start<15000);Sleep(0);}
    Check(h);
}

int main(){
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    FStarGlowDesc native={};native.Scale=8;native.Field48=1;native.Field4C=1;
    const float inner[3]={1,.8f,.3f},outer[3]={.9f,.5f,.3f};
    memcpy(native.InnerColor,inner,sizeof(inner));memcpy(native.OuterColor,outer,sizeof(outer));
    float point[3]={},colour[3],strength=0,core=0;
    auto draw=[&](){draws.clear();return DrawNebulaSunScatter(&native,point,70,point,point,.8f);};
    auto original=native;
    assert(draw()&&draws.size()==2);
    assert(!memcmp(&native,&original,sizeof(native)));
    assert(draws[0].desc.Scale==native.Scale&&draws[0].desc.Field48==native.Field48);
    assert(draws[1].desc.Scale==native.Scale*.14f);
    GbSolarPostBurnthrough=false;assert(!draw()&&draws.empty());GbSolarPostBurnthrough=true;
    for(int mode=0;mode<5;++mode){
        available=mode!=0;GbProgramFailed=mode==1;GSettings.Enabled=mode==2?0.f:1.f;
        GFrameLightingCount=mode==3?0:1;GEntries[0].bInside=mode!=4;
        assert(!draw()&&draws.empty());
    }
    available=true;GbProgramFailed=false;GSettings.Enabled=1;GFrameLightingCount=1;GEntries[0].bInside=true;
    GEntries[0].Settings.SunScatterStrength=0;assert(!draw());GEntries[0].Settings.SunScatterStrength=.9f;
    immersion=0;assert(!draw());immersion=.001f;assert(!draw());immersion=.5f;assert(draw());
    auto half=draws[0].desc;immersion=1;assert(draw());
    for(int i=0;i<3;++i)assert(std::abs(half.InnerColor[i]-(native.InnerColor[i]+draws[0].desc.InnerColor[i])*.5f)<1e-6f);
    assert(draws[1].desc.Field48==native.Field48&&draws[1].desc.Field4C==native.Field4C);
    assert(std::abs(draws[1].alpha-.8f*.9f)<1e-6f);
    native.Field4C=0;assert(draw()&&draws[1].desc.Field4C==0&&draws[1].alpha==.8f);native.Field4C=1;
    GFrameLightingCount=2;GEntries[1].Settings.SunScatterStrength=.2f;
    assert(NebulaVolume::SunScatter(colour,&strength,&core)&&strength==.9f);GFrameLightingCount=1;
    puts("PASS actual scatter selection/draw: opt-out, low/off, failure, outside, smooth weight, unmodified native descriptor/halo size, alpha and screen fade");

    HWND window=CreateWindowA("STATIC","Scatter GPU check",WS_POPUP,0,0,W,H,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    IDirect3D9* api=Direct3DCreate9(D3D_SDK_VERSION);assert(api);
    D3DPRESENT_PARAMETERS pp={};pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=W;pp.BackBufferHeight=H;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    pp.EnableAutoDepthStencil=TRUE;pp.AutoDepthStencilFormat=D3DFMT_D24S8;
    Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&device));
    Check(D3DXCreateTextureFromFileA(device,"glow2.tga",&glow));
    Check(device->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE|D3DFVF_TEX1));
    Check(device->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_MODULATE));
    Check(device->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_TEXTURE));
    Check(device->SetTextureStageState(0,D3DTSS_ALPHAARG2,D3DTA_DIFFUSE));
    Check(device->SetRenderState(D3DRS_LIGHTING,FALSE));Check(device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE));
    Check(device->SetRenderState(D3DRS_ZENABLE,TRUE));Check(device->SetRenderState(D3DRS_ZWRITEENABLE,FALSE));
    Check(device->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
    Check(device->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR));Check(device->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR));
    Check(device->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP));Check(device->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP));
    IDirect3DSurface9 *back=nullptr,*read=nullptr;Check(device->GetRenderTarget(0,&back));
    Check(device->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&read,nullptr));
    for(int improved=0;improved<2;++improved){
        Check(device->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff121026,1,0));
        // A foreground blocker beside the centre. Far depth stays behind both glows.
        D3DRECT foreground={int(W/2-48),int(H/2-180),int(W/2-16),int(H/2+180)};
        Check(device->Clear(1,&foreground,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff090713,.3f,0));
        Check(device->BeginScene());
        if(improved)draw();else StarGlowDrawBillboard(&native,point,70,point,point,.8f);
        Check(device->EndScene());Check(device->GetRenderTargetData(back,read));
        D3DLOCKED_RECT lock;Check(read->LockRect(&lock,nullptr,D3DLOCK_READONLY));
        DWORD const* row=(DWORD*)((char*)lock.pBits+H/2*lock.Pitch);
        assert((row[W/2-32]&0xffffff)==0x090713);assert((row[W/2]&0xffffff)!=0x121026);
        assert((row[W/2-559]&0xffffff)==0x121026); // native glow has transparent margins
        Check(read->UnlockRect());
        Check(D3DXSaveSurfaceToFileA(improved?"scatter_after.png":"scatter_before.png",D3DXIFF_PNG,back,nullptr,nullptr));
    }
    puts("PASS GPU foreground depth occludes wide halo and core; unobstructed/far background receives light");
    IDirect3DQuery9 *start,*end,*frequency,*disjoint;
    Check(device->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&start));Check(device->CreateQuery(D3DQUERYTYPE_TIMESTAMP,&end));
    Check(device->CreateQuery(D3DQUERYTYPE_TIMESTAMPFREQ,&frequency));Check(device->CreateQuery(D3DQUERYTYPE_TIMESTAMPDISJOINT,&disjoint));
    record=false;std::vector<double> times[2];
    for(int frame=0;frame<48;++frame)for(int mode=0;mode<2;++mode){
        int improved=(frame+mode)%2;
        Check(device->BeginScene());Check(disjoint->Issue(D3DISSUE_BEGIN));Check(start->Issue(D3DISSUE_END));
        for(int batch=0;batch<32;++batch){
            if(improved)DrawNebulaSunScatter(&native,point,70,point,point,.8f);
            else StarGlowDrawBillboard(&native,point,70,point,point,.8f);
        }
        Check(end->Issue(D3DISSUE_END));Check(disjoint->Issue(D3DISSUE_END));Check(frequency->Issue(D3DISSUE_END));Check(device->EndScene());
        UINT64 a,b,hz;BOOL bad;Query(end,&b,8);Query(start,&a,8);Query(frequency,&hz,8);Query(disjoint,&bad,4);
        if(frame>=8&&!bad&&hz)times[improved].push_back(double(b-a)*1000/hz/32);
    }
    FILE* report=fopen("gpu.json","wb");assert(report);fprintf(report,"{");
    for(int i=0;i<2;++i){auto& t=times[i];assert(t.size()>30);std::sort(t.begin(),t.end());
        printf("%s halo median %.6f ms p95 %.6f ms\n",i?"scatter":"native",t[t.size()/2],t[(t.size()-1)*95/100]);
        fprintf(report,"%s\"%s_ms\":%.9f",i?",":"",i?"scatter":"native",t[t.size()/2]);}
    fprintf(report,"}\n");fclose(report);
    return 0;
}
