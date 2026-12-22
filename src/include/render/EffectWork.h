#pragma once

#include "nomad_config_path.h"
#include <atomic>
#include <float.h>

// CPU geometry only. All input spans and disjoint output spans are fixed before
// dispatch. The caller also drains the queue and joins within this draw pass.
namespace EffectWork
{
    inline unsigned WorkerLimit()
    {
        static const unsigned limit = [] {
            char path[MAX_PATH] = {};
            if (NomadConfigPath(path) && !GetPrivateProfileIntA("Render", "parallel_effects", 1, path))
                return 0u;
            DWORD_PTR mask = 0, system = 0;
            if (!GetProcessAffinityMask(GetCurrentProcess(), &mask, &system)) return 0u;
            unsigned cpus = 0;
            while (mask) { mask &= mask - 1; ++cpus; }
            // Leave room for simulation, audio and the driver on small machines.
            if (cpus < 4) return 0u;
            return cpus >= 10 ? 4u : cpus / 2 - 1;
        }();
        return limit;
    }

    struct FQueue
    {
        void* Data;
        void (*Build)(void*, unsigned);
        unsigned Count;
        unsigned Control;
        std::atomic<unsigned> Next{0};

        unsigned Drain()
        {
            unsigned completed = 0;
            for (;;)
            {
                unsigned index = Next.fetch_add(1, std::memory_order_relaxed);
                if (index >= Count) return completed;
                Build(Data, index);
                ++completed;
            }
        }

        static void CALLBACK Worker(PTP_CALLBACK_INSTANCE, void* data, PTP_WORK)
        {
            auto& queue = *static_cast<FQueue*>(data);
            unsigned saved, ignored;
            _controlfp_s(&saved, 0, 0);
            _controlfp_s(&ignored, queue.Control, _MCW_PC | _MCW_RC);
            queue.Drain();
            _controlfp_s(&ignored, saved, _MCW_PC | _MCW_RC);
        }
    };

    inline unsigned Workers(unsigned jobs, unsigned units, unsigned grain)
    {
        if (jobs < 2 || units < 2 * grain) return 0;
        unsigned workers = units / grain - 1;
        if (workers >= jobs) workers = jobs - 1;
        return workers < WorkerLimit() ? workers : WorkerLimit();
    }

    // Number of jobs actually completed off-thread, including the case where
    // the pool was busy and the caller finished everything before a worker ran.
    inline unsigned Run(unsigned workers, unsigned jobs, void* data, void (*build)(void*, unsigned))
    {
        if (workers)
        {
            FQueue queue{data, build, jobs, 0};
            _controlfp_s(&queue.Control, 0, 0);
            PTP_WORK work = CreateThreadpoolWork(FQueue::Worker, &queue, nullptr);
            if (work)
            {
                for (unsigned i = 0; i < workers; ++i) SubmitThreadpoolWork(work);
                unsigned local = queue.Drain();
                WaitForThreadpoolWorkCallbacks(work, TRUE);
                CloseThreadpoolWork(work);
                return jobs - local;
            }
        }
        for (unsigned i = 0; i < jobs; ++i) build(data, i);
        return 0;
    }
}
