// Hidden D3D9 device with the production EffectSurface reader, mesh and draw code.
#define NOMINMAX
#include <windows.h>
#include <d3dx9.h>
#include <fcntl.h>
#include <io.h>
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <deque>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include "effect_surface.h"
#include "tradelane_visual_noise.h"
#include "nebula_shell.h"

#ifdef PORTAL_TIMING
constexpr int W=2560,H=1440;
#else
constexpr int W=1440,H=900;
#endif
#ifdef PROMETHEUS
constexpr bool Prometheus=true;
#else
constexpr bool Prometheus=false;
#endif
constexpr float PocketRadius=Prometheus?8000.f:9000.f;
constexpr float PocketFog=Prometheus?15000.f:17000.f;
constexpr auto ShellGroup=Prometheus?"prom_field":"order_field";
constexpr int GR_OK=0, RPExPassKeepDepth=1, RPExFilterLinear=2, RPExMipNone=0;
constexpr int RPExFilterPoint=1,RPExAddressClamp=3;
constexpr int RPExAddressWrap=1, RPExFormatA8R8G8B8=0, kGameOptNebula=1, kGameOptEffectsGroup=2;
constexpr int RPExFormatA16B16G16R16F=1;
int GetGameOption(int) {return 1;}
namespace GraphicsSettings {
    enum {Nebulae,Anomalies};
    int Levels[]={3,3};
    int Get(int Which){return Levels[Which];}
}
namespace Timing { double Now=0; double GetGlobalTime(){return Now;} }
namespace NebulaVolume {
    float Boundary[4]={};
    bool ScenePass=false;
    bool ObjectFadeActive(){return ScenePass;}
    float ExteriorWallVisibility(float);
    void NoteExteriorWall(float const*,float const*,float,float,float);
    void NoteEnclosingWall(float const*,float const*,float,float);
    void NoteOpaqueSphere(float const* Centre,float Radius){
        std::memcpy(Boundary,Centre,3*sizeof(float));
        Boundary[3]=Radius;
    }
    float Transmission=1;
    float EffectVisibility(float const*,float const*){return Transmission;}
}
struct FVisEffectArch { FEffectSurface const* Surface=nullptr; };
std::map<std::string,FVisEffectArch> Vis={{"orderbase_shield",{}},{"orderbase_out",{}},{"orderbase_flamer",{}}};
FVisEffectArch* FindVisEffectByNickname(char const* Name){return Vis.count(Name)?&Vis[Name]:nullptr;}
unsigned CreateID(char const* Name){
    if(!strcmp(Name,Prometheus?"asf_prom":"asf_hq"))return 1;
    if(!strcmp(Name,Prometheus?"asf_hq":"asf_prom"))return 5;
    if(!strcmp(Name,Prometheus?"hidden_connect":"orderbase_attach_root"))return 2;
    if(Prometheus && !strcmp(Name,"space_industriala"))return 4;
    char const* Hulls[]={"ku_battleship_m13_assault","ku_battleship","ku_destroyer","ku_gunboat",
                         "or_osiris","or_logos","li_dreadnought","li_cruiser"};
    for(unsigned I=0;I<8;I++)if(!strcmp(Name,Hulls[I]))return 10+I;
    return 3;
}
unsigned System=1;
unsigned StarSysGetActiveSystemId(){return System;}
struct Arch {struct {unsigned Id=2;} Nickname;} Station;
struct ObjectData { Arch* Archetype=&Station; } Ship;
struct FVector {float X,Y,Z;};
struct FTransform {struct {float D[3][3];} Rotation; FVector Translation;};
struct CObject {unsigned ObjectClass=0;};
struct CEqObj : CObject {float CloakPercent=0;};
struct FNebulaEffect {
    bool FlagLoaded=true;
    float FogNear=0, FogDistance=3000, Immersion=1;
    float GetFloat294(){return Immersion;}
} Field;
class FClientGameobj {
public:
    ObjectData* Object=&Ship;
    int ManagerKind=2;
    CEqObj Equipped;
    CObject const* cobject(){return &Equipped;}
    unsigned Slot18c(unsigned*){return reinterpret_cast<unsigned>(&Field);}
} Owner;
struct ICamera {
    float View[9], Eye[3];
    int Rect[4]={0,0,W-1,H-1};
    float* GetViewTransform(){return View;}
    float* GetPosition(){return Eye;}
    int* GetViewport(){return Rect;}
    float GetZFar(){return 21000;}
    float GetZNear(){return 1;}
} Camera;
void GetFileSysPath(char* Path,char const* File,int){
#ifdef PORTAL_EXCLUSION
    DWORD Count=GetEnvironmentVariableA("PORTAL_TEST_PROFILE",Path,MAX_PATH);
    assert(Count && Count<MAX_PATH);
#else
    sprintf_s(Path,MAX_PATH,"DATA_EXTRA\\%s",File);
#endif
}
#define FDUMP(Level,...) fprintf(stderr,__VA_ARGS__)
struct INI_Reader {
    std::ifstream File;
    std::string Line,Header,Key;
    std::vector<std::string> Values;
    bool open(char const* Path,bool){File.open(Path);return File.good();}
    bool read_header(){
        if(Line.empty())while(std::getline(File,Line)&&Line[0]!='['){}
        if(Line.empty() || Line[0]!='[')return false;
        Header=Line.substr(1,Line.find(']')-1);
        Line.clear();
        return true;
    }
    bool read_value(){
        while(std::getline(File,Line)){
            if(Line[0]=='[')return false;
            auto E=Line.find(';');
            if(E!=std::string::npos)Line.resize(E);
            auto Eq=Line.find('=');
            if(Eq==std::string::npos)continue;
            Key=Line.substr(0,Line.find_first_of(" ="));
            Values.clear();
            std::istringstream Input(Line.substr(Eq+1));
            std::string V;
            while(std::getline(Input,V,',')){
                V.erase(0,V.find_first_not_of(" \t"));
                V.resize(V.find_last_not_of(" \t\r")+1);
                Values.push_back(V);
            }
            Line.clear();
            return true;
        }
        return false;
    }
    bool is_header(char const* H){return Header==H;}
    bool is_value(char const* K){return Key==K;}
    bool is_value_empty(unsigned I){return Values.at(I).empty();}
    unsigned get_num_parameters(){return unsigned(Values.size());}
    char const* get_value_string(unsigned I=0){return Values.at(I).c_str();}
    float get_value_float(unsigned I){return std::stof(Values.at(I));}
    int get_value_int(unsigned I){return std::stoi(Values.at(I));}
    bool get_value_bool(unsigned I){return Values.at(I)=="true";}
};

