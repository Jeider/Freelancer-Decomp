#pragma once
#include "hud_target.h"
#include "nn_montage_draw.h"
#include "health_window_state.h"
#include <array>

class HUD_Status;
bool HealthOwnsShipView(HUD_Status const* source);
bool HealthWindowOpen();
void HealthSetWindowOpen(bool open);
void HealthNotifyDamageMessage(unsigned messageId);

// Independent player damage view; HUD_Status retains the weapons and consumables.
class HUD_Health final : public HudTargetBase, public ButtonScaler
{
public:
    explicit HUD_Health(INI_Reader& reader);
    ~HUD_Health() override;
    bool Init() override;
    void Destroy() override;
    void SetTarget(IObjRW* target) override;
    void Update() override;
    void Draw() override;
    bool HitTest(float const* ray) override;
    bool MouseEvent(FWin3DMouseEvent const* event) override;
    intptr_t SetProperty(int msg, uintptr_t a, uintptr_t b) override;
    void OnMoveFinished() override;
    void OnScaleFinished() override;
    bool OnEvent(unsigned) override { return false; }
    bool Owns(HUD_Status const* source) const;
    bool WindowOpen() const { return windowState.open; }
    void SetWindowOpen(bool open);
    void NotifyDamage();
    static void NotifyProjectileHit(IObjRW* ship, FVector const& point, bool shield);
private:
    void Slot16() override;
    FPartPose const* ViewPartPose() const override { return wirePose.empty() ? nullptr : &wirePose; }
    FPartPose wirePose;
    HUD_Status* Source() const;
    bool BindHost();
    bool CanShow() const;
    void ReleaseHost();
    void TogglePanel();
    void SyncPanel();
    void ObserveDamage();
    void RestoreSavedState();
    void DrawShip();
    void DrawProjectileHits(FTransform const& ship);
    bool HitFlash() const;
    void UpdateVisibility();
    FVector IconHome() const;
    void NormalizeIcon(WinControl* control, int index, float radius);
    enum class Motion { None, OpeningSlide, OpeningScale, ClosingScale, ClosingSlide };
    Motion motion = Motion::None;
    bool IsAnimating() const { return motion != Motion::None; }
    HUD_Status* owner = nullptr;
    WinControl* windowButton = nullptr;
    WinControl* closeButton = nullptr;
    WinControl* slideIcon = nullptr;
    WinControl* toolbar[4] = {};
    WinControl* weaponGroups[3] = {};
    bool viewLeft = false;
    FButtonMontageTile tiles[16] = {};
    FButtonMontageTile* originalTiles[16] = {};
    WinControl* normalized[16] = {};
    HealthWindowState windowState;
    HealthDamageState damageState;
    struct ProjectileHit
    {
        FVector local;
        bool shield;
        double expires;
    };
    std::array<ProjectileHit, 8> hits = {};
    unsigned nextHit = 0;
    double flashStart = 0;
    unsigned savedStateRevision = ~0u;
    FVector center = {0.152f, -0.300f, -1.0f};
    bool enabled = true;
    bool open = false;
};
