#pragma once
#include "radar_symbols.h"
#include "../../include/mission_radar.h"

namespace RadarDanger
{
    // Keep the scanner's own detection limit, including interference. A contact
    // at its edge projects partway across a larger mission display.
    inline float ScanRange(float scanner, float display, RadarProjection::Layout& layout)
    {
        if (!std::isfinite(scanner) || scanner <= 0 || display <= 0) return 0;
        if (scanner >= display) return display;
        layout.radius *= scanner / display;
        return scanner;
    }

    struct Zone
    {
        RadarProjection::Contact point;
        unsigned id, color;
        float radius;
    };

    inline bool Project(MissionRadar::Contact const& contact, RadarProjection::Vec3 origin,
                        float const rotation[3][3], float range, RadarProjection::Layout const& layout, Zone& zone)
    {
        if (!RadarProjection::Project({contact.x,contact.y,contact.z},origin,rotation,range,layout,
                                      zone.point)) return false;
        zone.id = contact.id;
        float const distance = std::sqrt(zone.point.distanceSquared);
        zone.color = distance <= contact.danger ? 0xff4438u :
                     distance <= contact.warning ? 0xffb335u : 0xe0f6ffu;
        // A detector is a sphere centred on the ship, including when flying above the player.
        zone.radius = float(double(contact.danger) * layout.radius / range);
        return true;
    }

    template<class DrawLine>
    void Emit(Zone const& zone, RadarProjection::Layout const& layout, float opacity, DrawLine draw)
    {
        float const r = zone.radius;
        if (!std::isfinite(r) || r <= 0) return;
        auto clipped = [&](float ax,float ay,float bx,float by,unsigned color,float width) {
            // In oblique view the sphere may rise above or descend below the radar plane.
            if (layout.topDown)
            {
                if (!RadarSymbols::ClipToDish(layout,ax,ay,bx,by)) return;
            }
            else if (!RadarSymbols::Clip(layout,ax,ay,bx,by)) return;
            draw(ax,ay,bx,by,color,width);
        };
        RadarSymbols::PlanetSilhouette(zone.point,r,layout,RadarFrame::Color(0xff372cu,opacity*.21f),
                                      RadarFrame::Color(0xff6452u,opacity*.95f),clipped);
        if (layout.topDown || r < 8.f) return;

        // A faint back half and brighter front half give the globe depth.
        float const x = zone.point.x, y = zone.point.tipY;
        unsigned const front = RadarFrame::Color(0xff7361u,opacity*.64f);
        unsigned const back = RadarFrame::Color(0xff6452u,opacity*.23f);
        float ax = r, ay = 0;
        for (int i=1; i<=32; ++i)
        {
            float const angle = i * (6.28318530718f/32);
            float const bx = r*std::cos(angle), by = r*std::sin(angle);
            clipped(x+ax,y+ay*layout.ellipse,x+bx,y+by*layout.ellipse,ay+by>0 ? front : back,1.f);
            clipped(x+ax*.48f,y+ay,x+bx*.48f,y+by,ax+bx>0 ? front : back,1.f);
            ax = bx;
            ay = by;
        }
    }
}