using Vec=D3DXVECTOR3;
static IDirect3DDevice9* Device;
static IDirect3DSurface9* Target;
static D3DXMATRIX Projection,View;
struct FRPExProgram {IDirect3DVertexShader9* VS; IDirect3DPixelShader9* PS;};
struct FRPExBuffer {IDirect3DVertexBuffer9* VB;};
#define CHECK(Hr) do { HRESULT Res=(Hr);if(FAILED(Res)){fprintf(stderr,"D3D %08lx at %d\n",Res,__LINE__);exit(2);} } while(0)
struct FRPExTexture {IDirect3DBaseTexture9* Tex;} SceneDepth;
IDirect3DSurface9* Depth;
struct FRPExRenderTargetDesc {int W,H;float Scale;int Format;};
namespace Iids {constexpr int RPSceneCapture=1;}
struct IRPSceneCapture {
    bool Fail=false;
    int Copies=0;
    int CaptureSceneColor(FRPExTexture* Scene){
        if(Fail)return -1;
        IDirect3DSurface9* Copy;
        CHECK(Device->EndScene());
        CHECK(static_cast<IDirect3DTexture9*>(Scene->Tex)->GetSurfaceLevel(0,&Copy));
        CHECK(Device->StretchRect(Target,nullptr,Copy,nullptr,D3DTEXF_NONE));
        Copy->Release();
        CHECK(Device->BeginScene());
        ++Copies;
        return 0;
    }
    void Release(){}
} CaptureTest;
struct FRPExSamplerState {int Values[5];};
struct FRPExPassDesc {void* Target;int Flags,Clear;};
ID3DXBuffer* Compile(char const* File,char const* Stage,char const* Entry=nullptr){
    ID3DXBuffer *Code=nullptr,*Errors=nullptr;
    HRESULT Result=D3DXCompileShaderFromFileA(File,nullptr,nullptr,Entry?Entry:(Stage[0]=='p'?"PSMain":"VSMain"),
        Stage,0, &Code,&Errors,nullptr); // use RP9's normal SM3 optimisation level
    if(Errors){fprintf(stderr,"%s\n",(char*)Errors->GetBufferPointer());Errors->Release();}
    CHECK(Result);
    return Code;
}
struct Backend {
    int Programs=0,Textures=0,Buffers=0,Draws=0;
    unsigned Binds=0;
    std::map<std::string,FRPExProgram*> Compiled;
    bool Error=false;
    float LastGain=0,LastLod=0;
    unsigned MeshTriangles=0;
    int QueryInterface(int,void** Out){*Out=&CaptureTest;return 0;}
    int CreateExRenderTarget(FRPExRenderTargetDesc* Desc,FRPExTexture** Out){
        IDirect3DTexture9* Tex;
        auto Format=Desc->Format?D3DFMT_A16B16G16R16F:D3DFMT_A8R8G8B8;
        CHECK(Device->CreateTexture(unsigned(W*Desc->Scale),unsigned(H*Desc->Scale),1,D3DUSAGE_RENDERTARGET,Format,D3DPOOL_DEFAULT,&Tex,nullptr));
        *Out=new FRPExTexture{Tex};
        ++Textures;
        return 0;
    }
    int CreateExProgram(int,char const* File,char const*,char const* PixelEntry,FRPExProgram** Out){
        // The quality sweep creates the same program for each combination.
        std::string Key=std::string(File)+":"+PixelEntry;
        auto Found=Compiled.find(Key);
        if(Found!=Compiled.end()){
            *Out=new FRPExProgram(*Found->second);
            (*Out)->VS->AddRef();(*Out)->PS->AddRef();++Programs;
            return 0;
        }
        *Out=new FRPExProgram{};
        std::string Path=std::string("DATA_EXTRA\\")+File;
        auto* V=Compile(Path.c_str(),"vs_3_0");
        auto* P=Compile(Path.c_str(),"ps_3_0",PixelEntry);
        CHECK(Device->CreateVertexShader((DWORD*)V->GetBufferPointer(),&(*Out)->VS));
        CHECK(Device->CreatePixelShader((DWORD*)P->GetBufferPointer(),&(*Out)->PS));
        Compiled[Key]=new FRPExProgram(**Out);
        (*Out)->VS->AddRef();(*Out)->PS->AddRef();
        V->Release();P->Release();++Programs;return 0;
    }
    void ClearPrograms(){
        for(auto& Pair:Compiled){
            Pair.second->VS->Release();Pair.second->PS->Release();delete Pair.second;
        }
        Compiled.clear();
    }
    int CreateExVertexBuffer(unsigned Bytes,void* Data,FRPExBuffer** Out){
        *Out=new FRPExBuffer{};
        CHECK(Device->CreateVertexBuffer(Bytes,D3DUSAGE_WRITEONLY,0,D3DPOOL_DEFAULT,&(*Out)->VB,nullptr));
        void* P=nullptr;CHECK((*Out)->VB->Lock(0,0,&P,0));memcpy(P,Data,Bytes);CHECK((*Out)->VB->Unlock());
        ++Buffers;return 0;
    }
    int CreateExVolumeTexture(unsigned N,unsigned,unsigned,int,const std::uint32_t* Data,FRPExTexture** Out){
        IDirect3DVolumeTexture9* Tex;
        CHECK(Device->CreateVolumeTexture(N,N,N,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,&Tex,nullptr));
        *Out=new FRPExTexture{Tex};
        D3DLOCKED_BOX Box;
        CHECK(Tex->LockBox(0,&Box,nullptr,0));
        for(unsigned Z=0;Z<N;++Z)for(unsigned Y=0;Y<N;++Y)
            memcpy((char*)Box.pBits+Z*Box.SlicePitch+Y*Box.RowPitch,Data+(Z*N+Y)*N,N*4);
        CHECK(Tex->UnlockBox(0));++Textures;return 0;
    }
    void DestroyExTexture(FRPExTexture* T){T->Tex->Release();delete T;--Textures;}
    void DestroyExProgram(FRPExProgram* P){P->VS->Release();P->PS->Release();delete P;--Programs;}
    void DestroyExVertexBuffer(FRPExBuffer* B){B->VB->Release();delete B;--Buffers;}
    int GetSceneDepth(FRPExTexture** Out){*Out=&SceneDepth;return 0;}
    int GetExTextureSize(FRPExTexture*,unsigned long* X,unsigned long* Y){*X=W;*Y=H;return 0;}
    int GetProjection(float* M){D3DXMATRIX P;D3DXMatrixTranspose(&P,&Projection);memcpy(M,&P,sizeof(P));return 0;}
    int GetDepthRange(float* A,float* B){*A=0;*B=1;return 0;}
    int TargetWidth=W,TargetHeight=H;
    int BeginExPass(FRPExPassDesc* Desc){
        if(!Desc->Flags){
            CHECK(Device->SetDepthStencilSurface(nullptr));
            Device->SetRenderState(D3DRS_ZENABLE,0);
            Device->SetRenderState(D3DRS_ALPHABLENDENABLE,0);
            if(Desc->Target){
                auto* Tex=static_cast<IDirect3DTexture9*>(static_cast<FRPExTexture*>(Desc->Target)->Tex);
                IDirect3DSurface9* Rt;
                CHECK(Tex->GetSurfaceLevel(0,&Rt));
                D3DSURFACE_DESC Info;
                CHECK(Rt->GetDesc(&Info));
                TargetWidth=Info.Width;TargetHeight=Info.Height;
                CHECK(Device->SetRenderTarget(0,Rt));
                Rt->Release();
            }
        }
        return 0;
    }
    void SetRenderState(D3DRENDERSTATETYPE S,int V){CHECK(Device->SetRenderState(S,V));}
    int BindExProgram(FRPExProgram* P){
        if(Error)return -1;
        ++Binds;
        CHECK(Device->SetVertexShader(P->VS)); CHECK(Device->SetPixelShader(P->PS)); return 0;
    }
    int BindExTexture(int I,FRPExTexture* T,FRPExSamplerState* S){
        Device->SetSamplerState(I,D3DSAMP_MINFILTER,S->Values[0]);
        Device->SetSamplerState(I,D3DSAMP_MAGFILTER,S->Values[0]);
        Device->SetSamplerState(I,D3DSAMP_ADDRESSU,S->Values[2]);
        Device->SetSamplerState(I,D3DSAMP_ADDRESSV,S->Values[3]);
        return Device->SetTexture(I,T->Tex);
    }
    int DrawFullscreenQuad(int Width=0,int Height=0){
        if(!Width){Width=TargetWidth;Height=TargetHeight;}
        float X=1.f/Width,Y=1.f/Height;
        float Q[][5]={{-1-X,1+Y,0,0,0},{1-X,1+Y,0,1,0},{-1-X,-1+Y,0,0,1},{1-X,-1+Y,0,1,1}};
        CHECK(Device->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
        CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,Q,sizeof(Q[0])));
        return 0;
    }
    int SetExVertexConstants(int R,float* V,int N){return Device->SetVertexShaderConstantF(R,V,N);}
    int SetExPixelConstants(int R,float* V,int N){
        LastGain=V[4];
        if(N>=13)LastLod=V[46];
        return Device->SetPixelShaderConstantF(R,V,N);
    }
    int DrawExVertexBuffer(FRPExBuffer* B,D3DPRIMITIVETYPE Type,int Fvf,int Stride,int Start,int Count){
        CHECK(Device->SetFVF(Fvf));CHECK(Device->SetStreamSource(0,B->VB,0,Stride));
        CHECK(Device->DrawPrimitive(Type,Start,Count));++Draws;MeshTriangles+=Count;return 0;
    }
    int EndExPass(){
        if(TargetWidth!=W || TargetHeight!=H){
            CHECK(Device->SetRenderTarget(0,Target));
            TargetWidth=W;TargetHeight=H;
        }
        Device->SetStreamSource(0,nullptr,0,0);
        for(int I=0;I<3;++I)Device->SetTexture(I,nullptr);
        CHECK(Device->SetDepthStencilSurface(Depth));
        Device->SetVertexShader(nullptr);Device->SetPixelShader(nullptr);
        return 0;
    }
} GPU;
namespace DALib {auto* Pipeline=&GPU;}
namespace RenderEx {
    bool IsAvailable(){return true;}
    int GetExtraData(){return 1;}
    auto* GetPipelineEx(){return &GPU;}
    auto* GetDrawEx(){return &GPU;}
}
FTransform Zone={{{{1,0,0},{0,1,0},{0,0,1}}},{}};
#include "portal_visibility.inl"
#include "surface.inl"

struct Vertex3D {Vec Pos; DWORD Color;};
std::vector<Vertex3D> Base,Fighter,Assault;
Vec AssaultCentre,AssaultEye;
Vec Waypoint,ApproachDirection;
constexpr int ShowFleet=32768;
constexpr int ShowShip=256,WithoutMedium=512,CloseShip=1024;
constexpr int Deck=2048,TestPlate=4096,ShowAssault=8192;
constexpr int FullHaze=1048576;
constexpr int RetailFog=16384;
Vec const DeckCentre(560,339,-984);
std::string Output;
FTransform Poses[4];
FTransform Generators[72];
Vec GeneratorCentre;
constexpr int FollowGenerator=65536,NoGenerators=131072;
constexpr int LensProbe=262144,NearHull=524288;

// Run both volume passes with the moving camera and the wall as the
// nearest opaque sphere, including in the object-fade background.
FRPExProgram* FogProgram=nullptr;
FRPExTexture CloudSky,WhiteMask;
float GCompositeConstants[30*4]={},GObjectFadeRange[16]={};
void Set4(float* P,float X,float Y,float Z,float W){P[0]=X;P[1]=Y;P[2]=Z;P[3]=W;}
auto& Local=NebulaVolume::GEntries[0];
FNebulaEffect* GController=&Field;
float GControllerMarchCap=Prometheus?20500.f:22500.f;
#include "portal_wall.inl"
#include "portal_fade.inl"
#include "portal_clouds.inl"

