// Standalone Sigma-8 [Exterior] test. Only the device, camera and zone are fixtures.
// geometry.inl is the client's placement, sorting and both original drawing routines.
#define NOMINMAX
#include <windows.h>
#include <d3dx9.h>
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <io.h>
#include <vector>
#include <cstdint>
#include <string>

unsigned CreateID(char const* name) { return unsigned(std::hash<std::string>{}(name)); }

constexpr int Width=1440, Height=810;
using Vector = D3DXVECTOR3;
struct Matrix {float E[3][3];};
struct FVector {float X,Y,Z;};
struct FTransform {Matrix Rotation; FVector Translation;};
struct ICamera
{
    FTransform Pose;
    float const* GetPosition() {return &Pose.Translation.X;}
    float const* GetViewTransform() {return &Pose.Rotation.E[0][0];}
    float GetFovYDeg() {return 25.f;}
    float GetAspect() {return float(Width)/Height;}
    int const* GetViewport() {static int r[]={0,0,Width-1,Height-1};return r;}
    FTransform* GetOrientation() {return &Pose;}
    int ClassifySphere(float const*,float) {return 3;}
};
struct FEffectBase {void SetIntensity(float){}};
struct Math
{
    void InverseTransform(FVector& result, FTransform const& camera, FVector point)
    {
        float x=point.X-camera.Translation.X;
        float y=point.Y-camera.Translation.Y;
        float z=point.Z-camera.Translation.Z;
        auto& m=camera.Rotation.E;
        result.X=x*m[0][0]+y*m[1][0]+z*m[2][0];
        result.Y=x*m[0][1]+y*m[1][1]+z*m[2][1];
        result.Z=x*m[0][2]+y*m[1][2]+z*m[2][2];
    }
} mathApi;
Math* AcquireNebulaMath(){return &mathApi;}
float Vec3Length(float* p){return sqrtf(p[0]*p[0]+p[1]*p[1]+p[2]*p[2]);}
namespace Universe
{
    enum {ZoneShapeSphere,ZoneShapeEllipsoid};
    struct IZone
    {
        int GetShape() {return ZoneShapeEllipsoid;}
        Vector Centre, Axes;
        Matrix Orientation;
        Vector GetSize(){return Axes;}
        Vector GetPos(){return Centre;}
        Matrix GetOrientation(){return Orientation;}
        float GetRadius(){return Axes.z;}
        float GetRadiusAlong(Vector v)
        {
            Vector u;
            for(int i=0;i<3;i++)
                u[i]=(v.x*Orientation.E[0][i]+v.y*Orientation.E[1][i]+v.z*Orientation.E[2][i])/Axes[i];
            return D3DXVec3Length(&v)/D3DXVec3Length(&u);
        }
        Vector GetSurfacePoint(Vector point)
        {
            Vector d=point-Centre;
            return Centre+d*(GetRadiusAlong(d)/D3DXVec3Length(&d));
        }
    };
}
struct FNebulaEffect
{
    char Raw[0x20]; Universe::IZone* Zone; char Rest[0x298-0x24];
    float FogDistance,FogNear,Fog[3],FogStart;
    template<class T> T& At(int offset) {return *reinterpret_cast<T*>(reinterpret_cast<char*>(this)+offset);}
};
static_assert(sizeof(FNebulaEffect)==0x2b0);
float G_NebulaDetail=1,G_NebulaDetailEase=1,G_NebulaDetailMix=1,G_NebulaDetailFog=1;
struct FTexShape {float U0,V0,U1,V1; int Field04=1; int Texture=0;};
struct PixelDesc {int HasAlpha=1;} Alpha;
PixelDesc* PixelFormatGetDesc(int){return &Alpha;}
int PixelFormatFromD3D(int){return 0;}
namespace DALib
{
    struct Stub
    {
        void GetGroupPixelFormat(int,void*,int*){}
        void GetRenderState(int,int*){}
        void SetRenderState(int,int){}
    } Item, *TextureLib=&Item, *Pipeline=&Item;
}

