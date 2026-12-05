// Included in nebula_volume.cpp's private namespace, after DrawEntry.
IRPObjectFade* GObjectFade=nullptr;
IRPSceneCapture* GObjectCapture=nullptr;
FRPExTexture* GObjectSky=nullptr;
FRPExTexture* GObjectBackground=nullptr;
FRPExTexture* GObjectVisibility=nullptr;
FRPExProgram* GObjectCopy=nullptr;
FRPExProgram* GObjectComposite=nullptr;
bool GObjectFadeActive=false;
bool GObjectFadeFailed=false;
float GObjectProjection[4]={};

void ShutdownObjectFade()
{
    GObjectFadeActive=false;
    if(GObjectFade) {GObjectFade->SetObjectFadeTarget(nullptr);GObjectFade->Release();GObjectFade=nullptr;}
    if(GObjectCapture) {GObjectCapture->Release();GObjectCapture=nullptr;}
    auto* Ex=RenderEx::GetPipelineEx();
    for(auto** Target:{&GObjectSky,&GObjectBackground,&GObjectVisibility}) {
        if(Ex && *Target) Ex->DestroyExTexture(*Target);
        *Target=nullptr;
    }
    for(auto** Program:{&GObjectCopy,&GObjectComposite}) {
        if(Ex && *Program) Ex->DestroyExProgram(*Program);
        *Program=nullptr;
    }
    GObjectFadeFailed=false;
}

bool PrepareObjectFade()
{
    if(GObjectFadeFailed) return false;
    if(GObjectComposite) return true;
    auto* Ex=RenderEx::GetPipelineEx();
    if(!Ex || !RenderEx::GetDrawEx()) return false;
    auto* Pipe=DALib::Pipeline;
    bool Ok=Pipe->QueryInterface(Iids::RPObjectFade,reinterpret_cast<void**>(&GObjectFade))==GR_OK &&
        Pipe->QueryInterface(Iids::RPSceneCapture,reinterpret_cast<void**>(&GObjectCapture))==GR_OK;
    FRPExRenderTargetDesc Desc={0,0,1,RPExFormatA8R8G8B8};
    if(Ok) Ok=Ex->CreateExRenderTarget(&Desc,&GObjectSky)==GR_OK &&
        Ex->CreateExRenderTarget(&Desc,&GObjectBackground)==GR_OK;
    Desc.Format=RPExFormatG16R16F;
    if(Ok) Ok=Ex->CreateExRenderTarget(&Desc,&GObjectVisibility)==GR_OK &&
        GObjectFade->SetObjectFadeTarget(GObjectVisibility)==GR_OK;
    if(GObjectFade) GObjectFade->SetObjectFadeTarget(nullptr);
    if(Ok) Ok=Ex->CreateExProgram(RenderEx::GetExtraData(),"SHADERS\\nebula_object_fade.hlsl",
        "VSMain","PSCopy",&GObjectCopy)==GR_OK &&
        Ex->CreateExProgram(RenderEx::GetExtraData(),"SHADERS\\nebula_object_fade.hlsl",
        "VSMain","PSMain",&GObjectComposite)==GR_OK;
    if(!Ok) {ShutdownObjectFade();GObjectFadeFailed=true;}
    return Ok;
}

bool DrawObjectFade(FRPExTexture* Source,bool Composite)
{
    auto* Ex=RenderEx::GetPipelineEx();
    FRPExTexture* Depth=nullptr;
    unsigned long Width=0,Height=0;
    if(Ex->GetSceneDepth(&Depth)!=GR_OK || Ex->GetExTextureSize(Source,&Width,&Height)!=GR_OK) return false;
    FRPExPassDesc Pass={nullptr,0,0};
    if(Ex->BeginExPass(&Pass)!=GR_OK) return false;
    const FRPExSamplerState Point={RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    bool Ok=Ex->BindExProgram(Composite?GObjectComposite:GObjectCopy)==GR_OK &&
        Ex->BindExTexture(0,Source,&Point)==GR_OK;
    if(Ok && Composite) {
        Ok=Ex->BindExTexture(1,GObjectVisibility,&Point)==GR_OK &&
            Ex->BindExTexture(2,Depth,&Point)==GR_OK &&
            Ex->SetExPixelConstants(0,GObjectProjection,1)==GR_OK;
        auto* Pipe=DALib::Pipeline;
        Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE,1);
        Pipe->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA);
        Pipe->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
        Pipe->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
    }
    const float Rect[4]={0,0,1,1};
    if(Ok) Ok=DrawVolumeRect(RenderEx::GetDrawEx(),Rect,Width,Height,0);
    return Ex->EndExPass()==GR_OK && Ok;
}
