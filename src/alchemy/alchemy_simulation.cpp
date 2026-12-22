#include "alchemy_alchemy.h"
#include "alchemy_appearances.h"
#include "alchemy_effectobject.h"
#include "alchemy_emitters.h"
#include "alchemy_fields.h"
#include "render/EffectWork.h"
#include "runtime_hitch_log.h"

#include <cstdio>
#include <cstring>
#include <typeinfo>

namespace AlchemyImpl
{
    extern FAlchemy::FnUpdateCallback G_UpdateCallback;
    thread_local FSimulationBatch* WorkerBatch = nullptr;

    bool FFxEffectObject::CollectSimulationNodes(FSimulationBatch& Batch, bool Visible)
    {
        if (Simulation_ == ESimulation::Unknown)
            Simulation_ = InspectSimulationNodes() ? ESimulation::Worker : ESimulation::Inline;
        if (Simulation_ == ESimulation::Inline) return false;
        if (Visible)
        {
            for (auto* Beam : Beams_) Batch.Ribbons.push_back(Beam);
            for (auto* Sprite : Sprites_) Batch.Sprites.push_back(Sprite);
        }
        return true;
    }

    bool FFxEffectObject::InspectSimulationNodes()
    {
        for (unsigned long i = 0; i < NodeCount_; ++i)
        {
            auto* Node = static_cast<IGenericFx*>(Nodes_[i].Node);
            if (!Node) return false;
            const auto& Type = typeid(*Node);
            if (Type == typeid(FLBeamAppearance))
            {
                Beams_.push_back(static_cast<FLBeamAppearance*>(Node));
                continue;
            }
            if (Type == typeid(FxBasicAppearance))
            {
                Sprites_.push_back(static_cast<FxBasicAppearance*>(Node));
                continue;
            }
            if (Type == typeid(FxNode) || Type == typeid(FxConeEmitter) ||
                Type == typeid(FxCubeEmitter) || Type == typeid(FxSphereEmitter) ||
                Type == typeid(FxRectAppearance) ||
                Type == typeid(FxPerpAppearance) || Type == typeid(FxOrientedAppearance) ||
                Type == typeid(FLDustAppearance) || Type == typeid(FLBeamField) ||
                Type == typeid(FxAirField) || Type == typeid(FxGravityField) ||
                Type == typeid(FxCollideField) || Type == typeid(FxRadialField) ||
                Type == typeid(FxTurbulenceField) || Type == typeid(FLDustField))
                continue;

            // Mesh, nested effects and external nodes may call back into the client.
            return false;
        }
        return true;
    }

    FSimulationBatch::~FSimulationBatch()
    {
        if (Work) CloseThreadpoolWork(Work);
    }

    void FSimulationBatch::Advance()
    {
        void* Delta = nullptr;
        std::memcpy(&Delta, &Dt, sizeof(Dt));
        for (IFxEffect* Effect : Effects)
        {
            Effect->Slot7(nullptr);
            Effect->Slot8(Delta);
        }
    }

    void CALLBACK FSimulationBatch::Run(PTP_CALLBACK_INSTANCE, void* Context, PTP_WORK)
    {
        auto& Batch = *static_cast<FSimulationBatch*>(Context);
        Batch.Started = RuntimeHitchNow();
        unsigned Saved, Ignored;
        _controlfp_s(&Saved, 0, 0);
        _controlfp_s(&Ignored, Batch.Control, _MCW_PC | _MCW_RC);
        WorkerBatch = &Batch;
        Batch.Advance();
        // Later emitters may evict older particles. Read final lists only.
        Batch.Points = 0;
        for (auto* Beam : Batch.Ribbons)
            Batch.Points += Beam->PrepareRibbon();
        Batch.SpriteCount = 0;
        for (auto* Sprite : Batch.Sprites)
            Batch.SpriteCount += Sprite->PrepareSprites();
        WorkerBatch = nullptr;
        _controlfp_s(&Ignored, Saved, _MCW_PC | _MCW_RC);
        Batch.Completed = RuntimeHitchNow();
    }