using Texture=IDirect3DTexture9*;
IDirect3DDevice9* Device;
IDirect3DSurface9 *Target,*Cpu;
IDirect3DVertexShader9* VS;
IDirect3DPixelShader9* PS;
Texture Atlas[2];
float V[32],P[28];
bool Native;
struct Vertex {Vector XYZ;DWORD Colour;float U,V;};
std::vector<Vertex> Quads, Mesh;
std::vector<Vertex> Reference[2];
Vertex Current;
enum class Material {Original, Shader};
enum class Layer {Both, Clouds, Fill};
Material Mode;
unsigned CloudCount, FillCount;
#define Check(call) do{HRESULT hr=(call); if(FAILED(hr)){fprintf(stderr,"D3D9 %08lx at %d\n",hr,__LINE__);exit(1);}}while(0)

void Win3DBegin(int){Quads.clear();}
void Win3DTexCoord2f(float u,float v){Current.U=u;Current.V=v;}
void Win3DColor4f(float r,float g,float b,float a){
    Current.Colour=D3DCOLOR_COLORVALUE(r,g,b,std::clamp(a,0.f,1.f));
}
void Win3DColor3f(float r,float g,float b){Win3DColor4f(r,g,b,1);}
void Win3DVertex3f(float x,float y,float z){Current.XYZ={x,y,z};Quads.push_back(Current);}
void Win3DEnd(){}
void Win3DSetBlendFunc(int,int){}
void Win3DSetDepthWrite(int){}
void Win3DEnable(int){}
void Win3DDisable(int){}
void Win3DBindTexture(void*){}
void Win3DApplyCamera(ICamera*){}
void* TexShapeGetGpuHandle(FTexShape*,int){return nullptr;}
enum {kWin3DQuads,kWin3DLightingCap,kWin3DCullFace,kWin3DDepthTest,kWin3DBlend,
      kWin3DBlendSrcAlpha,kWin3DBlendInvSrcAlpha,kWin3DBlendOne};
namespace NebulaVolume {float ExteriorOpacity(FNebulaEffect*,bool){return 1;}}
namespace NebulaExterior
{
    void Draw(FNebulaEffect* Field,bool Fill)
    {
        assert(!Quads.empty() && Quads.size()%4==0);
        if(Fill)FillCount=unsigned(Quads.size()/4);
        else CloudCount=unsigned(Quads.size()/4);
        if(Mode==Material::Original)Reference[Fill]=Quads;
        else if(!Reference[Fill].empty())
        {
            assert(Reference[Fill].size()==Quads.size());
            assert(!memcmp(Reference[Fill].data(),Quads.data(),Quads.size()*sizeof(Vertex)));
        }
        Mesh.clear();
        for(size_t i=0;i<Quads.size();i+=4)
        {
            for(int j:{0,1,2,0,2,3})
            {
                auto p=Quads[i+j];
                p.XYZ-=Field->Zone->Centre;
                Mesh.push_back(p);
            }
        }
        P[7]=Fill?1.f:0.f;
        float start=Field->FogStart;
        P[10]=start;
        float end=start+Field->FogDistance+20*std::max(0.f,start-Field->FogNear);
        P[11]=Fill?0.f:1.f/(end-start);
        Check(Device->SetTexture(0,Atlas[Fill]));
        if(Native)
        {
            DWORD nearBits,farBits;
            memcpy(&nearBits,&start,sizeof(float));
            memcpy(&farBits,&end,sizeof(float));
            Check(Device->SetRenderState(D3DRS_FOGSTART,nearBits));
            Check(Device->SetRenderState(D3DRS_FOGEND,farBits));
            Check(Device->SetRenderState(D3DRS_FOGCOLOR,D3DCOLOR_COLORVALUE(P[12],P[13],P[14],1)));
            Check(Device->SetRenderState(D3DRS_FOGENABLE,!Fill));
        }
        else Check(Device->SetPixelShaderConstantF(0,P,7));
        Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,UINT(Mesh.size()/3),Mesh.data(),sizeof(Vertex)));
    }
    void EndFill(FNebulaEffect* f,ICamera*){Draw(f,true);}
    void EndClouds(FNebulaEffect* f,ICamera*){Draw(f,false);}
}
#define FREELANCER_RP9
#include "geometry.inl"

float Clamp(float x,float low,float high){return std::clamp(x,low,high);}
#include "distance.inl"

