#pragma once
#include <cstring>

// Extended IRPRockNormals scope for one merged retail cube. Only the indexed
// vertices carry a finish. The sparse HUD wire positions use normal white.
namespace AsteroidFieldSurface
{
    enum Finish : unsigned
    {
        Native, Rock, Quarry, Beryl, Ice, Block, Crystal, Fissure, Caldera,
        Carbon, Ore, Ore2, Uranium
    };
    constexpr unsigned ScopeBase = 16;

    inline unsigned FromScope(unsigned scope)
    {
        return scope > ScopeBase && scope <= ScopeBase + Uranium ? scope - ScopeBase : Native;
    }

    // FVF 0x252. In the exported 3DB, R and G are 5-bit access and ore/heat
    // masks biased towards white, B is 220+finish, and alpha remains opaque.
    // Mixed cubes, such as a mine and a rock, keep their original material.
    inline unsigned Detect(const void* vertices, unsigned vertexCount,
                           const unsigned short* indices, unsigned indexCount)
    {
        unsigned finish = Native;
        const auto* data = static_cast<const unsigned char*>(vertices);
        for (unsigned i = 0; i < indexCount; ++i)
        {
            if (indices[i] >= vertexCount) return Native;
            unsigned colour;
            std::memcpy(&colour, data + indices[i] * 44 + 24, 4);
            unsigned type = (colour & 255) - 220;
            if ((colour & 0xffe0e000u) != 0xffe0e000u || type < Rock || type > Uranium)
                return Native;
            if (i && finish != type) return Native;
            finish = type;
        }
        return finish;
    }
}
