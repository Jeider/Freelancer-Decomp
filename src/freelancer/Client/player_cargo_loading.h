#pragma once
class WinControl;
namespace PlayerCargoLoading {
void Tick(float dt,bool docking);
void Reset();
void UpdateHud(WinControl* host, bool visible);
void DrawHud(WinControl* host);
}