    GENRESULT DACOM_API FAlchemy::BeginSimulation(float Dt)
    {
        auto& Batch = Simulation_;
        if (!EffectWork::WorkerLimit() || G_UpdateCallback || G_bInDraw ||
            G_InitializedAlchemy != this || Batch.Collecting || Batch.Submitted)
            return GR_GENERIC;
        if (!Batch.Work)
        {
            // Lazy DACOM creation must stay on the owner thread.
            if (!PrepareSimulationMath() || !PrepareNodeMath() || !PrepareAnimatedTransformMath() ||
                !PrepareEmitterMath() || !PrepareFieldMath())
                return GR_GENERIC;
            Batch.Work = CreateThreadpoolWork(FSimulationBatch::Run, &Batch, nullptr);
            if (!Batch.Work) return GR_GENERIC;
        }
        Batch.Dt = Dt;
        Batch.Inline = 0;
        Batch.Collecting = true;
        return GR_OK;
    }

    void DACOM_API FAlchemy::QueueSimulation(IFxEffect* Effect, unsigned long Visible)
    {
        auto& Batch = Simulation_;
        if (!Batch.Collecting || !Effect) return;
        auto* Local = dynamic_cast<FFxEffectObject*>(Effect);
        if (Local && Local->CollectSimulationNodes(Batch, Visible != 0))
        {
            Batch.Effects.push_back(Effect);
            return;
        }
        // Keep pool allocation and random draws in the original order at a barrier.
        Batch.Effects.push_back(Effect);
        Batch.Advance();
        Batch.Inline += static_cast<unsigned>(Batch.Effects.size());
        Batch.Effects.clear();
    }

    void DACOM_API FAlchemy::StartSimulation()
    {
        auto& Batch = Simulation_;
        if (!Batch.Collecting) return;
        Batch.Collecting = false;
        if (Batch.Effects.empty() && Batch.Ribbons.empty() && Batch.Sprites.empty()) return;
        _controlfp_s(&Batch.Control, 0, 0);
        Batch.Submitted = true;
        SubmitThreadpoolWork(Batch.Work);
    }

    void DACOM_API FAlchemy::FinishSimulation()
    {
        auto& Batch = Simulation_;
        if (Batch.Collecting)
        {
            // The client left the preparation pass before submitting it.
            Batch.Collecting = false;
            Batch.Effects.clear();
            Batch.Ribbons.clear();
            Batch.Sprites.clear();
        }
        if (!Batch.Submitted) return;
        const auto Wait = RuntimeHitchNow();
        WaitForThreadpoolWorkCallbacks(Batch.Work, FALSE);
        const auto Joined = RuntimeHitchNow();
        Batch.Submitted = false;
        for (auto* Appearance : Batch.Textures)
            Appearance->UpdateTexture(Batch.Dt);

        static unsigned Frame = 0;
        if ((++Frame % 120) == 1)
        {
            LARGE_INTEGER Frequency;
            QueryPerformanceFrequency(&Frequency);
            const double Ms = 1000.0 / Frequency.QuadPart;
            char Info[192];
            std::snprintf(Info, sizeof(Info),
                "ALE async=%u inline=%u ribbons=%u points=%u sprites=%u textures=%u worker=%.3fms wait=%.3fms",
                unsigned(Batch.Effects.size()), Batch.Inline, unsigned(Batch.Ribbons.size()),
                Batch.Points, Batch.SpriteCount, unsigned(Batch.Textures.size()), (Batch.Completed - Batch.Started) * Ms,
                (Joined - Wait) * Ms);
            if (auto Sink = RuntimeHitchGetSink()) Sink("effect_work", Info, Wait, Joined);
        }
        Batch.Effects.clear();
        Batch.Ribbons.clear();
        Batch.Sprites.clear();
        Batch.Textures.clear();
    }
}
