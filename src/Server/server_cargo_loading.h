#pragma once
namespace PlayerShipTransfer { struct Packet; }
class CShip;
// True for a stand-owned locomotive, including while its own wagons are uncoupled.
bool CargoLoadingTrailer(CShip const* locomotive, unsigned& trailer);
// -1 means this is not the loading stand's vehicle; use the mission callback.
int CargoLoadingShipTransfer(PlayerShipTransfer::Packet* packet, int phase);
void CargoLoadingDestroyed(unsigned id);
bool CargoRouteProtectHull(CShip* locomotive, float& hitpoints);
bool CargoRoutePrepareSave(unsigned player);
bool CargoRouteSystemSwitch(unsigned player, unsigned system, bool arriving);
void CargoRouteAnimate(float dt);
struct CargoServiceAnimation {
    unsigned object = 0;
    char const* start = nullptr;
    char const* end = nullptr;
};
CargoServiceAnimation CargoRouteAnimation();
