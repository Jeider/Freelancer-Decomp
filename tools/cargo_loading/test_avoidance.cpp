#include "cargo_avoidance.h"
#include <cassert>
#include <cstdio>

using namespace CargoAvoidance;

// Coordinates relative to the Bismarck docking ring.
static const V terminals[] = {
    {-150, 200, -500}, {-150, 200, 500}, {-150, -200, -500}, {-150, -200, 500}
};

static void fly(V start, V goal, double speed, double radius) {
    V position = start;
    V velocity = (goal - start) * (speed / (goal - start).length());
    double clearance = 1e6;
    int turns = 0;
    for (int tick = 0; tick < 1600; ++tick) {
        V delta = goal - position;
        if (delta.length() < speed * .15) break;
        Course course(delta, velocity);
        for (V terminal : terminals)
            course.addTerminal(terminal - position, radius);
        V heading = delta * (1 / delta.length());
        if (course.bypass(heading)) {
            assert(course.clear(heading));
            ++turns;
        }
        // 10 Hz steering with a delayed velocity response.
        velocity = velocity * .8 + heading * (speed * .2);
        position = position + velocity * .1;
        for (V terminal : terminals)
            clearance = (std::min)(clearance, (terminal - position).length() - radius);
    }
    std::printf("speed %.0f, radius %.0f, turns %d, terminal clearance %.1f, end distance %.1f\n",
                speed, radius, turns, clearance, (goal - position).length());
    assert(turns > 0 && (goal - position).length() < speed * .15);
    assert(clearance >= 320);
}

int main() {
    V heading;
    Course inbound({2000,0,0}, {80,0,0});
    inbound.addTerminal({700,360,0}, 25);
    assert(inbound.bypass(heading) && inbound.clear(heading));
    Course clear({2000,0,0}, {80,0,0});
    clear.addTerminal({700,400,0}, 25);
    clear.addTerminal({-200,0,0}, 25);
    clear.addTerminal({1600,0,0}, 25);
    assert(!clear.bypass(heading));
    Course dock({150,0,0}, {60,0,0});
    dock.addTerminal({300,0,0}, 25);
    assert(!dock.bypass(heading));
    Course loose({0,1400,0}, {0,80,0});
    loose.addContainer({0,650,0}, {}, 25);
    assert(loose.bypass(heading) && loose.clear(heading));
    Course moving({1000,0,0}, {100,0,0});
    moving.addContainer({600,300,0}, {0,-50,0}, 15);
    assert(moving.bypass(heading) && moving.clear(heading));
    Course leaving({1000,0,0}, {100,0,0});
    leaving.addContainer({600,300,0}, {0,50,0}, 15);
    assert(!leaving.bypass(heading));

    fly({-1600,200,-500}, {1500,200,-500}, 80, 14);
    fly({1500,0,500}, {-1600,0,500}, 100, 65);
    fly({-150,0,-2000}, {-150,0,2000}, 300, 30);
    fly({-600,0,2000}, {0,0,0}, 80, 25);
    fly({-600,0,-2000}, {0,350,0}, 80, 25);
    std::puts("PASS cargo terminal routes, dock, moving and loose containers");
}
