#pragma once
#include "cargo_loading_bridge.h"
class WinControl;
namespace PlayerCargoLoading {
void Tick(float dt,bool docking);
void Reset();
void UpdateManifest(WinControl* host);
void UpdateHud(WinControl* host, bool visible);
void DrawHud(WinControl* host);
bool Service(CargoLoadingTest::Packet& request);
bool StarterContact(Vector& point);
}
