#pragma once
#include "cargo_loading_math.h"
#include "common_cobject.h"
namespace CargoLoadingMath {
inline V v(Vector const& a) {return {a.x,a.y,a.z};}
inline Vector native(V a) {return {float(a.x),float(a.y),float(a.z)};}
inline T frame(Transform const& a) {
    T t;t.p=v(a.Translation);
    for(int i=0;i<3;++i)t.r.axes[i]={a.Rotation.E[0][i],a.Rotation.E[1][i],a.Rotation.E[2][i]};
    return t;
}
inline Transform native(T const& t) {
    Transform a;a.Translation=native(t.p);
    for(int i=0;i<3;++i){a.Rotation.E[0][i]=float(t.r.axes[i].x);a.Rotation.E[1][i]=float(t.r.axes[i].y);a.Rotation.E[2][i]=float(t.r.axes[i].z);}
    return a;
}
}
