#pragma once
#include "cargo_loading_bridge.h"

namespace SolarSatellite {
struct Guide {
    unsigned size = sizeof(Guide);
    unsigned selected = 0;
    unsigned short subTarget = 0;
    unsigned station = 0;
    unsigned mounted = 0;
    Transform pods[3];
    int focus = -1;
    CargoLoadingTest::Packet load;
    float scale = 1;
    bool cockpit = false;
    unsigned arrowCount = 0;
    Transform arrows[4];
    bool aiming = false;
    bool attached = false;
    Transform arrow;
    unsigned effect = 0;
    Transform flash;
};
using Update = void (__cdecl*)(unsigned, unsigned, unsigned short, float, Guide*);
}
