#include "cargo_route_history.h"
#include <cassert>
#include <cstdio>

using namespace CargoRoute;

static void simulate(Config const& offer,Catalog const& catalog) {
    State state;
    History history;
    assert(state.begin(offer.route,1));
    state.accepted=true;
    history.start(offer);
    unsigned aboard=0, peak=0;
    while(state.current()) {
        auto step=*state.current();
        auto const& port=*offer.port(step.terminal);
        assert(state.openService(step.terminal,"train") && state.grant(step.operation));
        for(auto& box:state.boxes) {
            if(step.operation==Operation::Pickup && box.source==step.terminal) {
                box.location=Location::Source;
                box.system=port.system;
                box.sourceHardpoint="HpCargo"+std::to_string(box.id);
                assert(state.release(box.id));
                assert(state.startMount(box.id,"train",box.sourceHardpoint));
                assert(state.finishMount(box.id));
                peak=std::max(peak,++aboard);
            }
            if(step.operation==Operation::Deliver && box.destination==step.terminal) {
                box.system=port.system;
                assert(state.release(box.id));
                assert(state.startIntake(box.id,0));
                assert(state.finishIntake(box.id));
                history.record(offer,catalog,box,state.stage,Operation::Deliver);
                assert(!state.finishIntake(box.id));
                --aboard;
            }
        }
        assert(state.advance());
        if(step.operation==Operation::Pickup)for(auto const& box:state.boxes)if(box.source==step.terminal) {
            history.record(offer,catalog,box,state.stage-1,Operation::Pickup);
            history.record(offer,catalog,box,state.stage-1,Operation::Pickup);
        }
        std::string text;
        assert(saveSnapshot(state,history,text));
        assert(loadSnapshot(text,state,history));
    }
    assert(state.outcome==Outcome::Complete && aboard==0 && peak==offer.route.capacity);
    auto const& trip=history.trips.back();
    assert(trip.outcome==Outcome::Complete && trip.shipments.size()==state.boxes.size()*2);
    for(auto const& e:trip.shipments) {
        assert(e.source.root==catalog.points.at(e.source.object).root);
        assert(e.units==state.find(e.box)->units && e.commodity==state.find(e.box)->commodity);
        if(e.operation==Operation::Deliver)assert(e.destination.root==catalog.points.at(e.destination.object).root);
        else assert(e.destination.object.empty());
    }
    static bool stress=true;
    if(stress && peak==40) {
        stress=false;
        auto copy=trip;
        for(int i=0;i<100;++i)history.trips.push_back(copy);
        std::string text;
        assert(saveSnapshot(state,history,text) && text.size()>262144);
        assert(loadSnapshot(text,state,history) && history.trips.size()==101);
        assert(!loadSnapshot(text.substr(0,text.find("history_end")),state,history));
        assert(history.trips.size()==101);
        assert(loadSnapshot(text.substr(0,text.find("[CargoHistory]")),state,history) && history.trips.empty());
    }
}

int main(int argc,char** argv) {
    assert(argc==2);
    INI_Reader reader;
    assert(reader.open(argv[1],false));
    Catalog catalog;
    assert(catalog.read(reader));
    assert(!catalog.boards.empty());
    for(auto const& board:catalog.boards) {
        assert(catalog.first(board.first));
        for(auto const& offer:board.second) {
            assert(catalog.find(offer.route.nickname,offer.route.revision)==&offer);
            assert(!catalog.find(offer.route.nickname,offer.route.revision+1));
            simulate(offer,catalog);
        }
    }
    std::printf("Native catalog: %zu boards, %zu completed routes, %zu points\n",
        catalog.boards.size(),catalog.index.size(),catalog.points.size());
}
