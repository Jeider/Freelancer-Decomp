#pragma once
#include "cargo_route_state.h"
#include "common_ini.h"

namespace CargoRoute {
struct Port {
    std::string nickname, system, object, hardpoint;
    unsigned name = 0;
    std::array<float,3> position{}, berth{}, berthRotation{}, dispatch{}, intake{}, finish{}, lift{};
    std::array<float,3> half{12,8,15};
    std::vector<std::string> sourceHardpoints;
    float sourceSpacing = 35, berthRange = 80, berthAngle = 20, berthSpeed = 5;
    float alignSeconds = 1.2f, travelSeconds = 5, liftSeconds = 1.5f;
    float intakeYaw = 90, baySpacing = 36;
};
struct Config {
    Route route;
    std::string base, vehicle, trailer;
    unsigned title=0, description=0;
    std::vector<Port> ports;
    Port const* port(std::string const& nickname) const {
        for(auto const& p:ports) if(p.nickname==nickname) return &p;
        return nullptr;
    }
    bool read(INI_Reader& in) {
        auto vector=[&](std::array<float,3>& out) {
            for(unsigned i=0;i<3;++i) out[i]=float(in.get_value_float(i));
        };
        while(in.read_header()) {
            if(in.is_header("Route")) while(in.read_value()) {
                if(in.is_value("nickname")) route.nickname=in.get_value_string();
                else if(in.is_value("revision")) route.revision=in.get_value_int(0);
                else if(in.is_value("employer")) route.employer=in.get_value_string();
                else if(in.is_value("base")) base=in.get_value_string();
                else if(in.is_value("vehicle")) vehicle=in.get_value_string();
                else if(in.is_value("trailer")) trailer=in.get_value_string();
                else if(in.is_value("capacity")) route.capacity=in.get_value_int(0);
                else if(in.is_value("reward")) route.reward=in.get_value_int(0);
                else if(in.is_value("title")) title=in.get_value_int(0);
                else if(in.is_value("description")) description=in.get_value_int(0);
                else if(in.is_value("step")) route.stages.push_back({in.get_value_string(1),Operation(in.get_value_int(0))});
            } else if(in.is_header("Lot")) {
                Lot lot;
                while(in.read_value()) {
                    if(in.is_value("commodity")) lot.commodity=in.get_value_string();
                    else if(in.is_value("shell")) lot.shell=in.get_value_string();
                    else if(in.is_value("source")) lot.source=in.get_value_string();
                    else if(in.is_value("destination")) lot.destination=in.get_value_string();
                    else if(in.is_value("boxes")) lot.boxes=in.get_value_int(0);
                    else if(in.is_value("units")) lot.units=in.get_value_int(0);
                    else if(in.is_value("mass")) lot.mass=float(in.get_value_float(0));
                }
                route.lots.push_back(lot);
            } else if(in.is_header("Port")) {
                Port p;
                while(in.read_value()) {
                    if(in.is_value("nickname")) p.nickname=in.get_value_string();
                    else if(in.is_value("system")) p.system=in.get_value_string();
                    else if(in.is_value("object")) p.object=in.get_value_string();
                    else if(in.is_value("hardpoint")) p.hardpoint=in.get_value_string();
                    else if(in.is_value("name")) p.name=in.get_value_int(0);
                    else if(in.is_value("position")) vector(p.position);
                    else if(in.is_value("berth")) vector(p.berth);
                    else if(in.is_value("berth_rotation")) vector(p.berthRotation);
                    else if(in.is_value("dispatch")) vector(p.dispatch);
                    else if(in.is_value("intake")) vector(p.intake);
                    else if(in.is_value("finish")) vector(p.finish);
                    else if(in.is_value("lift")) vector(p.lift);
                    else if(in.is_value("half")) vector(p.half);
                    else if(in.is_value("source_hardpoint")) p.sourceHardpoints.push_back(in.get_value_string());
                    else if(in.is_value("berth_range")) p.berthRange=float(in.get_value_float(0));
                    else if(in.is_value("berth_angle")) p.berthAngle=float(in.get_value_float(0));
                    else if(in.is_value("berth_speed")) p.berthSpeed=float(in.get_value_float(0));
                    else if(in.is_value("source_spacing")) p.sourceSpacing=float(in.get_value_float(0));
                    else if(in.is_value("bay_spacing")) p.baySpacing=float(in.get_value_float(0));
                    else if(in.is_value("intake_yaw")) p.intakeYaw=float(in.get_value_float(0));
                    else if(in.is_value("align_seconds")) p.alignSeconds=float(in.get_value_float(0));
                    else if(in.is_value("travel_seconds")) p.travelSeconds=float(in.get_value_float(0));
                    else if(in.is_value("lift_seconds")) p.liftSeconds=float(in.get_value_float(0));
                }
                ports.push_back(p);
            }
        }
        State test;
        if(base.empty() || vehicle.empty() || trailer.empty() || !title || !description || !test.begin(route,1)) return false;
        for(auto const& step:route.stages) if(!port(step.terminal)) return false;
        for(auto const& p:ports) {
            for(auto const& other:ports) if(&other!=&p && (other.nickname==p.nickname || other.object==p.object)) return false;
            for(float value:{p.sourceSpacing,p.berthRange,p.berthAngle,p.berthSpeed,p.baySpacing,p.intakeYaw,
                p.alignSeconds,p.travelSeconds,p.liftSeconds}) if(!std::isfinite(value)) return false;
            if(p.nickname.empty() || p.object.empty() || p.system.empty() || p.berthRange<=0 || p.berthRange>200 ||
                p.berthAngle<=0 || p.berthAngle>45 || p.berthSpeed<=0 || p.berthSpeed>20 ||
                p.sourceSpacing<=0 || p.baySpacing<=0 || p.alignSeconds<=0 || p.travelSeconds<=0 || p.liftSeconds<=0) return false;
            for(auto const& values:{p.position,p.berth,p.berthRotation,p.dispatch,p.intake,p.finish,p.lift,p.half})
                for(float value:values) if(!std::isfinite(value)) return false;
            for(float extent:p.half) if(extent<=0) return false;
        }
        return true;
    }
};
}
