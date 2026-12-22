#pragma once
#include "cargo_route_catalog.h"
#include "cargo_route_save.h"
#include <iomanip>
#include <sstream>
#include <set>

namespace CargoRoute {
struct Address {
    std::string system, object, root;
};
struct Shipment {
    unsigned box=0, stage=0, units=0;
    Operation operation=Operation::Pickup;
    std::string commodity;
    Address source, destination;
};
struct Trip {
    std::string route, issuer;
    unsigned revision=0;
    Outcome outcome=Outcome::Active;
    std::vector<Shipment> shipments;
};

// Sequence numbers are one-based positions in this player's journal.
struct History {
    std::vector<Trip> trips;

    void start(Config const& config) {
        trips.push_back({config.route.nickname,config.ports.front().object,config.route.revision});
    }
    void record(Config const& config,Catalog const& catalog,Box const& box,unsigned stage,Operation operation) {
        if(trips.empty())return;
        auto& trip=trips.back();
        for(auto const& entry:trip.shipments)
            if(entry.box==box.id && entry.operation==operation)return;

        auto address=[&](std::string const& terminal) {
            auto* port=config.port(terminal);
            auto it=catalog.points.find(port->object);
            return Address{port->system,port->object,it==catalog.points.end()?port->object:it->second.root};
        };
        Shipment entry;
        entry.box=box.id;entry.stage=stage;entry.units=box.units;
        entry.operation=operation;entry.commodity=box.commodity;
        entry.source=address(box.source);
        if(operation==Operation::Deliver)entry.destination=address(box.destination);
        trip.shipments.push_back(std::move(entry));
    }

    void append(std::string& snapshot) const {
        if(trips.empty())return;
        std::ostringstream out;
        out.imbue(std::locale::classic());
        out<<"\n[CargoHistory]\nhistory_version = 1\n";
        unsigned serial=0, count=0;
        for(auto const& trip:trips) {
            out<<"trip = "<<++serial<<' '<<trip.revision<<' '<<unsigned(trip.outcome)<<' '
               <<std::quoted(trip.route)<<' '<<std::quoted(trip.issuer)<<'\n';
            for(auto const& entry:trip.shipments) {
                out<<"shipment = "<<serial<<' '<<entry.box<<' '<<entry.stage<<' '<<unsigned(entry.operation)
                   <<' '<<entry.units<<' '<<std::quoted(entry.commodity)
                   <<' '<<std::quoted(entry.source.system)<<' '<<std::quoted(entry.source.object)
                   <<' '<<std::quoted(entry.source.root);
                if(entry.operation==Operation::Deliver)
                    out<<' '<<std::quoted(entry.destination.system)<<' '<<std::quoted(entry.destination.object)
                       <<' '<<std::quoted(entry.destination.root);
                out<<'\n';
                ++count;
            }
        }
        out<<"history_end = "<<serial<<' '<<count<<'\n';
        snapshot+=out.str();
    }
    bool read(std::string const& text) {
        std::istringstream input(text);
        input.imbue(std::locale::classic());
        std::string key, separator;
        unsigned version=0,count=0;
        if(!(input>>key) || key!="[CargoHistory]" || !(input>>key>>separator>>version) ||
           key!="history_version" || separator!="=" || version!=1)return false;
        History next;
        std::set<std::pair<unsigned,unsigned>> recorded;
        while(input>>key) {
            unsigned serial=0;
            if(!(input>>separator>>serial) || separator!="=" || !serial)return false;
            if(key=="trip") {
                Trip trip;
                unsigned status=0;
                if(!(input>>trip.revision>>status>>std::quoted(trip.route)>>std::quoted(trip.issuer)) ||
                   serial!=next.trips.size()+1 || status>unsigned(Outcome::Cancelled) ||
                   !trip.revision || trip.route.empty() || trip.issuer.empty())return false;
                if(!next.trips.empty() && next.trips.back().outcome==Outcome::Active)return false;
                trip.outcome=Outcome(status);
                next.trips.push_back(std::move(trip));
                recorded.clear();
            } else if(key=="shipment") {
                Shipment entry;
                unsigned operation=0;
                if(serial!=next.trips.size() || !(input>>entry.box>>entry.stage>>operation>>entry.units
                   >>std::quoted(entry.commodity)>>std::quoted(entry.source.system)
                   >>std::quoted(entry.source.object)>>std::quoted(entry.source.root)))return false;
                if(!entry.box || entry.box>128 || entry.stage>=32 || operation>unsigned(Operation::Deliver) ||
                   !entry.units || entry.units>1000000 || entry.commodity.empty() || entry.source.system.empty() ||
                   entry.source.object.empty() || entry.source.root.empty() ||
                   !recorded.emplace(entry.box,operation).second)return false;
                entry.operation=Operation(operation);
                auto& destination=entry.destination;
                if(entry.operation==Operation::Deliver &&
                   (!(input>>std::quoted(destination.system)>>std::quoted(destination.object)>>std::quoted(destination.root))
                    || destination.system.empty() || destination.object.empty() || destination.root.empty()))return false;
                next.trips.back().shipments.push_back(std::move(entry));
                ++count;
            } else if(key=="history_end") {
                unsigned expected=0;
                if(!(input>>expected) || serial!=next.trips.size() || expected!=count)return false;
                input>>std::ws;
                if(!input.eof())return false;
                trips=std::move(next.trips);
                return true;
            } else return false;
        }
        return false;
    }
};

inline bool saveSnapshot(State const& state,History& history,std::string& snapshot) {
    if(!save(state,snapshot) || snapshot.size()>=262144)return false;
    if(state.accepted && !history.trips.empty())history.trips.back().outcome=state.outcome;
    history.append(snapshot);
    return snapshot.size()<(std::numeric_limits<unsigned>::max)();
}

inline bool loadSnapshot(std::string const& snapshot,State& state,History& history) {
    auto start=snapshot.find("[CargoHistory]");
    State next;
    History journal;
    if(!load(snapshot.substr(0,start),next))return false;
    if(start!=std::string::npos) {
        if(!journal.read(snapshot.substr(start)))return false;
        auto const& trip=journal.trips.back();
        if(next.accepted && (trip.route!=next.route || trip.revision!=next.routeRevision ||
                             trip.outcome!=next.outcome))return false;
        if(!next.accepted && trip.outcome==Outcome::Active)return false;
    }
    state=std::move(next);
    history=std::move(journal);
    return true;
}
}
