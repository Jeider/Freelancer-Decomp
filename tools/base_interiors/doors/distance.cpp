// Minimum Euclidean separation at the sampled times. Meshes stay in their
// local coordinate systems. Transform just the gate branches near the hull.
#include <algorithm>
#include <cmath>
#include <vector>
using std::min;
using std::max;

struct Point {
    double x, y, z;
    Point operator+(Point b) const { return {x+b.x, y+b.y, z+b.z}; }
    Point operator-(Point b) const { return {x-b.x, y-b.y, z-b.z}; }
    Point operator*(double k) const { return {k*x, k*y, k*z}; }
    double dot(Point b) const { return x*b.x+y*b.y+z*b.z; }
    Point cross(Point b) const { return {y*b.z-z*b.y, z*b.x-x*b.z, x*b.y-y*b.x}; }
    Point abs() const { return {fabs(x),fabs(y),fabs(z)}; }
    double squared() const { return dot(*this); }
    double coord(int i) const { return i==0 ? x : (i==1 ? y : z); }
};

struct Pose {
    Point rows[3], origin;
    Point apply(Point p) const {
        return origin + Point{rows[0].dot(p),rows[1].dot(p),rows[2].dot(p)};
    }
    Point extent(Point p) const {
        return {rows[0].abs().dot(p),rows[1].abs().dot(p),rows[2].abs().dot(p)};
    }
};

struct Triangle {
    Point v[3];
    Point center() const { return (v[0]+v[1]+v[2])*(1./3.); }
    Triangle move(const Pose& pose) const {
        return {pose.apply(v[0]),pose.apply(v[1]),pose.apply(v[2])};
    }
};

static double unit(double x) { return min(1.,max(0.,x)); }

// Squared distance between finite segments, including zero-length edges.
static double edges(Point a, Point b, Point c, Point d)
{
    Point u=b-a, v=d-c, w=a-c;
    double uu=u.squared(), uv=u.dot(v), vv=v.squared(), uw=u.dot(w), vw=v.dot(w);
    if (uu < 1e-22) return (w-v*unit(vv ? vw/vv : 0.)).squared();
    if (vv < 1e-22) return (w+u*unit(-uw/uu)).squared();
    double det=uu*vv-uv*uv;
    double s=det>1e-15*uu*vv ? unit((uv*vw-vv*uw)/det) : 0.;
    double t=unit((uv*s+vw)/vv);
    s=unit((uv*t-uw)/uu);
    return (w+u*s-v*t).squared();
}

// For a segment and the interior of a face, test plane crossings and
// projected endpoints. Edge minima are covered separately.
static double face(const Triangle& a, const Triangle& b, double best)
{
    Point edge[3]={b.v[1]-b.v[0], b.v[2]-b.v[1], b.v[0]-b.v[2]};
    Point normal=edge[0].cross(edge[1]);
    double nn=normal.squared();
    if (nn<1e-24) return best;
    auto inside=[&](Point p) {
        for (int j=0;j<3;++j)
            if (edge[j].cross(p-b.v[j]).dot(normal)<-1e-12*nn) return false;
        return true;
    };
    for (int i=0;i<3;++i) {
        Point p=a.v[i], q=a.v[(i+1)%3];
        double h=(p-b.v[0]).dot(normal), k=(q-b.v[0]).dot(normal);
        if (h*h<best*nn && inside(p)) best=h*h/nn;
        if (h*k<0 && inside(p+(q-p)*(h/(h-k)))) return 0.;
    }
    return best;
}

static double distance2(const Triangle& a, const Triangle& b, double best)
{
    best=face(a,b,best);
    best=face(b,a,best);
    if (!best) return 0.;
    for (int i=0;i<3;++i)
        for (int j=0;j<3;++j)
            best=min(best,edges(a.v[i],a.v[(i+1)%3],b.v[j],b.v[(j+1)%3]));
    return best;
}

struct Box {
    Point center, radius;
    int begin, end, left=-1, right=-1;
    double gap2(Point c, Point r) const {
        Point delta=(center-c).abs()-radius-r;
        return Point{max(delta.x,0.),max(delta.y,0.),max(delta.z,0.)}.squared();
    }
};

struct Mesh {
    std::vector<Triangle> triangles;
    std::vector<Box> boxes;
    Mesh(const Triangle* t, int count) : triangles(t,t+count) { split(0,count); }
    int split(int begin, int end) {
        Point lo=triangles[begin].v[0], hi=lo;
        for (int i=begin;i<end;++i)
            for (Point v: triangles[i].v) {
                lo={min(lo.x,v.x),min(lo.y,v.y),min(lo.z,v.z)};
                hi={max(hi.x,v.x),max(hi.y,v.y),max(hi.z,v.z)};
            }
        int index=int(boxes.size());
        Point size=hi-lo;
        boxes.push_back({(lo+hi)*.5,size*.5,begin,end});
        if (end-begin>2) {
            int axis=size.x>size.y ? 0 : 1;
            if (size.z>size.coord(axis)) axis=2;
            int mid=(begin+end)/2;
            auto first=triangles.begin();
            std::nth_element(first+begin,first+mid,first+end,[&](const Triangle& a,const Triangle& b){
                return a.center().coord(axis)<b.center().coord(axis);
            });
            int left=split(begin,mid), right=split(mid,end);
            boxes[index].left=left;
            boxes[index].right=right;
        }
        return index;
    }
};

struct Check {
    const Mesh& hull;
    const Mesh& gate;
    const Pose& pose;
    double best;
    void visit(int i, int j) {
        const Box& a=hull.boxes[i];
        const Box& b=gate.boxes[j];
        Point c=pose.apply(b.center), r=pose.extent(b.radius);
        if (a.gap2(c,r)>=best) return;
        if (a.left>=0 && (b.left<0 || a.radius.squared()>b.radius.squared())) {
            bool first=hull.boxes[a.left].gap2(c,r)<hull.boxes[a.right].gap2(c,r);
            visit(first ? a.left : a.right,j);
            visit(first ? a.right : a.left,j);
        } else if (b.left>=0) {
            visit(i,b.left);
            visit(i,b.right);
        } else {
            for (int q=b.begin;q<b.end;++q) {
                Triangle t=gate.triangles[q].move(pose);
                for (int p=a.begin;p<a.end;++p) best=distance2(hull.triangles[p],t,best);
            }
        }
    }
};

extern "C" __declspec(dllexport) double minimum(const Triangle* body,int count,
    const Triangle* door,int parts,const int* lengths,const Pose* transforms,
    int frames,int* frame,int* panel,double threshold)
{
    Mesh hull(body,count);
    std::vector<Mesh> gates;
    for (int j=0;j<parts;++j) {
        gates.emplace_back(door,lengths[j]);
        door+=lengths[j];
    }
    // A positive threshold asks only whether some distance is smaller.
    double best=threshold>0 ? threshold*threshold : 1e30;
    for (int i=0;i<frames;++i) {
        for (int j=0;j<parts;++j) {
            Check query{hull,gates[j],transforms[i*parts+j],best};
            query.visit(0,0);
            if (query.best<best) {
                best=query.best;
                *frame=i;
                *panel=j;
                if (threshold>0) return 0.;
                if (best<1e-16) return 0.;
            }
        }
    }
    return sqrt(best);
}
