// Compare the beam colour conversion with the original x87 path on Win32.
#include "alchemy_math.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <float.h>
#include <limits>
#include <random>
#include <vector>

using namespace AlchemyImpl;
using Colour = std::array<float, 4>;
struct FLBeamAppearance {
    static unsigned long PackRingColor(const float* Rgba);
};

// PRODUCTION_PACK

#pragma optimize("", off)
#pragma float_control(except, on, push)
__declspec(noinline) unsigned long Original(const float* Rgba)
{
    unsigned long Packed = static_cast<unsigned long>(ConvertAlchemyFpuInteger(static_cast<double>(Rgba[3]) * 255.0f));
    Packed = (Packed << 8) | (static_cast<unsigned long>(ConvertAlchemyFpuInteger(static_cast<double>(Rgba[0]) * 255.0f)) & 0xffu);
    Packed = (Packed << 8) | (static_cast<unsigned long>(ConvertAlchemyFpuInteger(static_cast<double>(Rgba[1]) * 255.0f)) & 0xffu);
    Packed = (Packed << 8) | (static_cast<unsigned long>(ConvertAlchemyFpuInteger(static_cast<double>(Rgba[2]) * 255.0f)) & 0xffu);
    return Packed;
}
#pragma float_control(pop)
#pragma optimize("", on)

static unsigned Control()
{
    unsigned state;
    __control87_2(0, 0, &state, nullptr);
    return state;
}

static volatile unsigned long Result;
static double Measure(unsigned long (*pack)(const float*), const std::vector<Colour>& colours)
{
    unsigned long sum = 0;
    auto begin = std::chrono::steady_clock::now();
    for (auto const& colour : colours)
        sum += pack(colour.data());
    auto end = std::chrono::steady_clock::now();
    Result = sum;
    return std::chrono::duration<double, std::nano>(end - begin).count() / colours.size();
}

int main()
{
    std::mt19937 rng(62498);
    std::uniform_real_distribution<float> channel(-.25f, 1.5f);
    std::vector<Colour> colours(32768);
    for (auto& sample : colours)
        for (auto& c : sample) c = channel(rng);
    std::vector<Colour> edges;
    for (int i = -255; i <= 510; ++i) {
        float c = i / 255.f;
        edges.push_back({c, std::nextafter(c, -3.f), std::nextafter(c, 3.f), c});
    }
    const float inf = std::numeric_limits<float>::infinity();
    edges.push_back({-inf, inf, std::numeric_limits<float>::quiet_NaN(), -0.f});
    edges.push_back({1e8f, -1e8f, 1e25f, -1e25f});

    unsigned initial = Control(), current, checked = 0;
    for (unsigned pc : {_PC_24, _PC_53, _PC_64}) {
        for (unsigned rc : {_RC_NEAR, _RC_DOWN, _RC_UP, _RC_CHOP}) {
            __control87_2(pc | rc, _MCW_PC | _MCW_RC, &current, nullptr);
            unsigned before = Control();
            for (auto batch : {&colours, &edges}) {
                for (auto const& sample : *batch) {
                    auto expected = Original(sample.data());
                    auto actual = FLBeamAppearance::PackRingColor(sample.data());
                    if (expected != actual || Control() != before) {
                        std::printf("Mismatch PC=%x RC=%x %08lx vs %08lx\n", pc, rc, expected, actual);
                        return 1;
                    }
                    ++checked;
                }
            }
        }
        __control87_2(pc | _RC_NEAR, _MCW_PC | _MCW_RC, &current, nullptr);
        std::vector<double> times[2];
        for (int pair = 0; pair < 22; ++pair) {
            for (int step = 0; step < 2; ++step) {
                int variant = (pair + step) & 1;
                double ns = Measure(variant ? FLBeamAppearance::PackRingColor : Original, colours);
                if (pair >= 2) times[variant].push_back(ns);
            }
        }
        for (auto& t : times) std::sort(t.begin(), t.end());
        std::printf("PC=%x ns/colour original=%.2f new=%.2f\n", pc, times[0][10], times[1][10]);
    }
    __control87_2(initial, _MCW_PC | _MCW_RC, &current, nullptr);
    std::printf("PASS %u packed colours and control words\n", checked);
}
