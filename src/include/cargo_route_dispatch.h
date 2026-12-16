#pragma once
#include "cargo_route_bridge.h"

namespace CargoRoute {
// The order follows CARGO_DISPATCH in Pythonlancer's text/static.py.
enum class Cue {
    None, Collect, Deliver, License, RequestPickup, RequestDelivery,
    Leave, Board, Wrong, Paid, Failed, Load, Unload, Destination, Count
};
struct RadioTemplate {
    unsigned first;
    char const* code;
};
constexpr RadioTemplate RadioTemplates[] = {
    {0, nullptr},
    {239330, "cr_collect"},
    {239340, "cr_deliver"},
    {239350, "cr_license"},
    {239360, "cr_request_pickup"},
    {239370, "cr_request_delivery"},
    {239380, "cr_leave"},
    {239390, "cr_board"},
    {239400, "cr_wrong"},
    {239410, "cr_paid"},
    {239420, "cr_failed"},
    {239430, "cr_magnet"},
    {239440, "cr_unload"},
    {239470, "cr_destination"},
};
static_assert(sizeof(RadioTemplates)/sizeof(RadioTemplates[0])==unsigned(Cue::Count));

// Re-evaluate the current step after each message instead of queuing stale instructions.
struct Dispatcher {
    unsigned stage=~0u;
    bool licensed=false, briefed=false, board=false, hailed=false;
    bool wasGranted=false, leave=false, handling=false, rejected=false;
    bool destinationAnnounced=false, magnetExplained=false;
    float wait=2.f;
    unsigned variants[unsigned(Cue::Count)]{};

    unsigned variant(Cue cue,unsigned seed) {
        auto& current=variants[unsigned(cue)];
        if(!current)current=seed%10+1;
        else current=current%10+1;
        return current;
    }

    Cue next(Packet const& p, DispatchInfo const& info, float dt) {
        if(!p.active || p.outcome || !info.inSpace)return Cue::None;
        if(dt>0)wait-=dt;
        if(!p.accepted) {
            if(licensed || wait>0)return Cue::None;
            licensed=true;
            return Cue::License;
        }
        if(stage!=p.stage) {
            stage=p.stage;
            briefed=board=hailed=wasGranted=leave=handling=rejected=false;
        }
        if(!info.manifest.rejected)rejected=false;
        if(!info.granted && wasGranted) {
            // Moving away revokes permission. Prompt on return, once.
            handling=hailed=leave=false;
        }
        wasGranted=info.granted;
        if(wait>0 || !p.remaining || !info.manifest.count)return Cue::None;
        if(info.granted && info.manifest.rejected && !rejected) {
            rejected=true;
            return Cue::Wrong;
        }
        if(info.granted) {
            destinationAnnounced=true;
            briefed=true;
            hailed=true;
            if(info.aboard) {
                if(leave)return Cue::None;
                leave=true;
                return Cue::Leave;
            }
            if(handling || info.manifest.rejected)return Cue::None;
            handling=true;
            return p.pickup?Cue::Load:Cue::Unload;
        }
        if(info.nearby) {
            briefed=true;
            if(!hailed) {
                hailed=true;
                return p.pickup?Cue::RequestPickup:Cue::RequestDelivery;
            }
            if(!stage && !handling && !destinationAnnounced && info.destinationName) {
                destinationAnnounced=true;
                return Cue::Destination;
            }
            return Cue::None;
        }
        if(!briefed) {
            briefed=true;
            return p.pickup?Cue::Collect:Cue::Deliver;
        }
        if(!info.aboard && !board) {
            board=true;
            return Cue::Board;
        }
        return Cue::None;
    }
};
}
