#pragma once
#include "train_joint_math.h"

namespace CargoLoadingMath {
using TrainJoint::V;
using TrainJoint::M;
using TrainJoint::clamp;
struct T {
    M r;
    V p;
    V point(V v) const { return p+r.mul(v); }
    T inverse() const {
        M t;
        t.axes[0]={r.axes[0].x,r.axes[1].x,r.axes[2].x};
        t.axes[1]={r.axes[0].y,r.axes[1].y,r.axes[2].y};
        t.axes[2]={r.axes[0].z,r.axes[1].z,r.axes[2].z};
        return {t,t.mul(-p)};
    }
    T operator*(T const& b) const {
        M m;
        for(int i=0;i<3;++i)m.axes[i]=r.mul(b.r.axes[i]);
        return {m,point(b.p)};
    }
};
inline bool finite(V v) {return std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z);}
inline T halfTurn() {
    T turn;
    turn.r.axes[0] = {-1, 0, 0};
    turn.r.axes[2] = {0, 0, -1};
    return turn;
}
inline double orientationCosine(M const& a, M const& b) {
    double trace = 0;
    for (int i = 0; i < 3; ++i) {
        if (!finite(a.axes[i]) || !finite(b.axes[i])) return -2;
        trace += a.axes[i].dot(b.axes[i]);
    }
    return clamp((trace - 1) * .5, -1., 1.);
}
inline V corner(T const& pose, V minimum, V maximum, int index)
{
    return pose.point({index & 1 ? maximum.x : minimum.x,
                       index & 2 ? maximum.y : minimum.y,
                       index & 4 ? maximum.z : minimum.z});
}
inline bool arrowHead(V start, V tip, V eye, V& left, V& right)
{
    V delta = tip - start;
    double length = delta.length();
    if (!finite(delta) || !finite(eye) || length < .35) return false;
    V direction = delta * (1 / length);
    // Face the camera so a chevron does not disappear when viewed edge-on.
    V side = direction.cross(eye - tip);
    if (side.length() < .001)
        side = direction.cross(std::abs(direction.y) < .9 ? V{0, 1, 0} : V{1, 0, 0});
    double size = (std::min)(3., length * .3);
    V base = tip - direction * size;
    V wing = side * (size * .45 / side.length());
    left = base + wing;
    right = base - wing;
    return true;
}
inline bool inside(T const& entry,V center,V half) {
    V p=entry.r.inv(center-entry.p);
    return finite(p)&&finite(half)&&half.x>0&&half.y>0&&half.z>0&&
        std::abs(p.x)<=half.x&&std::abs(p.y)<=half.y&&std::abs(p.z)<=half.z;
}
struct Dwell {
    unsigned cargo=0,slot=0;
    double elapsed=0;
    void reset() {cargo=slot=0;elapsed=0;}
    bool update(unsigned c,unsigned s,bool eligible,double dt,double seconds) {
        if(!eligible||!c||!s||!std::isfinite(dt)||dt<=0||dt>.2) {reset();return false;}
        if(cargo!=c||slot!=s) {cargo=c;slot=s;elapsed=0;}
        elapsed+=dt;
        return elapsed>=seconds;
    }
};
// Unit quaternions avoid singular interpolation at an upside-down approach.
struct Q {double w=1,x=0,y=0,z=0;};
inline Q quaternion(M const& m) {
    double a[3][3]={{m.axes[0].x,m.axes[1].x,m.axes[2].x},
                    {m.axes[0].y,m.axes[1].y,m.axes[2].y},
                    {m.axes[0].z,m.axes[1].z,m.axes[2].z}};
    double q[4]={};double trace=a[0][0]+a[1][1]+a[2][2];
    if(trace>0) {
        double s=std::sqrt(trace+1)*2;q[0]=s*.25;
        q[1]=(a[2][1]-a[1][2])/s;q[2]=(a[0][2]-a[2][0])/s;q[3]=(a[1][0]-a[0][1])/s;
    } else {
        int i=a[1][1]>a[0][0]?1:0;if(a[2][2]>a[i][i])i=2;
        int j=(i+1)%3,k=(i+2)%3;
        double s=std::sqrt((std::max)(0.,1+a[i][i]-a[j][j]-a[k][k]))*2;
        q[i+1]=s*.25;q[0]=(a[k][j]-a[j][k])/s;
        q[j+1]=(a[j][i]+a[i][j])/s;q[k+1]=(a[k][i]+a[i][k])/s;
    }
    return {q[0],q[1],q[2],q[3]};
}
inline M rotation(Q q) {
    double n=std::sqrt(q.w*q.w+q.x*q.x+q.y*q.y+q.z*q.z);
    q.w/=n;q.x/=n;q.y/=n;q.z/=n;
    M m;
    m.axes[0]={1-2*(q.y*q.y+q.z*q.z),2*(q.x*q.y+q.z*q.w),2*(q.x*q.z-q.y*q.w)};
    m.axes[1]={2*(q.x*q.y-q.z*q.w),1-2*(q.x*q.x+q.z*q.z),2*(q.y*q.z+q.x*q.w)};
    m.axes[2]={2*(q.x*q.z+q.y*q.w),2*(q.y*q.z-q.x*q.w),1-2*(q.x*q.x+q.y*q.y)};
    return m;
}
inline T blend(T a,T b,double t) {
    t=clamp(t,0,1);t=t*t*(3-2*t);
    Q x=quaternion(a.r),y=quaternion(b.r);
    double d=x.w*y.w+x.x*y.x+x.y*y.y+x.z*y.z;
    if(d<0) {y={-y.w,-y.x,-y.y,-y.z};d=-d;}
    double u=1-t,v=t;
    if(d<.9995) {
        double angle=std::acos(clamp(d,-1,1)),s=std::sin(angle);
        u=std::sin((1-t)*angle)/s;v=std::sin(t*angle)/s;
    }
    return {rotation({u*x.w+v*y.w,u*x.x+v*y.x,u*x.y+v*y.y,u*x.z+v*y.z}),a.p*(1-t)+b.p*t};
}
// Hardpoints describe the visual centre. Keep the bottom orientation throughout
// dispatch: legacy upper HPs on the opposite side can face the other way.
inline T dispatchPose(T hidden,T bottom,T entry,V centre,double elapsed,double travel,double lift) {
    hidden.r=entry.r=bottom.r;
    T pose=elapsed<travel ? blend(hidden,bottom,elapsed/travel) : blend(bottom,entry,(elapsed-travel)/lift);
    pose.p=pose.p-pose.r.mul(centre);
    return pose;
}
inline double mooringSeconds(T const& from,T const& to) {
    double angle=std::acos(orientationCosine(from.r,to.r));
    // Smoothstep's maximum derivative is 1.5: cap the actual peak speed,
    // not only the average. Keep the existing 1.5 s minimum inspection time.
    return (std::max)({1.5,1.5*(to.p-from.p).length()/10.,1.5*angle/(8.*std::acos(-1.)/180.)});
}
// Receiver-local path: align outside, then enter through the mouth before
// moving to the hidden endpoint. The receiver transform is applied each frame.
inline T deliveryPose(T start,M orientation,V entry,V mouth,V finish,V liftOffset,
                      double elapsed,double align,double travel,double lift) {
    T aligned{orientation,entry};
    if(elapsed<align)return blend(start,aligned,elapsed/align);
    if(elapsed>=align+travel)
        return blend({orientation,finish},{orientation,finish+liftOffset},(elapsed-align-travel)/lift);
    double first=(mouth-entry).length(),second=(finish-mouth).length();
    double distance=clamp((elapsed-align)/travel,0,1)*(first+second);
    if(distance<first)return {orientation,entry+(mouth-entry)*(distance/first)};
    return {orientation,mouth+(finish-mouth)*clamp((distance-first)/second,0,1)};
}
}
