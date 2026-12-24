// Included by render_ex.cpp. The sorted disc and the post-cockpit corona use the same
// projected radius and light curves. Both programs must load before replacing the sprites.
namespace SiriusA
{
    static FRPExProgram* Disc = nullptr;
    static FRPExProgram* Halo = nullptr;
    static FRPExProgram* CoreMask = nullptr;
    static FRPExProgram* CoreBlur = nullptr;
    static FRPExTexture* Core = nullptr;
    static FRPExTexture* Scratch = nullptr;
    static constexpr unsigned CoreSize = 160;
    static FRPExTexture* Profiles = nullptr;
    static FRPExTexture* Flow = nullptr;
    static bool Failed = false;

    void Shutdown()
    {
        if (GPipelineEx)
        {
            if (Disc) GPipelineEx->DestroyExProgram(Disc);
            if (Halo) GPipelineEx->DestroyExProgram(Halo);
            if (CoreMask) GPipelineEx->DestroyExProgram(CoreMask);
            if (CoreBlur) GPipelineEx->DestroyExProgram(CoreBlur);
            if (Core) GPipelineEx->DestroyExTexture(Core);
            if (Scratch) GPipelineEx->DestroyExTexture(Scratch);
            if (Profiles) GPipelineEx->DestroyExTexture(Profiles);
            if (Flow) GPipelineEx->DestroyExTexture(Flow);
        }
        Disc = Halo = nullptr;
        CoreMask = CoreBlur = nullptr;
        Core = Scratch = nullptr;
        Profiles = Flow = nullptr;
        Failed = false;
    }

    bool LoadTextures()
    {
        char Path[MAX_PATH] = {};
        GetFileSysPath(Path, "VOLUMETRIC\\sirius_a.bin", GExtraData);
        FILE* File = std::fopen(Path, "rb");
        if (!File) return false;
        unsigned Header[3] = {};
        unsigned Curves[512];
        std::vector<unsigned> Volume(64 * 64 * 64);
        const bool Ok = std::fread(Header, sizeof(Header), 1, File) == 1 &&
            Header[0] == 0x31524953 && Header[1] == 512 && Header[2] == 64 &&
            std::fread(Curves, sizeof(Curves), 1, File) == 1 &&
            std::fread(Volume.data(), sizeof(unsigned), Volume.size(), File) == Volume.size() &&
            std::fgetc(File) == EOF && !std::ferror(File);
        std::fclose(File);
        // RP9 exposes volume textures. A single slice carries the four radial curves.
        return Ok && GPipelineEx->CreateExVolumeTexture(512, 1, 1, RPExFormatA8R8G8B8,
                         Curves, &Profiles) == GR_OK &&
                     GPipelineEx->CreateExVolumeTexture(64, 64, 64, RPExFormatA8R8G8B8,
                         Volume.data(), &Flow) == GR_OK;
    }

    bool Prepare()
    {
        if (Failed || !RenderEx::IsAvailable()) return false;
        if (Disc) return true;
        const char* Path = "SHADERS\\sirius_a.hlsl";
        if (!LoadTextures() ||
            GPipelineEx->CreateExProgram(GExtraData, Path, "VSMain", "PSDisc", &Disc) != GR_OK ||
            GPipelineEx->CreateExProgram(GExtraData, Path, "VSMain", "PSHalo", &Halo) != GR_OK)
        {
            Shutdown();
            Failed = true;
            FDUMP(0x100002, "WARNING: Sirius A shader or textures unavailable, using native sun.");
            return false;
        }
        // The small light mask covers only the core. Keep the existing disc and outer
        // halo available even when the device cannot allocate this optional pass.
        const FRPExRenderTargetDesc Target = {CoreSize, CoreSize, 0, RPExFormatA8R8G8B8};
        if (GPipelineEx->CreateExProgram(GExtraData, Path, "VSMain", "PSCoreMask", &CoreMask) != GR_OK ||
            GPipelineEx->CreateExProgram(GExtraData, Path, "VSMain", "PSCoreBlur", &CoreBlur) != GR_OK ||
            GPipelineEx->CreateExRenderTarget(&Target, &Core) != GR_OK ||
            GPipelineEx->CreateExRenderTarget(&Target, &Scratch) != GR_OK)
            FDUMP(0x100002, "WARNING: Sirius A core bloom unavailable, retaining disc and halo.");
        return true;
    }