void DrawSky(float Immersion,bool Composite){
    if(!FogProgram){
        GPU.CreateExProgram(0,"SHADERS\\nebula_object_fade.hlsl","VSMain","PSMain",&FogProgram);
        IDirect3DTexture9 *Clouds,*Mask;
        CHECK(Device->CreateTexture(W,H,1,D3DUSAGE_RENDERTARGET,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,&Clouds,nullptr));
        CHECK(Device->CreateTexture(1,1,1,D3DUSAGE_DYNAMIC,D3DFMT_A8R8G8B8,D3DPOOL_DEFAULT,&Mask,nullptr));
        D3DLOCKED_RECT Lock;
        CHECK(Mask->LockRect(0,&Lock,nullptr,0));
        *static_cast<DWORD*>(Lock.pBits)=0xffffffff;
        CHECK(Mask->UnlockRect(0));
        CloudSky.Tex=Clouds;WhiteMask.Tex=Mask;
    }
    if(!Composite){
        IDirect3DSurface9* Image;
        CHECK(static_cast<IDirect3DTexture9*>(CloudSky.Tex)->GetSurfaceLevel(0,&Image));
        CHECK(Device->StretchRect(Target,nullptr,Image,nullptr,D3DTEXF_NONE));
        Image->Release();
        return;
    }
    SetObjectFadeRange();
    float Params[]={Projection._33,Projection._43,1,0};
    FRPExPassDesc Pass={};
    FRPExSamplerState Point={RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    GPU.BeginExPass(&Pass);
    CHECK(GPU.BindExProgram(FogProgram));
    CHECK(GPU.BindExTexture(0,&CloudSky,&Point));
    CHECK(GPU.BindExTexture(1,&WhiteMask,&Point));
    CHECK(GPU.BindExTexture(2,&SceneDepth,&Point));
    CHECK(Device->SetPixelShaderConstantF(0,Params,1));
    CHECK(Device->SetPixelShaderConstantF(1,GObjectFadeRange,4));
    GPU.SetRenderState(D3DRS_ALPHABLENDENABLE,Composite);
    GPU.SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
    GPU.SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
    GPU.DrawFullscreenQuad();
    GPU.EndExPass();
}

void ReleaseSky(){
    ReleaseClouds();
    if(!FogProgram)return;
    GPU.DestroyExProgram(FogProgram);
    CloudSky.Tex->Release();WhiteMask.Tex->Release();FogProgram=nullptr;
}

#ifdef PORTAL_TIMING
IDirect3DQuery9* Stamp[13];
#ifdef PORTAL_DISTANCE_LOD
IDirect3DQuery9* GeneratorStart;
#endif
IDirect3DVertexBuffer9* StaticStation;
bool LookingOut=false;
int Index=0;
void Mark(){assert(Index<13);CHECK(Stamp[Index++]->Issue(D3DISSUE_END));}
#else
void Mark(){}
#endif

void CheckWallCoverage(){
    // Test the same split at closest approach as energy_wall.hlsl. A
    // partial exit at any pixel must keep the exterior gas pass alive.
    float Radius=Prometheus?8500:11400;
    float Inner=Prometheus?7000:9000;
    float Width=Radius-Inner;
    float Inv[]={.91f,.51f};
    int Skipped=0,Open=0;
    for(int I=0;I<=24;I++)for(int J=0;J<=36;J++){
        float D=Inner+Width*I/24;
        float A=J*D3DX_PI/36;
        Vec C(D*.8f*std::sin(A),D*.6f*std::sin(A),D*std::cos(A));
        float Centre[]={C.x,C.y,C.z,Radius*Radius};
        if(!BehindOpaqueWall(Centre,Inner,Inv)){
            ++Open;
            continue;
        }
        ++Skipped;
        for(int X=-8;X<=8;X++)for(int Y=-8;Y<=8;Y++){
            Vec Ray(Inv[0]*X/8,Inv[1]*Y/8,1);
            float B=D3DXVec3Dot(&C,&Ray)/D3DXVec3Length(&Ray);
            float Impact=std::max(0.f,D*D-B*B);
            float Exit=B+std::sqrt(std::max(0.f,Radius*Radius-Impact));
            float Start=std::max(0.f,B+std::sqrt(std::max(0.f,Inner*Inner-Impact)));
            assert(Exit-Start>=Width-.01f);
        }
    }
    assert(Skipped>0 && Open>0);
    printf("PASS opaque wall: %d closed views, %d open, 289 rays per closed view\n",Skipped,Open);
}

void Render(Vec Eye,int Mask,char const* Name=nullptr,bool Cover=false,bool ShieldLast=false,DWORD Background=0xff08152b){
    Vec Aim=Mask&(Deck|TestPlate)?DeckCentre:Vec(0,0,0),Up(0,1,0);
    if(Mask&ShowAssault)Aim=AssaultCentre;
    if(Mask&FollowGenerator)Aim=GeneratorCentre;
#ifdef PORTAL_TIMING
    if(LookingOut)Aim=2*Eye;
#endif
    D3DXMatrixLookAtLH(&View,&Eye,&Aim,&Up);
    D3DXMatrixPerspectiveFovLH(&Projection,.89f,float(W)/H,1,Camera.GetZFar());
    memcpy(Camera.Eye,&Eye,sizeof(Eye));
    for(int I=0;I<3;++I)for(int J=0;J<3;++J)Camera.View[3*I+J]=View(J,I)*(I==2?-1:1);
    CHECK(Device->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,Background,Cover?0.f:1.f,0));
    CHECK(Device->BeginScene());
    Mark();
    float Immersion=std::clamp((PocketRadius-D3DXVec3Length(&Eye))/(PocketRadius*.2f),0.f,1.f);
    NebulaVolume::ScenePass=false;
    auto Wall=[&](NebulaShellPass Pass){
        if((Mask&6)==6)
            EffectSurface::DrawShell(ShellGroup,&Camera,Zone,PocketRadius,NebulaShellAlpha(Immersion,.5f),Pass);
    };
    auto Front=[&](){
        NebulaVolume::Boundary[3]=0;
        NebulaVolume::GEntryCount=1;
        Local={};
        Wall(NebulaShellPass::OuterWall);
        Mark();
        if(Mask&128)DrawClouds(Eye,Immersion);
        Mark();
        NebulaVolume::GEntryCount=0;
        Wall(NebulaShellPass::InnerWall);
        Mark();
    };
    if(Mask&128){
        Front();
        DrawSky(Immersion,false);
        CHECK(Device->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0));
    }
    Mark();
    if(Mask&1){
        D3DXMATRIX World;
        D3DXMatrixIdentity(&World);
        Device->SetTransform(D3DTS_WORLD,&World);
        Device->SetRenderState(D3DRS_ZENABLE,1);Device->SetRenderState(D3DRS_ZWRITEENABLE,1);
        Device->SetRenderState(D3DRS_ALPHABLENDENABLE,0);
        Device->SetTransform(D3DTS_VIEW,&View);Device->SetTransform(D3DTS_PROJECTION,&Projection);
        Device->SetFVF(D3DFVF_XYZ|D3DFVF_DIFFUSE);
        if(Mask&TestPlate){
            Vertex3D Panel[4];
            for(int I=0;I<4;++I)
                Panel[I]={DeckCentre+Vec(I&1?240:-240,I&2?180:-180,0),Mask&FullHaze?Background:0xff404040};
            CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,Panel,sizeof(Vertex3D)));
        }else{
#ifdef PORTAL_TIMING
            CHECK(Device->SetStreamSource(0,StaticStation,0,sizeof(Vertex3D)));
            CHECK(Device->DrawPrimitive(D3DPT_TRIANGLELIST,0,Base.size()/3));
            CHECK(Device->SetStreamSource(0,nullptr,0,0));
#else
            CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,Base.size()/3,Base.data(),sizeof(Vertex3D)));
