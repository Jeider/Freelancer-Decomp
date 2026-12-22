#pragma once
#include "radar_frame.h"
#include "radar_wireframe_geometry.h"
#include <map>
#include <set>
#include <tuple>
#include <type_traits>

namespace RadarPassages
{
    inline bool Matches(char const* name, char const* prefix)
    {
        return name && prefix && *prefix && _strnicmp(name, prefix, std::strlen(prefix)) == 0;
    }

    // A horizontal section of the empty cells. Keep only the walls, in metres.
    struct Wall
    {
        bool alongX;
        float side, start, end;
    };

    struct Opening
    {
        float x, z;
        int direction;
    };

    struct Level
    {
        std::vector<Wall> walls;
        std::vector<Opening> openings;
    };

    struct Field
    {
        float pitch = 0;
        std::map<int, Level> levels;

        template<class Zone>
        bool Build(int cubeSize, Zone const& field, std::vector<Zone const*> const& passages)
        {
            levels.clear();
            if (cubeSize <= 0) return false;
            pitch = float(cubeSize);
            using Cell = std::tuple<int, int, int>;
            std::set<Cell> open;
            auto center = [cubeSize](int index) {
                // Same signed integer half-step as CAsteroidField::closest_cube_pos.
                float const half = float(cubeSize / 2 + cubeSize % 2);
                return index < 0 ? float(index + 1) * cubeSize - half : float(index) * cubeSize + half;
            };
            using Position = std::decay_t<decltype(field.GetPos())>;
            auto inside = [&](int x, int y, int z) {
                return field.GetImmersion({center(x),center(y),center(z)}) > .001;
            };

            // Only scan the selected exclusions. Limit work at load time if a
            // dense field with very small cubes has been enabled by mistake.
            int budget = 2000000;
            for (auto zone : passages)
            {
                auto const& p = zone->GetPos();
                float const r = zone->GetRadius();
                if (!std::isfinite(r) || r < 0 || r > 64 * pitch ||
                    !(std::abs(p.x) < 1.e8f && std::abs(p.y) < 1.e8f && std::abs(p.z) < 1.e8f))
                    return false;
                int const x0 = int(std::floor((p.x - r) / pitch)), x1 = int(std::floor((p.x + r) / pitch));
                int const y0 = int(std::floor((p.y - r) / pitch)), y1 = int(std::floor((p.y + r) / pitch));
                int const z0 = int(std::floor((p.z - r) / pitch)), z1 = int(std::floor((p.z + r) / pitch));
                for (int y = y0; y <= y1; ++y)
                    for (int z = z0; z <= z1; ++z)
                        for (int x = x0; x <= x1; ++x)
                        {
                            if (--budget < 0) return false;
                            Position const point{center(x),center(y),center(z)};
                            if (zone->GetImmersion(point) != 0 && field.GetImmersion(point) > .001)
                                open.emplace(x,y,z);
                        }
            }

            // Sort each run by its free axis. Opposite wall normals must not
            // join at a diagonal corner. Leave openings into space uncapped.
            using Edge = std::tuple<int, bool, int, int, int>;
            std::set<Edge> edges;
            for (auto const& [x,y,z] : open)
            {
                for (int d : {-1,1})
                {
                    if (!open.count({x+d,y,z}) && inside(x+d,y,z))
                        edges.emplace(y, false, d, x + (d>0), z);
                    if (!open.count({x,y,z+d}) && inside(x,y,z+d))
                        edges.emplace(y, true, d, z + (d>0), x);
                }

                // A shaft or a narrow side passage on the next level can look
                // like a dead end here. Require a face-connected vertical step.
                for (int dy : {-1,1})
                {
                    int const next = y + dy;
                    if (!open.count({x,next,z})) continue;
                    bool const acrossX = open.count({x-1,next,z}) || open.count({x+1,next,z});
                    bool const acrossZ = open.count({x,next,z-1}) || open.count({x,next,z+1});
                    auto& hints = levels[y].openings;
                    if (!acrossX && !acrossZ)
                        hints.push_back({center(x),center(z),dy});
                    for (int d : {-1,1})
                    {
                        if (!open.count({x+d,y,z}) && open.count({x+d,next,z}) &&
                            !open.count({x+d,next,z-1}) && !open.count({x+d,next,z+1}))
                            hints.push_back({center(x)+d*pitch*.5f,center(z),dy});
                        if (!open.count({x,y,z+d}) && open.count({x,next,z+d}) &&
                            !open.count({x-1,next,z+d}) && !open.count({x+1,next,z+d}))
                            hints.push_back({center(x),center(z)+d*pitch*.5f,dy});
                    }
                }
            }
            int lastDirection = 0;
            for (auto const& [y,alongX,d,side,start] : edges)
            {
                auto& walls = levels[y].walls;
                if (!walls.empty() && d == lastDirection && walls.back().alongX == alongX &&
                    walls.back().side == side * pitch && walls.back().end == start * pitch)
                    walls.back().end = (start + 1) * pitch;
                else
                    walls.push_back({alongX, side * pitch, start * pitch, (start + 1) * pitch});
                lastDirection = d;
            }
            return !levels.empty();
        }

