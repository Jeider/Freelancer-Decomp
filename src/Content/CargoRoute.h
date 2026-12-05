#pragma once
#include <cstdio>
class INI_Reader;
bool CargoRouteCanStart(unsigned base);
void CargoRouteOnPlayerLoad(unsigned player,INI_Reader* reader);
void CargoRouteOnPlayerSave(unsigned player,FILE* file);
void CargoRouteUpdate(float dt);
