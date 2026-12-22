// Included by hud_vulnerable.cpp. One visible-surface mask per sub-target,
// shared by all its moving pieces and reused for the next sub-target.
namespace PartOutline
{
    struct Mesh
    {
        void* instance;
        FRPExBuffer* buffer;
        unsigned triangles;
    };

    FRPExTexture* mask = nullptr;
    FRPExProgram* surface = nullptr;
    FRPExProgram* outline = nullptr;
    bool failed = false;
    bool sampleDepth = false;

    void Clear(std::vector<Mesh>& meshes)
    {
        if (auto* ex = RenderEx::GetPipelineEx())
            for (auto const& mesh : meshes) ex->DestroyExVertexBuffer(mesh.buffer);
        meshes.clear();
    }

    void Shutdown()
    {
        if (auto* ex = RenderEx::GetPipelineEx())
        {
            if (mask) ex->DestroyExTexture(mask);
            if (surface) ex->DestroyExProgram(surface);
            if (outline) ex->DestroyExProgram(outline);
        }
        mask = nullptr;
        surface = outline = nullptr;
        sampleDepth = false;
        failed = false;
    }

    bool Ready()
    {
        if (failed || !RenderEx::IsAvailable()) return false;
        if (mask) return true;
        auto* ex = RenderEx::GetPipelineEx();
        auto* data = RenderEx::GetExtraData();
        char const* file = "SHADERS\\target_outline.hlsl";
        FRPExRenderTargetDesc desc = {0, 0, 1, RPExFormatA8R8G8B8};
        FRPExTexture* depth = nullptr;
        sampleDepth = ex->GetSceneDepth(&depth) == GR_OK && depth;
        char const* entry = sampleDepth ? "PSVisibleMask" : "PSMask";
        if (ex->CreateExProgram(data, file, "VSMask", entry, &surface) == GR_OK &&
            ex->CreateExProgram(data, file, "VSOutline", "PSOutline", &outline) == GR_OK &&
            ex->CreateExRenderTarget(&desc, &mask) == GR_OK && mask) return true;
        Shutdown();
        failed = true;
        return false;
    }

    void AddMesh(void* instance, std::vector<Mesh>& meshes)
    {
        // VMeshLibrary returns a borrowed facet of the current LOD. Retain
        // only the local triangles, never the archetype or the live pose.
        IVMeshPart* raw = nullptr;
        if (DALib::Engine->QueryInstance(instance, Iids::VMeshLibrary,
                reinterpret_cast<void**>(&raw)) < 0 || !raw) return;
        auto const* ref = raw->GetRef();
        auto const* data = raw->GetHeader();
        if (!ref || !data) return;
        CloakGeometry::Part part = {ref->VertexStart, ref->VertexCount, ref->IndexStart,
            ref->IndexCount, ref->FacegroupStart, ref->FacegroupCount};
        std::vector<CloakGeometry::Vertex> vertices;
        if (!CloakGeometry::Decode(data, CloakGeometry::Bytes(data), part, vertices)) return;
        FRPExBuffer* buffer = nullptr;
        if (RenderEx::GetPipelineEx()->CreateExVertexBuffer(vertices.size() * sizeof(vertices[0]),
                vertices.data(), &buffer) == GR_OK && buffer)
            meshes.push_back({instance, buffer, static_cast<unsigned>(vertices.size() / 3)});
    }

