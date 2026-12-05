#pragma once
#include "common_csys.h"

namespace CargoRoute {
enum class Command : unsigned {
    Available, Issue, Query, Accept, Pickup, Deliver, Tick,
    Save, Load, Reset, JumpBegin, JumpEnd, Abort, AcknowledgePayment, AcknowledgePenalty, RestoreControl
};
enum class Result : unsigned { None, Ready, OutOfRange, Granted, Invalid, Complete };
// SP-only, synchronous bridge. Buffer belongs to the calling module and is never retained.
struct Packet {
    unsigned size=sizeof(Packet), version=4, player=0;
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
    unsigned routeCount=0, routeSystems[32]{};
};
using Bridge = int (__cdecl*)(Packet*);
constexpr char Export[]="CargoRouteBridge";
}
