#include "cargo_loading_math.h"
#include <cstdio>
#include <cstdlib>
#include <limits>
using namespace CargoLoadingMath;
static void need(bool ok,char const* text){if(!ok){std::fprintf(stderr,"FAIL: %s\n",text);std::exit(1);}}
int main() {
    T wagon;wagon.r=rotation({.5,.5,.5,.5});wagon.p={-20000,420,-30000};
    T hp;hp.p={5,-3,21};T child;child.p={0,-10,0};child.r=rotation({0,0,0,1});
    T seated=wagon*hp*child.inverse();
    need(((seated*child).p-(wagon*hp).p).length()<1e-8,"HpChild seats on actual wagon HP");
    T entry=seated;entry.p=entry.p+wagon.r.axes[1]*45;
    need(inside(entry,entry.point({11.9,0,0}),{12,12,18}),"rotated entry accepts inside");
    need(!inside(entry,entry.point({12.1,0,0}),{12,12,18}),"rotated entry rejects outside");
    need(!inside(entry,{NAN,0,0},{12,12,18}),"NaN rejected");
    need(!inside(entry,seated.p,{12,12,18}),"final groove is not approach zone");
    V minimum{-7,-11,-23}, maximum{8,9,24};
    for (int i=0;i<8;++i) {
        V start=corner(wagon,minimum,maximum,i), tip=corner(entry,minimum,maximum,i);
        V local=entry.inverse().point(tip);
        need(std::abs(local.x-(i&1?maximum.x:minimum.x))<1e-8 &&
             std::abs(local.y-(i&2?maximum.y:minimum.y))<1e-8 &&
             std::abs(local.z-(i&4?maximum.z:minimum.z))<1e-8,"arrow ends on corresponding rotated wire corner");
        for (V eye:{tip,tip+(tip-start)*3,V{200,300,-400}}) {
            V left,right;
            need(arrowHead(start,tip,eye,left,right),"corner arrow supports any camera direction");
            V direction=(tip-start)*(1/(tip-start).length());
            V base=(left+right)*.5, wing=left-right;
            need(finite(left)&&finite(right)&&wing.length()>.01,"finite visible arrowhead at axial camera");
            need((tip-base).dot(direction)>0 && (tip-base).length()<=3.00001,"arrow points to destination without oversized head");
            need(std::abs(wing.dot(direction))<1e-8,"arrowhead lies across its shaft");
        }
    }
    V left,right;
    need(!arrowHead({}, {}, {}, left, right),"coincident corners have no arrow");
    need(!arrowHead({}, {.1,0,0}, {}, left, right),"almost aligned corners have no spikes");
    need(!arrowHead({}, {NAN,0,0}, {}, left, right),"invalid corner rejected");
    Dwell d;
    need(!d.update(1,1,true,.1,.3),"first frame does not mount");
    need(!d.update(1,1,false,.1,.3),"excessive speed resets dwell");
    need(!d.update(1,1,true,.1,.3),"new steady interval");
    need(!d.update(2,1,true,.1,.3),"changing cargo resets dwell");
    need(!d.update(2,2,true,.1,.3),"changing slot resets dwell");
    need(!d.update(2,2,true,2,.3),"hitch cannot trigger auto mount");
    need(!d.update(2,2,true,.1,.3)&&!d.update(2,2,true,.1,.3)&&d.update(2,2,true,.1,.3),"steady dwell accepts");
    for(Q q:{Q{0,1,0,0},Q{0,0,1,0},Q{0,0,0,1},Q{.5,.5,.5,.5}}) {
        T a,b;b.r=rotation(q);b.p={15,45,20};
        for(int i=0;i<=100;++i) {
            T p=blend(a,b,i/100.);
            for(int j=0;j<3;++j)need(finite(p.r.axes[j])&&std::abs(p.r.axes[j].length()-1)<1e-9,"unit interpolation at 180 degrees");
            need(std::abs(p.r.axes[0].dot(p.r.axes[1]))<1e-9,"no shear during alignment");
            need(p.r.axes[0].cross(p.r.axes[1]).dot(p.r.axes[2])>.99999,"rotation retains handedness");
        }
        T end=blend(a,b,1);
        for(int j=0;j<3;++j)need((end.r.axes[j]-b.r.axes[j]).length()<1e-9,"exact final orientation");
    }
    std::puts("PASS: rotated slots, corner guidance and camera-facing arrowheads, native HP composition, dwell interruptions, 180-degree alignment");
}
