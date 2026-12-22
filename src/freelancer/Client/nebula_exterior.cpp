#include "nebula_exterior.h"

#ifdef FREELANCER_RP9
#include "cli_nebula.h"
#include "nebula_volume.h"
#include "common_universe.h"
#include "dacom_iids.h"
#include "render/IRPSceneCapture.h"
#include <cmath>
#include "graphics_settings.h"
#include "common_id.h"
#include "common_misc.h"
#include "common_timing.h"
#include "render_ex.h"
#include "star_sys.h"
#include "win3d_immediate.h"
#include "DALib.h"
#include "dacom.h"
#include "render/IRenderPipeline.h"
#include "render/IRenderPipelineEx.h"
#include <algorithm>
#include <cstring>
#include <vector>

namespace NebulaExterior
{
    namespace
    {
        FRPExProgram* Program = nullptr;
        double StartTime = 0;

        // Gap is measured to the surface, even for an elongated field.
        // The last animated frame converges to the original Win3D material.
        float NearbyDetail(float Gap, float Radius)
        {
            float const T = std::clamp((3.f * Radius - Gap) / (1.75f * Radius), 0.f, 1.f);
            return T * T * (3.f - 2.f * T);
        }

        // Only the exterior artwork is animated. Match a painted profile at
        // system load, never by the texture name shared by unrelated fields.
        struct FRibbons
        {
            char const* Style;
            float Curve[4];  // across, along, bend, speed
            float Main[4];   // RGB, inverse width
            float Side[4];
            float Tint;      // contribution of the local painted colour
            float Lip;       // 1 follows a contour, 0 follows a broad stroke
        };

        FRibbons const Styles[] = {
            { "edge", {1.48f,.57f,.13f,1.f}, {.021f,.255f,.137f,4.75f}, {.025f,.149f,.228f,8.5f}, 0,0 },
            { "rheinland", {1.33f,.71f,.26f,1.f}, {.226f,.14f,.041f,6.1f}, {.009f,.063f,.056f,14.f}, 0,1 },
            { "crow_exclusion", {1.12f,.86f,.29f,.83f}, {.103f,.193f,.232f,7.f}, {.045f,.104f,.151f,11.f}, .8f,1 },
            { "walker", {1.21f,.74f,.17f,.78f}, {.22f,.13f,.043f,4.1f}, {.112f,.049f,.018f,6.7f}, 0,0 },
            { "generic", {1.25f,.76f,.24f,.89f}, {.143f,.111f,.194f,6.8f}, {.086f,.064f,.132f,11.f}, 1,1 },
            { "tau4", {1.17f,.91f,.31f,.8f}, {.161f,.124f,.158f,7.4f}, {.095f,.061f,.09f,12.f}, 0,1 },
            { "tau37_frost", {1.39f,.68f,.18f,.61f}, {.121f,.154f,.218f,8.2f}, {.064f,.092f,.147f,13.f}, 0,1 },
            { "badlands", {1.06f,.79f,.18f,.68f}, {.095f,.071f,.179f,3.8f}, {.051f,.042f,.096f,6.3f}, 0,0 },
        };

        FRibbons const Omega15 = {
            "walker", {1.29f,.74f,.17f,1.05f}, {.342f,.228f,.112f,4.2f}, {.16f,.093f,.066f,6.6f}, 0,0
        };

        bool InteriorSystem(unsigned Id)
        {
            static unsigned const Skip[] = { CreateID("sig13"), CreateID("tau23"), CreateID("om7"), CreateID("tau31") };
            for (unsigned System : Skip)
                if (Id == System) return true;
            return false;
        }

        FRibbons const* RibbonsFor(unsigned System, char const* File, char const* Style)
        {
            if (_strnicmp(File, "gen_", 4) != 0) return nullptr;
            if (System == CreateID("om15") && _stricmp(Style, Omega15.Style) == 0)
                return &Omega15;
            for (auto const& Profile : Styles)
                if (_stricmp(Style, Profile.Style) == 0) return &Profile;
            return nullptr;
        }

