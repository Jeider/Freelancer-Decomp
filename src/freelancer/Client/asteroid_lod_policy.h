#pragma once

namespace AsteroidLod
{
// Reviewed chains have up to seven levels. Thresholds already include silhouette
// error; multiplying radius by instance scale gives the same apparent-size policy.
inline unsigned SelectChain(double projectedRadiusSquared,double distanceSquared,
                            float const* thresholds,unsigned count,unsigned previous)
{
    unsigned result=0;
    for(unsigned level=1;level<count;++level){
        double threshold=thresholds[level]*(previous<count?(previous>=level?1.10:.90):1.0);
        if(projectedRadiusSquared>distanceSquared*threshold*threshold)break;
        result=level;
    }
    return result;
}
// Apparent radius in pixels. Hysteresis is per instance, not per frame;
// teleporting can cross both thresholds in one update.
inline unsigned Select(double projectedRadiusSquared, double distanceSquared, unsigned previous)
{
    double nearThreshold = previous == 0 ? 28.0 : previous < 3 ? 36.0 : 32.0;
    double farThreshold = previous == 2 ? 14.0 : previous < 3 ? 10.0 : 12.0;
    if (projectedRadiusSquared >= distanceSquared * nearThreshold * nearThreshold) return 0;
    if (projectedRadiusSquared >= distanceSquared * farThreshold * farThreshold) return 1;
    return 2;
}
}
