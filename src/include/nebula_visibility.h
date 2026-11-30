#pragma once
#include <algorithm>
#include <cmath>

namespace NebulaVisibility
{
    // Stateless opacity across a depth interval. Depth and the two limits must
    // use the same units (metres or normalized immersion). A retraced camera
    // path produces exactly the same opacity, regardless of speed or frame rate.
    // The quintic curve has zero first/second derivatives at both ends, so it
    // joins fully visible and fully hidden regions without an opacity edge.
    inline float OpacityAtDepth(float depth, float visibleDepth=0, float hiddenDepth=1)
    {
        if(!std::isfinite(depth) || !std::isfinite(visibleDepth) ||
           !std::isfinite(hiddenDepth) || !(hiddenDepth>visibleDepth)) return 1;
        if(depth<=visibleDepth) return 1;
        if(depth>=hiddenDepth) return 0;
        double const t=(double(depth)-visibleDepth)/(double(hiddenDepth)-visibleDepth);
        double const fade=t*t*t*(t*(t*6-15)+10);
        return float((std::max)(0.0,(std::min)(1.0,1-fade)));
    }
}