        void RibbonConstants(FRibbons const& Profile, float* P)
        {
            P[8] = Profile.Tint;
            P[9] = Profile.Lip;
            std::memcpy(P + 16, Profile.Curve, sizeof(Profile.Curve));
            std::memcpy(P + 20, Profile.Main, sizeof(Profile.Main));
            std::memcpy(P + 24, Profile.Side, sizeof(Profile.Side));
        }

        struct FField
        {
            FNebulaEffect* Nebula;
            FRibbons const* Ribbons;
        };
        std::vector<FField> Fields;
        int Quality = 0;

        FRibbons const* StyleFor(FNebulaEffect* Nebula, bool Fill)
        {
            if (!Program || (Fill && Quality < 3)) return nullptr;
            for (auto const& Field : Fields)
                if (Nebula == Field.Nebula) return Field.Ribbons;
            return nullptr;
        }

        struct FLens
        {
            FNebulaEffect* Nebula;
            float Pixels;
        };
        std::vector<FLens> Lenses;
        IRPSceneCapture* Capture = nullptr;
        FRPExTexture* Background = nullptr;
        FRPExProgram* Refraction = nullptr;

        void ResetRefraction()
        {
            Lenses.clear();
            auto* Ex = RenderEx::GetPipelineEx();
            if (Refraction) Ex->DestroyExProgram(Refraction);
            if (Background) Ex->DestroyExTexture(Background);
            if (Capture) Capture->Release();
            Refraction = nullptr;
            Background = nullptr;
            Capture = nullptr;
        }

        void PrepareRefraction()
        {
            auto* Ex = RenderEx::GetPipelineEx();
            FRPExRenderTargetDesc Target = {0, 0, 1.f, RPExFormatA8R8G8B8};
            if (DALib::Pipeline->QueryInterface(Iids::RPSceneCapture, reinterpret_cast<void**>(&Capture)) == GR_OK &&
                Capture && Ex->CreateExProgram(RenderEx::GetExtraData(), "SHADERS\\nebula_refraction.hlsl",
                    "VSMain", "PSMain", &Refraction) == GR_OK && Refraction &&
                Ex->CreateExRenderTarget(&Target, &Background) == GR_OK && Background)
                return;
            ResetRefraction();
            FDUMP(0x100002, "Nebula refraction unavailable, keeping the original background.\n");
        }

        struct FLensVertex
        {
            float X, Y, Z, U, V;
        };

