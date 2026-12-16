#pragma once

#include <future>
#include <vector>

namespace NebulaVolume
{
    // The worker owns its texels. No device, nebula or system pointers cross threads.
    struct FNoiseData
    {
        std::vector<unsigned long> Base;
        std::vector<unsigned long> Faceted;
        unsigned long Histogram[256] = {};
    };

    // StarSysEnter keeps the job local to this load, across the other graphics warmups.
    std::future<FNoiseData> PrepareSystem();
    void FinishSystemPreparation(std::future<FNoiseData>& Pending);
}
