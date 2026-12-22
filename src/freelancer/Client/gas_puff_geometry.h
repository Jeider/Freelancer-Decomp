#pragma once

#include <algorithm>
#include <vector>

namespace GasPuff
{
    constexpr float Radius = 51.f;
    constexpr unsigned Fvf = D3DFVF_XYZ | D3DFVF_NORMAL | D3DFVF_TEX4 |
        D3DFVF_TEXCOORDSIZE3(0) | D3DFVF_TEXCOORDSIZE3(1) | D3DFVF_TEXCOORDSIZE3(2);

    struct Mine
    {
        float Centre[3];    // view space, forward positive
        float Axes[3][3];   // view right, up and forward in mine space
        float Alpha, Phase, Offset;

        float DistanceSquared() const
        {
            return Centre[0]*Centre[0] + Centre[1]*Centre[1] + Centre[2]*Centre[2];
        }
    };

    struct Vertex
    {
        Mine Gas;
        float X, Y;
    };
    static_assert(sizeof(Vertex) == 68, "XYZ | NORMAL | TEX3,3,3,2");

    // Cubes can overlap in projection and a cube contains several mines.
    // Sort all the individual volumes together before submitting a single draw.
    inline void BuildQuads(std::vector<Mine>& Mines, std::vector<Vertex>& Vertices)
    {
        std::stable_sort(Mines.begin(), Mines.end(), [](const Mine& A, const Mine& B) {
            return A.DistanceSquared() > B.DistanceSquared();
        });
        Vertices.clear();
        Vertices.reserve(Mines.size() * 6);
        for (auto const& Gas : Mines)
        {
            Vertices.push_back({Gas, -1,  1});
            Vertices.push_back({Gas,  1,  1});
            Vertices.push_back({Gas, -1, -1});
            Vertices.push_back({Gas, -1, -1});
            Vertices.push_back({Gas,  1,  1});
            Vertices.push_back({Gas,  1, -1});
        }
    }
}