        // Project a conservative rectangle. The pixel shader tests the actual rotated
        // ellipsoid. One background snapshot serves every visible lens in this frame.
        bool ProjectLens(FLens const& Lens, ICamera* Camera, float W, float H,
                         FLensVertex* Quad, float* V, float* P)
        {
            auto* Zone = Lens.Nebula->Zone;
            Vector Size = Zone->GetSize();
            if (Zone->GetShape() == Universe::ZoneShapeSphere)
                Size.y = Size.z = Size.x;
            else if (Zone->GetShape() != Universe::ZoneShapeEllipsoid)
                return false;
            float const Radii[] = { Size.x, Size.y, Size.z };
            float const Radius = (std::max)({Size.x, Size.y, Size.z});
            auto const& Basis = Zone->GetOrientation();
            auto const& Centre = Zone->GetPos();
            auto* Eye = Camera->GetPosition();
            auto* View = Camera->GetViewTransform();
            float const D[] = { Centre.x - Eye[0], Centre.y - Eye[1], Centre.z - Eye[2] };
            float CameraPos[3] = {};
            float DistanceSq = 0.f;
            for (int I = 0; I < 3; ++I)
            {
                if (!(Radii[I] > 0.f)) return false;
                for (int J = 0; J < 3; ++J)
                {
                    CameraPos[I] += View[I*3+J] * D[J];
                    P[I] -= Basis.E[J][I] * D[J] / Radii[I];
                }
                DistanceSq += P[I] * P[I];
            }
            float const Z = -CameraPos[2];
            if (Z <= -Radius || DistanceSq <= 1.f || DistanceSq >= 225.f) return false;
            float const Distance = std::sqrt(DistanceSq);
            float const Fade = std::clamp((Distance - 1.f) * 5.f, 0.f, 1.f) *
                               std::clamp((15.f - Distance) / 9.f, 0.f, 1.f);
            float const TanY = std::tan(Camera->GetFovYDeg() * .01745329252f);
            float const TanX = TanY * Camera->GetAspect();
            int const* Rect = Camera->GetViewport();
            float const Width = float(Rect[2] - Rect[0] + 1);
            float const Height = float(Rect[3] - Rect[1] + 1);
            if (!(TanX > 0 && TanY > 0 && Width > 0 && Height > 0)) return false;
            float const Half[] = {TanX, TanY};
            float Min[2], Max[2];
            for (int I = 0; I < 2; ++I)
            {
                // Slopes of the two tangent planes through the eye.
                float const A = CameraPos[I];
                float const T = Half[I];
                if (std::abs(A) > Z*T + Radius*std::sqrt(1.f+T*T)) return false;
                Min[I] = -1.f;
                Max[I] = 1.f;
                if (Z > Radius * 1.001f)
                {
                    float const Denom = Z*Z - Radius*Radius;
                    float const Root = Radius * std::sqrt(A*A + Denom);
                    Min[I] = (std::max)(-1.f, (A*Z - Root) / (T*Denom));
                    Max[I] = (std::min)(1.f, (A*Z + Root) / (T*Denom));
                    if (Min[I] >= Max[I]) return false;
                }
            }

            // Inverse projection, in local radii. The game camera looks down -Z.
            for (int I = 0; I < 3; ++I)
                for (int J = 0; J < 3; ++J)
                    for (int K = 0; K < 3; ++K)
                        V[4*I+J] += Basis.E[K][I] * View[3*J+K] / Radii[I];
            for (int I = 0; I < 4; ++I)
            {
                float const X = (I & 1) ? Max[0] : Min[0];
                float const Y = (I & 2) ? Min[1] : Max[1];
                float const U = (Rect[0] + .5f * Width * (1.f + X)) / W;
                float const B = (Rect[1] + .5f * Height * (1.f - Y)) / H;
                Quad[I] = { 2*U-1-1/W, 1-2*B+1/H, 0.f, X*TanX, Y*TanY };
            }
            P[3] = Lens.Pixels * Height / 1080.f * Fade * Fade * (3.f - 2.f*Fade);
            P[4] = 1.f/W;
            P[5] = 1.f/H;
            P[6] = float(Timing::GetGlobalTime() - StartTime);
            P[8] = (Rect[0]+.5f)/W;
            P[9] = (Rect[1]+.5f)/H;
            P[10] = (Rect[2]+.5f)/W;
            P[11] = (Rect[3]+.5f)/H;
            return true;
        }

        std::vector<FWin3DVertex> Triangles;

        struct FExteriorPass final : IWin3DQuadPass
        {
            FNebulaEffect* Nebula;
            ICamera* Camera;
            bool Fill;
            FRibbons const* FieldStyle;

            FExteriorPass(FNebulaEffect* Field, ICamera* Cam, bool IsFill)
                : Nebula(Field), Camera(Cam), Fill(IsFill), FieldStyle(StyleFor(Field, IsFill)) {}