    bool CorePass(FRPExProgram* Program, FRPExTexture* Target, FRPExTexture* Source,
                  const float* Params, float X, float Y)
    {
        const FRPExPassDesc Pass = {Target, 0, 0};
        if (GPipelineEx->BeginExPass(&Pass) != GR_OK) return false;
        const bool Mask = Program == CoreMask;
        const FRPExSamplerState Sampler = {Mask ? RPExFilterPoint : RPExFilterLinear,
            RPExMipNone, RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
        const float Step[4] = {X, Y, 0, 1.0f / CoreSize};
        const bool Ok = GPipelineEx->BindExProgram(Program) == GR_OK &&
            GPipelineEx->BindExTexture(Mask ? 0 : 3, Source, &Sampler) == GR_OK &&
            GPipelineEx->SetExPixelConstants(0, Params, 2) == GR_OK &&
            GPipelineEx->SetExPixelConstants(2, Step, 1) == GR_OK &&
            GDrawEx->DrawFullscreenQuad() == GR_OK;
        GPipelineEx->EndExPass();
        return Ok;
    }

    bool Draw(FRPExProgram* Program, const float* Params, FRPExTexture* Depth)
    {
        const float Texel = 1.0f / CoreSize;
        const bool Bloom = Depth && CoreMask && CoreBlur && Core && Scratch &&
            CorePass(CoreMask, Core, Depth, Params, 0, 0) &&
            CorePass(CoreBlur, Scratch, Core, Params, Texel, 0) &&
            CorePass(CoreBlur, Core, Scratch, Params, 0, Texel);
        const FRPExPassDesc Pass = {nullptr, 0, 0};
        if (GPipelineEx->BeginExPass(&Pass) != GR_OK) return false;
        const FRPExSamplerState Clamp = {RPExFilterLinear, RPExMipNone, RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
        const FRPExSamplerState Wrap = {RPExFilterLinear, RPExMipNone, RPExAddressWrap, RPExAddressWrap, RPExAddressWrap};
        const FRPExSamplerState Point = {RPExFilterPoint, RPExMipNone, RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
        bool Ok = GPipelineEx->BindExProgram(Program) == GR_OK &&
                  GPipelineEx->BindExTexture(2, Profiles, &Clamp) == GR_OK &&
                  GPipelineEx->SetExPixelConstants(0, Params, 2) == GR_OK;
        if (Ok && Depth)
        {
            const float Filter[4] = {0, 0, Bloom ? 1.0f : 0.0f, Texel};
            Ok = GPipelineEx->BindExTexture(0, Depth, &Point) == GR_OK &&
                 GPipelineEx->BindExTexture(1, Flow, &Wrap) == GR_OK &&
                 GPipelineEx->BindExTexture(3, Bloom ? Core : nullptr, &Clamp) == GR_OK &&
                 GPipelineEx->SetExPixelConstants(2, Filter, 1) == GR_OK;
        }
        if (Ok)
        {
            // Screen blending gives base + (1 - base) * halo, as in the approved preview.
            DALib::Pipeline->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
            DALib::Pipeline->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ONE);
            DALib::Pipeline->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCCOLOR);
            DALib::Pipeline->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
            Ok = GDrawEx->DrawFullscreenQuad() == GR_OK;
        }
        GPipelineEx->EndExPass();
        return Ok;
    }
}

bool RenderEx::DrawSiriusDisc(float U, float V, float Radius, float Aspect, float Optics)
{
    if (!(Radius > 0) || !IsAvailable()) return false;
    FRPExTexture* Depth = nullptr;
    if (GPipelineEx->GetSceneDepth(&Depth) != GR_OK || !SiriusA::Prepare()) return false;
    const float Params[8] = {U, V, Radius, Aspect, Optics, 0, 0, 0};
    return SiriusA::Draw(SiriusA::Disc, Params, nullptr);
}

bool RenderEx::DrawSiriusHalo(float U, float V, float Radius, float Aspect, float Strength,
                              float SunFrontDistance, float Seconds)
{
    if (!(Radius > 0) || !SiriusA::Halo) return false;
    const float Reach = 1.15f * Radius;
    if (!(Strength > 0) || U < -Reach/Aspect || U > 1+Reach/Aspect || V < -Reach || V > 1+Reach)
        return true;
    FRPExTexture* Depth = nullptr;
    if (GPipelineEx->GetSceneDepth(&Depth) != GR_OK) return false;
    const float Cutoff = SolarHaloSceneDepth(SunFrontDistance, GSolarSceneNear, GSolarSceneFar,
                                              GSolarDepthMin, GSolarDepthMax) - 0.00000012f;
    // The volume scrolls by 5, 6 and 7 complete tiles every 1000 seconds.
    const float Params[8] = {U, V, Radius, Aspect, Strength, std::fmod(Seconds, 1000.0f), Cutoff, GSolarDepthMax};
    return SiriusA::Draw(SiriusA::Halo, Params, Depth);
}
