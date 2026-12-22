#include "energy_shield.h"

#ifdef FREELANCER_RP9
#include "cli_projectile_fx.h"
#include "client_gameobj.h"
#include "client_objdb.h"
#include "common_timing.h"
#include "game_options.h"
#include "graphics_settings.h"
#include "nebula_volume.h"
#include "render_ex.h"
#include "space_camera.h"
#include "star_sys.h"
#include "tradelane_visual_noise.h"
#include "vis_effect_arch.h"
#include "DALib.h"
#include "dacom.h"
#include "x86math.h"
#include "render/IRenderPipeline.h"
#include "render/IRenderPipelineEx.h"
#include <cmath>
#include <vector>

namespace EnergyShield
{
    namespace
    {
        FRPExProgram* Shell = nullptr;
        FRPExProgram* Halo = nullptr;
        FRPExTexture* Noise = nullptr;
        FRPExBuffer* Sphere = nullptr;
        unsigned PrimitiveCount = 0;
        double TimeOrigin = 0;

        // Read live attachments, not the set of beams drawn by this camera.
        // The script removes each emitter separately and drops the shell later.
        bool StationFeeds(FVisEffectArch const& Vis, void const* Owner, FTransform const& World,
                          float& Positive, float& Negative)
        {
            if (!Owner || !Vis.FeedSystem || StarSysGetActiveSystemId() != Vis.FeedSystem)
                return false;

            int const SolarKind = static_cast<int>(EClientGameobjKind::Solar);
            auto* First = ClientObjDb_GetKindHead(&SolarKind);
            auto* Station = First;
            while (Station && Station != Owner)
                Station = Station->ListNext;
            if (!Station || !Station->Object || !Station->Object->Archetype ||
                Station->Object->Archetype->Nickname.Id != Vis.FeedStation)
                return false;

            Positive = Negative = 0.f;
            auto const* Beam = FindEffectArch(&Vis.FeedEffect);
            if (!Beam) return true;
            for (auto* Source = First; Source; Source = Source->ListNext)
            {
                if (!Source->Object || !Source->Object->Archetype ||
                    Source->Object->Archetype->Nickname.Id != Vis.FeedEmitter ||
                    !CliHasAttachedEffect(Source, Beam))
                    continue;

                // Emitters sit just outside opposite poles of the local X axis.
                // Reject another station's emitters even if they use the same beam.
                auto const Pos = Source->get_position();
                float const X = Pos.x - World.Translation.X;
                float const Y = Pos.y - World.Translation.Y;
                float const Z = Pos.z - World.Translation.Z;
                auto const& R = World.Rotation.D;
                float const Along = X * R[0][0] + Y * R[1][0] + Z * R[2][0];
                float const Radius = Vis.ShaderRadius;
                if (std::abs(Along) < Radius || std::abs(Along) > 1.5f * Radius ||
                    X*X + Y*Y + Z*Z - Along*Along > 0.01f * Radius * Radius)
                    continue;
                if (Along > 0) Positive = 1.f;
                else Negative = 1.f;
            }
            return true;
        }

        // A single strip with degenerate joins. Both sides of the shell emit light.
        bool CreateSphere(int Slices, int Bands)
        {
            std::vector<FVector> Vertices;
            Vertices.reserve(Bands * (Slices + 2) * 2);
            constexpr float Pi = 3.14159265f;
            for (int Y = 0; Y < Bands; ++Y)
            {
                float const A = Pi * Y / Bands;
                float const B = Pi * (Y + 1) / Bands;
                for (int X = 0; X <= Slices; ++X)
                {
                    float const Angle = X == Slices ? 0.f : 2 * Pi * X / Slices;
                    float const C = std::cos(Angle), S = std::sin(Angle);
                    FVector const Top = {C * std::sin(A), std::cos(A), S * std::sin(A)};
                    if (X == 0 && Y != 0)
                    {
                        Vertices.push_back(Vertices.back());
                        Vertices.push_back(Top);
                    }
                    Vertices.push_back(Top);
                    Vertices.push_back({C * std::sin(B), std::cos(B), S * std::sin(B)});
                }
            }
            PrimitiveCount = static_cast<unsigned>(Vertices.size()) - 2;
            return RenderEx::GetPipelineEx()->CreateExVertexBuffer(
                Vertices.size() * sizeof(FVector), Vertices.data(), &Sphere) == GR_OK;
        }
    }

    void Shutdown()
    {
        auto* Ex = RenderEx::GetPipelineEx();
        if (Shell) Ex->DestroyExProgram(Shell);
        if (Halo) Ex->DestroyExProgram(Halo);
        if (Sphere) Ex->DestroyExVertexBuffer(Sphere);
        if (Noise) Ex->DestroyExTexture(Noise);
        Shell = Halo = nullptr;
        Sphere = nullptr;
        Noise = nullptr;
    }

    void PrepareSystem()
    {
        // F1 stops the simulation clock and particle updates while the menu keeps ticking.
        TimeOrigin = Timing::GetGlobalTime();
        int const Quality = GraphicsSettings::Get(GraphicsSettings::Anomalies);
        if (Shell || Quality < 2 || !RenderEx::IsAvailable() || !GetGameOption(kGameOptEffectsGroup))
            return;

        auto* Ex = RenderEx::GetPipelineEx();
        char const* Path = "SHADERS\\energy_shield.hlsl";
        bool Ok = Ex->CreateExProgram(RenderEx::GetExtraData(), Path, "VSMain", "PSMain", &Shell) == GR_OK;
        if (Ok && Quality >= 3)
            Ok = Ex->CreateExProgram(RenderEx::GetExtraData(), Path, "VSMain", "PSHalo", &Halo) == GR_OK;
        if (Ok) Ok = Quality >= 3 ? CreateSphere(192, 112) : CreateSphere(96, 56);
        if (Ok)
        {
            constexpr unsigned N = TradeLaneNoiseSize;
            auto const& Data = TradeLaneNoiseTexels();
            Ok = Ex->CreateExVolumeTexture(N, N, N, RPExFormatA8R8G8B8, Data.data(), &Noise) == GR_OK;
        }
        if (!Ok)
        {
            Shutdown();
            FDUMP(0x100002, "Energy shield unavailable, using the original Alchemy effect.\n");
        }
    }

