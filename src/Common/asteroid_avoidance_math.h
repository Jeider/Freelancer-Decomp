#pragma once
#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace AsteroidAvoidance {
struct Vec { double x, y, z; };
inline Vec Add(Vec a, Vec b) { return {a.x+b.x, a.y+b.y, a.z+b.z}; }
inline Vec Sub(Vec a, Vec b) { return {a.x-b.x, a.y-b.y, a.z-b.z}; }
inline Vec Mul(Vec a, double n) { return {a.x*n, a.y*n, a.z*n}; }
inline double Dot(Vec a, Vec b) { return a.x*b.x+a.y*b.y+a.z*b.z; }
inline Vec Cross(Vec a, Vec b) { return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x}; }
inline Vec Unit(Vec a, Vec fallback) { double d=Dot(a,a); return d>1e-12 ? Mul(a,1/std::sqrt(d)) : fallback; }
inline bool Finite(Vec a) { return std::isfinite(a.x)&&std::isfinite(a.y)&&std::isfinite(a.z); }

// Time to first contact of two moving spheres; infinity means no contact in
// the horizon. Receding overlaps do not trap the ship in an avoidance loop.
inline double Contact(Vec offset, Vec relativeVelocity, double radius, double horizon) {
    double a=Dot(relativeVelocity,relativeVelocity), b=Dot(offset,relativeVelocity);
    double c=Dot(offset,offset)-radius*radius;
    if (c<=0) return b<=0 ? 0.0 : INFINITY;
    if (a<1e-12 || b>=0) return INFINITY;
    double discriminant=b*b-a*c;
    if (discriminant<0) return INFINITY;
    double t=(-b-std::sqrt(discriminant))/a;
    return t<=horizon ? t : INFINITY;
}

struct Bounds {
    Vec axes[3]={{1,0,0},{0,1,0},{0,0,1}};
    double half[3]={0,0,0};
    bool valid=false;
};
struct Rock { Vec position, velocity; double radius; unsigned id=0; Bounds bounds; };
enum Strafe { None, Left, Right, Up, Down };
struct Handling { double speed, dragRate, strafeAcceleration; bool cruise=false; };
struct Result { Vec direction; double speedScale; Strafe strafe; bool brakeCruise=false; };
struct Memory { unsigned rockId=0; Strafe strafe=None; bool engaged=false; bool braking=false; };
constexpr double MaxLookAhead=6.0;
constexpr double MaxTurn=0.2617993877991494; // 15 degrees from the route, never accumulated.

inline double LookAhead(Handling const& ship) {
    return ship.cruise ? 2.0 : std::clamp(1.5+1.0/ship.dragRate,2.0,6.0);
}

inline double Project(Bounds const& box, Vec axis) {
    double radius=0;
    for (unsigned i=0;i<3;++i) radius+=box.half[i]*std::fabs(Dot(box.axes[i],axis));
    return radius;
}

inline double EscapeDistance(Vec offset, Vec side, double radius, Bounds const& bounds, Rock const& rock) {
    double extent=bounds.valid && rock.bounds.valid ?
        Project(bounds,side)+Project(rock.bounds,side)+2 : radius+rock.radius;
    return (std::max)(0.0,extent+Dot(offset,side));
}

// Continuous separating-axis test of the actual SUR extents. A tall Badlands
// rock does not acquire a sideways exclusion radius equal to its height.
inline double ContactBounds(Vec offset, Vec velocity, double radius, double horizon,
                            Bounds const& ship, Rock const& rock) {
    if (!ship.valid || !rock.bounds.valid)
        return Contact(offset,velocity,radius+rock.radius,horizon);
    double enter=0,leave=horizon;
    auto axisContact=[&](Vec axis) {
        double length=Dot(axis,axis);
        if (length<1e-10) return true;
        axis=Mul(axis,1/std::sqrt(length));
        // Two metres cover the update interval without inflating the model.
        double extent=Project(ship,axis)+Project(rock.bounds,axis)+2.0;
        double p=Dot(offset,axis),v=Dot(velocity,axis);
        if (std::fabs(v)<1e-10) return std::fabs(p)<=extent;
        double a=(-extent-p)/v,b=(extent-p)/v;
        if (a>b) std::swap(a,b);
        enter=(std::max)(enter,a);leave=(std::min)(leave,b);
        return enter<=leave;
    };
    for (unsigned i=0;i<3;++i) {
        if (!axisContact(ship.axes[i]) || !axisContact(rock.bounds.axes[i])) return INFINITY;
        for (unsigned j=0;j<3;++j)
            if (!axisContact(Cross(ship.axes[i],rock.bounds.axes[j]))) return INFINITY;
    }
    if (enter==0 && Dot(offset,velocity)>0) return INFINITY;
    return enter;
}

