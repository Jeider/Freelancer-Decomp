#pragma once
struct FMouseEvent;
struct FSpaceCamera;
class CETractor;
class WinControl;

namespace PlayerMagnetControls
{
bool ConsumeMouseEvent(FMouseEvent const& event);
bool BlocksMouseFlight();
void Tick();
void Cancel();
void Reset();
void Draw(CETractor& tractor,FSpaceCamera* camera);
bool InitHud(WinControl* host);
void UpdateHud(WinControl* host,bool visible,float rowY);
void DrawHud(WinControl* host);
}
