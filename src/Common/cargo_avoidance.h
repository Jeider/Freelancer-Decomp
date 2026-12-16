#pragma once
#include "cargo_loading_math.h"
#include <vector>

struct IObjRW;
struct IObjDB;
class Vector;

namespace CargoAvoidance {
using CargoLoadingMath::V;

constexpr double TerminalRadius = 350;
constexpr double ContainerRadius = 120;

struct Zone {
    V offset;
    V velocity;
    double radius;
};

struct Course {
    V destination; // Relative to the ship. Limit the sweep to this leg of the route.
    V velocity;
    double speed;
    double reach;
    std::vector<Zone> zones;

    Course(V goal, V motion) : destination(goal), velocity(motion) {
        speed = (std::max)(60., motion.length());
        reach = (std::min)(goal.length(), (std::max)(900., speed * 6));
    }

    void addTerminal(V offset, double shipRadius) {
        // A nearby dock point must stay reachable even if its approach overlaps a work area.
        double radius = (std::min)(TerminalRadius + shipRadius, (offset - destination).length());
        if (radius > 0 && offset.length() <= reach + radius)
            zones.push_back({offset, {}, radius});
    }

    void addContainer(V offset, V motion, double shipRadius) {
        double radius = ContainerRadius + shipRadius;
        if (offset.length() <= reach + radius + motion.length() * (reach / speed))
            zones.push_back({offset, motion, radius});
    }

    bool clear(V heading) const {
        for (auto const& zone : zones) {
            V relative = heading * speed - zone.velocity;
            double closing = zone.offset.dot(relative);
            if (closing <= 0) continue; // Allow a ship already inside to leave.
            double time = (std::min)(reach / speed, closing / relative.dot(relative));
            V nearest = zone.offset - relative * time;
            if (nearest.dot(nearest) < zone.radius * zone.radius) return false;
        }
        return true;
    }

    bool bypass(V& heading) const {
        if (zones.empty() || reach < 1) return false;
        V forward = destination * (1 / destination.length());
        if (clear(forward)) return false;

        // Check a whole heading against all terminals together. Prefer continuing
        // the current turn over switching sides at each pathfinder update.
        V axis = std::abs(forward.y) < .9 ? V{0, 1, 0} : V{1, 0, 0};
        V side = forward.cross(axis);
        side = side * (1 / side.length());
        V up = side.cross(forward);
        constexpr double pi = 3.141592653589793;
        V directions[12];
        for (int i = 0; i < 12; ++i) {
            double a = i * pi / 6;
            directions[i] = up * std::cos(a) + side * std::sin(a);
        }
        for (int degrees = 10; degrees <= 120; degrees += 10) {
            double turn = degrees * pi / 180;
            V along = forward * std::cos(turn);
            double across = std::sin(turn);
            bool found = false;
            double best = 0;
            for (V direction : directions) {
                V candidate = along + direction * across;
                double alignment = candidate.dot(velocity);
                if (found && alignment <= best + .001) continue;
                if (!clear(candidate)) continue;
                heading = candidate;
                best = alignment;
                found = true;
            }
            if (found) return true;
        }
        return false;
    }
};

bool FindBypass(IObjRW* ship, IObjDB* db, unsigned target, Vector const& goal, Vector& point);
}
