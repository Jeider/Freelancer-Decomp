#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

// Persistent contract data. Archetype IDs are stable; live object IDs/pointers are not stored.
namespace CargoRoute {
enum class Operation : unsigned { Pickup, Deliver };
enum class Location : unsigned { Pending, Source, Loose, Mounting, Carrier, Intake, Delivered, Lost };
enum class Outcome : unsigned { Active, Complete, Failed, Cancelled };

struct Pose {
    std::array<float, 3> position{};
    std::array<float, 9> rotation{1,0,0, 0,1,0, 0,0,1};
    std::array<float, 3> velocity{}, angularVelocity{};
};
struct Stage {
    std::string terminal;
    Operation operation = Operation::Pickup;
};
struct Lot {
    // shell is read only for compatibility with the first route prototype.
    // Physical containers now use Commodity::pod_appearance.
    std::string commodity, shell, source, destination;
    unsigned boxes = 0, units = 0;
    float mass = 100;
};
struct Route {
    std::string nickname, employer;
    unsigned revision = 1, capacity = 8;
    int reward = 0;
    std::vector<Stage> stages;
    std::vector<Lot> lots;

    // Slots freed at a delivery are available again on the next pickup.
    unsigned requiredSlots() const {
        unsigned peak = 0;
        std::vector<unsigned> aboard(stages.size());
        for (auto const& lot : lots) {
            bool loaded = false;
            for (size_t i = 0; i < stages.size(); ++i) {
                auto const& step = stages[i];
                if (step.operation == Operation::Pickup && step.terminal == lot.source) loaded = true;
                if (!loaded) continue;
                if (step.operation == Operation::Deliver && step.terminal == lot.destination) break;
                aboard[i] += lot.boxes;
                if (aboard[i] > peak) peak = aboard[i];
            }
        }
        return peak;
    }
};
struct OriginalPod {
    bool replaced = false;
    unsigned shell = 0, commodity = 0;
    unsigned units = 0;
    float shellHealth = 0, contentsHealth = 0;
};
struct Box {
    unsigned id = 0, units = 0;
    std::string commodity, shell, source, destination, sourceHardpoint;
    // shell is the legacy save slot. New records leave it empty; the commodity
    // owns the model. Loading an old save clears it after migrating its pods.
    float mass = 100, shellHealth = 1, contentsHealth = 1;
    Location location = Location::Pending;
    std::string system, carrier, hardpoint;
    unsigned appearance = 0;
    bool appearanceShip = false;
    Pose pose;
    unsigned bay = 0;
    float progress = 0;
    // Keep the distance-based anti-snap-back rule across saves.
    std::string returnCarrier;
    bool returnBlocked = false;
    OriginalPod original;
};
struct Equipment {
    unsigned archetype = 0;
    std::string hardpoint;
    unsigned count = 0;
    float health = 1;
    bool mounted = false;
};
struct Vehicle {
    std::string name, system;
    unsigned archetype = 0;
    Pose pose;
    float health = 1;
    bool driven = false, coupled = false;
    std::vector<Equipment> equipment;
    std::vector<std::pair<unsigned, float>> groups;
};
struct Fleet {
    std::vector<Vehicle> vehicles;
    bool deployed = false;
    bool inTransit = false;
    bool evacuating = false;
    std::string arrivalSystem;

    bool valid() const;
    void destroy(std::string const& name) {
        auto found = std::find_if(vehicles.begin(), vehicles.end(),
            [&](Vehicle const& v) { return v.name == name; });
        if (found != vehicles.end()) vehicles.erase(found);
        for (auto& vehicle : vehicles) vehicle.coupled = false;
        deployed = true;
        inTransit = false;
        arrivalSystem.clear();
        if (name == "train") evacuating = false;
    }
};
struct State {
    Fleet fleet;
    std::string shipyard;
    unsigned version = 1, instance = 0, routeRevision = 0, capacity = 0, stage = 0;
    std::string route, employer;
    int reward = 0;
    Outcome outcome = Outcome::Active;
    bool accepted = false, paid = false, cleanupPending = false;
    unsigned penalties = 0;
    std::vector<Stage> stages;
    std::vector<Box> boxes;
    std::string terminal, serviceCarrier;
    bool serviceActive = false, inspected = false, pickupGranted = false, deliveryGranted = false;
    unsigned heldBox = 0;
    bool magnetEnabled = false;
    unsigned flightControls = 0; // Legacy save slot; cargo service never changes flight controls.
    bool locomotiveLost = false;
    float returnRemaining = 0; // Legacy save slot; leaving a transport has no time limit.