            bool Draw(FWin3DVertex const* Vertices, unsigned Count, void* Texture) override
            {
                if (!Texture || !Camera || !Count) return false;
                auto* Pipe = DALib::Pipeline;
                auto* Ex = RenderEx::GetPipelineEx();
                auto* Zone = Nebula->Zone;
                Vector const Centre = Zone->GetPos();
                Vector const Size = Zone->GetSize();
                float const* Eye = Camera->GetPosition();
                float const* View = Camera->GetViewTransform();
                float V[32] = {};
                float P[28] = {};
                float const Smallest = (std::min)({Size.x, Size.y, Size.z});
                if (!(Smallest > 0.f)) return false;
                P[15] = NearbyDetail(Nebula->GetFloat2AC() - Nebula->FogNear, Smallest);
                if (Fill)
                    P[15] *= NebulaVolume::ExteriorFillDetail(Nebula);
                // At zero detail the original material already gives the final image.
                if (P[15] <= 0.f) return false;
                for (int Row = 0; Row < 3; ++Row)
                    for (int Col = 0; Col < 3; ++Col)
                        V[4 * Row + Col] = View[3 * Row + Col] * (Row == 2 ? -1.f : 1.f);
                V[3] = Centre.x - Eye[0];
                V[7] = Centre.y - Eye[1];
                V[11] = Centre.z - Eye[2];
                if (Pipe->GetProjection(V + 12) != GR_OK) return false;

                // Ex passes use the entire colour target. Preserve the active camera rect.
                unsigned long W = 0, H = 0;
                FRPExTexture* Depth = nullptr;
                if (Ex->GetSceneDepth(&Depth) == GR_OK && Depth)
                    Ex->GetExTextureSize(Depth, &W, &H);
                if (!W || !H)
                {
                    HWND Window = nullptr;
                    int X, Y, Width, Height;
                    if (Pipe->GetWindow(&Window, &X, &Y, &Width, &Height) != GR_OK || Width <= 0 || Height <= 0)
                        return false;
                    W = Width;
                    H = Height;
                }
                int const* Rect = Camera->GetViewport();
                V[28] = float(Rect[2] - Rect[0] + 1) / W;
                V[29] = float(Rect[3] - Rect[1] + 1) / H;
                V[30] = 2.f * Rect[0] / W + V[28] - 1.f;
                V[31] = 1.f - 2.f * Rect[1] / H - V[29];

                P[3] = float(Timing::GetGlobalTime() - StartTime);
                P[7] = Fill ? 1.f : 0.f;
                RibbonConstants(*FieldStyle, P);
                // Keep the native linear fog set by DrawBoltsPass, also with volumes off.
                int Fog = 0;
                Pipe->GetRenderState(D3DRS_FOGENABLE, &Fog);
                if (Fog)
                {
                    int Start = 0, End = 0, Color = 0;
                    Pipe->GetRenderState(D3DRS_FOGSTART, &Start);
                    Pipe->GetRenderState(D3DRS_FOGEND, &End);
                    Pipe->GetRenderState(D3DRS_FOGCOLOR, &Color);
                    float Near, Far;
                    std::memcpy(&Near, &Start, 4);
                    std::memcpy(&Far, &End, 4);
                    if (Far > Near)
                    {
                        P[10] = Near;
                        P[11] = 1.f / (Far - Near);
                        P[12] = ((Color >> 16) & 255) / 255.f;
                        P[13] = ((Color >> 8) & 255) / 255.f;
                        P[14] = (Color & 255) / 255.f;
                    }
                }

                Triangles.clear();
                Triangles.reserve(Count / 4 * 6);
                for (unsigned I = 0; I < Count; I += 4)
                {
                    auto const* Quad = Vertices + I;
                    for (int Corner : {0, 1, 2, 0, 2, 3})
                    {
                        FWin3DVertex Point = Quad[Corner];
                        Point.X -= Centre.x;
                        Point.Y -= Centre.y;
                        Point.Z -= Centre.z;
                        Triangles.push_back(Point);
                    }
                }
                FRPExPassDesc Pass = {};
                if (Ex->BeginExPass(&Pass) != GR_OK) return false;
                Pipe->SetRenderState(D3DRS_ZENABLE, 0);
                Pipe->SetRenderState(D3DRS_ZWRITEENABLE, 0);
                Pipe->SetRenderState(D3DRS_FOGENABLE, 0);
                Pipe->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
                Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
                Pipe->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
                Pipe->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
                Pipe->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
                FRPExSamplerState Atlas = {RPExFilterLinear, RPExMipLinear,
                    RPExAddressClamp, RPExAddressClamp, RPExAddressClamp};
                bool const Drawn = Ex->BindExProgram(Program) == GR_OK &&
                    Ex->BindExPipelineTexture(0, Texture, &Atlas) == GR_OK &&
                    Ex->SetExVertexConstants(0, V, 8) == GR_OK &&
                    Ex->SetExPixelConstants(0, P, 7) == GR_OK &&
                    RenderEx::GetDrawEx()->DrawExPrimitiveUp(D3DPT_TRIANGLELIST,
                        D3DFVF_XYZ | D3DFVF_DIFFUSE | D3DFVF_TEX1, Triangles.data(),
                        unsigned(Triangles.size())) == GR_OK;
                Ex->EndExPass();
                return Drawn;
            }
        };
    }

