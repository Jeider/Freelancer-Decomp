#pragma once
#include "../../Common/cargo_loading_math.h"

namespace MagnetRotation
{
using TrainJoint::V;
using TrainJoint::M;
constexpr double Pi = 3.141592653589793;
struct Point { double x=0, y=0; };

inline double SegmentDistance(Point mouse, Point a, Point b, double& fraction)
{
    double x=b.x-a.x, y=b.y-a.y, length=x*x+y*y;
    fraction=length>1e-8 ? std::clamp(((mouse.x-a.x)*x+(mouse.y-a.y)*y)/length,0.,1.) : 0;
    double dx=mouse.x-a.x-x*fraction, dy=mouse.y-a.y-y*fraction;
    return std::sqrt(dx*dx+dy*dy);
}
inline V RingPoint(V center, M const& basis, int axis, double radius, double angle)
{
    return center+(basis.axes[(axis+1)%3]*std::cos(angle)+basis.axes[(axis+2)%3]*std::sin(angle))*radius;
}
inline bool PlaneAngle(V eye, V ray, V center, M const& basis, int axis, double& angle)
{
    double length=ray.length();
    if (!(length>0)) return false;
    ray=ray*(1/length);
    double denominator=ray.dot(basis.axes[axis]);
    // An edge-on ring uses a screen tangent instead of an unstable plane intersection.
    if (std::abs(denominator)<.08) return false;
    double distance=(center-eye).dot(basis.axes[axis])/denominator;
    if (!(distance>0)) return false;
    V point=eye+ray*distance-center;
    double x=point.dot(basis.axes[(axis+1)%3]), y=point.dot(basis.axes[(axis+2)%3]);
    if (x*x+y*y<.01) return false;
    angle=std::atan2(y,x);
    return std::isfinite(angle);
}
struct Drag
{
    int axis=-1;
    M basis;
    Point previous, tangent;
    double angle=0, previousAngle=0;
    bool plane=false;

    void Reset() { axis=-1;angle=0; }
    void Move(Point cursor, bool hasAngle, double currentAngle, bool fine)
    {
        double delta=0;
        if (plane && hasAngle) delta=std::remainder(currentAngle-previousAngle,2*Pi);
        else if (!plane)
        {
            double length=tangent.x*tangent.x+tangent.y*tangent.y;
            if (length>1) delta=((cursor.x-previous.x)*tangent.x+(cursor.y-previous.y)*tangent.y)/length;
            else delta=(cursor.x-previous.x)*.01;
        }
        angle+=std::clamp(delta,-Pi*.5,Pi*.5)*(fine ? .25 : 1);
        previous=cursor;
        if (hasAngle) previousAngle=currentAngle;
    }
    M Orientation() const
    {
        V local;
        if (axis==0) local.x=std::sin(angle*.5);
        if (axis==1) local.y=std::sin(angle*.5);
        if (axis==2) local.z=std::sin(angle*.5);
        M turn=CargoLoadingMath::rotation({std::cos(angle*.5),local.x,local.y,local.z});
        M result;
        for (int i=0;i<3;++i) result.axes[i]=basis.mul(turn.axes[i]);
        return result;
    }
};
}
