#pragma once
#include "common_csys.h"

namespace CargoRoute {
enum class Command : unsigned {
    Available, Issue, Query, Accept, Pickup, Deliver, Tick,
    Save, Load, Reset, JumpBegin, JumpEnd, Abort, AcknowledgePayment, AcknowledgePenalty, RestoreControl,
    Ships, SelectShip
};
enum class Result : unsigned { None, Ready, OutOfRange, Granted, Invalid, Complete, Exchanging };
constexpr unsigned MaxCargoSlots = 40;

struct TerminalActions {
    bool ships=false, contracts=false, pickup=false, deliver=false;
    bool exchanging=false;
    unsigned selectedShip=0;
};
struct ShipChoice {
    unsigned ship=0, trailer=0, wagons=0, capacity=0;
    unsigned title=0, trailerLoadout=0;
    unsigned id() const { return trailer ? trailer : ship; }
};
struct ShipList {
    unsigned count=0, selected=0;
    struct Preview {
        float ypr[3]{}, fov=0, margin=0;
    } preview;
    ShipChoice ships[128]{}; // Packet limit, independent of the number of offers.
};
// Query buffers are optional. The board requests an Itinerary for a selected
// terminal. The flight HUD requests the outstanding tasks in route order.
// The mission controller requests only the current radio instructions.
struct Manifest {
    struct Item {
        unsigned stage=0, name=0, commodity=0, count=0;
        bool pickup=false;
    };
    struct Unload { unsigned hardpoint=0, commodity=0; };
    unsigned count=0;
    Item items[256]{}; // At most 128 boxes, each with a pickup and a delivery.
    unsigned unloadSource=0; // Zero means the player's carrier.
    unsigned unloadCount=0;
    Unload unload[MaxCargoSlots]{}; // Mounted boxes to remove from the carrier or a pickup site.
    bool rejected=false;

    bool needsUnload(unsigned hardpoint, unsigned commodity) const {
        for(unsigned i=0;i<unloadCount;++i)
            if(unload[i].hardpoint==hardpoint && unload[i].commodity==commodity)return true;
        return false;
    }
};
struct DispatchInfo {
    Manifest manifest;
    unsigned voiceName=0, intakeHint=0;
    unsigned destinationName=0, destinationVoice=0;
    bool inSpace=false, nearby=false, aboard=false, granted=false;
};
struct Stop {
    unsigned system, name;
    Vector position;
};
struct Itinerary {
    unsigned count=0;
    Stop stops[32]{};
};
struct BoardInfo {
    Itinerary trip;
    unsigned cargoType=0, workType=0, peak=0, capacity=0;
    bool returns=false;
};
using MapLine = void (__cdecl*)(void* context, Vector const& from, Vector const& to, bool route);
using Preview = bool (__cdecl*)(unsigned system, Itinerary const* trip, MapLine line, void* context);
constexpr char PreviewExport[]="CargoRoutePreview";

// SP-only, synchronous bridge. Buffer belongs to the calling module and is never retained.
struct Packet {
    unsigned size=sizeof(Packet), version=5, player=0;
    Command command=Command::Query;
    unsigned target=0, base=0, system=0;
    float dt=0;
    char* buffer=nullptr;
    unsigned bufferSize=0, bytes=0;
    Result result=Result::None;
    unsigned active=0, accepted=0, canAccept=0, stage=0, outcome=0, remaining=0;
    unsigned pickup=0, paid=0, penalties=0, employer=0, locomotiveLost=0;
    int reward=0;
    unsigned objective=0, objectiveSystem=0, objectiveName=0, title=0, description=0;
    Vector objectivePosition{};
    unsigned restoreControl=0, magnetEnabled=0, magnet=0;
    unsigned offer=0, alternative=0;
    unsigned routeCount=0, routeSystems[32]{};
};
using Bridge = int (__cdecl*)(Packet*);
constexpr char Export[]="CargoRouteBridge";
}