// Predict native drag and strafe acceleration, not an instant sideways velocity.
// Swept segments catch small rocks between samples.
inline double Clearance(Vec position, Vec velocity, Vec targetVelocity, double dragRate,
                        double horizon, double radius, Rock const* rocks, unsigned count,
                        Bounds const& bounds) {
    const unsigned steps=12;
    double dt=horizon/steps, decay=std::exp(-dragRate*dt), coast=(1-decay)/dragRate;
    double closest=INFINITY;
    for (unsigned step=0;step<steps;++step) {
        Vec next=Add(position,Add(Mul(targetVelocity,dt),Mul(Sub(velocity,targetVelocity),coast)));
        for (unsigned i=0;i<count;++i) {
            Rock const& rock=rocks[i];
            if (!Finite(rock.position)||!Finite(rock.velocity)||!std::isfinite(rock.radius)||rock.radius<=0) continue;
            Vec a=Sub(position,Add(rock.position,Mul(rock.velocity,step*dt)));
            Vec b=Sub(next,Add(rock.position,Mul(rock.velocity,(step+1)*dt)));
            Vec delta=Sub(b,a);
            if (bounds.valid && rock.bounds.valid) {
                double contact=ContactBounds(a,delta,radius,1,bounds,rock);
                if (std::isfinite(contact)) return -1;
                continue;
            }
            double length=Dot(delta,delta);
            double t=length>1e-12 ? std::clamp(-Dot(a,delta)/length,0.0,1.0) : 0;
            Vec nearest=Add(a,Mul(delta,t));
            closest=(std::min)(closest,std::sqrt(Dot(nearest,nearest))-radius-rock.radius);
        }
        position=next;
        velocity=Add(targetVelocity,Mul(Sub(velocity,targetVelocity),decay));
    }
    return closest;
}