        template<class DrawLine>
        void Draw(RadarProjection::Vec3 player, float const rotation[3][3], float range,
                  RadarProjection::Layout const& layout, float opacity, DrawLine draw) const
        {
            if (!(range > 0) || !std::isfinite(range) || levels.empty()) return;
            static constexpr float identity[] = {1,0,0, 0,1,0, 0,0,1, 0,0,0};
            auto project = [&](float x, float z) {
                return RadarWireframe::Project({x,player.y,z},identity,player,rotation,range,layout);
            };
            for (auto const& [level,slice] : levels)
            {
                // Cross-fade just at a floor change. Project the section through
                // the ship so a long straight corridor stays centred in either view.
                float const distance = std::abs(player.y / pitch - (level + .5f));
                if (distance >= .6f) continue;
                float const alpha = opacity * (std::min)(1.f, (.6f - distance) * 5.f);
                for (auto const& wall : slice.walls)
                {
                    float const offset = wall.side - (wall.alongX ? player.z : player.x);
                    if (std::abs(offset) >= range) continue;
                    float const reach = std::sqrt(range*range - offset*offset);
                    float const origin = wall.alongX ? player.x : player.z;
                    float const start = (std::max)(wall.start, origin - reach);
                    float const end = (std::min)(wall.end, origin + reach);
                    if (end <= start) continue;
                    auto a = wall.alongX ? project(start,wall.side) : project(wall.side,start);
                    auto b = wall.alongX ? project(end,wall.side) : project(wall.side,end);
                    if (!RadarSymbols::ClipToDish(layout,a.x,a.y,b.x,b.y)) continue;
                    draw(a.x,a.y,b.x,b.y,RadarFrame::Color(0x062536,alpha*.8f),3.f);
                    draw(a.x,a.y,b.x,b.y,RadarFrame::Color(0x66e0f6,alpha*.96f),1.8f);
                }
                for (auto const& hint : slice.openings)
                {
                    if (std::hypot(hint.x-player.x,hint.z-player.z) >= range) continue;
                    auto const p = project(hint.x,hint.z);
                    float const s = (std::max)(3.f, layout.radius * .02f);
                    for (int side : {-1,1})
                    {
                        float x=p.x+side*s, y=p.y-hint.direction*s, a=p.x, b=p.y-hint.direction*s*2;
                        if (RadarSymbols::ClipToDish(layout,x,y,a,b))
                            draw(x,y,a,b,RadarFrame::Color(0xc0f9ff,alpha),1.7f);
                    }
                }
            }
        }
    };

    // The client field registry owns the lifetime. No live zone or mesh handles.
    extern std::vector<Field> Fields;
}