    bool Draw(FSpaceCamera* camera, std::vector<Mesh> const& meshes, float damage)
    {
        auto* pipe = DALib::Pipeline;
        auto* ex = RenderEx::GetPipelineEx();
        auto* draw = RenderEx::GetDrawEx();
        unsigned long width = 0, height = 0;
        float v[36] = {};
        if (ex->GetExTextureSize(mask, &width, &height) != GR_OK || !width || !height ||
            pipe->GetProjection(v + 12) != GR_OK || pipe->GetDepthRange(v + 32, v + 33) != GR_OK)
            return false;
        v[33] -= v[32];
        // Ex targets use the whole backbuffer, even for an inset camera.
        auto const* vp = camera->GetViewport();
        v[28] = float(vp[2] - vp[0] + 1) / width;
        v[29] = float(vp[3] - vp[1] + 1) / height;
        v[30] = 2.f * vp[0] / width + v[28] - 1.f;
        v[31] = 1.f - 2.f * vp[1] / height - v[29];

        // Project interpolated view depth once per pixel. Interpolating both
        // clip Z and W loses precision on long, almost edge-on hull panels.
        float p[12] = {1.f / width, 1.f / height, 2.45f, .32f, 1.f, .53f, .13f, 1.f,
            v[22] * v[33] + v[32], v[23] * v[33], 0, 0};
        if (damage >= .5f)
        {
            unsigned long color = 0;
            HudDamageColorArgb(&color, damage);
            for (int i = 0; i < 3; ++i) p[4 + i] = ((color >> (8 * i)) & 255) / 255.f;
        }

        FRPExPassDesc pass = {mask, RPExPassClearColor, 0};
        FRPExTexture* depth = nullptr;
        if (sampleDepth)
        {
            if (ex->GetSceneDepth(&depth) != GR_OK || !depth) return false;
        }
        else pass.Flags |= RPExPassKeepDepth;
        if (ex->BeginExPass(&pass) != GR_OK) return false;
        pipe->SetRenderState(D3DRS_FILLMODE, D3DFILL_SOLID);
        bool ok = ex->BindExProgram(surface) == GR_OK;
        if (sampleDepth)
        {
            FRPExSamplerState point = {RPExFilterPoint, RPExMipNone,
                RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
            ok = ok && ex->BindExTexture(1, depth, &point) == GR_OK &&
                ex->SetExPixelConstants(0, p, 3) == GR_OK;
        }
        else
        {
            // Adapters without a readable scene depth still support hardware occlusion.
            pipe->SetRenderState(D3DRS_ZENABLE, 1);
            pipe->SetRenderState(D3DRS_ZWRITEENABLE, 0);
            pipe->SetRenderState(D3DRS_ZFUNC, D3DCMP_LESSEQUAL);
            pipe->SetRenderState(D3DRS_ZBIAS, 6);
        }
        static I3DMathEngine* const math = Acquire3DMathEngine();
        auto const& view = *reinterpret_cast<FTransform const*>(camera->GetViewTransform());
        for (auto const& mesh : meshes)
        {
            if (!ok) break;
            auto const* world = reinterpret_cast<FTransform const*>(
                DALib::Engine->GetInstanceTransform(mesh.instance));
            if (!world) continue;
            FTransform modelview;
            math->MulTransform(modelview, view, *world);
            for (int row = 0; row < 3; ++row)
            {
                for (int col = 0; col < 3; ++col)
                    v[row * 4 + col] = modelview.Rotation.D[row][col];
                v[row * 4 + 3] = (&modelview.Translation.X)[row];
            }
            ok = ex->SetExVertexConstants(0, v, 9) == GR_OK &&
                draw->DrawExVertexBuffer(mesh.buffer, D3DPT_TRIANGLELIST, D3DFVF_XYZ | D3DFVF_NORMAL,
                    sizeof(CloakGeometry::Vertex), 0, mesh.triangles) == GR_OK;
        }
        if (ok && ex->SetExRenderTarget(nullptr, 0) == GR_OK)
        {
            pipe->SetRenderState(D3DRS_ZBIAS, 0);
            pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
            pipe->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
            pipe->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
            pipe->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
            FRPExSamplerState sampler = {RPExFilterLinear, RPExMipNone,
                RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
            ok = ex->BindExProgram(outline) == GR_OK && ex->BindExTexture(0, mask, &sampler) == GR_OK &&
                ex->SetExPixelConstants(0, p, 2) == GR_OK && draw->DrawFullscreenQuad() == GR_OK;
        }
        else ok = false;
        ex->EndExPass();
        return ok;
    }
}