    bool Draw(FSpaceCamera* Camera, FTransform const& World, FVisEffectArch const& Vis,
              void const* Owner, float Opacity, float ShutdownPhase)
    {
        if (!Shell || !Camera || !Vis.EnergyShield || !(Vis.ShaderRadius > 0) ||
            !std::isfinite(Vis.ShaderRadius)) return false;
        auto* Ex = RenderEx::GetPipelineEx();
        auto* Pipe = DALib::Pipeline;
        float const* View = Camera->GetViewTransform();
        float const* Eye = Camera->GetPosition();
        float const Centre[3] = {World.Translation.X, World.Translation.Y, World.Translation.Z};
        if (GetGameOption(kGameOptNebula))
            Opacity *= NebulaVolume::EffectVisibility(Eye, Centre);

        // The camera looks along -Z. Convert to the pipeline's positive view depth.
        // Subtract the eye before rotation to retain precision far from the origin.
        float V[36] = {};
        float P[16] = {};
        for (int Row = 0; Row < 3; ++Row)
        {
            for (int K = 0; K < 3; ++K)
            {
                float const Axis = View[Row * 3 + K] * (Row == 2 ? -1.f : 1.f);
                for (int Col = 0; Col < 3; ++Col)
                    V[Row * 4 + Col] += Axis * World.Rotation.D[K][Col];
                V[Row * 4 + 3] += Axis * (Centre[K] - Eye[K]);
                P[Row] += (Eye[K] - Centre[K]) * World.Rotation.D[K][Row] / Vis.ShaderRadius;
            }
        }
        if (Pipe->GetProjection(V + 12) != GR_OK) return false;

        // BeginExPass resets the device viewport to the whole colour target.
        FRPExTexture* Depth = nullptr;
        unsigned long W = 0, H = 0;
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
        int const* Vp = Camera->GetViewport();
        V[28] = float(Vp[2] - Vp[0] + 1) / W;
        V[29] = float(Vp[3] - Vp[1] + 1) / H;
        V[30] = 2.f * Vp[0] / W + V[28] - 1.f;
        V[31] = 1.f - 2.f * Vp[1] / H - V[29];
        V[32] = Vis.ShaderRadius;
        if (Pipe->GetDepthRange(V + 33, V + 34) != GR_OK) return false;
        V[34] -= V[33];

        P[4] = float(Timing::GetGlobalTime() - TimeOrigin);
        P[5] = Opacity;
        P[6] = ShutdownPhase;
        float Positive = 1.f, Negative = 1.f;
        bool const External = StationFeeds(Vis, Owner, World, Positive, Negative);
        float const* Color = External && Vis.FeedColor[0] >= 0 ? Vis.FeedColor : Vis.ShaderColor;
        P[7] = ShutdownPhase > 0 ? 0.f : Positive;
        for (int I = 0; I < 3; ++I) P[8 + I] = Color[I];
        P[12] = 1.f;
        P[15] = ShutdownPhase > 0 ? 0.f : Negative;

        FRPExPassDesc Pass = {nullptr, RPExPassKeepDepth, 0};
        if (Ex->BeginExPass(&Pass) != GR_OK) return false;
        Pipe->SetRenderState(D3DRS_ZENABLE, 1);
        Pipe->SetRenderState(D3DRS_ZWRITEENABLE, 0);
        Pipe->SetRenderState(D3DRS_ZFUNC, D3DCMP_LESSEQUAL);
        Pipe->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
        Pipe->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ONE);
        Pipe->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_ONE);
        Pipe->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
        FRPExSamplerState Sampler = {RPExFilterLinear, RPExMipNone,
            RPExAddressWrap, RPExAddressWrap, RPExAddressWrap};
        auto* DrawEx = RenderEx::GetDrawEx();
        bool const Drawn = Ex->BindExProgram(Shell) == GR_OK &&
            Ex->BindExTexture(0, Noise, &Sampler) == GR_OK &&
            Ex->SetExVertexConstants(0, V, 9) == GR_OK &&
            Ex->SetExPixelConstants(0, P, 4) == GR_OK &&
            DrawEx->DrawExVertexBuffer(Sphere, D3DPT_TRIANGLESTRIP, D3DFVF_XYZ, sizeof(FVector),
                                       0, PrimitiveCount) == GR_OK;
        // Once the shell is visible, a failed optional halo must not double it with ALE.
        if (Drawn && Halo && Ex->BindExProgram(Halo) == GR_OK)
        {
            V[32] *= 1.12f;
            if (Ex->SetExVertexConstants(8, V + 32, 1) == GR_OK)
                DrawEx->DrawExVertexBuffer(Sphere, D3DPT_TRIANGLESTRIP, D3DFVF_XYZ, sizeof(FVector),
                                           0, PrimitiveCount);
        }
        Ex->EndExPass();
        return Drawn;
    }
}
#endif