#endif
        }
        if(Mask&(ShowAssault|ShowFleet))
            CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,Assault.size()/3,Assault.data(),sizeof(Vertex3D)));
        if(Mask&ShowShip){
            D3DXMATRIX Pose,Offset,Bank;
            D3DXMatrixInverse(&Pose,nullptr,&View);
            D3DXMatrixRotationYawPitchRoll(&Bank,-.57f,.28f,.17f);
            if(Mask&CloseShip)D3DXMatrixTranslation(&Offset,0,-4,25);
            else D3DXMatrixTranslation(&Offset,0,-11,48);
            World=Bank*Offset*Pose;
            if(Mask&Deck){
                D3DXMatrixRotationY(&Bank,-.65f);
                D3DXMatrixTranslation(&Offset,DeckCentre.x,DeckCentre.y,DeckCentre.z);
                World=Bank*Offset;
            }
            Device->SetTransform(D3DTS_WORLD,&World);
            CHECK(Device->DrawPrimitiveUP(D3DPT_TRIANGLELIST,Fighter.size()/3,Fighter.data(),sizeof(Vertex3D)));
        }
    }
    Mark();
    NebulaVolume::ScenePass=(Mask&128)!=0;
    Front();
    if(Mask&128)DrawSky(Immersion,true);
    Mark();
    for(auto const& S:EffectSurface::Surfaces){
        if(!S.Shell)continue;
        if(Mask&TestPlate){
            if(S.Shader=="energy_medium.hlsl"){
                // Isolate surface light from the different lengths of haze.
                auto Medium=S;
                if(!(Mask&FullHaze))Medium.Density[3]=0;
                assert(EffectSurface::Draw(Medium,&Camera,Zone,1,1));
            }
            continue;
        }
        if((Mask&6)==6 && !(Mask&WithoutMedium)){
            EffectSurface::DrawShell(ShellGroup,&Camera,Zone,PocketRadius,NebulaShellAlpha(Immersion,.5f),NebulaShellPass::Effects);
            break;
        }
        if(S.Shader=="energy_medium.hlsl")continue;
        int Bit=S.Radius>0?2:4;
        if(!(Bit&Mask))continue;
        float Alpha=S.ShellOpacity>=0?S.ShellOpacity:NebulaShellAlpha(Immersion,.5f);
        bool Outside=S.VolumeBoundary && D3DXVec3Length(&Eye)>S.Radius;
        assert(EffectSurface::Draw(S,&Camera,Zone,1,S.Wall[0]>0?1:Alpha,Outside));
    }
    Mark();
    char const* Names[]={"orderbase_shield","orderbase_out","orderbase_flamer","orderbase_flamer"};
    for(int Slot=Prometheus?1:0;Slot<4;++Slot){
        int I=ShieldLast && Slot<2 ? 1-Slot : Slot;
        if(!(Mask&(8<<I)))continue;
        if((Mask&128) && !HardpointVisible(Vis.at(Names[I]),Poses[I],Immersion,Mask&RetailFog))
            continue;
        assert(EffectSurface::DrawAttached(*Vis.at(Names[I]).Surface,&Camera,Poses[I],&Owner,1));
    }
    if(Prometheus && (Mask&8) && !(Mask&NoGenerators)){
#ifdef PORTAL_DISTANCE_LOD
        CHECK(GeneratorStart->Issue(D3DISSUE_END));
#endif
        auto& Loop=Vis.at("dyson_lightning");
        unsigned Saved=Station.Nickname.Id;
        Station.Nickname.Id=CreateID("space_industriala");
        for(auto const& Pose:Generators){
            if(HardpointVisible(Loop,Pose,Immersion,Mask&RetailFog))
                assert(EffectSurface::DrawAttached(*Loop.Surface,&Camera,Pose,&Owner,1));
        }
        Station.Nickname.Id=Saved;
    }
    Mark();
    if(Mask&LensProbe){
        // The hull is opaque, the lamp is submitted after the VisEffect.
        // Repeat the same lamp over empty sky to reveal depth-dependent slip.
        float Z=Mask&NearHull ? Projection._33+Projection._43/25 : 1;
        CHECK(Device->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff000000,Z,0));
        D3DRECT Light={W/2-1,H/2-1,W/2+2,H/2+2};
        CHECK(Device->Clear(1,&Light,D3DCLEAR_TARGET,0xff00ff00,1,0));
    }
    EffectSurface::DrawInteriors(&Camera);
    Mark();
    CHECK(Device->EndScene());
    if(Name){
        std::string Path=Output+"/"+Name+".png";
        CHECK(D3DXSaveSurfaceToFileA(Path.c_str(),D3DXIFF_PNG,Target,nullptr,nullptr));
    }
}

std::vector<DWORD> Pixels(){
    IDirect3DSurface9* Cpu;
    CHECK(Device->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&Cpu,nullptr));
    CHECK(Device->GetRenderTargetData(Target,Cpu));
    D3DLOCKED_RECT Rect;
    CHECK(Cpu->LockRect(&Rect,nullptr,D3DLOCK_READONLY));
    std::vector<DWORD> Frame(W*H);
    for(int Y=0;Y<H;Y++)memcpy(Frame.data()+Y*W,(char*)Rect.pBits+Y*Rect.Pitch,W*4);
    Cpu->UnlockRect();Cpu->Release();return Frame;
}

// Project a grid of fixed points on one panel from three camera positions.
// Only screen sampling and depth quantisation may change their brightness.
void CheckSurfaceLighting(){
    float Centre[3]={},Beyond[3]={PocketRadius+1,0,0};
    auto Wall=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
        [](auto const& S){return S.VolumeBoundary && S.Name==ShellGroup;});
    assert(Wall!=EffectSurface::Surfaces.end() && Wall->NativeNpc.empty());
    for(unsigned I=0;I<8;I++) assert(!EffectSurface::NativeNpcSurface(10+I,Centre));
    // Exercise the optional override without reducing detail in the shipped fields.
    for(unsigned I=0;I<4;I++) Wall->NativeNpc.push_back((Prometheus?14:10)+I);
    for(unsigned I=0;I<8;I++){
        assert(EffectSurface::NativeNpcSurface(10+I,Centre)==(Prometheus==(I>=4)));
        assert(!EffectSurface::NativeNpcSurface(10+I,Beyond));
    }
    assert(!EffectSurface::NativeNpcSurface(Station.Nickname.Id,Centre));
    Field.FlagLoaded=false;
    assert(!EffectSurface::NativeNpcSurface(Prometheus?14:10,Centre));
    Field.FlagLoaded=true;
    Wall->NativeNpc.clear();
    puts("PASS full NPC materials by default and optional override in the loaded exclusion");
    auto Medium=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
        [](auto const& S){return S.Shader=="energy_medium.hlsl";});
    assert(Medium!=EffectSurface::Surfaces.end());
    float Period=Medium->Ribbons[0];
    Medium->Ribbons[0]=0;
    for(float D:{35.f,250.f,1100.f}){
        Render(DeckCentre+Vec(0,0,-D),1|TestPlate|FullHaze,nullptr,false,false,0xff1848c0);
        auto Panel=Pixels();
        assert((Panel[W*H/2+W/2]&0xffffff)==0x1848c0);
    }
    Render(DeckCentre+Vec(0,0,-35),TestPlate|FullHaze);
    auto Sky=Pixels();
    assert((Sky[W*H/2+W/2]&0xffffff)!=0x08152b);
    Medium->Ribbons[0]=Prometheus?1200.f:1440.f;
    Render(DeckCentre+Vec(0,0,-35),TestPlate|FullHaze);
    assert(Sky==Pixels());
    printf("PASS unlit hull at 35/250/1100 m and identical mist over open sky, profile period %.0f\n",Period);
    auto Sample=[&](Vec Offset,float Spacing=6){
        Render(DeckCentre+Offset,1|TestPlate);
        auto Frame=Pixels();
        D3DVIEWPORT9 VP={0,0,W,H,0,1};
        D3DXMATRIX World;
        D3DXMatrixIdentity(&World);
        std::vector<int> Colours;
        for(int Y=-5;Y<=5;++Y)for(int X=-8;X<=8;++X){
            Vec Point=DeckCentre+Vec(X*Spacing,Y*Spacing,0),Screen;
            D3DXVec3Project(&Screen,&Point,&VP,&Projection,&View,&World);
            assert(Screen.x>1 && Screen.x<W-1 && Screen.y>1 && Screen.y<H-1);
            DWORD Pixel=Frame[int(Screen.y)*W+int(Screen.x)];
            for(int K=0;K<3;++K)Colours.push_back((Pixel>>(8*K))&255);
        }
        return Colours;
    };
    auto Front=Sample(Vec(0,0,-98));
    for(auto Side:{Sample(Vec(82,30,-100)),Sample(Vec(-90,-32,-154))}){
        int Worst=0;
        for(size_t I=0;I<Front.size();++I)Worst=std::max(Worst,std::abs(Front[I]-Side[I]));
        printf("Surface: 187 world points, maximum camera delta %d/255\n",Worst);
        fflush(stdout);
        assert(Worst<=3);
    }
    // Sample a capital ship sized area for the broad, static bands.
    // Keep the near panel for camera and time stability.
    auto Broad=Sample(Vec(0,0,-250),15);
    int Span=0;
    for(int K=0;K<3;++K){
        int Low=255,High=0;
        for(size_t I=K;I<Broad.size();I+=3){
            Low=std::min(Low,Broad[I]);
            High=std::max(High,Broad[I]);
        }
        Span=std::max(Span,High-Low);
    }
    printf("Surface: spatial variation %d/255\n",Span);
    assert(Span>=6);
    double Saved=Timing::Now;
    Timing::Now+=3;
    assert(Front==Sample(Vec(0,0,-98)));
    // Measure contrast with the whole local column present. Use the same
    // depth and illumination for both panels, including the edge pixels.
    for(float D:{35.f,250.f}){
        auto Panel=[&](DWORD Colour){
            Render(DeckCentre+Vec(0,0,-D),1|TestPlate|FullHaze,nullptr,false,false,Colour);
            return Pixels();
        };
        auto Dark=Panel(0xff181818),Bright=Panel(0xffc0c0c0);
        Timing::Now+=17;
        assert(Dark==Panel(0xff181818));
        double Lift=0,Gap=0;
        for(int I=0;I<W*H;++I)for(int K=0;K<24;K+=8){
            int A=(Dark[I]>>K)&255,B=(Bright[I]>>K)&255;
            Lift+=A-24;
            Gap+=B-A;
        }
        double Contrast=Gap/(W*H*3.*(192-24));
        printf("Surface %.0f m: dark lift %.2f/255, retained contrast %.1f%%, time invariant\n",
               D,Lift/(W*H*3.),100*Contrast);
        assert(Contrast>(Prometheus?.85:.76));
    }
    Medium->Ribbons[0]=Period;
    Timing::Now=Saved;
}