void Compile(char const* file,char const* entry,IDirect3DPixelShader9** pixel)
{
    ID3DXBuffer *code=nullptr,*errors=nullptr,*listing=nullptr;
    auto hr=D3DXCompileShaderFromFileA(file,nullptr,nullptr,entry,pixel?"ps_3_0":"vs_3_0",
                                      D3DXSHADER_OPTIMIZATION_LEVEL3,&code,&errors,nullptr);
    if(errors)fprintf(stderr,"%s\n",(char*)errors->GetBufferPointer());
    Check(hr);
    DWORD* bytes=(DWORD*)code->GetBufferPointer();
    Check(D3DXDisassembleShader(bytes,FALSE,nullptr,&listing));
    fprintf(stderr,"%s %s",entry,strstr((char*)listing->GetBufferPointer(),"approximately"));
    if(pixel)Check(Device->CreatePixelShader(bytes,pixel));
    else Check(Device->CreateVertexShader(bytes,&VS));
    code->Release();listing->Release();
}

void Setup(char const* shader)
{
    HWND window=CreateWindowA("STATIC","Exterior",WS_POPUP,0,0,64,64,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    auto* api=Direct3DCreate9(D3D_SDK_VERSION);
    assert(api && window);
    D3DADAPTER_IDENTIFIER9 adapter;
    Check(api->GetAdapterIdentifier(0,0,&adapter));
    fprintf(stderr,"%s\n",adapter.Description);
    D3DPRESENT_PARAMETERS pp={};
    pp.Windowed=TRUE;pp.BackBufferWidth=pp.BackBufferHeight=64;
    pp.SwapEffect=D3DSWAPEFFECT_DISCARD;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
    Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&Device));
    Check(Device->CreateRenderTarget(Width,Height,D3DFMT_X8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&Target,nullptr));
    Check(Device->CreateOffscreenPlainSurface(Width,Height,D3DFMT_X8R8G8B8,D3DPOOL_SYSTEMMEM,&Cpu,nullptr));
    Check(Device->SetRenderTarget(0,Target));
    Compile(shader,"VSMain",nullptr);
    Compile(shader,"PSMain",&PS);
    // Win3D ApplyTextureStages: modulate atlas and diffuse for both colour and alpha.
    Check(Device->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_MODULATE));
    Check(Device->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_TEXTURE));
    Check(Device->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_DIFFUSE));
    Check(Device->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_MODULATE));
    Check(Device->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_TEXTURE));
    Check(Device->SetTextureStageState(0,D3DTSS_ALPHAARG2,D3DTA_DIFFUSE));
    Check(Device->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE));
    Check(Device->SetTextureStageState(1,D3DTSS_ALPHAOP,D3DTOP_DISABLE));
    Check(Device->SetRenderState(D3DRS_LIGHTING,FALSE));
    Check(Device->SetRenderState(D3DRS_FOGVERTEXMODE,D3DFOG_LINEAR));
    Device->SetRenderState(D3DRS_ZENABLE,0);
    Device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
    Device->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
    Device->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
    Device->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
    for(int s:{0,1})
    {
        Device->SetSamplerState(s,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
        Device->SetSamplerState(s,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
    }
    Device->SetSamplerState(0,D3DSAMP_MIPFILTER,D3DTEXF_LINEAR);
    Device->SetSamplerState(0,D3DSAMP_ADDRESSU,D3DTADDRESS_CLAMP);
    Device->SetSamplerState(0,D3DSAMP_ADDRESSV,D3DTADDRESS_CLAMP);
}

static FTexShape atlasUV[]={{0,0,.5,.5},{.5,0,1,.5},{0,.5,.5,1},{.5,.5,1,1}};
static FTexShape fillUV{0,0,1,1};

void LoadAtlas(FNebulaEffect& f,const char* clouds,const char* fill)
{
    static std::string loaded[2];
    const char* names[]={clouds,fill};
    for(int s=0;s<2;s++)
    {
        if(loaded[s]==names[s])continue;
        loaded[s]=names[s];
        if(Atlas[s])Atlas[s]->Release();
        if(loaded[s]=="crow_circle")
        {
            Check(D3DXCreateTextureFromFileA(Device,"crow_circle.dds",&Atlas[s]));
            continue;
        }
        Check(Device->CreateTexture(2048,2048,7,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&Atlas[s],nullptr));
        for(unsigned level=0;level<7;level++)
        {
            char path[80];
            sprintf_s(path,"%s_%u.tga",names[s],level);
            IDirect3DSurface9* surface=nullptr;
            Check(Atlas[s]->GetSurfaceLevel(level,&surface));
            Check(D3DXLoadSurfaceFromFileA(surface,nullptr,nullptr,path,nullptr,D3DX_FILTER_NONE,0,nullptr));
            surface->Release();
        }
    }
    f.At<FTexShape*>(0x5c)=&fillUV;
    for(int t=0;t<4;t++)
    {
        f.At<FTexShape*>(0x60+t*4)=atlasUV+t;
        f.At<float>(0x80+t*4)=1.f;
    }
    f.At<int>(0xa0)=4;
}

void Initialise(int id,FNebulaEffect& f)
{
    bool edge=id!=4;
    auto& z=*f.Zone;
    z.Centre=id==1?Vector(43000,0,-27000):id==2?Vector(42000,0,30000):Vector(-40000,0,-65000);
    z.Axes=id==1?Vector(13000,13000,18000):id==2?Vector(15000,15000,25000):Vector(10000,9000,13000);
    float a=D3DXToRadian(id==1?25.f:id==2?-25.f:-60.f);
    z.Orientation={cosf(a),0,sinf(a),0,1,0,-sinf(a),0,cosf(a)};
    LoadAtlas(f,edge?"edge_exterior":"generic_exterior",edge?"edge_circle":"nebula_circle2");
    f.At<float>(0xa4)=edge?7000.f:8000.f;
    f.At<float>(0xb4)=.75f;
    f.At<int>(0xbc)=edge?7:3;
    f.At<int>(0xc0)=3;
    f.At<int>(0xc4)=edge?7:8;
    f.At<float>(0xc8)=edge?.75f:.8f;
    f.At<float>(0xcc)=edge?1.25f:1.2f;
    f.At<float>(0xd0)=.5f;
    f.At<float>(0xd4)=.5f;
    f.At<int>(0xd8)=1;
    f.FogDistance=edge?2500.f:3000.f;
    f.FogNear=edge?200.f:600.f;
    Vector tint=edge?Vector(170,170,170):Vector(50,45,25);
    Vector fog=edge?Vector(40,80,60):Vector(40,20,10);
    for(int i=0;i<3;i++)
    {
        f.At<float>(0xa8+i*4)=tint[i]/255;
        P[12+i]=f.Fog[i]=fog[i]/255;
    }
    RibbonConstants(*RibbonsFor(CreateID("sig8"),"gen_sig8",edge?"edge":"rheinland"),P);
    srand(7458+id);
    NebulaRebuild(&f);
}

std::vector<DWORD> ReadPixels();

std::vector<DWORD> Render(FNebulaEffect& f,Vector eye,float time,Material mode,
                          Layer layer=Layer::Both,bool forceNear=false,bool nativeFill=false)
{
    Mode=mode;
    FillCount=CloudCount=0;
    auto& z=*f.Zone;
    Vector delta=eye-z.Centre;
    f.FogStart=f.FogNear+std::max(0.f,D3DXVec3Length(&delta)-z.GetRadiusAlong(delta));
    f.At<float>(0x54)=2.f;
    NebulaOrientBolts(&f,eye.x,eye.y,eye.z);
    Vector up(0,1,0);
    D3DXMATRIX view,projection;
    D3DXMatrixLookAtLH(&view,&eye,&z.Centre,&up);
    D3DXMatrixPerspectiveFovLH(&projection,.88f,float(Width)/Height,1.f,200000.f);
    ICamera cam={};
    cam.Pose.Translation={eye.x,eye.y,eye.z};
    for(int i=0;i<3;i++)
    {
        for(int j=0;j<3;j++)
        {
            V[4*i+j]=view(j,i);
            // The client looks down -Z. D3DXMatrixLookAtLH and the GPU use +Z.
            cam.Pose.Rotation.E[j][i]=view(j,i)*(i==2?-1.f:1.f);
        }
        V[4*i+3]=-delta[i];
    }
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)V[12+i*4+j]=projection(j,i);
    V[28]=V[29]=1.f;
    P[3]=time;
    P[15]=NearbyDetail(f.FogStart-f.FogNear,std::min({z.Axes.x,z.Axes.y,z.Axes.z}));
    Native=mode==Material::Original || (P[15]<=0 && !forceNear);
    Check(Device->Clear(0,nullptr,D3DCLEAR_TARGET,0xff050911,1,0));
    Check(Device->BeginScene());
    Check(Device->SetRenderState(D3DRS_FOGENABLE,FALSE));
    if(Native || nativeFill)
    {
        // Independent fixed-function reference. Mesh positions are relative to the field.
        D3DXMATRIX localView;
        Vector origin(0,0,0);
        D3DXMatrixLookAtLH(&localView,&delta,&origin,&up);
        Check(Device->SetTexture(1,nullptr));
        Check(Device->SetVertexShader(nullptr));
        Check(Device->SetPixelShader(nullptr));
        Check(Device->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE|D3DFVF_TEX1));
        Check(Device->SetTransform(D3DTS_VIEW,&localView));
        Check(Device->SetTransform(D3DTS_PROJECTION,&projection));
    }
    if(nativeFill && !Native)
    {
        Native=true;
        NebulaUpdateBoltCamera(&f,eye.x,eye.y,eye.z,&cam);
        Native=false;
    }
    if(!Native)
    {
        Check(Device->SetVertexShader(VS));
        Check(Device->SetPixelShader(PS));
        Check(Device->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE|D3DFVF_TEX1));
        Check(Device->SetVertexShaderConstantF(0,V,8));
    }
    if(layer!=Layer::Clouds && (!nativeFill || Native))NebulaUpdateBoltCamera(&f,eye.x,eye.y,eye.z,&cam);
    if(layer!=Layer::Fill)NebulaDrawBolts(&f,&cam);
    assert((CloudCount>0)==(layer!=Layer::Fill));
    assert((FillCount>0)==(layer!=Layer::Clouds));
    Check(Device->EndScene());
    return ReadPixels();
}

