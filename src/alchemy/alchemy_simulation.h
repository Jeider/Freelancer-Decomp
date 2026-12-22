#pragma once

#include <windows.h>
#include <vector>

struct IFxEffect;

namespace AlchemyImpl
{
    class FFxBillboardAppearance;
    class FLBeamAppearance;
    class FxBasicAppearance;

    // The pools, eviction order and random stream belong to the whole DLL.
    // Transfer them to one worker for the opaque pass, never one job per emitter.
    struct FSimulationBatch
    {
        PTP_WORK Work = nullptr;
        bool Collecting = false;
        bool Submitted = false;
        unsigned Control = 0;
        float Dt = 0;
        std::vector<IFxEffect*> Effects;
        std::vector<FFxBillboardAppearance*> Textures;
        std::vector<FLBeamAppearance*> Ribbons;
        std::vector<FxBasicAppearance*> Sprites;
        unsigned Inline = 0;
        unsigned Points = 0;
        unsigned SpriteCount = 0;
        LONGLONG Started = 0;
        LONGLONG Completed = 0;

        ~FSimulationBatch();
        void Advance();
        static void CALLBACK Run(PTP_CALLBACK_INSTANCE, void* Context, PTP_WORK);
    };

    extern thread_local FSimulationBatch* WorkerBatch;
    bool PrepareSimulationMath();
    bool PrepareEmitterMath();
    bool PrepareFieldMath();
    bool PrepareNodeMath();
    bool PrepareAnimatedTransformMath();
}