Vec OrbitEye(float U){
    float A=1.05f-1.82f*U;
    return DeckCentre+Vec(35*std::sin(A),12+8*U,-35*std::cos(A));
}

#ifdef PORTAL_LIGHTING
// Same patch and flight path as the outbound video. A fixed pattern must
// also be broad enough to cross at cruising speed without flashing.
void CheckOutboundLight(){
    double Saved=Timing::Now,Previous=0;
    std::vector<double> Changes;
    for(int I=0;I<150;++I){
        float T=I/60.f;
        Timing::Now=4.+T;
        Vec Bearing(25500,0,17500);
        float Distance=4600+620*T+44*T*T;
        Render(Bearing*(Distance/D3DXVec3Length(&Bearing)),7|ShowShip);
        auto Frame=Pixels();
        double Sum=0;
        for(int Y=645;Y<645+58;++Y)for(int X=718;X<718+64;++X){
            DWORD P=Frame[Y*W+X];
            Sum+=.299*((P>>16)&255)+.587*((P>>8)&255)+.114*(P&255);
        }
        double Mean=Sum/(64*58);
        if(I)Changes.push_back(std::abs(Mean-Previous));
        Previous=Mean;
    }
    Timing::Now=Saved;
    std::sort(Changes.begin(),Changes.end());
    double P95=Changes[Changes.size()*95/100];
    printf("Outbound: 150 frames, aft hull brightness delta p95 %.2f/255, peak %.2f/255\n",P95,Changes.back());
    assert(P95<6);
}
#endif

Vec ApproachEye(float Distance){
    float B=D3DXVec3Dot(&Waypoint,&ApproachDirection);
    if(Distance<D3DXVec3Length(&Waypoint))return Waypoint*(Distance/D3DXVec3Length(&Waypoint));
    float Step=std::sqrt(B*B+Distance*Distance-D3DXVec3LengthSq(&Waypoint))-B;
    return Waypoint+ApproachDirection*Step;
}

void Record(std::string const& Shot,int Frames,int Fps){
    _setmode(_fileno(stdout),_O_BINARY);
    int Mask=Shot=="entry"||Shot=="station"||Shot=="liquid"||Shot=="core"?127:Shot=="envelope"?2:Shot=="funnels"?96:0;
    if(Shot=="entry"||Shot=="crossing"||Shot=="currents")Mask=255;
    if(Shot=="outbound"||Shot=="hull")Mask=255|ShowShip;
    if(Shot=="hull")Mask|=CloseShip;
    if(Shot=="orbit")Mask=255|ShowShip|Deck;
    if(Shot=="assault")Mask=255|ShowAssault;
    if(Shot=="approach")Mask=255;
    if(Shot=="generators")Mask=255|FollowGenerator;
    assert(Mask && Fps>0 && Frames>0);
    IDirect3DSurface9* Resolved;
    IDirect3DSurface9* Cpu;
    CHECK(Device->CreateRenderTarget(W,H,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&Resolved,nullptr));
    CHECK(Device->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&Cpu,nullptr));
    for(int I=0;I<Frames;++I){
        float T=float(I)/Fps;
        Timing::Now=(Shot=="station"?6.0:4.0)+double(I)/Fps;
        Vec Eye(1500,1000,-6300);
        if(Shot=="approach"){
            float Distance=12300-530*T;
            Eye=ApproachEye(Distance);
            if(Distance<10000)Mask|=ShowFleet;
        }
        if(Shot=="generators"){
            float U=std::clamp((T-3.f)/7.f,0.f,1.f);
            U=U*U*(3-2*U);
            float A=.47f+1.32f*U;
            float R=555+590*U;
            Eye=GeneratorCentre+Vec(R*std::sin(A),-86+620*U,R*std::cos(A));
        }
        if(Shot=="currents"){
            float U=T/16.f;
            float Angle=0.97f-1.42f*U;
            float Distance=6600+17600*(1-U)*(1-.66f*U);
            Vec Bearing(std::sin(Angle),.26f,-std::cos(Angle));
            Eye=Bearing*(Distance/D3DXVec3Length(&Bearing));
        }
        if(Shot=="assault"){
            float U=std::min(T/10.f,1.f);
            float Angle=1.23f*(1-U*U*(3-2*U));
            Eye=AssaultCentre+Vec(2100*std::sin(Angle),200+370*U,-2100*std::cos(Angle));
        }
        if(Shot=="orbit"){
            float U=std::min(T/7.f,1.f);
            Eye=OrbitEye(U*U*(3-2*U));
            Timing::Now=4.0+std::max(0.f,T-7.f);
        }
        if(Shot=="outbound"||Shot=="hull"){
            float Distance=Shot=="hull"?4800:4600+620*T+44*T*T;
            Vec Bearing=Shot=="hull"?Vec(0,.27f,-.96286f):Vec(25500,0,17500);
            Eye=Bearing*(Distance/D3DXVec3Length(&Bearing));
        }
        if(Shot=="entry"){
            float Distance=12700-560*T;
            Eye=Vec(0,.27f,-.96286f)*Distance;
        }
        if(Shot=="crossing"){
            // Hold the view on the station and cross both faces in both directions.
            float Distance=9650+2220*std::cos(T*6.2831853f/12.f);
            Eye=Vec(0,.27f,-.96286f)*Distance;
        }
        if(Shot=="core") Eye=Vec(0,720,-1180);
        if(Shot=="station"){
            float U=std::clamp((T-5.f)/12.f,0.f,1.f);
            U=U*U*(3-2*U);
            float A=std::atan2(Eye.x,-Eye.z)-.76f*U;
            float R=std::hypot(Eye.x,Eye.z)-2100*U;
            Eye=Vec(R*std::sin(A),1000+850*U,-R*std::cos(A));
        }
        if(Shot=="liquid"){
            float U=std::clamp((T-2.f)/10.f,0.f,1.f);
            U=U*U*(3-2*U);
            Eye=Vec(0,540,-824)*(1-.96f*U);
        }
        Render(Eye,Mask);
        CHECK(Device->StretchRect(Target,nullptr,Resolved,nullptr,D3DTEXF_NONE));
        CHECK(Device->GetRenderTargetData(Resolved,Cpu));
        D3DLOCKED_RECT Rect;
        CHECK(Cpu->LockRect(&Rect,nullptr,D3DLOCK_READONLY));
        if(Rect.Pitch==W*4){
            if(fwrite(Rect.pBits,W*4,H,stdout)!=H)exit(3);
        }else{
            for(int Y=0;Y<H;Y++)
                if(fwrite((char*)Rect.pBits+Y*Rect.Pitch,4,W,stdout)!=W)exit(3);
        }
        CHECK(Cpu->UnlockRect());
    }
    Cpu->Release();
    Resolved->Release();
}

#include "prometheus/check.inl"
void CheckWallRange(){
    auto Wall=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
        [](auto const& S){return S.VolumeBoundary;});
    assert(Wall!=EffectSurface::Surfaces.end());
    float Cap=GControllerMarchCap;
    for(int Gap:{1,3000,4125,5249,5250,10000,100000}){
        float Alpha=NebulaVolume::ExteriorWallVisibility(float(Gap));
        if(Gap<=3000)assert(Alpha==1);
        if(Gap==4125)assert(Alpha==.5f);
        if(Gap>=5250)assert(Alpha==0);
        unsigned Before=GPU.Binds;
        Vec Eye(0,0,-(Wall->Radius+Gap));
        Render(Eye,2);
        assert((GPU.Binds>Before)==(Gap<5250));
        if(Gap<5250){
            float Limit=NebulaVolume::Boundary[2]-Eye.z-NebulaVolume::Boundary[3];
            assert(std::abs(Limit-(Gap+(Cap-Gap)*(1-Alpha)))<.02f);
        }
    }
    GControllerMarchCap=1800;
    assert(NebulaVolume::ExteriorWallVisibility(1800)==0);
    GControllerMarchCap=Cap;
    Field.Immersion=0;
    unsigned Before=GPU.Binds;
    Render(Vec(0,0,-(Wall->Radius+1)),2);
    assert(GPU.Binds==Before);
    Field.Immersion=1;
    puts("PASS smooth fog handoff, shorter march cap, exit from field, no distant wall binds");
}

