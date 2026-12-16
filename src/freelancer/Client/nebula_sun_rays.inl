// Local fog shafts. The existing wide sun halo and open-space rays keep their paths.
void RenderEx::PrepareNebulaSunRays()
{
    const int Quality = GraphicsSettings::Get(GraphicsSettings::Nebulae);
    if (!IsAvailable() || Quality < 2)
        return;
    if (!GbNebulaRaysTried)
    {
        GbNebulaRaysTried = true;
        GPipelineEx->CreateExProgram(GExtraData,"SHADERS\\nebula_sun_rays.hlsl","VSMain","PSRays",&GNebulaRaysProgram);
        GPipelineEx->CreateExProgram(GExtraData,"SHADERS\\nebula_sun_rays.hlsl","VSMain","PSMask",&GNebulaRaysMaskProgram);
        GPipelineEx->CreateExProgram(GExtraData,"SHADERS\\nebula_sun_rays.hlsl","VSMain","PSComposite",&GNebulaRaysComposite);
    }
    if (!GNebulaRaysProgram || !GNebulaRaysComposite || !GNebulaRaysMaskProgram)
        return;
    const float Scale = Quality >= 3 ? 0.33f : 0.25f;
    if (GNebulaRaysScale != Scale)
    {
        if (GNebulaRaysTarget) GPipelineEx->DestroyExTexture(GNebulaRaysTarget);
        if (GNebulaRaysMask) GPipelineEx->DestroyExTexture(GNebulaRaysMask);
        GNebulaRaysTarget = nullptr;
        GNebulaRaysMask = nullptr;
        GNebulaRaysScale = Scale; // a failed allocation is not retried every frame
        FRPExRenderTargetDesc Desc = {0,0,Scale,RPExFormatA8R8G8B8};
        GPipelineEx->CreateExRenderTarget(&Desc,&GNebulaRaysTarget);
        Desc.BackBufferScale = 0.125f;
        GPipelineEx->CreateExRenderTarget(&Desc,&GNebulaRaysMask);
    }
}

void RenderEx::DrawNebulaSunRays(float U,float V,float Radius,float Strength,const float* Colour,
                                float Aspect,float SunDepth,float WorldDepthMax)
{
    const int Quality = GraphicsSettings::Get(GraphicsSettings::Nebulae);
    if (!IsAvailable() || Quality < 2 || !(Strength > 0.001f) ||
        U < -0.2f || U > 1.2f || V < -0.2f || V > 1.2f)
        return;
    FRPExTexture* Depth = nullptr;
    if (GPipelineEx->GetSceneDepth(&Depth) != GR_OK)
        return;
    PrepareNebulaSunRays();
    if (!GNebulaRaysTarget || !GNebulaRaysMask || !GNebulaRaysProgram ||
        !GNebulaRaysComposite || !GNebulaRaysMaskProgram)
        return;
    unsigned long Width = 0, Height = 0;
    if (GPipelineEx->GetExTextureSize(Depth,&Width,&Height) != GR_OK || !Width || !Height)
        return;
    const float Params[16] = {U,V,Radius,Strength,Colour[0],Colour[1],Colour[2],Aspect,
                              SunDepth - 0.00000012f,WorldDepthMax,Quality >= 3 ? 48.0f : 32.0f,0,
                              (float)Width,(float)Height,1.0f / Width,1.0f / Height};
    const FRPExSamplerState Point = {RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    const FRPExSamplerState Linear = {RPExFilterLinear,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    float ObjectProjection[4]={};
    auto* ObjectVisibility=NebulaVolume::ObjectFadeVisibility(ObjectProjection);
    FRPExPassDesc Pass = {GNebulaRaysMask,0,0};
    if (GPipelineEx->BeginExPass(&Pass) != GR_OK)
        return;
    bool Ready = GPipelineEx->BindExProgram(GNebulaRaysMaskProgram) == GR_OK &&
                 GPipelineEx->BindExTexture(0,Depth,&Point) == GR_OK &&
                 GPipelineEx->BindExTexture(2,ObjectVisibility,&Point) == GR_OK &&
                 GPipelineEx->SetExPixelConstants(4,ObjectProjection,1) == GR_OK &&
                 GPipelineEx->SetExPixelConstants(0,Params,4) == GR_OK;
    if (Ready)
    {
        DALib::Pipeline->SetRenderState(D3DRS_ALPHABLENDENABLE,0);
        Ready = GDrawEx->DrawFullscreenQuad() == GR_OK;
    }
    GPipelineEx->EndExPass();
    if (!Ready)
        return;
    Pass.ColorTarget = GNebulaRaysTarget;
    if (GPipelineEx->BeginExPass(&Pass) != GR_OK)
        return;
    Ready = GPipelineEx->BindExProgram(GNebulaRaysProgram) == GR_OK &&
            GPipelineEx->BindExTexture(1,GNebulaRaysMask,&Linear) == GR_OK &&
            GPipelineEx->SetExPixelConstants(0,Params,4) == GR_OK;
    if (Ready)
    {
        DALib::Pipeline->SetRenderState(D3DRS_ALPHABLENDENABLE,0);
        Ready = GDrawEx->DrawFullscreenQuad() == GR_OK;
    }
    GPipelineEx->EndExPass();
    if (!Ready)
        return;
    Pass.ColorTarget = nullptr;
    if (GPipelineEx->BeginExPass(&Pass) != GR_OK)
        return;
    if (GPipelineEx->BindExProgram(GNebulaRaysComposite) == GR_OK &&
        GPipelineEx->BindExTexture(0,Depth,&Point) == GR_OK &&
        GPipelineEx->BindExTexture(1,GNebulaRaysTarget,&Linear) == GR_OK &&
        GPipelineEx->SetExPixelConstants(0,Params,4) == GR_OK)
    {
        DALib::Pipeline->SetRenderState(D3DRS_ALPHABLENDENABLE,1);
        DALib::Pipeline->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE);
        DALib::Pipeline->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_ONE);
        DALib::Pipeline->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
        GDrawEx->DrawFullscreenQuad();
    }
    GPipelineEx->EndExPass();
}
