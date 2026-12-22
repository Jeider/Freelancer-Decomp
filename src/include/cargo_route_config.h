#pragma once
#include "cargo_route_state.h"
#include "common_ini.h"

namespace CargoRoute {
struct TerminalSlot {
    std::string entry, bottom, hidden;
};
struct Port {
    std::string nickname, system, object, hardpoint, berthHardpoint;
    unsigned name = 0;
    std::array<float,3> position{}, berth{}, berthRotation{}, dispatch{}, intake{}, finish{}, lift{};
    std::array<float,3> half{12,8,15};
    std::vector<std::string> via;
    std::vector<std::string> sourceHardpoints;
    std::vector<TerminalSlot> terminalSlots;
    float sourceSpacing = 35, berthRange = 80, berthAngle = 20, berthSpeed = 5;
    float alignSeconds = 1.2f, travelSeconds = 5, liftSeconds = 1.5f;
    float intakeYaw = 90, baySpacing = 36;
    std::string voiceName;
    std::string serviceStart, serviceEnd;
    unsigned intakeHint = 0;
};
struct Config {
    Route route;
    std::string base, vehicle, trailer;
    unsigned title=0, description=0;
    unsigned cargoType=0, workType=0;
    bool retired=false;
    std::vector<Port> ports;
    Port const* port(std::string const& nickname) const {
        for(auto const& p:ports) if(p.nickname==nickname) return &p;
        return nullptr;
    }
    Port const* animatedService(State const& state) const {
        auto* step=state.current();
        if(!state.licensed() || !state.accepted || !step || state.fleet.inTransit)return nullptr;
        auto* site=port(step->terminal);
        if(!site || site->serviceStart.empty())return nullptr;
        // A captured box finishes its trip even if the player leaves Hail range.
        for(auto const& box:state.boxes)
            if(box.location==Location::Intake && box.destination==site->nickname)return site;
        if(!state.serviceActive || state.terminal!=site->nickname)return nullptr;
        if(state.pickupGranted || state.deliveryGranted)return site;
        // Keep the array folded between delivery and pickup at the same plant.
        if(state.stage && state.stages[state.stage-1].terminal==site->nickname)return site;
        return nullptr;
    }
    bool read(INI_Reader& in, bool catalog=false) {
        bool ended=false, started=false;
        auto vector=[&](std::array<float,3>& out) {
            for(unsigned i=0;i<3;++i) out[i]=float(in.get_value_float(i));
        };
        while(in.read_header()) {
            if(catalog && in.is_header("EndRoute")) {ended=true;break;}
            if(in.is_header("Route")) {
                if(started)return false;
                started=true;
            }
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
                else if(in.is_value("cargo_type")) cargoType=in.get_value_int(0);
                else if(in.is_value("work_type")) workType=in.get_value_int(0);
                else if(in.is_value("retired")) retired=in.get_value_int(0)!=0;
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
                    else if(in.is_value("via")) p.via.push_back(in.get_value_string());
                    else if(in.is_value("object")) p.object=in.get_value_string();
                    else if(in.is_value("hardpoint")) p.hardpoint=in.get_value_string();
                    else if(in.is_value("berth_hardpoint")) p.berthHardpoint=in.get_value_string();
                    else if(in.is_value("name")) p.name=in.get_value_int(0);
                    else if(in.is_value("voice_name")) p.voiceName=in.get_value_string();
                    else if(in.is_value("intake_hint")) p.intakeHint=in.get_value_int(0);
                    else if(in.is_value("service_animation")) {
                        p.serviceStart=in.get_value_string(0);
                        p.serviceEnd=in.get_value_string(1);
                        if(p.serviceStart.empty() || p.serviceEnd.empty() || p.serviceStart==p.serviceEnd ||
                           p.serviceStart.size()>=96 || p.serviceEnd.size()>=96)return false;
                    }
                    else if(in.is_value("position")) vector(p.position);
                    else if(in.is_value("berth")) vector(p.berth);
                    else if(in.is_value("berth_rotation")) vector(p.berthRotation);
                    else if(in.is_value("dispatch")) vector(p.dispatch);
                    else if(in.is_value("intake")) vector(p.intake);
                    else if(in.is_value("finish")) vector(p.finish);
                    else if(in.is_value("lift")) vector(p.lift);
                    else if(in.is_value("half")) vector(p.half);
                    else if(in.is_value("source_hardpoint")) p.sourceHardpoints.push_back(in.get_value_string());
                    else if(in.is_value("terminal_slot")) p.terminalSlots.push_back({
                        in.get_value_string(0), in.get_value_string(1), in.get_value_string(2)});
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
        if(catalog && (!ended || !started || route.requiredSlots()!=route.capacity))return false;
        if(base.empty() || (!catalog && vehicle.empty()) || !title || !description || !test.begin(route,1)) return false;
        size_t systems=0;
        std::string previous;
        for(auto const& step:route.stages) {
            auto* stop=port(step.terminal);
            if(!stop)return false;
            if(stop->system!=previous)systems+=1+stop->via.size();
            previous=stop->system;
        }
        if(systems>32)return false;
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
            if(!p.sourceHardpoints.empty()) {
                unsigned boxes=0;
                for(auto const& lot:route.lots) if(lot.source==p.nickname) boxes+=lot.boxes;
                // The miner has the same mounts for short and full shipments.
                if(!boxes || boxes>p.sourceHardpoints.size() || boxes>route.capacity)return false;
                for(auto const& hp:p.sourceHardpoints) {
                    if(hp.empty())return false;
                    for(auto const& other:p.sourceHardpoints)
                        if(&other!=&hp && _stricmp(hp.c_str(),other.c_str())==0)return false;
                }
            }
            if(p.terminalSlots.size()>12) return false;
            for(auto const& slot:p.terminalSlots) {
                if(slot.entry.empty() || slot.bottom.empty() || slot.hidden.empty()) return false;
                for(auto const& other:p.terminalSlots)
                    if(&other!=&slot && (other.entry==slot.entry || other.bottom==slot.bottom)) return false;
            }
            // A miner can receive through lanes and dispatch from mounted pods.
            if(!p.terminalSlots.empty() && p.sourceHardpoints.empty()) {
                unsigned boxes=0;
                for(auto const& lot:route.lots) if(lot.source==p.nickname) boxes+=lot.boxes;
                if(boxes>p.terminalSlots.size()) return false;
            }
        }
        return true;
    }
};
}
