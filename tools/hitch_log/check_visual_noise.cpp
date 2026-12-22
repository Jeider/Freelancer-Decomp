#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <future>
#include "tradelane_visual_noise.h"

namespace Original {
#include "old.inl"
}
namespace Current {
#include "new.inl"
}

const void* AnotherConsumer();
using Clock = std::chrono::steady_clock;
static double Time(Clock::time_point Start)
{
    return std::chrono::duration<double, std::milli>(Clock::now()-Start).count();
}

int main()
{
    std::vector<unsigned long> Before, After;
    unsigned long OldHistogram[256], NewHistogram[256];
    double OldTime[5], NewTime[5];
    for (int I=0; I<5; ++I)
    {
        auto Start = Clock::now();
        Original::GenerateNoise(&Before,OldHistogram);
        OldTime[I] = Time(Start);
        Start = Clock::now();
        Current::GenerateNoise(&After,NewHistogram);
        NewTime[I] = Time(Start);
        if (Before.size()!=64*64*64 || Before!=After ||
            memcmp(OldHistogram,NewHistogram,sizeof(OldHistogram))) return 1;
    }
    std::sort(OldTime,OldTime+5);
    std::sort(NewTime,NewTime+5);
    printf("PASS full RGBA nebula + 256 histogram bins, 5 runs median %.3f -> %.3f ms\n",OldTime[2],NewTime[2]);

    auto Start = Clock::now();
    auto First = std::async(std::launch::async, AnotherConsumer);
    auto Second = std::async(std::launch::async, AnotherConsumer);
    auto const& Shared = TradeLaneNoiseTexels();
    if (First.get()!=Shared.data() || Second.get()!=Shared.data()) return 2;
    double Cold = Time(Start);
    std::vector<std::uint32_t> Reference(64*64*64);
    Start = Clock::now();
    BuildTradeLaneNoise(Reference.data());
    double Single = Time(Start);
    if (Reference!=Shared) return 3;
    Start = Clock::now();
    for (int I=0; I<10000; ++I)
        if (AnotherConsumer()!=Shared.data()) return 4;
    printf("PASS shared CPU noise across threads and consumers, one original %.3f ms, shared cold %.3f ms, 10000 hits %.3f ms\n",
           Single, Cold, Time(Start));
}
