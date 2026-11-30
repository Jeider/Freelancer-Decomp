#include "nebula_visibility.h"
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>
#include "planet_visibility.inl" // Extracted production functions, not reimplemented policy.

int main()
{
    using NebulaVisibility::OpacityAtDepth;
    assert(OpacityAtDepth(-1)==1 && OpacityAtDepth(0)==1);
    assert(OpacityAtDepth(.5f)==.5f && OpacityAtDepth(1)==0 && OpacityAtDepth(2)==0);
    std::vector<float> forward;
    float previous=1;
    for(int i=0;i<=10000;++i) {
        float depth=i/10000.f,opacity=OpacityAtDepth(depth);
        assert(std::isfinite(opacity) && opacity>=0 && opacity<=previous);
        assert(previous-opacity<.0002f);previous=opacity;forward.push_back(opacity);
        // The same curve can be reused with metres and an offset interval.
        assert(std::abs(OpacityAtDepth(400+depth*2400,400,2800)-opacity)<.000001f);
    }
    for(int i=10000;i>=0;--i) assert(OpacityAtDepth(i/10000.f)==forward[i]);
    for(int fps:{30,60,144}) for(int step:{1,31,997}) {
        // Different traversal speeds/order cannot change opacity at a position.
        for(int frame=0;frame<fps*4;++frame) {
            int sample=(frame*step)%10001;
            assert(OpacityAtDepth(sample/10000.f)==forward[sample]);
        }
    }
    assert(1-OpacityAtDepth(.001f)<.0000001f && OpacityAtDepth(.999f)<.0000001f);
    float nan=std::numeric_limits<float>::quiet_NaN(),inf=std::numeric_limits<float>::infinity();
    assert(OpacityAtDepth(nan)==1 && OpacityAtDepth(inf)==1);
    assert(OpacityAtDepth(.5f,1,0)==1 && OpacityAtDepth(.5f,1,1)==1);
    assert(OpacityAtDepth(.5f,nan,1)==1 && OpacityAtDepth(.5f,0,inf)==1);
    puts("PASS generic opacity: monotonic, bounded, smooth endpoints, reversible, no frame/time history, metre intervals, invalid inputs");

    Universe::IZone zone{{12000,-3000,7000},{20000,12000,30000}};
    FNebulaEffect field{&zone,1000};CameraField=&field;
    FClientGameobj planet;FSpaceCamera camera;
    // Native geometric depth and actual policy, including core culling: no
    // residual alpha when the enqueue gate flips to fully enclosed (>=1).
    for(float fog:{300.f,1000.f,4000.f}) for(int axis=0;axis<3;++axis) {
        field.FogDistance=fog;
        float const center[3]={zone.Center.x,zone.Center.y,zone.Center.z};
        float const radius[3]={zone.Axes.x,zone.Axes.y,zone.Axes.z};
        float last=1;
        for(int i=-10;i<=110;++i) {
            for(int k=0;k<3;++k) camera.Position[k]=center[k];
            camera.Position[axis]+=radius[axis]-fog*(i/100.f);
            float depth=field.ZoneExteriorFactor(camera.GetPosition());
            CameraEnclosure=depth>=1 ? 2 : depth>0 ? 1 : 0;
            float opacity=PlanetOpacity(&planet,&camera);
            assert(opacity<=last+.000001f && last-opacity<.02f);last=opacity;
            if(CameraEnclosure==2) assert(opacity==0);
            if(CameraEnclosure==0) assert(opacity==1);
            // Changing another camera cannot leave behind a temporal state.
            FSpaceCamera other;PlanetOpacity(&planet,&other);
            assert(PlanetOpacity(&planet,&camera)==opacity);
        }
    }
    // At half immersion a stationary camera remains at half opacity, even
    // though the legacy sun sample (FogDistance+FogNear) would be different.
    field.FogDistance=1000;camera.Position[0]=zone.Center.x+zone.Axes.x-500;
    camera.Position[1]=zone.Center.y;camera.Position[2]=zone.Center.z;CameraEnclosure=1;
    for(int i=0;i<10000;++i) assert(PlanetOpacity(&planet,&camera)==.5f);
    planet.Type=4;assert(PlanetOpacity(&planet,&camera)==1);planet.Type=1;
    assert(PlanetOpacity(&planet,&camera)==.5f);planet.ManagerKind=1;
    assert(PlanetOpacity(&planet,&camera)==1);planet.ManagerKind=2;
    planet.Field=&field;planet.Depth=.5f;assert(PlanetOpacity(&planet,&camera)==1);
    planet.Field=nullptr;planet.Depth=0;ReplacesFog=true;assert(PlanetOpacity(&planet,&camera)==1);
    ReplacesFog=false;CameraField=nullptr;assert(PlanetOpacity(&planet,&camera)==1);
    assert(PlanetOpacity(nullptr,&camera)==1 && PlanetOpacity(&planet,nullptr)==1);
    puts("PASS actual geometry + planet policy: three ellipsoid axes, three fog widths, zero opacity before native culling, current camera, stationary/retrace independence, planet/moon scope and local fog exemptions");
}
