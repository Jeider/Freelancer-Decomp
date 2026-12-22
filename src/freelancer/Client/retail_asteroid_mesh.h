#pragma once

#include "retail_asteroid_damage.h"

namespace RetailAsteroids
{
    struct IndexRange
    {
        unsigned First;
        unsigned Count;
    };

    // Chunks are concatenated in [Cube] order. Draw consecutive survivors
    // together, leaving both the shared vertex and index arrays untouched.
    template<class Draw>
    void draw_survivors(std::vector<IndexRange> const& slots, unsigned count,
                        std::map<unsigned, float> const& hits, Draw draw)
    {
        unsigned first = 0;
        for (auto const& hit : hits)
        {
            if (hit.second != 0 || !hit.first || hit.first > slots.size())
                continue;
            auto const& hole = slots[hit.first - 1];
            if (!hole.Count)
                continue;
            if (first < hole.First)
                draw(first, hole.First - first);
            first = hole.First + hole.Count;
        }
        if (first < count)
            draw(first, count - first);
    }
}
