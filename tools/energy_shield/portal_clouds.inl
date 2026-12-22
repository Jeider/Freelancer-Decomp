// Offline replay of the ASF HQ bank profile. Constants and noise are
// produced from the same data as the nebula control probes.
namespace PortalNoise {
#include "portal_noise.inl"
}
float CloudInput[140][4],CloudDrift;
FRPExProgram *Banks=nullptr,*Composite=nullptr;
FRPExTexture *CloudNoise=nullptr,CloudTarget;
IDirect3DSurface9* Low=nullptr;

void PrepareClouds(){
    GPU.CreateExProgram(0,"SHADERS\\nebula_banks.hlsl","VSMain","PSRaymarch",&Banks);
    GPU.CreateExProgram(0,"SHADERS\\nebula_composite.hlsl","VSMain","PSComposite",&Composite);
    IDirect3DTexture9* Texture;
    CHECK(Device->CreateTexture(int(CloudInput[36][0]),int(CloudInput[36][1]),1,D3DUSAGE_RENDERTARGET,
                                D3DFMT_A16B16G16R16F,D3DPOOL_DEFAULT,&Texture,nullptr));
    CloudTarget.Tex=Texture;
    CHECK(Texture->GetSurfaceLevel(0,&Low));
    unsigned long Histogram[256];
    std::vector<unsigned long> Noise;
    PortalNoise::GenerateNoise(&Noise,Histogram);
    GPU.CreateExVolumeTexture(64,64,64,0,reinterpret_cast<std::uint32_t*>(Noise.data()),&CloudNoise);
    auto& Shape=CloudInput[16];
    double Above=0;
    int Lo=0,Hi=-1;
    for(int I=255;I>=0;--I){
        Above+=Histogram[I];
        if(Hi<0 && Above>=Shape[0]*(1-Shape[1])*Noise.size())Hi=I;
        if(Above>=Shape[0]*Noise.size()){Lo=I;break;}
    }
    Shape[0]=Lo/255.f;
    Shape[1]=1.f/std::max((Hi-Lo)/255.f,.01f);
    CloudInput[91][3]=Shape[0]+.5f/Shape[1];
}

void DrawClouds(Vec Eye,float Immersion){
    if(!Banks)PrepareClouds();
    float C[112][4],P[30][4]={};
    memcpy(C,CloudInput,sizeof(C));
    memcpy(P,CloudInput+112,28*16);
    Set4(C[0],Projection._33,Projection._43,1,0);
    Set4(C[2],1/Projection._11,1/Projection._22,.5f/W,.5f/H);
    for(int I=0;I<3;++I){
        for(int J=0;J<3;++J){
            C[3+I][J]=Camera.View[3*I+J];
            double Coord=Eye[J]*(J==1?1+C[12][3]:1);
            Coord-=PortalNoise::kDriftDir[I][J]*CloudDrift*PortalNoise::kDriftMul[I]*Timing::Now;
            double Phase=Coord*C[13+I][3]+.37*I;
            C[13+I][J]=float(Phase-std::floor(Phase));
        }
        C[6][I]=C[37][I]=-Eye[I];
    }
    auto* Sphere=NebulaVolume::Boundary;
    if(Sphere[3]>0){
        Vec Centre=Vec(Sphere)-Eye;
        Set4(C[93],Centre.x,Centre.y,Centre.z,D3DXVec3LengthSq(&Centre)-Sphere[3]*Sphere[3]);
    }
    memcpy(P[0],C[0],16);
    memcpy(P[4],C[1],5*16);
    memcpy(P[14],C[93],4*16);
    memcpy(P[19],C[6],4*16);
    if(Local.Wall[3]>0){
        memcpy(C[108],Local.Wall,16);
        memcpy(P[25],Local.Wall,16);
        WallInViewSpace(Local.Wall,C[3],P[29]);
        Immersion=0;
    }
    float Density=1+C[45][3]*Immersion;
    if(Prometheus)Set4(P[23],90/255.f,0,70/255.f,0);
    else Set4(P[23],15/255.f,30/255.f,60/255.f,0);
    Set4(P[28],0,1/(3000+(PocketFog-3000)*Immersion),Density,Density);
    memcpy(GCompositeConstants,P,sizeof(P));
    if(BehindOpaqueWall(P[29],Local.WallInnerRadius,C[2]))return;
    if(NebulaVolume::ScenePass)C[6][3]=-1;

    FRPExPassDesc Pass={};
    GPU.BeginExPass(&Pass);
    FRPExSamplerState Point={RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    FRPExSamplerState Wrap={RPExFilterLinear,RPExMipNone,RPExAddressWrap,RPExAddressWrap,RPExAddressWrap};
    FRPExSamplerState Linear={RPExFilterLinear,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    CHECK(Device->SetRenderTarget(0,Low));
    CHECK(GPU.BindExProgram(Banks));
    CHECK(GPU.BindExTexture(0,&SceneDepth,&Point));
    CHECK(GPU.BindExTexture(1,CloudNoise,&Wrap));
    CHECK(Device->SetPixelShaderConstantF(0,C[0],112));
    GPU.DrawFullscreenQuad(int(C[36][0]),int(C[36][1]));
    CHECK(Device->SetRenderTarget(0,Target));
    CHECK(GPU.BindExProgram(Composite));
    CHECK(GPU.BindExTexture(1,&CloudTarget,&Linear));
    CHECK(Device->SetPixelShaderConstantF(0,P[0],30));
    GPU.SetRenderState(D3DRS_ALPHABLENDENABLE,1);
    GPU.SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE);
    GPU.SetRenderState(D3DRS_DESTBLEND,D3DBLEND_SRCALPHA);
    GPU.DrawFullscreenQuad();
    GPU.EndExPass();
}

void ReleaseClouds(){
    if(!Banks)return;
    GPU.DestroyExProgram(Banks);
    GPU.DestroyExProgram(Composite);
    GPU.DestroyExTexture(CloudNoise);
    Low->Release();
    CloudTarget.Tex->Release();
}