inline bool Choose(Vec position, Vec velocity, Vec goal, Vec right, Vec up,
                   double shipRadius, Handling const& ship, Rock const* rocks,
                   unsigned count, Result& out, Memory* memory=nullptr, Bounds const& bounds={}) {
    auto reset=[&]() { if (memory) *memory=Memory{}; };
    if (!Finite(position)||!Finite(velocity)||!Finite(goal)||!Finite(right)||!Finite(up)||
        !std::isfinite(shipRadius)||shipRadius<0||!std::isfinite(ship.speed)||ship.speed<=0||
        !std::isfinite(ship.dragRate)||ship.dragRate<=0||!std::isfinite(ship.strafeAcceleration)||
        ship.strafeAcceleration<0||(count && !rocks)) { reset();return false; }
    Vec toGoal=Sub(goal,position);
    double distance=std::sqrt(Dot(toGoal,toGoal));
    if (distance<1) { reset();return false; }
    Vec desired=Mul(toGoal,1/distance);
    // Keep looking ahead at normal engine speed after braking. A stopped ship
    // must not declare the same blocked route safe and surge forward again.
    double speed=(std::max)(ship.speed,std::sqrt(Dot(velocity,velocity)));
    double scanTime=(std::min)(MaxLookAhead,distance/speed);
    double radius=shipRadius+2.0;
    right=Unit(right,{1,0,0});up=Unit(up,{0,1,0});
    Vec sides[]={{0,0,0},Mul(right,-1),right,up,Mul(up,-1)};
    double lateralSpeed=ship.strafeAcceleration/ship.dragRate;
    double horizon=LookAhead(ship);
    double earliest=INFINITY;
    double actualContact=INFINITY;
    unsigned critical=count;
    for (unsigned i=0;i<count;++i) {
        Rock const& rock=rocks[i];
        if (!Finite(rock.position)||!Finite(rock.velocity)||!std::isfinite(rock.radius)||rock.radius<=0) continue;
        Vec offset=Sub(rock.position,position);
        double maneuverTime=LookAhead(ship);
        if (lateralSpeed>0) {
            double escape=INFINITY;
            for (unsigned side=1;side<=4;++side)
                escape=(std::min)(escape,EscapeDistance(offset,sides[side],radius,bounds,rock));
            // Time to cross the real narrow side, plus acceleration and one
            // update margin. A fixed two seconds is too late for slow strafers.
            maneuverTime=(std::max)(maneuverTime,escape/lateralSpeed+1/ship.dragRate+.4);
        }
        maneuverTime=(std::min)(maneuverTime,scanTime);
        double contact=ContactBounds(Sub(rock.position,position),Sub(rock.velocity,Mul(desired,speed)),
                                     radius,maneuverTime,bounds,rock);
        // Existing momentum matters too when the ship has not turned yet.
        double actual=ContactBounds(Sub(rock.position,position),Sub(rock.velocity,velocity),
                                    radius,maneuverTime,bounds,rock);
        actualContact=(std::min)(actualContact,actual);
        contact=(std::min)(contact,actual);
        if (contact<earliest || (std::isfinite(contact) && contact==earliest &&
                                 critical<count && rock.id<rocks[critical].id)) {
            earliest=contact;critical=i;horizon=maneuverTime;
        }
    }
    if (critical==count) { reset();return false; }

    // Choose the physical strafe first; a small course correction can assist it.
    out={desired,0,None};
    double throttle[]={1.0,.65,.3,0.0};
    Strafe preferred=memory && memory->engaged ? memory->strafe : None;
    bool found=false;
    // Release a completed lateral maneuver before testing its held direction.
    // Continuing that strafe may hit another rock even though the forward
    // route is already clear. Include remaining lateral inertia in this test.
    if (Clearance(position,velocity,Mul(desired,ship.speed),ship.dragRate,horizon,radius,rocks,count,bounds)>=0) {
        out.speedScale=1;out.strafe=None;found=true;
    }
    // Cruise strafes retain cruise. Only an imminent, otherwise unavoidable
    // impact can release it; a distant forecast is not an emergency brake.
    bool emergency=(memory && memory->braking) || actualContact<=.35;
    // Keep the side throughout a maneuver, including while braking. Choosing
    // another side every tick makes dense fields produce endless zigzags.
    if (!found && preferred!=None && lateralSpeed>0) {
        for (double scale : throttle) {
            if (ship.cruise && scale<1) break;
            Vec target=Add(Mul(desired,ship.speed*scale),Mul(sides[preferred],lateralSpeed));
            if (Clearance(position,velocity,target,ship.dragRate,horizon,radius,rocks,count,bounds)>=0) {
                out.speedScale=scale;out.strafe=preferred;found=true;break;
            }
        }
    }
    if (!found && preferred==None) {
        for (double scale : throttle) {
            if (ship.cruise && scale<1) break;
            double best=-INFINITY;
            for (unsigned attempt=0;attempt<=4;++attempt) {
                // At reduced throttle, try an escape before choosing to sit
                // still. Otherwise the zero-speed path wins indefinitely.
                unsigned side=scale==1 ? attempt : (attempt+1)%5;
                if (side && lateralSpeed<=0) continue;
                Vec target=Add(Mul(desired,ship.speed*scale),Mul(sides[side],lateralSpeed));
                double gap=Clearance(position,velocity,target,ship.dragRate,horizon,radius,rocks,count,bounds);
                if (gap<0) continue;
                if (side==0) {if(!found){out.speedScale=scale;out.strafe=None;found=true;}break;}
                if (!std::isfinite(gap)) gap=-EscapeDistance(Sub(rocks[critical].position,position),sides[side],radius,bounds,rocks[critical]);
                if (gap>best) {best=gap;out.speedScale=scale;out.strafe=static_cast<Strafe>(side);found=true;}
            }
            if (found) break;
        }
    }
    if (!found) {
        out.strafe=lateralSpeed>0 ? preferred : None;
        if (out.strafe==None && lateralSpeed>0) {
            double shortest=INFINITY;
            Vec offset=Sub(rocks[critical].position,position);
            for (unsigned side=1;side<=4;++side) {
                double escape=EscapeDistance(offset,sides[side],radius,bounds,rocks[critical]);
                Vec target=Add(Mul(desired,ship.cruise && !emergency ? ship.speed : 0),Mul(sides[side],lateralSpeed));
                if (escape<shortest && Clearance(position,velocity,target,ship.dragRate,.35,radius,rocks,count,bounds)>=0) {
                    shortest=escape;out.strafe=static_cast<Strafe>(side);
                }
            }
        }
        if (ship.cruise && !emergency) {
            out.speedScale=1;
        }
        else out.brakeCruise=true;
    }
    if (out.speedScale<1) out.brakeCruise=true;
    if (out.strafe!=None && out.speedScale>0) {
        // Build up the turn as contact approaches, toward the chosen strafe.
        // Compare with the route heading each tick, not our previous turn.
        double approach=std::clamp((horizon-earliest)/(std::max)(.1,horizon*.5),0.0,1.0);
        double angle=MaxTurn*approach*approach*(3-2*approach);
        Vec side=Sub(sides[out.strafe],Mul(desired,Dot(sides[out.strafe],desired)));
        if (Dot(side,side)>1e-8) {
            Vec heading=Add(Mul(desired,std::cos(angle)),Mul(Unit(side,right),std::sin(angle)));
            Vec target=Add(Mul(heading,ship.speed*out.speedScale),Mul(sides[out.strafe],lateralSpeed));
            // Do not turn into the next rock while avoiding this one.
            if (Clearance(position,velocity,target,ship.dragRate,horizon,radius,rocks,count,bounds)>=0)
                out.direction=heading;
        }
    }
    if (memory) {
        memory->engaged=true;memory->rockId=rocks[critical].id;memory->strafe=out.strafe;
        memory->braking=out.brakeCruise || (memory->braking && out.speedScale<1);
    }
    if (memory && memory->braking) out.brakeCruise=true;
    return true;
}
}