#ifdef PORTAL_FLOW
void CheckFlow(){
    auto* Flow=Vis.at("orderbase_flamer").Surface;
    assert(Flow && Flow->Boundary && Flow->AlongZ && !Flow->Mirror && !Flow->Next);
    assert(Flow->Profile.front().Height==-Flow->Edge[0] && Flow->Profile[1].Height==Flow->Edge[0]);
    assert(Flow->Profile.front().Radius==Flow->Profile[1].Radius);
    assert(Flow->Profile.back().Radius>6000);
    auto* Core=Vis.at(Prometheus?"orderbase_out":"orderbase_shield").Surface;
    if(!Prometheus)Core=Core->Next;
    assert(Core && Core->BillboardRadius>0 && !Core->Next);
    printf("One profile per hardpoint, %zu rings, %u triangles per stream\n",Flow->Profile.size(),Flow->Triangles);
    Timing::Now=4;
    Vec Side(0,0,-2800);
    Render(Side,96,"flow",false,false,0xff000000);
    auto First=Pixels();
    Timing::Now+=1;
    Render(Side,96,nullptr,false,false,0xff000000);
    assert(First!=Pixels());
    // Sample the axes through the former joins without glare to hide gaps.
    for(int Slot=2;Slot<4;Slot++){
        auto& R=Poses[Slot].Rotation.D;
        D3DVIEWPORT9 VP={0,0,W,H,0,1};
        D3DXMATRIX World;
        D3DXMatrixIdentity(&World);
        int Dim=255;
        for(int D=0;D<=1250;D+=2){
            Vec Point=Vec(R[0][2],R[1][2],R[2][2])*float(D),Screen;
            D3DXVec3Project(&Screen,&Point,&VP,&Projection,&View,&World);
            assert(Screen.x>1 && Screen.x<W-1 && Screen.y>1 && Screen.y<H-1);
            DWORD P=First[int(Screen.y)*W+int(Screen.x)];
            Dim=std::min(Dim,int(P>>(Prometheus?16:0)&255));
        }
        printf("HpOrderFX0%d minimum along axis %d/255\n",Slot-1,Dim);
        assert(Dim>10);
    }
    Render(Side,255,"station");
    Render(Vec(0,220,-840),255,"throat");
    Render(Vec(42,205,-317),255|ShowShip,"membrane");
    Render(Vec(0,45,-112),255|ShowShip,"inside");
    Render(Vec(0,0,-25),255,"centre");
    auto Wall=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
        [](auto const& S){return S.VolumeBoundary;});
    assert(Wall!=EffectSurface::Surfaces.end());
    int Cavity=int(Wall->Radius-Wall->Wall[0]);
    for(int D:{Cavity-1000,Cavity,Cavity+300,int(Wall->Radius)+100}){
        Vec Eye=Vec(0,.27f,-.96286f)*float(D);
        Render(Eye,135);
        auto BaseOnly=Pixels();
        Render(Eye,135|96);
        auto WithStreams=Pixels();
        Render(Eye,255);
        bool Closed=D>=Wall->Radius;
        assert((WithStreams!=BaseOnly)==!Closed);
        assert((WithStreams!=Pixels())==!Closed);
    }
    for(float D:{410.f,310.f,230.f,115.f,45.f,20.f,5.f}){
        Vec Eye(0,0,-D);
        Render(Eye,(Prometheus?16:8)|96);
        auto Lit=Pixels();
        int Peak=0;
        for(int Y=H/2-8;Y<=H/2+8;Y++)for(int X=W/2-8;X<=W/2+8;X++){
            auto P=Lit[Y*W+X];
            int Red=(P>>16)&255;
            Peak=std::max(Peak,Prometheus?Red:std::min({Red,int((P>>8)&255),int(P&255)}));
        }
        printf("Core %.0f m: peak centre %d/255\n",D,Peak);
        assert(Peak>225);
        Render(Eye,96);
        assert(Lit!=Pixels());
    }
    Render(Side,0);
    auto Empty=Pixels();
    Render(Side,126,nullptr,true);
    assert(Empty==Pixels());
    puts("PASS continuous streams, core and opaque depth");
}
#endif
#ifdef PORTAL_TIMING
#include "portal_timing.inl"
#endif

int main(int argc,char** argv){
    if(argc!=2 && argc!=5)return 1;
    bool const Video=argc==5;
    if(!Video)setvbuf(stdout,nullptr,_IONBF,0);
    Output=argv[1];
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    _setmode(_fileno(stdin),_O_BINARY);
    assert(fread(CloudInput,sizeof(CloudInput),1,stdin)==1);
    assert(fread(&CloudDrift,sizeof(CloudDrift),1,stdin)==1);
    if(Prometheus){
        assert(fread(Poses+1,sizeof(FTransform),3,stdin)==3);
        assert(fread(&Waypoint,sizeof(Vec),1,stdin)==1);
        assert(fread(&ApproachDirection,sizeof(Vec),1,stdin)==1);
        assert(fread(&AssaultCentre,sizeof(Vec),1,stdin)==1);
        assert(fread(Generators,sizeof(Generators),1,stdin)==1);
        auto const& P=Generators[0].Translation;
        GeneratorCentre=Vec(P.X,P.Y,P.Z);
        Vis.emplace("dyson_lightning",FVisEffectArch{});
    }else{
        assert(fread(Poses,sizeof(Poses),1,stdin)==1);
        assert(fread(&AssaultCentre,sizeof(Vec),1,stdin)==1);
        assert(fread(&AssaultEye,sizeof(Vec),1,stdin)==1);
    }
    unsigned StationBytes,FleetBytes;
    assert(fread(&StationBytes,sizeof(StationBytes),1,stdin)==1);
    assert(fread(&FleetBytes,sizeof(FleetBytes),1,stdin)==1);
    assert(StationBytes%sizeof(Vertex3D)==0);
    Base.resize(StationBytes/sizeof(Vertex3D));
    assert(fread(Base.data(),1,StationBytes,stdin)==StationBytes);
    assert(FleetBytes && FleetBytes%(3*sizeof(Vertex3D))==0);
    Assault.resize(FleetBytes/sizeof(Vertex3D));
    assert(fread(Assault.data(),1,FleetBytes,stdin)==FleetBytes);
    Vertex3D V;
    while(fread(&V,sizeof(V),1,stdin))Fighter.push_back(V);
    assert(!Fighter.empty() && Fighter.size()%3==0);
    assert(Base.size()>(Prometheus?20000:300000) && Base.size()%3==0);
    HWND Window=CreateWindowA("STATIC","portal",WS_POPUP,0,0,64,64,nullptr,nullptr,GetModuleHandle(nullptr),nullptr);
    // Keep offscreen captures alive across changes to the desktop display mode.
    assert(Window);
    IDirect3D9Ex* Api;
    CHECK(Direct3DCreate9Ex(D3D_SDK_VERSION,&Api));
    D3DADAPTER_IDENTIFIER9 Adapter;
    CHECK(Api->GetAdapterIdentifier(0,0,&Adapter));
    fprintf(stderr,"%s, %zu base triangles\n",Adapter.Description,Base.size()/3);
    D3DPRESENT_PARAMETERS PP={};
    PP.Windowed=TRUE;PP.SwapEffect=D3DSWAPEFFECT_DISCARD;PP.BackBufferWidth=PP.BackBufferHeight=64;
    PP.BackBufferFormat=D3DFMT_A8R8G8B8;
    IDirect3DDevice9Ex* Graphics;
    CHECK(Api->CreateDeviceEx(0,D3DDEVTYPE_HAL,Window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&PP,nullptr,&Graphics));
    Device=Graphics;
    CHECK(Device->CreateRenderTarget(W,H,D3DFMT_A8R8G8B8,D3DMULTISAMPLE_NONE,0,FALSE,&Target,nullptr));
    IDirect3DTexture9* Intz;
    CHECK(Device->CreateTexture(W,H,1,D3DUSAGE_DEPTHSTENCIL,D3DFORMAT(MAKEFOURCC('I','N','T','Z')),D3DPOOL_DEFAULT,&Intz,nullptr));
    CHECK(Intz->GetSurfaceLevel(0,&Depth));
    SceneDepth.Tex=Intz;
    CHECK(Device->SetRenderTarget(0,Target));CHECK(Device->SetDepthStencilSurface(Depth));
    Device->SetRenderState(D3DRS_LIGHTING,FALSE);Device->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
    Device->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_SELECTARG1);
    Device->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_DIFFUSE);
    Device->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR);
    Device->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR);
#if defined(PORTAL_TIMING) || defined(PORTAL_LIGHTING) || defined(PORTAL_FLOW)
    constexpr bool Benchmark=true;
#else
    constexpr bool Benchmark=false;
