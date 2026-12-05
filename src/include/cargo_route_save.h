#pragma once
#include "cargo_route_state.h"
#include <iomanip>
#include <limits>
#include <locale>
#include <map>
#include <set>
#include <sstream>

namespace CargoRoute {
inline void writePose(std::ostream& out, Pose const& pose) {
    for (float value : pose.position) out << ' ' << value;
    for (float value : pose.rotation) out << ' ' << value;
    for (float value : pose.velocity) out << ' ' << value;
    for (float value : pose.angularVelocity) out << ' ' << value;
}
inline void readPose(std::istream& in, Pose& pose) {
    for (float& value : pose.position) in >> value;
    for (float& value : pose.rotation) in >> value;
    for (float& value : pose.velocity) in >> value;
    for (float& value : pose.angularVelocity) in >> value;
}
inline bool save(State const& state, std::string& result) {
    if (!state.valid()) return false;
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out << std::setprecision(std::numeric_limits<float>::max_digits10);
    out << "\n[CargoRouteSave]\nversion = " << state.version;
    out << "\ncontract = " << state.instance << ' ' << state.routeRevision << ' ' << state.capacity << ' '
        << state.stage << ' ' << unsigned(state.outcome) << ' ' << state.reward << ' ' << state.paid << ' '
        << state.penalties << ' ' << state.cleanupPending << ' ' << state.accepted << ' ' << std::quoted(state.route) << ' ' << std::quoted(state.employer);
    out << "\nservice = " << state.serviceActive << ' ' << state.inspected << ' ' << state.pickupGranted << ' '
        << state.deliveryGranted << ' ' << std::quoted(state.terminal) << ' ' << std::quoted(state.serviceCarrier);
    out << "\ncontrol = " << state.magnetEnabled << ' ' << state.heldBox << ' ' << state.inTransit << ' '
        << state.flightControls << ' ' << state.locomotiveLost << ' ' << state.returnRemaining << ' ' << std::quoted(state.arrivalSystem);
    for (auto const& stage : state.stages)
        out << "\nstep = " << unsigned(stage.operation) << ' ' << std::quoted(stage.terminal);
    for (auto const& box : state.boxes) {
        out << "\nbox = " << box.id << ' ' << unsigned(box.location) << ' ' << box.units << ' ' << box.mass << ' '
            << box.shellHealth << ' ' << box.contentsHealth << ' ' << std::quoted(box.shell) << ' '
            << std::quoted(box.commodity) << ' ' << std::quoted(box.source) << ' ' << std::quoted(box.destination);
        out << "\nplace = " << box.id << ' ' << box.bay << ' ' << box.progress << ' ' << box.returnBlocked << ' '
            << std::quoted(box.sourceHardpoint) << ' ' << std::quoted(box.system) << ' ' << std::quoted(box.carrier) << ' '
            << std::quoted(box.hardpoint) << ' ' << box.appearance << ' ' << box.appearanceShip << ' ' << std::quoted(box.returnCarrier);
        out << "\npose = " << box.id;
        writePose(out, box.pose);
        auto const& original = box.original;
        out << "\noriginal = " << box.id << ' ' << original.replaced << ' ' << original.units << ' '
            << original.shellHealth << ' ' << original.contentsHealth << ' ' << original.shell << ' ' << original.commodity;
    }
    for (auto const& vehicle : state.vehicles) {
        out << "\nvehicle = " << std::quoted(vehicle.name) << ' ' << vehicle.archetype << ' '
            << std::quoted(vehicle.system) << ' ' << vehicle.health << ' ' << vehicle.driven << ' ' << vehicle.coupled;
        writePose(out, vehicle.pose);
        for (auto const& item : vehicle.equipment)
            out << "\nequipment = " << std::quoted(vehicle.name) << ' ' << item.archetype << ' '
                << std::quoted(item.hardpoint) << ' ' << item.count << ' ' << item.health << ' ' << item.mounted;
        for (auto const& group : vehicle.groups)
            out << "\ngroup = " << std::quoted(vehicle.name) << ' ' << group.first << ' ' << group.second;
    }
    out << "\nend = " << state.boxes.size() << ' ' << state.stages.size() << ' ' << state.vehicles.size() << '\n';
    result = out.str();
    return true;
}

// Transactional read: a truncated or unsupported record leaves the caller unchanged.
inline bool load(std::string const& text, State& result) {
    if (text.size() > 262144) return false;
    State next;
    std::istringstream input(text);
    input.imbue(std::locale::classic());
    std::string line;
    bool section = false, ended = false;
    std::set<std::string> single;
    std::map<unsigned, unsigned> fields;
    while (std::getline(input, line)) {
        if (line.empty() || line == "\r") continue;
        if (line.back() == '\r') line.pop_back();
        if (line == "[CargoRouteSave]") {
            if (section) return false;
            section = true; continue;
        }
        if (!section) continue;
        if (line[0] == '[') break;
        auto equal = line.find('=');
        if (equal == std::string::npos || ended) return false;
        std::string key = line.substr(0, equal);
        while (!key.empty() && key.back() == ' ') key.pop_back();
        std::istringstream value(line.substr(equal + 1));
        value.imbue(std::locale::classic());
        if (key == "version" || key == "contract" || key == "service" || key == "control" || key == "end")
            if (!single.insert(key).second) return false;
        if (key == "version") value >> next.version;
        else if (key == "contract") {
            unsigned outcome = 0;
            value >> next.instance >> next.routeRevision >> next.capacity >> next.stage >> outcome >> next.reward >> next.paid
                >> next.penalties >> next.cleanupPending >> next.accepted >> std::quoted(next.route) >> std::quoted(next.employer);
            next.outcome = Outcome(outcome);
        } else if (key == "service") {
            value >> next.serviceActive >> next.inspected >> next.pickupGranted >> next.deliveryGranted
                >> std::quoted(next.terminal) >> std::quoted(next.serviceCarrier);
        } else if (key == "control") {
            value >> next.magnetEnabled >> next.heldBox >> next.inTransit >> next.flightControls >> next.locomotiveLost >> next.returnRemaining >> std::quoted(next.arrivalSystem);
        } else if (key == "step") {
            Stage stage; unsigned operation = 0;
            value >> operation >> std::quoted(stage.terminal); stage.operation = Operation(operation);
            if (next.stages.size() >= 32) return false;
            next.stages.push_back(stage);
        } else if (key == "box") {
            Box box; unsigned location = 0;
            value >> box.id >> location >> box.units >> box.mass >> box.shellHealth >> box.contentsHealth
                >> std::quoted(box.shell) >> std::quoted(box.commodity) >> std::quoted(box.source) >> std::quoted(box.destination);
            box.location = Location(location);
            if (next.boxes.size() >= 128 || next.find(box.id)) return false;
            next.boxes.push_back(box);
        } else if (key == "place" || key == "pose" || key == "original") {
            unsigned id = 0; value >> id;
            auto* box = next.find(id); if (!box) return false;
            unsigned flag = key == "place" ? 1u : key == "pose" ? 2u : 4u;
            if (fields[id] & flag) return false;
            fields[id] |= flag;
            if (key == "place")
                value >> box->bay >> box->progress >> box->returnBlocked >> std::quoted(box->sourceHardpoint)
                    >> std::quoted(box->system) >> std::quoted(box->carrier) >> std::quoted(box->hardpoint)
                    >> box->appearance >> box->appearanceShip >> std::quoted(box->returnCarrier);
            else if (key == "pose") readPose(value, box->pose);
            else {
                auto& original = box->original;
                value >> original.replaced >> original.units >> original.shellHealth >> original.contentsHealth
                    >> original.shell >> original.commodity;
            }
        } else if (key == "vehicle") {
            Vehicle vehicle;
            value >> std::quoted(vehicle.name) >> vehicle.archetype >> std::quoted(vehicle.system)
                >> vehicle.health >> vehicle.driven >> vehicle.coupled;
            readPose(value, vehicle.pose);
            if (next.vehicles.size() >= 2) return false;
            next.vehicles.push_back(vehicle);
        } else if (key == "equipment" || key == "group") {
            std::string name; value >> std::quoted(name);
            auto vehicle = std::find_if(next.vehicles.begin(), next.vehicles.end(),
                [&](Vehicle const& v) { return v.name == name; });
            if (vehicle == next.vehicles.end()) return false;
            if (key == "equipment") {
                Equipment item;
                value >> item.archetype >> std::quoted(item.hardpoint) >> item.count >> item.health >> item.mounted;
                if (vehicle->equipment.size() >= 256) return false;
                vehicle->equipment.push_back(item);
            } else {
                std::pair<unsigned, float> group;
                value >> group.first >> group.second;
                if (vehicle->groups.size() >= 128) return false;
                vehicle->groups.push_back(group);
            }
        } else if (key == "end") {
            unsigned boxes = 0, stages = 0, vehicles = 0;
            value >> boxes >> stages >> vehicles;
            if (boxes != next.boxes.size() || stages != next.stages.size() || vehicles != next.vehicles.size()) return false;
            ended = true;
        } else return false;
        if (!value) return false;
        value >> std::ws;
        if (!value.eof()) return false;
    }
    if (!section || !ended || single.size() != 5 || !next.valid()) return false;
    for (auto const& box : next.boxes) if (fields[box.id] != 7) return false;
    next.returnRemaining = 0; // Do not resume the disabled evacuation countdown.
    result = next;
    return true;
}
}
