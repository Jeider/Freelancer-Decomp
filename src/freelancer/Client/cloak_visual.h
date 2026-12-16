#pragma once
struct FSpaceCamera;
// Visual only: never changes CEqObj::CloakPercent, targeting or collision geometry.
void CloakVisualDraw(FSpaceCamera* Camera);
// Refract the visible player together with its lights, before the cockpit and HUD.
void PlayerRefractionDraw(FSpaceCamera* Camera);
void CloakVisualShutdown();
