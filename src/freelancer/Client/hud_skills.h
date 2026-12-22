#pragma once

class HUD_Status;
class HUDItem;

// Hardware actions belong to the flight HUD, independently of the Health window.
// HUD_Status owns only the menu button; HUD_Skills owns the independent skill row.
namespace HudSkills
{
    bool InitHostButton(HUD_Status* host);
    void UpdateHostButton(HUD_Status* host);
    HUDItem* CreatePanel();

    constexpr float HalfWidth = .022f;
    constexpr float HalfHeight = .032f;
    // Mesh icons use their native bounding-sphere radius; the montage icon
    // uses its quad half extent. Fit each asset's real painted bounds separately.
    constexpr float CloakIconRadius = .025f;
    constexpr float RepairDroidIconRadius = .029f;
    constexpr float MagnetIconRadius = .0155f;
    constexpr float CloakIconY = .009f;
    constexpr float RepairDroidIconY = .011f;
    constexpr float MagnetIconY = .009f;
    constexpr float CounterWidth = .040f;
    constexpr float CounterHeight = .018f;
    constexpr float CounterY = -.010f;
    constexpr float Right = .495f;
    // Keep the bottom of the row above the Status toolbar in either layout.
    constexpr float ExpandedRowY = -.146f + HalfHeight;
    constexpr float CollapsedRowY = -.346f + HalfHeight;
    constexpr float Step = .048f;
    constexpr float CourierX = .215f;
    constexpr float CourierY = .295f;
    constexpr float CourierWidth = .28f;
}