    void RefractBackground(ICamera* Camera)
    {
        if (!Camera || !Refraction || !RenderEx::IsAvailable()) return;
        auto* Ex = RenderEx::GetPipelineEx();
        unsigned long W = 0, H = 0;
        if (Ex->GetExTextureSize(Background, &W, &H) != GR_OK || !W || !H) return;
        bool Drawing = false;
        for (auto const& Lens : Lenses)
        {
            FLensVertex Quad[4];
            float V[12] = {}, P[12] = {};
            if (!ProjectLens(Lens, Camera, float(W), float(H), Quad, V, P)) continue;
            if (!Drawing)
            {
                if (Capture->CaptureSceneColor(Background) != GR_OK) return;
                FRPExPassDesc Pass = {};
                if (Ex->BeginExPass(&Pass) != GR_OK) return;
                Drawing = true;
                auto* Pipe = DALib::Pipeline;
                Pipe->SetRenderState(D3DRS_ZENABLE, 0);
                Pipe->SetRenderState(D3DRS_ZWRITEENABLE, 0);
                Pipe->SetRenderState(D3DRS_FOGENABLE, 0);
                Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 0);
                Pipe->SetRenderState(D3DRS_ALPHATESTENABLE, 0);
                Pipe->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
                FRPExSamplerState Linear = { RPExFilterLinear, RPExMipNone,
                    RPExAddressClamp, RPExAddressClamp, RPExAddressClamp };
                if (Ex->BindExProgram(Refraction) != GR_OK ||
                    Ex->BindExTexture(0, Background, &Linear) != GR_OK) break;
            }
            if (Ex->SetExVertexConstants(0, V, 3) == GR_OK && Ex->SetExPixelConstants(0, P, 3) == GR_OK)
                RenderEx::GetDrawEx()->DrawExPrimitiveUp(D3DPT_TRIANGLESTRIP,
                    D3DFVF_XYZ | D3DFVF_TEX1, Quad, 4);
        }
        if (Drawing) Ex->EndExPass();
    }

    void ClearSystem()
    {
        Fields.clear();
        ResetRefraction();
    }

    void Shutdown()
    {
        ClearSystem();
        auto* Ex = RenderEx::GetPipelineEx();
        if (Program) Ex->DestroyExProgram(Program);
        Program = nullptr;
    }

    void PrepareSystem()
    {
        ClearSystem();
        Quality = GraphicsSettings::Get(GraphicsSettings::Nebulae);
        unsigned const System = StarSysGetActiveSystemId();
        if (!Quality || InteriorSystem(System) || !RenderEx::IsAvailable()) return;
        StartTime = Timing::GetGlobalTime();
        for (auto* Nebula : StarSysNebulaList())
        {
            NebulaVolume::FExteriorSource Source;
            if (!Nebula || !Nebula->Zone || !NebulaVolume::ExteriorSource(Nebula, Source)) continue;
            if (Source.RefractionPx > 0.f)
                Lenses.push_back({Nebula, Source.RefractionPx});
            if (!Source.HasClouds) continue;
            if (auto* Profile = RibbonsFor(System, Source.File, Source.Style))
                Fields.push_back({Nebula, Profile});
        }
        if (!Lenses.empty()) PrepareRefraction();
        if (Fields.empty() || Program) return;
        auto* Ex = RenderEx::GetPipelineEx();
        char const* Path = "SHADERS\\nebula_exterior.hlsl";
        char const* Pixel = Quality == 1 ? "PSLow" : "PSMain";
        if (Ex->CreateExProgram(RenderEx::GetExtraData(), Path, "VSMain", Pixel, &Program) == GR_OK) return;
        if (Program) Ex->DestroyExProgram(Program);
        Program = nullptr;
        FDUMP(0x100002, "Nebula exterior unavailable, using native exterior.\n");
    }

    void EndFill(FNebulaEffect* Nebula, ICamera* Camera)
    {
        FExteriorPass Pass(Nebula, Camera, true);
        Win3DEndQuads(Pass.FieldStyle ? &Pass : nullptr);
    }

    void EndClouds(FNebulaEffect* Nebula, ICamera* Camera)
    {
        FExteriorPass Pass(Nebula, Camera, false);
        Win3DEndQuads(Pass.FieldStyle ? &Pass : nullptr);
    }
}
#endif
