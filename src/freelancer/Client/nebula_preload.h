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

    // The base noise doesn't depend on a particular destination. A cancelled
    // approach can leave it ready for the next system that actually needs it.
    void PrepareApproach();
    std::future<FNoiseData> PrepareSystem();
    void FinishSystemPreparation(std::future<FNoiseData>& Pending);
}
