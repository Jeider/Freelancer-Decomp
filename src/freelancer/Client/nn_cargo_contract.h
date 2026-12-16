#pragma once
#include "cargo_route_bridge.h"

bool CargoRouteRequest(CargoRoute::Packet& packet);
void NnCargoContractPrepare();
void NnCargoContractOpen(unsigned terminal);
void NnCargoShipOpen(unsigned terminal);
void NnCargoContractClose();
