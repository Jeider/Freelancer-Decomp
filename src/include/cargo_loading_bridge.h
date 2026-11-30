#pragma once
#include "common_cobject.h"

namespace CargoLoadingTest {
enum class Command : unsigned { Tick, Query, Leave };
enum class Status : unsigned { Idle, Carry, SlowDown, Accepting, Aligning, Seating, Mounted, Cancelled, Failed, Releasing, Released };
struct Zone {
    unsigned slot=0;
    Transform seated, entry;
    Vector halfExtents;
    float distance=0;
    unsigned highlighted=0, ready=0;
};
struct Packet {
    unsigned size=sizeof(Packet), version=4, player=0, revision=0;
    Command command=Command::Tick;
    unsigned onboard=0, canLeave=0, canBoard=0;
    unsigned reset=0, suspended=0;
    unsigned short magnet=0;
    float dt=0;
    unsigned locomotive=0, carrier=0, loose=0, mounted=0, event=0;
    unsigned source=0, total=0;
    Status status=Status::Idle;
    unsigned cargo = 0;
    Transform cargoPose;
    Vector cargoMin, cargoMax;
    unsigned zoneCount=0;
    Zone zones[3];
};
using Bridge=int (__cdecl*)(Packet*);
constexpr char Export[]="CargoLoadingTestBridge";
}
