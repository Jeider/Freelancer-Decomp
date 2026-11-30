#pragma once
#include <algorithm>
#include <cmath>

// The late halo keeps its authored billboard projection, but compares against
// the depth written with the opaque scene's projection. Project() supplies
// positive view Z, including for a detached turret camera.
inline float SolarHaloSceneDepth(float viewZ, float nearZ, float farZ, float minDepth, float maxDepth)
{
    if (!std::isfinite(viewZ) || !std::isfinite(nearZ) || !std::isfinite(farZ) ||
        !(nearZ > 0.0f) || !(farZ > nearZ))
        return maxDepth;
    if (viewZ <= nearZ) return minDepth;
    if (viewZ >= farZ) return maxDepth;
    double const depth = double(farZ) / (double(farZ) - nearZ) * (1.0 - double(nearZ) / viewZ);
    return float(minDepth + (maxDepth - minDepth) * depth);
}