std::vector<DWORD> ReadPixels()
{
    Check(Device->GetRenderTargetData(Target,Cpu));
    D3DLOCKED_RECT lr;
    Check(Cpu->LockRect(&lr,nullptr,D3DLOCK_READONLY));
    std::vector<DWORD> pixels(Width*Height);
    for(int y=0;y<Height;y++)memcpy(pixels.data()+y*Width,(char*)lr.pBits+lr.Pitch*y,Width*4);
    Check(Cpu->UnlockRect());
    return pixels;
}

int Difference(std::vector<DWORD> const& a,std::vector<DWORD> const& b)
{
    int count=0;
    for(size_t i=0;i<a.size();i++)
        if((a[i]&0xffffff)!=(b[i]&0xffffff))++count;
    return count;
}

#ifndef EXTERIOR_WORLD
int main(int argc,char** argv)
{
    assert(argc>=3 && argc<=5);
    bool const video=argc>3;
    int const fixed=argc==5?std::atoi(argv[4]):0;
    if(video)_setmode(_fileno(stdout),_O_BINARY);
    setbuf(stdout,nullptr);
    Setup(argv[1]);
    // The existing Rheinland profile fades over 10% of its smallest radius
    // outside the noisy shell. Only the original exterior is drawn beyond it.
    float previous=0;
    float halo=.06f/std::hypot(std::sin(D3DX_PI/3)/10000,std::cos(D3DX_PI/3)/13000);
    for(int gap=4000;gap>=-3600;--gap)
    {
        float t=Clamp(1-(gap-halo)/900,0,1);
        float mix=ExteriorVolumeMix(t*t*(3-2*t),std::max(0,gap),Clamp(-gap/3600.f,0,1),3600,1);
        assert(mix>=previous && mix-previous<.0006f);
        if(gap>=halo+900)assert(mix==0);
        if(gap==0)assert(std::abs(mix-.352f)<1e-5f);
        if(gap==-3600)assert(mix==1);
        if(!video && gap%600==0)printf("gap %d m: %.5f volume\n",gap,mix);
        previous=mix;
    }
    for(int id:{1,2,4})
    {
        if(fixed && fixed!=id)continue;
        Universe::IZone zone={};
        FNebulaEffect f={};
        f.Zone=&zone;
        Initialise(id,f);
        Vector eye=id==1?Vector(-6000,5500,-31500):id==2?Vector(24000,3000,-35000):Vector(-15000,7000,-42000);
        if(video)
        {
            for(int frame=0;frame<(fixed?360:180);frame++)
            {
                Vector path=zone.Centre+(eye-zone.Centre)*.52f;
                if(!fixed)
                {
                    float t=frame/179.f;
                    float u=t*t*(3-2*t);
                    path=zone.Centre+(eye-zone.Centre)*(1.08f-.55f*u);
                    Vector right(eye.z-zone.Centre.z,0,zone.Centre.x-eye.x);
                    path+=right*(.07f*sinf(t*3.14159265f));
                }
                auto pixels=Render(f,path,(fixed?10.f:0.f)+frame/30.f,Material::Shader);
                if(fwrite(pixels.data(),sizeof(DWORD),pixels.size(),stdout)!=pixels.size())return 2;
            }
            operator delete(f.At<void*>(0xe0));
            continue;
        }
        auto compare=[&](Vector position,float time,char const* view)
        {
            for(auto mode:{Material::Original,Material::Shader})
            {
                char const* material=mode==Material::Original?"original":"shader";
                auto capture=[&](Layer layer,char const* name)
                {
                    auto pixels=Render(f,position,time,mode,layer);
                    char file[1024];
                    sprintf_s(file,"%s/neb%d_%s_%s_%s.png",argv[2],id,view,name,material);
                    Check(D3DXSaveSurfaceToFileA(file,D3DXIFF_PNG,Cpu,nullptr,nullptr));
                    return pixels;
                };
                auto fill=capture(Layer::Fill,"fill");
                auto clouds=capture(Layer::Clouds,"clouds");
                auto both=capture(Layer::Both,"both");
                int cloudPixels=Difference(both,fill);
                int fillPixels=Difference(both,clouds);
                printf("neb%d %s %s: %u/%d clouds, %u sheets, clouds affect %d pixels, fill affects %d pixels\n",
                    id,view,material,CloudCount,f.At<int>(0xdc),FillCount,cloudPixels,fillPixels);
                assert(cloudPixels>10000 && fillPixels>1000);
            }
        };
        compare(eye,0,"wide");
        Vector approach=zone.Centre+(eye-zone.Centre)*.52f;
        auto before=Render(f,approach,0,Material::Original);
        auto after=Render(f,approach,0,Material::Shader);
        assert(Render(f,approach,0,Material::Shader)==after);
        auto drift=Render(f,approach,20,Material::Shader);
        auto next=Render(f,approach,1.f/60,Material::Shader);
        int changed=0, motion=0, clipped=0, step=0;
        for(size_t i=0;i<before.size();i++)
        {
            changed+=before[i]!=after[i];
            motion+=drift[i]!=after[i];
            for(int j=0;j<24;j+=8)
            {
                int level=(after[i]>>j)&255;
                clipped+=level==255;
                step=std::max(step,abs(level-int((next[i]>>j)&255)));
            }
        }
        printf("neb%d %d bits: %d changed pixels, %d animated, %d clipped channels, max step %d, repeat identical\n",
            id,f.At<int>(0xdc),changed,motion,clipped,step);
        assert(changed>20000 && motion>10000 && clipped<Width*Height/100 && step<12);
        compare(zone.Centre+(zone.Centre-eye)*1.12f,12,"reverse");
        compare(approach,10,"approach");
        Vector direction=eye-zone.Centre;
        D3DXVec3Normalize(&direction,&direction);
        float radius=std::min({zone.Axes.x,zone.Axes.y,zone.Axes.z});
        Vector distant=zone.Centre+direction*(zone.GetRadiusAlong(direction)+3*radius+2);
        auto farOriginal=Render(f,distant,0,Material::Original);
        auto farImage=Render(f,distant,0,Material::Shader);
        assert(farImage==farOriginal);
        assert(P[15]==0 && Render(f,distant,40,Material::Shader)==farImage);
        auto limit=Render(f,distant,0,Material::Shader,Layer::Both,true);
        int error=0;
        for(size_t i=0;i<limit.size();i++)
            for(int j=0;j<24;j+=8)
                error=std::max(error,abs(int((limit[i]>>j)&255)-int((farImage[i]>>j)&255)));
        printf("neb%d static far, maximum LOD mismatch %d, detail from %.0f to %.0f m\n",
               id,error,1.25f*radius,3*radius);
        assert(error<=4);
        operator delete(f.At<void*>(0xe0));
    }
}
#endif
