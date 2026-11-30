#pragma once
#include <algorithm>
#include <cmath>

namespace ProceduralAsteroidMaterial {
// The smallest physical bubble is 1 km. Start below it, so either handoff
// (1 km in a nebula or 2 km in clear space) retains the proxy's smooth normals.
constexpr float SmoothDistance=900.f, FullDistance=300.f;
inline float Strength(float distance,float appearance) {
    if(!std::isfinite(distance)||!std::isfinite(appearance))return 0;
    float t=(std::max)(0.f,(std::min)(1.f,(SmoothDistance-distance)/(SmoothDistance-FullDistance)));
    return t*t*(3.f-2.f*t)*(std::max)(0.f,(std::min)(1.f,appearance));
}
inline unsigned Scope(float distance,float appearance) {
    return 4096u|(unsigned(Strength(distance,appearance)*255.f+.5f)<<24);
}
}
