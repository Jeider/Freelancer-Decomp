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
float GObjectFadeRange[16]={};

// Save the controller's own viewport and fog range before another zone draws.
// The clear pocket stretches the transition without pushing it out to fog_far.
void SetObjectFadeRange()
{
    const float* View=&GCompositeConstants[4*4];
    const float* Inverse=&GCompositeConstants[5*4];
    const float* Layer=&GCompositeConstants[28*4];
    if(View[2]<=0 || View[3]<=0 || Layer[1]<=0) {
        std::memset(GObjectFadeRange,0,sizeof(GObjectFadeRange));
        return;
    }
    const float X=2*Inverse[0]/View[2];
    const float Y=2*Inverse[1]/View[3];
    Set4(GObjectFadeRange,X,Y,-Inverse[0]-View[0]*X,-Inverse[1]-View[1]*Y);

    const float Density=Layer[3];
    const float Scale=1.0f+0.30f*(1.0f-Density);
    const float Span=Scale/Layer[1];
    const float Start=Layer[0]+0.45f*Span;
    const float End=Layer[0]+1.75f*Span;
    // At 25% gas and above the distant veil can close fully. Retain the
    // camera's continuous edge weight and taper to zero in truly clear pockets.
    const float Weight=Layer[2]/std::fmax(0.25f,Density);
    Set4(GObjectFadeRange+4,Start,1.0f/(End-Start),Weight,0);

    // At fog_far even an opaque mesh with zero transmission can leave a
    // silhouette by shortening the cloud ray. Restore the unobstructed ray
    // over the last quarter of the same view-Z interval as FinishVolume.
    const float Interior=GCompositeConstants[18*4+3];
    Set4(GObjectFadeRange+8,Layer[0],Layer[1],Interior,0);
    std::memcpy(GObjectFadeRange+12,GCompositeConstants+29*4,4*sizeof(float));
}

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
            Ex->SetExPixelConstants(0,GObjectProjection,1)==GR_OK &&
            Ex->SetExPixelConstants(1,GObjectFadeRange,4)==GR_OK;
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
