#pragma once

#include "common_csys.h"

class HardpointSummary;
struct ICamera;

// Draw separately from the hull so the canopy cannot occlude the seat
// before its opaque materials have reached the depth buffer.
struct FRoomPilot
{
    bool Bind(HardpointSummary const& Ship, void* Model);
    bool IsBound() const { return Instance != nullptr; }
    void Draw(ICamera* Camera);
    void Release();

private:
    void* Instance = nullptr;
    void* Parent = nullptr;
    Csys Offset;
};
