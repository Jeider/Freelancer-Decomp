#pragma once
#include <cstdio>
#include "cargo_route_bridge.h"
class INI_Reader;
CargoRoute::Result CargoRouteOffer(unsigned base);
void CancelCargoRouteIssue(unsigned player, unsigned controller);
void CargoRouteOnPlayerLoad(unsigned player,INI_Reader* reader);
void CargoRouteOnPlayerSave(unsigned player,FILE* file);
void CargoFleetJump(bool arriving,unsigned const* values);
void CargoRouteUpdate(float dt);
