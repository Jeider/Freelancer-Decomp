#pragma once

#include "x86math.h"
#include <cmath>

namespace RingCrest
{
    // Along the orbit, then up the sloping bank of the wave.
    constexpr int Steps = 12;
    constexpr int Strips = 3;
    struct FPoint
    {
        FVector Pos;
        float U, V;
        float Opacity;
    };
    using FMesh = FPoint[Steps + 1][Strips + 1];

    // Position, centre and axis must be in the same frame. No eye vector enters
    // the shape. The same crest can be viewed from above, underneath or end-on.
    inline bool Build(FMesh& Mesh, FVector const& Pos, FVector const& Centre, FVector const& Axis,
                      float Length, float Width, unsigned Seed)
    {
        FVector const D = {Pos.X - Centre.X, Pos.Y - Centre.Y, Pos.Z - Centre.Z};
        FVector T = {Axis.Y * D.Z - Axis.Z * D.Y, Axis.Z * D.X - Axis.X * D.Z, Axis.X * D.Y - Axis.Y * D.X};
        float const Radius = std::sqrt(T.X * T.X + T.Y * T.Y + T.Z * T.Z);
        if (Radius < 0.001f)
            return false;
        T = {T.X / Radius, T.Y / Radius, T.Z / Radius};
        FVector const R = {T.Y * Axis.Z - T.Z * Axis.Y, T.Z * Axis.X - T.X * Axis.Z, T.X * Axis.Y - T.Y * Axis.X};

        float const Side = (Seed & 1) ? 1.0f : -1.0f;
        float const Skew = ((Seed >> 8) & 255) / 255.0f - 0.5f;
        float const Peak = 0.55f + 0.95f * ((Seed >> 16) & 255) / 255.0f;
        float const Lean = ((Seed >> 24) & 255) / 255.0f - 0.5f;
        for (int I = 0; I <= Steps; ++I)
        {
            float const U = static_cast<float>(I) / Steps;
            float const X = U * 2.0f - 1.0f;
            float const Angle = X * Length / Radius;
            float const S = std::sin(Angle), C = std::cos(Angle);
            float const Arch = (1.0f - X * X) * (1.0f + Skew * X);
            float const Height = Peak * Arch;
            float const Sweep = Lean * X + Skew * Arch;
            for (int J = 0; J <= Strips; ++J)
            {
                float const V = static_cast<float>(J) / Strips;
                float const Y = (V * 2.0f - 1.0f) * (0.85f + 0.35f * Arch);
                float const Across = Width * (Sweep + Y * (Lean * 1.7f + X * Skew) + 0.2f * Y * Y);
                float const Lift = Side * Width * (Height - 0.55f + X * Skew + Y);
                float const Along = S * (Radius + Across);
                float const Out = C * (Radius + Across) - Radius;
                Mesh[I][J] = {{Pos.X + T.X * Along + R.X * Out + Axis.X * Lift,
                               Pos.Y + T.Y * Along + R.Y * Out + Axis.Y * Lift,
                               Pos.Z + T.Z * Along + R.Z * Out + Axis.Z * Lift}, U, V, 1.0f};
            }
        }
        return true;
    }

    // At a grazing angle the folded surface can draw a sharp silhouette.
    // Fade around that tangent with one shared value per vertex, never per face.
    inline void Fade(FMesh& Mesh, float NearLo, float NearHi)
    {
        auto Smooth = [](float T) {
            if (T <= 0.0f) return 0.0f;
            if (T >= 1.0f) return 1.0f;
            return T * T * (3.0f - 2.0f * T);
        };
        for (int I = 0; I <= Steps; ++I)
        {
            for (int J = 0; J <= Strips; ++J)
            {
                FPoint& Point = Mesh[I][J];
                FVector const& P = Point.Pos;
                if (-P.Z <= NearLo)
                {
                    Point.Opacity = 0.0f;
                    continue;
                }
                FVector const& A = Mesh[I > 0 ? I - 1 : I][J].Pos;
                FVector const& B = Mesh[I < Steps ? I + 1 : I][J].Pos;
                FVector const& C = Mesh[I][J > 0 ? J - 1 : J].Pos;
                FVector const& D = Mesh[I][J < Strips ? J + 1 : J].Pos;
                FVector const U = {B.X - A.X, B.Y - A.Y, B.Z - A.Z};
                FVector const V = {D.X - C.X, D.Y - C.Y, D.Z - C.Z};
                FVector const N = {U.Y * V.Z - U.Z * V.Y, U.Z * V.X - U.X * V.Z, U.X * V.Y - U.Y * V.X};
                float const Den = (P.X * P.X + P.Y * P.Y + P.Z * P.Z) * (N.X * N.X + N.Y * N.Y + N.Z * N.Z);
                float const Cos = Den > 0.0f ? std::fabs(N.X * P.X + N.Y * P.Y + N.Z * P.Z) / std::sqrt(Den) : 0.0f;
                float const Near = -P.Z < NearHi ? Smooth((-P.Z - NearLo) / (NearHi - NearLo)) : 1.0f;
                Point.Opacity = Near * Smooth((Cos - 0.04f) / 0.25f);
            }
        }
    }
}
