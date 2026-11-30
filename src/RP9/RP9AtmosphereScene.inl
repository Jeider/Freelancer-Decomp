// Collected planet shells, composited once over opaque objects using scene depth.
GENRESULT DACOM_API FDirectX9::BeginPlanetAtmosphereScene(float Near,float Far)
{
    auto* E=Ex_;
    E->AtmosphereDraws.clear();E->AtmosphereOccluders.clear();
    E->bAtmosphereCollecting=E->bAtmosphereQueued=false;
    ExAtmosphereRead();
    if(!Device_ || E->bInPass || E->bShadowDrawing || !E->SceneDepth.Texture ||
       !std::isfinite(Near) || !std::isfinite(Far) || Near<=0 || Far<=Near ||
       E->bAtmosphereCompositeFailed || Rp9UserGraphics("planet_atmosphere",E->bAtmosphereEnabled?1.f:0.f)<.5f)
        return GR_GENERIC;
    E->AtmosphereNear=Near;E->AtmosphereFar=Far;E->bAtmosphereCollecting=true;
    return GR_OK;
}

GENRESULT DACOM_API FDirectX9::AddPlanetAtmosphereOccluder(const float* Sphere)
{
    auto* E=Ex_;
    if(!E->bAtmosphereCollecting || !Sphere || E->AtmosphereOccluders.size()>=32) return GR_GENERIC;
    for(unsigned I=0;I<4;++I) if(!std::isfinite(Sphere[I])) return GR_INVALID_PARMS;
    if(Sphere[3]<=0) return GR_INVALID_PARMS;
    E->AtmosphereOccluders.push_back({Sphere[0],Sphere[1],Sphere[2],Sphere[3]});
    return GR_OK;
}

GENRESULT DACOM_API FDirectX9::CompositePlanetAtmospheres()
{
    auto* E=Ex_;
    E->bAtmosphereCollecting=E->bAtmosphereQueued=false;
    auto& Draws=E->AtmosphereCompositeDraws;Draws.clear();Draws.swap(E->AtmosphereDraws);
    // Keep both capacities across frames, including every early/error return.
    struct ClearDraws {std::vector<FRp9AtmosphereDraw>& V;~ClearDraws(){V.clear();}} Clear{Draws};
    if(Draws.empty()) return GR_OK;
    if(!Device_ || !E->SceneDepth.Texture || !E->AtmosphereCompositePs) return GR_GENERIC;
    ExFlushSurfaceInstances();ExSurfaceRelease();
    std::sort(Draws.begin(),Draws.end(),[](auto const& A,auto const& B){
        auto D=[](auto const& X){return X.Pixel[0]*X.Pixel[0]+X.Pixel[1]*X.Pixel[1]+X.Pixel[2]*X.Pixel[2];};
        return D(A)>D(B);
    });
    FRPExPassDesc Pass={};
    GENRESULT Result=BeginExPass(&Pass);if(Result<0) return Result;
    FRPExProgram Program={};Program.Vs=E->AtmosphereCompositeVs;Program.Ps=E->AtmosphereCompositePs;
    BindExProgram(&Program);
    FRPExSamplerState Sampler={RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
    BindExTexture(0,&E->SceneDepth,&Sampler);
    ExSetPassState(this,D3DRS_ZENABLE,FALSE);ExSetPassState(this,D3DRS_ZWRITEENABLE,FALSE);
    ExSetPassState(this,D3DRS_ALPHABLENDENABLE,TRUE);ExSetPassState(this,D3DRS_ALPHATESTENABLE,FALSE);
    ExSetPassState(this,D3DRS_SRCBLEND,D3DBLEND_ONE);ExSetPassState(this,D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
    ExSetPassState(this,D3DRS_CULLMODE,D3DCULL_NONE);ExSetPassState(this,D3DRS_FOGENABLE,FALSE);
    RECT SavedScissor;Device_->GetScissorRect(&SavedScissor);
    ExSetPassState(this,D3DRS_SCISSORTESTENABLE,TRUE);
    float Occluders[32*4]={};
    for(size_t I=0;I<E->AtmosphereOccluders.size();++I) memcpy(Occluders+I*4,E->AtmosphereOccluders[I].data(),16);
    SetExPixelConstants(20,Occluders,32);
    ExPlanetSunHalosBegin();
    for(auto const& Draw:Draws)
    {
        auto const& V=Draw.Viewport;if(!V.Width || !V.Height) continue;
        const float* C=Draw.Pixel;const float R=C[4];
        // Project a conservative view-space box. At/inside the eye plane use
        // the viewport; the shader's analytic sphere still clips every pixel.
        float Left=-1,Right=1,Top=1,Bottom=-1;
        if(C[2]>R)
        {
            Left=Bottom=1.e20f;Right=Top=-1.e20f;
            D3DXMATRIX P;memcpy(&P,Draw.Projection,64);
            for(int X=-1;X<=1;X+=2) for(int Y=-1;Y<=1;Y+=2) for(int Z=-1;Z<=1;Z+=2)
            {
                D3DXVECTOR4 Point(C[0]+X*R,C[1]+Y*R,C[2]+Z*R,1),Clip;
                D3DXVec4Transform(&Clip,&Point,&P);
                Left=(std::min)(Left,Clip.x/Clip.w);Right=(std::max)(Right,Clip.x/Clip.w);
                Bottom=(std::min)(Bottom,Clip.y/Clip.w);Top=(std::max)(Top,Clip.y/Clip.w);
            }
        }
        Left=(std::max)(-1.f,Left);Right=(std::min)(1.f,Right);
        Bottom=(std::max)(-1.f,Bottom);Top=(std::min)(1.f,Top);
        if(Left>=Right || Bottom>=Top) continue;
        RECT Rect={LONG(V.X+(Left+1)*.5f*V.Width),LONG(V.Y+(1-Top)*.5f*V.Height),
                   LONG(std::ceil(V.X+(Right+1)*.5f*V.Width)),LONG(std::ceil(V.Y+(1-Bottom)*.5f*V.Height))};
        Device_->SetScissorRect(&Rect);Device_->SetViewport(&V);
        SetExVertexConstants(0,Draw.InverseProjection,4);
        SetExPixelConstants(0,Draw.Pixel,12);
        float Reveal[4]={Draw.Opacity,0,0,0};
        SetExPixelConstants(67,Reveal,1);
        float Screen[12]={1.f/E->SceneDepth.Width,1.f/E->SceneDepth.Height,E->AtmosphereNear,E->AtmosphereFar,
            V.MinZ,V.MaxZ-V.MinZ,float(E->AtmosphereOccluders.size()),0};
        SetExPixelConstants(12,Screen,3);
        struct Vertex{float X,Y,Z,U,V;};
        const float Hx=1.f/V.Width,Hy=1.f/V.Height;
        const Vertex Quad[4]={{-1-Hx,1+Hy,0,0,0},{1-Hx,1+Hy,0,1,0},
                              {-1-Hx,-1+Hy,0,0,1},{1-Hx,-1+Hy,0,1,1}};
        const GENRESULT DrawResult=DrawExPrimitiveUp(D3DPT_TRIANGLESTRIP,D3DFVF_XYZ|D3DFVF_TEX1,Quad,4);
        if(DrawResult<0) Result=DrawResult;
    }
    ExPlanetSunHalosEnd();
    Device_->SetScissorRect(&SavedScissor);
    EndExPass();E->AtmosphereOccluders.clear();
    return Result;
}