    Box* find(unsigned id) {
        for (auto& box : boxes) if (box.id == id) return &box;
        return nullptr;
    }
    Box const* find(unsigned id) const {
        for (auto const& box : boxes) if (box.id == id) return &box;
        return nullptr;
    }
    Stage const* current() const { return stage < stages.size() ? &stages[stage] : nullptr; }
    bool valid() const;
    bool licensed() const { return instance && outcome == Outcome::Active; }
    bool begin(Route const& definition, unsigned contractId);
    bool openService(std::string const& port, std::string const& carrier);
    void closeService();
    bool grant(Operation operation);
    bool outstanding(Box const& box, Stage const& step) const;
    bool outstanding(Box const& box) const { return current() && outstanding(box, *current()); }
    unsigned remaining(Operation operation) const;
    Box* deliveryOrder(Box const& cargo);
    bool release(unsigned id);
    bool startMount(unsigned id, std::string const& carrier, std::string const& hardpoint);
    bool finishMount(unsigned id);
    bool startIntake(unsigned id, unsigned bay);
    bool finishIntake(unsigned id);
    bool lose(unsigned id);
    bool advance();
};

inline bool validPose(Pose const& pose) {
    for (auto const& values : {pose.position, pose.velocity, pose.angularVelocity})
        for (float value : values) if (!std::isfinite(value)) return false;
    for (float value : pose.rotation) if (!std::isfinite(value)) return false;
    for (unsigned row = 0; row < 3; ++row) {
        float length = 0;
        for (unsigned column = 0; column < 3; ++column) {
            float value = pose.rotation[row * 3 + column];
            length += value * value;
        }
        if (std::abs(length - 1) > .02f) return false;
        for (unsigned other = row + 1; other < 3; ++other) {
            float dot = 0;
            for (unsigned column = 0; column < 3; ++column)
                dot += pose.rotation[row * 3 + column] * pose.rotation[other * 3 + column];
            if (std::abs(dot) > .02f) return false;
        }
    }
    auto const& m = pose.rotation;
    float determinant = m[0]*(m[4]*m[8]-m[5]*m[7]) - m[1]*(m[3]*m[8]-m[5]*m[6]) + m[2]*(m[3]*m[7]-m[4]*m[6]);
    return std::abs(determinant - 1) < .02f;
}
inline bool Fleet::valid() const {
    if (vehicles.size() > 2 || (inTransit && arrivalSystem.empty())) return false;
    for (auto const& vehicle : vehicles) {
        if ((vehicle.name != "train" && vehicle.name != "wagon") ||
            (vehicle.name == "wagon" && vehicle.driven) || !vehicle.archetype || vehicle.system.empty() ||
            !validPose(vehicle.pose) || !std::isfinite(vehicle.health) || vehicle.health <= 0 || vehicle.health > 1 ||
            vehicle.equipment.size() > 256 || vehicle.groups.size() > 128) return false;
        for (auto const& item : vehicle.equipment)
            if (!item.archetype || !item.count || !std::isfinite(item.health) || item.health < 0 || item.health > 1) return false;
        for (auto const& group : vehicle.groups)
            if (!std::isfinite(group.second) || group.second < 0 || group.second > 1) return false;
        for (auto const& other : vehicles)
            if (&other != &vehicle && other.name == vehicle.name) return false;
    }
    return true;
}
inline bool State::valid() const {
    if (!fleet.valid()) return false;
    if (!instance) return (fleet.deployed || !fleet.vehicles.empty()) && stages.empty() && boxes.empty();
    if (!std::isfinite(returnRemaining) || returnRemaining < 0 || returnRemaining > 60) return false;
    if (version != 1 || route.empty() || employer.empty() || !routeRevision ||
        !capacity || capacity > 40 || reward < 0 || stages.empty() || stages.size() > 32 ||
        stage > stages.size() || boxes.empty() || boxes.size() > 128 ||
        unsigned(outcome) > unsigned(Outcome::Cancelled)) return false;
    if ((outcome == Outcome::Active && stage == stages.size()) ||
        (outcome == Outcome::Complete && stage != stages.size()) ||
        (paid && outcome != Outcome::Complete) ||
        (outcome == Outcome::Complete && !accepted)) return false;
    if ((serviceActive && (terminal.empty() || serviceCarrier.empty())) ||
        (inspected && !serviceActive) || ((pickupGranted || deliveryGranted) && !inspected)) return false;
    for (auto const& step : stages)
        if (step.terminal.empty() || unsigned(step.operation) > unsigned(Operation::Deliver)) return false;
    unsigned mounted = 0;
    for (auto const& box : boxes) {
        if (!box.id || !box.units || box.units > 1000000 || box.commodity.empty() ||
            box.source.empty() || box.destination.empty() ||
            !std::isfinite(box.mass) || box.mass <= 0 ||
            !std::isfinite(box.shellHealth) || box.shellHealth < 0 ||
            !std::isfinite(box.contentsHealth) || box.contentsHealth < 0 ||
            unsigned(box.location) > unsigned(Location::Lost) || !validPose(box.pose) ||
            !std::isfinite(box.progress) || box.progress < 0 || box.progress > 1 || box.bay >= 128 ||
            (box.location == Location::Intake && box.bay >= 12)) return false;
        if (box.location == Location::Carrier || box.location == Location::Mounting) {
            if (box.carrier.empty() || box.hardpoint.empty()) return false;
            ++mounted;
        }
        if (box.returnBlocked && box.returnCarrier.empty()) return false;
        if (box.location == Location::Source && box.sourceHardpoint.empty()) return false;
        if ((box.location == Location::Loose || box.location == Location::Mounting || box.location == Location::Intake) &&
            box.system.empty()) return false;
        if (box.original.replaced && (box.sourceHardpoint.empty() || !box.original.shell ||
            !box.original.commodity || !box.original.units ||
            !std::isfinite(box.original.shellHealth) || box.original.shellHealth < 0 ||
            !std::isfinite(box.original.contentsHealth) || box.original.contentsHealth < 0)) return false;
        bool pickup = false, delivery = false;
        for (auto const& step : stages) {
            if (step.operation == Operation::Pickup && step.terminal == box.source) pickup = true;
            if (pickup && step.operation == Operation::Deliver && step.terminal == box.destination) delivery = true;
        }
        if (!delivery) return false;
        for (auto const& other : boxes) {
            if (&box == &other) continue;
            if (box.id == other.id) return false;
            if ((box.location == Location::Carrier || box.location == Location::Mounting) &&
                (other.location == Location::Carrier || other.location == Location::Mounting) &&
                box.carrier == other.carrier && box.hardpoint == other.hardpoint) return false;
            if (box.location == Location::Intake && other.location == Location::Intake &&
                box.destination == other.destination && box.bay == other.bay) return false;
        }
    }
    if (mounted > capacity) return false;
    auto const* held = find(heldBox);
    return !heldBox || (held && held->location == Location::Loose && magnetEnabled);
}
inline bool State::begin(Route const& definition, unsigned contractId) {
    if (instance || !contractId) return false;
    State next;
    next.fleet = fleet;
    next.instance = contractId; next.route = definition.nickname; next.routeRevision = definition.revision;
    next.employer = definition.employer; next.capacity = definition.capacity; next.reward = definition.reward;
    next.stages = definition.stages;
    for (auto const& lot : definition.lots) {
        if (!lot.boxes || lot.boxes > next.capacity || next.boxes.size() + lot.boxes > 128) return false;
        for (unsigned i = 0; i < lot.boxes; ++i) {
            Box box;
            box.id = unsigned(next.boxes.size()) + 1;
            box.commodity = lot.commodity; box.source = lot.source;
            box.destination = lot.destination; box.units = lot.units; box.mass = lot.mass;
            next.boxes.push_back(box);
        }
    }
    if (!next.valid()) return false;
    *this = next;
    return true;
}
inline bool State::openService(std::string const& port, std::string const& carrier) {
    if (!current() || outcome != Outcome::Active || port != current()->terminal || carrier.empty()) return false;
    if (serviceActive && terminal == port && serviceCarrier == carrier) return true;
    closeService();
    terminal = port; serviceCarrier = carrier; serviceActive = true; inspected = true;
    return true;
}
inline void State::closeService() {
    serviceActive = inspected = pickupGranted = deliveryGranted = false;
    terminal.clear(); serviceCarrier.clear();
}
inline bool State::outstanding(Box const& box, Stage const& step) const {
    if (step.operation == Operation::Deliver)
        return box.destination == step.terminal && box.location != Location::Delivered;
    return box.source == step.terminal &&
        (box.location == Location::Pending || box.location == Location::Source ||
         box.location == Location::Loose || box.location == Location::Mounting);
}
inline unsigned State::remaining(Operation operation) const {
    if (!current() || current()->operation != operation) return 0;
    unsigned count = 0;
    for (auto const& box : boxes) if (outstanding(box)) ++count;
    return count;
}
// A stop orders goods by type and quantity. Two equal loads from the same
// shipment are interchangeable, even if they were mounted in a different order.
inline Box* State::deliveryOrder(Box const& cargo) {
    if (!current() || current()->operation != Operation::Deliver) return nullptr;
    for (auto& order : boxes) {
        if (order.destination != current()->terminal) continue;
        if (order.location != Location::Carrier && order.location != Location::Loose &&
            order.location != Location::Mounting) continue;
        if (order.source == cargo.source && order.commodity == cargo.commodity &&
            order.units == cargo.units) return &order;
    }
    return nullptr;
}
inline bool State::grant(Operation operation) {
    if (!accepted || !current() || outcome != Outcome::Active || !serviceActive || !inspected ||
        terminal != current()->terminal || current()->operation != operation) return false;
    if (operation == Operation::Pickup) pickupGranted = true;
    else deliveryGranted = true;
    return true;
}
inline bool State::release(unsigned id) {
    auto* box = find(id);
    if (!box || outcome != Outcome::Active || box->system.empty()) return false;
    if (box->location == Location::Source) {
        if (!serviceActive || !inspected || !pickupGranted || terminal != box->source) return false;
        box->returnCarrier = box->source;
    } else if (box->location == Location::Carrier) box->returnCarrier = box->carrier;
    else return false;
    box->location = Location::Loose; box->returnBlocked = true;
    box->carrier.clear(); box->hardpoint.clear(); box->progress = 0;
    return true;
}
inline bool State::startMount(unsigned id, std::string const& carrier, std::string const& hardpoint) {
    auto* box = find(id);
    if (!box || outcome != Outcome::Active || box->location != Location::Loose || carrier.empty() ||
        hardpoint.empty() || (box->returnBlocked && box->returnCarrier == carrier)) return false;
    unsigned count = 0;
    for (auto const& other : boxes) {
        if (other.location != Location::Carrier && other.location != Location::Mounting) continue;
        ++count;
        if (other.carrier == carrier && other.hardpoint == hardpoint) return false;
    }
    if (count >= capacity) return false;
    box->location = Location::Mounting; box->carrier = carrier; box->hardpoint = hardpoint; box->progress = 0;
    if (heldBox == id) heldBox = 0;
    return true;
}
inline bool State::finishMount(unsigned id) {
    auto* box = find(id);
    if (!box || box->location != Location::Mounting || outcome != Outcome::Active) return false;
    box->location = Location::Carrier; box->progress = 0;
    return true;
}
inline bool State::startIntake(unsigned id, unsigned bay) {
    auto* box = find(id);
    if (!box || bay >= 12 || box->location != Location::Loose || !serviceActive || !inspected || !deliveryGranted ||
        outcome != Outcome::Active || !current() || current()->operation != Operation::Deliver ||
        current()->terminal != terminal) return false;
    auto* order = deliveryOrder(*box);
    if (!order) return false;
    for (auto const& other : boxes)
        if (other.location == Location::Intake && other.destination == terminal && other.bay == bay) return false;
    // Commit only after the bay is free. The other load keeps the next stop's quota.
    if (order != box) std::swap(box->destination, order->destination);
    box->location = Location::Intake; box->bay = bay; box->progress = 0;
    if (heldBox == id) heldBox = 0;
    return true;
}
inline bool State::finishIntake(unsigned id) {
    auto* box = find(id);
    if (!box || box->location != Location::Intake || outcome != Outcome::Active) return false;
    box->location = Location::Delivered; box->progress = 1;
    return true;
}
inline bool State::lose(unsigned id) {
    auto* box = find(id);
    if (!box || outcome != Outcome::Active || box->location == Location::Delivered ||
        box->location == Location::Lost || box->location == Location::Pending) return false;
    box->location = Location::Lost;
    if (heldBox == id) heldBox = 0;
    outcome = Outcome::Failed; cleanupPending = true;
    closeService();
    return true;
}
inline bool State::advance() {
    if (!accepted || !current() || outcome != Outcome::Active || remaining(current()->operation)) return false;
    // Every box must have reached this step's stable endpoint, not merely disappeared.
    bool found = false;
    for (auto const& box : boxes) {
        if (current()->operation == Operation::Pickup && box.source == current()->terminal) {
            found = true; if (box.location != Location::Carrier) return false;
        }
        if (current()->operation == Operation::Deliver && box.destination == current()->terminal) {
            found = true; if (box.location != Location::Delivered) return false;
        }
    }
    if (!found) return false;
    ++stage;
    // Keep service active while the player returns to the train, but revoke cargo permissions.
    pickupGranted = deliveryGranted = false;
    if (stage == stages.size()) { outcome = Outcome::Complete; cleanupPending = true; }
    return true;
}
}
