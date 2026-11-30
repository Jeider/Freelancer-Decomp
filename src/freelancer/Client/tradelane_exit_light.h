#pragma once
#include <algorithm>
inline float TradeLaneExitRayScale(float Remaining)
{
    const float T=(std::max)(0.f,(std::min)(1.f,Remaining/.5f));
    return 1.f-T*T*(3.f-2.f*T);
}
