#pragma once
#include "tractor_magnet.h"
#include "cargo_loading_math.h"
#include <algorithm>
#include <cmath>

namespace TractorMagnet
{
using TrainJoint::V;
using TrainJoint::M;
inline bool Finite(V v) { return std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z); }
inline double Length(V v) { return std::sqrt(v.x*v.x+v.y*v.y+v.z*v.z); }
inline double DistanceToBox(V point, V minimum, V maximum)
{
    V nearest{
        std::clamp(point.x, minimum.x, maximum.x),
        std::clamp(point.y, minimum.y, maximum.y),
        std::clamp(point.z, minimum.z, maximum.z)};
    return Length(point - nearest);
}
inline V Limit(V v,double limit)
{
    double n=Length(v);
    return n>limit && n>0 ? v*(limit/n) : v;
}
inline double MovementEnergy(Settings const& s, V velocity, double dt)
{
    if (!Finite(velocity) || !(dt>0 && dt<=.2)) return 0;
    double speed=Length(velocity);
    // Ignore sub-centimetre settling. Angular speed does not enter this cost.
    return speed>.05 ? (s.powerUsage+s.movePowerUsage*speed)*dt : 0;
}
inline V AngularChange(Settings const& s, M const& current, M const& desired, V omega, double dt)
{
    if (!(dt>0 && dt<=.2) || !Finite(omega)) return {};
    auto a=CargoLoadingMath::quaternion(current), b=CargoLoadingMath::quaternion(desired);
    // desired * inverse(current), taking the short arc, including an exact 180-degree turn.
    double w=b.w*a.w+b.x*a.x+b.y*a.y+b.z*a.z;
    V axis{-b.w*a.x+b.x*a.w-b.y*a.z+b.z*a.y,
           -b.w*a.y+b.x*a.z+b.y*a.w-b.z*a.x,
           -b.w*a.z-b.x*a.y+b.y*a.x+b.z*a.w};
    if (w<0) {w=-w;axis=-axis;}
    double sine=Length(axis);
    V error=sine>1e-8 ? axis*(2*std::atan2(sine,w)/sine) : axis*2;
    constexpr double radians=3.141592653589793/180;
    V wanted=Limit(error*4,s.turnSpeed*radians);
    double response=1-std::exp(-(16+s.angularDamping)*dt);
    return Limit((wanted-omega)*response,s.turnAcceleration*radians*dt);
}
inline V TurnImpulse(Settings const& s, V wantedChange, V inertia, double dt)
{
    // Convert the requested change to a real angular impulse, then bound the
    // device's torque. A large or elongated body cannot turn like a small load.
    V impulse{wantedChange.x*inertia.x,wantedChange.y*inertia.y,wantedChange.z*inertia.z};
    return Limit(impulse,s.turnTorque*dt);
}
inline double TurnEnergy(Settings const& s, V impulse, V omega, V change)
{
    // Work = torque dot angular displacement. The midpoint speed includes the
    // first acceleration step; braking also costs power rather than generating it.
    V midpoint=omega+change*.5;
    return s.turnPower*(std::abs(impulse.x*midpoint.x)+std::abs(impulse.y*midpoint.y)+
                        std::abs(impulse.z*midpoint.z));
}
// Damped attraction/repulsion about a moving point. No teleport, velocity reset,
// mass-dependent tuning, or force on the source ship. Existing collisions remain.
inline V Acceleration(Settings const& s,V toPoint,V relativeVelocity,double dt)
{
    if (!(s.force>0 && dt>0 && dt<=.2) || !Finite(toPoint) || !Finite(relativeVelocity)) return {};
    double distance=Length(toPoint);
    double r=(std::max)(0.,distance-s.deadZone);
    double weight=(std::min)(1.,r/(std::max)(.01f,s.softening));
    if (s.falloff>0) weight*=std::pow((std::max)(1.,distance/(std::max)(.01f,s.softening)),-s.falloff);
    V pull=distance>1e-8 ? toPoint*(s.force*weight*(s.mode==Mode::Repel ? -1:1)/distance) : V{};
    V acceleration=Limit(pull-relativeVelocity*s.damping,s.force);
    // Bound the intended relative speed, while braking pre-existing overspeed
    // gradually with the same force budget rather than clamping velocity.
    if (s.maxSpeed>0)
        acceleration=Limit((Limit(relativeVelocity+acceleration*dt,s.maxSpeed)-relativeVelocity)*(1/dt),s.force);
    return acceleration;
}
}