#endif
    if(!Video)CheckWallCoverage();
    if(Video || Prometheus || Benchmark){
        EffectSurface::PrepareSystem();
        assert(GPU.Programs==(Prometheus?5:8));
#ifdef PORTAL_TIMING
        MeasurePortal();
#elif defined(PORTAL_FLOW)
        CheckWallRange();
        CheckFlow();
#elif defined(PORTAL_LIGHTING)
        CheckSurfaceLighting();
        CheckOutboundLight();
        int Mask=255|ShowShip|Deck;
        Vec Eye=OrbitEye(.5f);
        Render(Eye,Mask|WithoutMedium,"deck_dry");auto Dry=Pixels();
        Render(Eye,Mask,"deck");auto Lit=Pixels();
        assert(Dry!=Lit);
        Timing::Now+=3;
        Render(Eye,Mask);
        assert(Lit!=Pixels());
        puts("PASS hull light switch and animated background");
#else
        if(Video)Record(argv[2],std::stoi(argv[3]),std::stoi(argv[4]));
        else {CheckWallRange();CheckPrometheus();}
#endif
        ReleaseSky();GPU.ClearPrograms();
        EffectSurface::Shutdown();
        Target->Release();Depth->Release();Intz->Release();Device->Release();Api->Release();DestroyWindow(Window);
        return 0;
    }
    System=3;EffectSurface::PrepareSystem();assert(!GPU.Programs);System=1;
    for(int Clouds=0;Clouds<4;++Clouds)for(int FX=0;FX<4;++FX){
        GraphicsSettings::Levels[0]=Clouds;
        GraphicsSettings::Levels[1]=FX;
        EffectSurface::PrepareSystem();
        assert(GPU.Programs==(Clouds?3:0)+(FX>=2?5:0));
        // The extra sphere buffer balances the interior program (no mesh).
        assert(GPU.Buffers==GPU.Programs-3*int(Clouds>0) && GPU.Textures==int(GPU.Programs>0)+int(FX>=2)+int(Clouds>0));
        for(auto& Pair:Vis)assert(bool(Pair.second.Surface)==(FX>=2));
    }
    puts("PASS system filter, all 16 quality combinations, bindings, mesh and shader loading");
    CheckWallRange();
    auto* Shield=Vis["orderbase_shield"].Surface;
    auto* Rays=Vis["orderbase_out"].Surface;
    auto* Glare=Shield->Next;
    assert(Rays->RayCount && Glare && Glare->BillboardRadius>0);
    assert(!Glare->Next);
    assert(Shield->FarBuffer && Shield->FarTriangles==48*48 && Shield->Triangles==128*128);
    for(auto const& Layer:EffectSurface::Surfaces){
        assert(Layer.DistanceLod[0]==1600 && Layer.DistanceLod[1]==4200);
        if(Layer.Shell)assert(Layer.DistanceLod[2]==3);
        if(&Layer!=Shield)assert(!Layer.FarBuffer);
    }
    for(int D : {1200,1600,2900,4199,4200,7500}){
        GPU.MeshTriangles=0;
        Render(Vec(0,0,-float(D)),8);
        assert(GPU.MeshTriangles==Glare->Triangles+(D<4200?Shield->Triangles:Shield->FarTriangles));
        if(D<=1600)assert(GPU.LastLod==0);
        if(D==2900)assert(std::abs(GPU.LastLod-.5f)<.001f);
        if(D>=4200)assert(GPU.LastLod==1);
    }
    puts("PASS distance LOD, sphere triangles and continuous glare");
    Station.Nickname.Id=3;
    assert(!EffectSurface::AppliesTo(*Shield,&Owner));
    assert(!EffectSurface::DrawAttached(*Shield,&Camera,Poses[0],&Owner,1));
    Station.Nickname.Id=2;
    assert(EffectSurface::AppliesTo(*Shield,&Owner));
    GPU.Error=true;
    assert(!EffectSurface::DrawAttached(*Shield,&Camera,Poses[0],&Owner,1));
    GPU.Error=false;
    Vec Close(0,720,-1180),Far(1500,1000,-6300);
    Timing::Now=4;
    CheckSurfaceLighting();
    Render(OrbitEye(0),255|ShowShip|Deck,"orbit");
    Render(OrbitEye(.5f),255|ShowShip|Deck,"deck");
    Render(OrbitEye(.5f),255|ShowShip|Deck|WithoutMedium,"deck_dry");
    Render(OrbitEye(1),255|ShowShip|Deck,"deck_side");
    Render(Close,0);auto Empty=Pixels();
    Render(Close,126,nullptr,true);assert(Empty==Pixels());
    // Without a volume boundary retain the ordinary attached fog path.
    GraphicsSettings::Levels[0]=0;
    EffectSurface::PrepareSystem();
    NebulaVolume::Transmission=0;
    Render(Close,120);assert(Empty==Pixels());
    NebulaVolume::Transmission=.25f;
    Render(Close,8);assert(GPU.LastGain==.25f);
    NebulaVolume::Transmission=1;
    GraphicsSettings::Levels[0]=3;
    EffectSurface::PrepareSystem();
    Shield=Vis["orderbase_shield"].Surface;
    Rays=Vis["orderbase_out"].Surface;
    Glare=Shield->Next;
    char const* Files[]={"envelope","funnels","shield","rays","jet_up","jet_down"};
    for(int I=0;I<6;++I){
        Render(I<2?Far:Close,I==1?96:2<<I,Files[I]);
        auto Result=Pixels();int Changed=0;
        for(int P=0;P<W*H;P++)if((Empty[P]^Result[P])&0xffffff)++Changed;
        printf("PASS %s: %d visible pixels\n",Files[I],Changed);fflush(stdout);assert(Changed>500);
    }
    Render(Close,127,"portal");auto Frame=Pixels();
    Render(Close,127);assert(Frame==Pixels());
    // Same camera, time and exposure. Compare bare rays, a diffuse source
    // and the production core with its corona and lens streak.
    for(auto& S:EffectSurface::Surfaces)if(&S==Glare){
        float Halo=S.Glow[3],Disc=S.Color[3],Glint=S.Accent[3],Filaments=S.Ribbons[1];
        S.Glow[3]=S.Color[3]=S.Accent[3]=S.Ribbons[1]=0;
        Render(Close,127,"convergence");auto Beams=Pixels();assert(Frame!=Beams);
        S.Glow[3]=Halo;
        Render(Close,127,"diffuse");assert(Frame!=Pixels() && Beams!=Pixels());
        S.Color[3]=Disc;S.Accent[3]=Glint;S.Ribbons[1]=Filaments;
        Render(Close,127,"core");assert(Frame==Pixels());
        S.Owner=3;
        Render(Close,127);assert(Beams==Pixels());
        S.Owner=2;
        auto Layer=*Shield;
        Layer.Owner=3;
        assert(EffectSurface::AppliesTo(Layer,&Owner));
    }
    puts("PASS independent layers, convergence, diffuse light, glare and owner filter");
    Render(Close,127,"shield_last",false,true);
    for(auto const& Image:{Frame,Pixels()}){
        int Bright=0;
        for(int Y=H/2-48;Y<H/2+48;++Y)for(int X=W/2-48;X<W/2+48;++X){
            DWORD Pixel=Image[Y*W+X];
            if((Pixel&255)>230 && ((Pixel>>8)&255)>230 && ((Pixel>>16)&255)>230)++Bright;
        }
        printf("PASS luminous core with either effect order: %d bright pixels\n",Bright);
        assert(Bright>500 && Bright<9000);
    }
    Timing::Now+=2;
    Render(Close,127);assert(Frame!=Pixels());
    Render(Far,127,"station");
    Render(Vec(530,1650,-410),127,"axis");
    Render(Vec(0,225,-343),127,"approach");
    int Copies=CaptureTest.Copies;
    Render(Far,127);assert(CaptureTest.Copies==Copies);
    Vec Near(0,135,-244),Inside(0,65,-99);
    CaptureTest.Fail=true;
    Render(Near,127,"membrane");auto Dry=Pixels();
    CaptureTest.Fail=false;
    Render(Near,127,"liquid");assert(Dry!=Pixels());
    Render(Vec(0,176,-268),127,"boundary");
    Render(Inside,127,"inside");auto Wet=Pixels();
    Render(Inside,127);assert(Wet==Pixels());
    assert(CaptureTest.Copies==Copies+4);
    int Captures=CaptureTest.Copies;
    Render(Vec(0,0,-1600),127);
    Render(Vec(0,0,-400),127);
    Render(Vec(0,0,-321.24f),127);
    assert(CaptureTest.Copies==Captures);
    Render(Vec(0,0,-321),127);
    Render(Vec(0,0,-280),127);
    assert(CaptureTest.Copies==Captures+2);
    puts("PASS scene capture only inside the 321.24 m membrane");
    Timing::Now+=.25;
    Render(Inside,127);assert(Wet!=Pixels());
    puts("PASS liquid, INTZ, capture fallback, inside, boundary, pause and far cutoff");
    for(auto& S:EffectSurface::Surfaces)if(S.InteriorProgram){
        float Saved=S.Liquid[3];
        S.Liquid[3]=0; // isolate displacement from scattering
        double Time=Timing::Now;
        int Moved=0;
        for(int I=0;I<8;I++){
            Timing::Now=Time+I*.67;
            Vec Eye(0,0,-300);
            Render(Eye,8|LensProbe);auto Sky=Pixels();
            Render(Eye,8|LensProbe|NearHull);auto Hull=Pixels();
            assert(Hull==Sky);
            int Peak=0;
            for(auto Pixel:Hull)Peak=std::max(Peak,int((Pixel>>8)&255));
            assert(Peak>240);
            if(((Hull[H/2*W+W/2]>>8)&255)<4)++Moved;
        }
        printf("Late lamp fully left its old centre in %d/8 frames, hull and sky identical\n",Moved);
        fflush(stdout);
        assert(Moved>0);
        Timing::Now=Time;
        S.Liquid[3]=Saved;
    }
    Render(Inside,255|ShowShip,"liquid_ship");
    // At 8.9 km the hull is clear, but the emitter used
    // to hit the retail 3 km field test after the volume list was retired.
    Vec Approach=Vec(0,.27f,-.96286f)*8900;
    Render(Approach,255|RetailFog,"late_fog");
    auto Missing=Pixels();
    Render(Approach,135);
    assert(Missing==Pixels());
    Render(Approach,255,"late_wall");
    auto Restored=Pixels();
    int Bright=0;
    for(int Y=H/2-14;Y<H/2+14;++Y)for(int X=W/2-14;X<W/2+14;++X){
        int I=Y*W+X;
        if((Restored[I]&255)>238 && ((Restored[I]>>8)&255)>220 && Restored[I]!=Missing[I])++Bright;
    }
    assert(Bright>10);
    printf("PASS late pass at 8900 m: %d luminous centre pixels\n",Bright);
    Render(Vec(0,0,-10800),255);
    assert(HardpointVisible(Vis.at("orderbase_shield"),Poses[0],0,false));
    assert(!HardpointVisible(Vis.at("orderbase_shield"),Poses[0],0,true));
    Station.Nickname.Id=3;
    assert(!HardpointVisible(Vis.at("orderbase_shield"),Poses[0],0,false));
    Station.Nickname.Id=2;
    Field.FlagLoaded=false;
    assert(!HardpointVisible(Vis.at("orderbase_shield"),Poses[0],0,false));
    Field.FlagLoaded=true;
    Owner.Equipped.ObjectClass=0x103;
    Owner.Equipped.CloakPercent=1;
    assert(!HardpointVisible(Vis.at("orderbase_shield"),Poses[0],0,false));
    Owner.Equipped={};
    Render(AssaultEye,255|ShowAssault,"assault");
    Render(AssaultCentre+Vec(0,570,-2100),255|ShowAssault,"assault_front");
    // Same time, identical background. Only the presence of the real station
    // changes. The hull must survive at the trigger and through the near wall.
    double AtEdge=0,PreviousContrast=0;
    for(int D : {8500,8999,9000,9001,9100,9250,9500,9750,10000,10500,11000,11400,11500}){
        Vec Eye(0,0,-float(D));
        auto Funnel=std::find_if(EffectSurface::Surfaces.begin(),EffectSurface::Surfaces.end(),
            [](auto const& S){return S.Shader=="cloud_funnel.hlsl";});
        assert(Funnel!=EffectSurface::Surfaces.end() && Funnel->Boundary);
        Render(Eye,128|6);
        auto EmptyField=Pixels();
        Render(Eye,128|7);
        auto WithStation=Pixels();
        Render(Eye,128|7|96);
        auto WithFunnel=Pixels();
        Render(Eye,255);
        auto Complete=Pixels();
        int Count=0;
        double Contrast=0,FunnelLight=0,CoreLight=0;
        for(int I=0;I<W*H;++I){
            int Diff=0;
            for(int K=0;K<3;++K)
                Diff+=std::abs(int(WithStation[I]>>(8*K)&255)-int(EmptyField[I]>>(8*K)&255));
            if(Diff>12)++Count;
            Contrast+=Diff;
            for(int K=0;K<3;++K){
                int Lit=int(WithFunnel[I]>>(8*K)&255);
                FunnelLight+=std::abs(Lit-int(WithStation[I]>>(8*K)&255));
                CoreLight+=std::abs(Lit-int(Complete[I]>>(8*K)&255));
            }
        }
        printf("Station %d m: %d pixels, contrast %.0f, funnel %.0f, attached %.0f\n",
               D,Count,Contrast,FunnelLight,CoreLight);fflush(stdout);
        if(D<=10000)assert(FunnelLight>10000 && CoreLight>1000);
        if(D>=11400)assert(FunnelLight==0 && CoreLight==0);
        if(D<=9250)assert(Count>10000);
        if(D==8999)AtEdge=Contrast;
        if(D==9000||D==9001)assert(std::abs(Contrast-AtEdge)<.015*AtEdge);
        if(D>=9100 && D<=10500)assert(Contrast<PreviousContrast);
        if(D==9500)assert(Contrast>.15*AtEdge && Contrast<.75*AtEdge);
        if(D==10000)assert(Contrast>.01*AtEdge && Contrast<.25*AtEdge);
        if(D>=11400)assert(Count==0);
        PreviousContrast=Contrast;
    }
    for(int D : {12700,11400,11000,10200,10000,9750,9500,9250,9000,8500,8000,7500,6350,4000}){
        char File[32];sprintf_s(File,"entry_%d",D);
        Vec Eye=Vec(0,.27f,-.96286f)*float(D);
        Render(Eye,255,File);
        if(D==11400 || D==10200 || D==9500 || D==9000 || D==7500){
            Render(Eye,2,nullptr,false,false,0xff000000);auto Black=Pixels();
            Render(Eye,2,nullptr,false,false,0xffffffff);auto White=Pixels();
            double Sum=0;int Max=0;
            for(int I=0;I<W*H;++I){
                int Delta=int((White[I]>>16)&255)-int((Black[I]>>16)&255);
                Sum+=Delta;Max=std::max(Max,Delta);
            }
            printf("Wall %d m mean background %.3f%%, max %.3f%%\n",D,Sum*100/(255.*W*H),Max*100./255);
            assert(Sum<.03*255*W*H && Max<=15);
        }
    }
    Vec Gate(25500,0,17500);
    Vec TowardGate=Gate/D3DXVec3Length(&Gate);
    Vec Cabin=Vec(0,.27f,-.96286f)*4800;
    int HullView=255|ShowShip|CloseShip;
    Render(Cabin,HullView|WithoutMedium,"hull_dry");auto Unlit=Pixels();
    Render(Cabin,HullView,"hull");auto Lit=Pixels();assert(Lit!=Unlit);
    Render(Cabin,HullView);assert(Lit==Pixels());
    Timing::Now+=.5;
    Render(Cabin,HullView,"hull_motion");assert(Lit!=Pixels());
    Render(Gate,255|ShowShip,"gate");
    for(int D : {11550,12000,13600,14400,15000,16000,16649,16650,18000,22000,30923,33901,42000,65000,95000}){
        Vec Eye=TowardGate*float(D);
        char File[32];sprintf_s(File,"outbound_%d",D);
        Render(Eye,255,File);
        auto Gas=Pixels();
        assert((NebulaVolume::Boundary[3]>0)==(D<16650));
        Render(Eye,129);
        auto NoWall=Pixels();
        double Contrast=0;
        for(int Y=H/2-50;Y<H/2+50;++Y)for(int X=W/2-50;X<W/2+50;++X)
            for(int K=0;K<3;++K)
                Contrast+=std::abs(int(Gas[Y*W+X]>>(8*K)&255)-int(NoWall[Y*W+X]>>(8*K)&255));
        printf("Wall %d m after foreground clouds: mean difference %.2f/255\n",D,Contrast/30000);
        if(D>=16650)assert(Gas==NoWall);
        if(D==11550)assert(Contrast>30000*5);
        if(D>14400)continue;
        Render(Eye,2,nullptr,false,false,0xff000000);auto Black=Pixels();
        Render(Eye,2,nullptr,false,false,0xffffffff);auto White=Pixels();
        for(int Y=H/2-32;Y<H/2+32;++Y)for(int X=W/2-32;X<W/2+32;++X)
            assert((Black[Y*W+X]&0xffffff)==(White[Y*W+X]&0xffffff));
        Render(Eye,2,nullptr,true);assert(Empty==Pixels());
        printf("PASS opaque centre at %d m, foreground intact\n",D);
    }
    // Both funnel halves now belong to the flamer hardpoints. The old
    // shell-only selection (4) must no longer contribute a second stream.
    for(int Mask : {4,8,16,32,64}){
        for(int D : {6900,8870,8900,9000,9500,10000,11400}){
            GPU.LastGain=0;
            Render(Vec(0,0,-float(D)),Mask);
            const float Expected = Mask==4 || D>=11400 ? 0.f : 1.f;
            if(GPU.LastGain!=Expected)
                printf("Unexpected gain for mask %d at %d m: %.3f (expected %.3f)\n",Mask,D,GPU.LastGain,Expected);
            assert(GPU.LastGain==Expected);
        }
    }
    Render(Gate,128);auto Clouds=Pixels();
    Render(Gate,128);assert(Clouds==Pixels());
    Timing::Now+=3;
    Render(Gate,128);assert(Clouds!=Pixels());
    Timing::Now-=3;
    Render(Gate,128);assert(Clouds==Pixels());
    ReleaseSky();GPU.ClearPrograms();
    EffectSurface::Shutdown();assert(!GPU.Programs&&!GPU.Buffers&&!GPU.Textures);
    for(auto& Pair:Vis)assert(!Pair.second.Surface);
    puts("PASS ownership, ALE fallback, foreground occlusion, pause, drift, distance fade, release");
    Target->Release();Depth->Release();Intz->Release();Device->Release();Api->Release();DestroyWindow(Window);
}
