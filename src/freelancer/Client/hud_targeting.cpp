#include "hud_interface_ids.h"
#include "hud_targeting.h"

#include "common_ini.h"
#include "common_misc.h"
#include "game_options.h"
#include "globals.h"
#include "hud_status_core.h"
#include "hud_vulnerable.h"
#include "input_manager.h"
#include "nn_modal.h"
#include "nn_button_control.h"
#include "nn_tooltip.h"
#include "nn_text_control.h"
#include "player_behavior.h"
#include "space_letterbox.h"
#include "win3d_immediate.h"
#include "dacom.h"
#include "DALib.h"
#include "engine/engbase.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace
{
    HUDFACTORY<HUD_Targeting> TargetingFactory("Targeting");
    HUD_Targeting* ActivePanel = nullptr;
    constexpr float PanelHalfWidth = 0.0923861f;
    constexpr float ViewHalfWidth = PanelHalfWidth - 0.008f;
    constexpr float ButtonStep = 0.026f;
    constexpr float ButtonLeft = -1.5f * ButtonStep;
    constexpr float ButtonY = -0.070f;
    constexpr float IconRadius = 0.016f;
    constexpr float ViewTop = 0.073f;
    constexpr float ViewBottom = ButtonY + IconRadius + 0.004f;
    constexpr float ViewHalfHeight = (ViewTop - ViewBottom) * 0.5f;
    constexpr float AnimSeconds = 0.3f; // HUD_Target: scale, then slide (reverse when opening).

    float PositionValue(float value, float limit, float fallback)
    {
        return std::isfinite(value) ? (std::max)(-limit, (std::min)(limit, value)) : fallback;
    }
}

bool TargetingOwnsContent(HudTarget const* source)
{
    return ActivePanel && ActivePanel->OwnsContent(source);
}

void TargetingUpdateHostButtons(HudTarget const* source)
{
    if (TargetingOwnsContent(source)) ActivePanel->UpdateHostButtons();
}

bool TargetingWindowOpen() { return ActivePanel && ActivePanel->WindowOpen(); }
void TargetingSetWindowOpen(bool open)
{
    if (ActivePanel) ActivePanel->SetWindowOpen(open);
}

HUD_Targeting::HUD_Targeting(INI_Reader& reader)
{
    HUDItem::Name = "Targeting";
    Win3D::SetName("HUD_Targeting");
    ClassName = "HUD_Targeting";
    while (reader.read_value())
    {
        if (reader.is_value("enabled")) enabled = reader.get_value_bool(0);
        else if (reader.is_value("position"))
        {
            center.X = PositionValue(static_cast<float>(reader.get_value_float(0)), 0.39f, -0.152f);
            center.Y = PositionValue(static_cast<float>(reader.get_value_float(1)), 0.30f, -0.300f);
        }
    }
    viewCenter = {center.X, center.Y + (ViewTop + ViewBottom) * 0.5f, -1.0f};
}

HUD_Targeting::~HUD_Targeting()
{
    ReleaseContent();
}

void HUD_Targeting::Destroy()
{
    // Win3D can destroy children before invoking our destructor.
    ReleaseContent();
    WinControl::Destroy();
}

void HUD_Targeting::ReleaseContent()
{
    ButtonMover::bActive = ButtonScaler::bActive = false;
    ButtonMover::Entries.clear();
    ButtonScaler::Entries.clear();
    for (auto& saved : iconSizes)
    {
        if (!saved.control) continue;
        static_cast<NnButtonControl*>(saved.control)->MontageTile = saved.originalTile;
        saved.control->SetOrientation(saved.orientation);
        std::memcpy(saved.control->HalfExtents, saved.half, sizeof(saved.half));
        saved.control = nullptr;
    }
    if (ActivePanel == this)
    {
        ActivePanel = nullptr;
        VulnerableTargetingReset();
    }
    // Either HUD can be destroyed first. Return the labels only while their
    // controller is alive; otherwise WinControl owns and destroys them here.
    if (HudTarget* source = Source())
    {
        if (teamSlot) { teamSlot->Destroy(); delete teamSlot; }
        for (auto& saved : labels)
        {
            Win3DReparent(saved.label, source);
            std::memcpy(saved.label->Offset, saved.offset, sizeof(saved.offset));
            std::memcpy(saved.label->HomeOffset, saved.home, sizeof(saved.home));
            std::memcpy(saved.label->AttachPosition, saved.attach, sizeof(saved.attach));
            saved.label->SetWidth(saved.width);
            saved.label->Dword358 = saved.alignment;
            saved.label->SetPosition(source->Position);
            saved.label->SetCachedDraw(0, 1);
            if (saved.pickable) saved.label->Flags |= kWin3DPickable;
        }
        for (auto& saved : subtargetButtons)
        {
            Win3DReparent(saved.button, source);
            std::memcpy(saved.button->Offset, saved.offset, sizeof(saved.offset));
            std::memcpy(saved.button->AttachPosition, saved.attach, sizeof(saved.attach));
            saved.button->SetPosition(source->Position);
        }
    }
    teamSlot = nullptr;
    owner = nullptr;
}

HudTarget* HUD_Targeting::Source() const
{
    return owner && G_HudTargetPanel == owner ? owner : nullptr;
}

bool HUD_Targeting::OwnsContent(HudTarget const* source) const
{
    return source && Source() == source;
}

void HUD_Targeting::NormalizeIcon(WinControl* control, int index, float radius)
{
    auto* button = static_cast<NnButtonControl*>(control);
    auto& saved = iconSizes[index];
    saved.control = control;
    saved.originalTile = button->MontageTile;
    std::memcpy(saved.orientation, control->Orientation, sizeof(saved.orientation));
    std::memcpy(saved.half, control->HalfExtents, sizeof(saved.half));
    float const targetRadius = radius > 0.f ? radius : index == ProjectionCount + 2 ? 0.014f : IconRadius;
    control->HalfExtents[0] = control->HalfExtents[1] = targetRadius;
    if (radius <= 0.f && index < ProjectionCount + 2) control->HalfExtents[0] = ButtonStep * 0.5f;
    control->HalfExtents[2] = 0.0f;
    // A private tile copy keeps the size of other HUD buttons unchanged.
    if (button->MontageTile)
    {
        saved.tile = *button->MontageTile;
        saved.tile.Scale = targetRadius;
        button->MontageTile = &saved.tile;
    }
    // Custom 3DBs need the same normalization when no montage tile is present.
    if (ClientMeshHolderHasInstance(&control->MeshHolder))
    {
        float radius = 0.0f, unusedCenter[3] = {};
        DALib::Engine->GetInstanceExtent(control->MeshHolder.EngineInstance, 1, &radius, unusedCenter);
        if (std::isfinite(radius) && radius > 0.0f)
        {
            float rotation[9];
            for (int i = 0; i < 9; ++i) rotation[i] = saved.orientation[i] * targetRadius / radius;
            control->SetOrientation(rotation);
        }
    }
}

FVector HUD_Targeting::IconHome() const
{
    auto* source = Source();
    float expanded = source && (source->bExpanded || source->ButtonScaler::IsActive()) ? 1.f : 0.f;
    if (source && source->ButtonMover::IsActive())
        expanded = (std::max)(0.f, (std::min)(1.f,
            (source->ToggleButton->Offset[0] - source->HomePosition.X) / (-.375f - source->HomePosition.X)));
    // Beside the minimized list button, or just beyond the expanded frame.
    return {-.254f + .029f * expanded, -.370f, 0};
}

void HUD_Targeting::ReconcileVisibility()
{
    HudTarget* source = Source();
    // Restore once per loaded player, even if the HUD itself survives loading.
    unsigned const revision = GetGameSessionLoadRevision();
    if (savedStateRevision != revision)
    {
        savedStateRevision = revision;
        blinkingTarget = 0;
        windowState.Restore(GetSavedTargetingWindowOpen(), GetSavedTargetingWindowLocked());
    }
    windowState.SetLocked(GetSavedTargetingWindowLocked());
    windowState.Observe(source ? source->TargetingObjectId() : 0,
                        source && source->TargetingIsHostileShip());
    // Unlocked target loss is temporary; a locked window keeps its open/closed
    // preference even while empty and across save loads.
    if ((windowState.targetId || windowState.locked) && !windowState.restorePending && !IsSpaceInitInProgress())
        SetSavedTargetingWindowOpen(windowState.open);
    if (CanShow() && !IsAnimating() && collapsed == windowState.open) TogglePanel();
}

void HUD_Targeting::SetWindowOpen(bool value)
{
    ReconcileVisibility();
    if (value && !windowState.targetId && !windowState.locked) return;
    windowState.open = value;
    windowState.restorePending = false;
    if (windowState.targetId || windowState.locked)
        SetSavedTargetingWindowOpen(value);
    ReconcileVisibility();
    UpdateButtons();
}

void HUD_Targeting::TogglePanel()
{
    if (IsAnimating()) return;
    if (HudTarget* source = Source()) source->SubTargetId = SUBOBJ_ID_NONE;
    NnToolTipHideGlobal();
    if (collapsed)
    {
        motion = Motion::OpeningSlide;
        FVector const home = IconHome();
        float const middle[] = {center.X, center.Y, 0.0f};
        openButton->SetOffset(home.X, home.Y, 0);
        ButtonMover::Start(AnimSeconds);
        ButtonMover::AddButton(openButton, &home.X, middle);
    }
    else
    {
        motion = Motion::ClosingScale;
        ButtonScaler::Start(AnimSeconds);
        ButtonScaler::AddButton(background, 1.0f, 0.1f);
    }
    UpdateButtons();
}

void HUD_Targeting::OnScaleFinished()
{
    if (motion == Motion::ClosingScale)
    {
        motion = Motion::ClosingSlide;
        float const middle[] = {center.X, center.Y, 0.0f};
        FVector const home = IconHome();
        openButton->SetOffset(middle[0], middle[1], middle[2]);
        ButtonMover::Start(AnimSeconds);
        ButtonMover::AddButton(openButton, middle, &home.X);
    }
    else if (motion == Motion::OpeningScale)
    {
        collapsed = false;
        motion = Motion::None;
    }
}

void HUD_Targeting::OnMoveFinished()
{
    if (motion == Motion::OpeningSlide)
    {
        motion = Motion::OpeningScale;
        ButtonScaler::Start(AnimSeconds);
        ButtonScaler::AddButton(background, 0.1f, 1.0f);
        // Like HUD_Status, apply the opening scale in the transition frame.
        ButtonScaler::Update();
    }
    else if (motion == Motion::ClosingSlide)
    {
        collapsed = true;
        motion = Motion::None;
    }
}

bool HUD_Targeting::Init()
{
    if (!enabled || ActivePanel) return false;
    float const zero[3] = {};
    background = CreateStaticControl("TargetingBackground", "Interface\\hud\\hud_target2.cmp",
                                      &center.X, nullptr, zero, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, zero);
    if (!background || !ClientMeshHolderHasInstance(&background->MeshHolder))
    {
        FDUMP(0x100002, "HUD_TARGETING: cannot load Interface\\hud\\hud_target2.cmp\n");
        return false;
    }
    float const half[] = {IconRadius, IconRadius, 0.0f};
    char const* const names[] = {"TargetingVanilla", "TargetingFit", "TargetingTop", "TargetingSide"};
    char const* const meshes[] = {"interface\\hud\\HUD_target_view1.3db",
        "interface\\hud\\HUD_target_view2.3db", "interface\\hud\\HUD_target_view3.3db",
        "interface\\hud\\HUD_target_view4.3db"};
    char const* const fallbackMeshes[] = {"interface\\hud\\hud_shiptarget.3db",
        "interface\\hud\\hud_targetedobject.3db", "interface\\hud\\hud_playershipinfo.3db",
        "interface\\hud\\hud_formation.3db"};
    for (int i = 0; i < ProjectionCount; ++i)
    {
        float const pos[] = {center.X + ButtonLeft + i * ButtonStep, center.Y + ButtonY, 0.0f};
        projections[i] = CreateButtonControl(names[i], meshes[i], nullptr, "ui_item_select",
            nullptr, pos, nullptr, half, 0, 1, 0, 0, HudIds::TargetVanilla + i, 0, 0);
        if (!projections[i]) return false;
        auto* button = static_cast<NnButtonControl*>(projections[i]);
        if (!ClientMeshHolderHasInstance(&button->MeshHolder) &&
            (!button->MontageTile || !button->MontageTile->Shape))
        {
            button->SetMesh(fallbackMeshes[i], 0);
            button->MontageTile = FindButtonMontageTile(fallbackMeshes[i]);
        }
        NormalizeIcon(button, i + 2);
    }
    float const openPos[] = {center.X, center.Y - 0.067f, 0.0f};
    float const slideHalf[] = {0.014f, 0.014f, 0.0f};
    openButton = CreateButtonControl("TargetingOpen", "interface\\hud\\hud_targetedobject.3db",
        nullptr, "ui_window_open", nullptr, openPos, nullptr, slideHalf, 0, 1, 0, 0, HudIds::TargetWindow, 0, 0);
    if (!openButton) return false;
    // Keep the native size shared by the moving icon and its resting button.
    FVector const home = IconHome();
    float const windowPos[] = {home.X, home.Y, 0};
    float const windowHalf[] = {0.012f, 0.014f, 0};
    windowButton = CreateButtonControl("TargetingWindow", "interface\\hud\\HUD_targetedobject.3db",
        nullptr, "ui_item_select", nullptr, windowPos, nullptr, windowHalf, 0, 1, 0, 0, HudIds::TargetWindow, 0, 0);
    if (!windowButton) return false;
    float const closeHalf[] = {0.012f, 0.012f, 0.0f};
    float const closePos[] = {center.X + PanelHalfWidth - 0.014f, center.Y + 0.068f, 0.0f};
    closeButton = CreateButtonControl("TargetingClose", "interface\\NeuroNet\\Inventory\\x.3db",
        nullptr, "ui_select_item", nullptr, closePos, nullptr, closeHalf, 0, 1, 0, 0,
        HudIds::TargetClose, 0, 0);
    if (!closeButton) return false;
    NormalizeIcon(closeButton, 0, 0.012f);
    SetOffset(0.0f, 0.0f, -1.0f);
    SetPosition(Position);
    background->Flags &= ~kWin3DPickable;
    if (!Win3D::Create(nullptr, nullptr)) return false;
    ActivePanel = this;
    BindContent();
    UpdateButtons();
    FDUMP(0x100002, "HUD_TARGETING Init position=%.3f,%.3f hud='%s'\n",
          center.X, center.Y, GetHudIniPath());
    return true;
}

bool HUD_Targeting::BindContent()
{
    if (Source()) return true;
    if (owner || !G_HudTargetPanel) return false;
    HudTarget* source = static_cast<HudTarget*>(G_HudTargetPanel);
    WinControl* controls[] = {source->ShipName, source->SubtargetName, source->RankText};
    for (auto* control : controls) if (!control) return false;
    if (!source->PreviousButton || !source->NextButton) return false;
    float const rows[] = {center.Y + 0.079f, center.Y + 0.061f, center.Y + 0.079f};
    for (int i = 0; i < 3; ++i)
    {
        auto& saved = labels[i];
        saved.label = static_cast<NnTextControl*>(controls[i]);
        std::memcpy(saved.offset, saved.label->Offset, sizeof(saved.offset));
        std::memcpy(saved.home, saved.label->HomeOffset, sizeof(saved.home));
        std::memcpy(saved.attach, saved.label->AttachPosition, sizeof(saved.attach));
        saved.width = saved.label->Width;
        saved.alignment = saved.label->Dword358;
        saved.pickable = (saved.label->Flags & kWin3DPickable) != 0;
        saved.label->Flags &= ~kWin3DPickable;
        Win3DReparent(saved.label, this);
        float const offset[] = {center.X - PanelHalfWidth + 0.010f, rows[i], 0.0f};
        float const attach[] = {0.0f, 0.0f, -1.0f};
        std::memcpy(saved.label->Offset, offset, sizeof(offset));
        std::memcpy(saved.label->HomeOffset, offset, sizeof(offset));
        std::memcpy(saved.label->AttachPosition, attach, sizeof(attach));
        // Centre each line within a symmetric box across the panel.
        saved.label->SetWidth(2.0f * (PanelHalfWidth - 0.010f));
        saved.label->Dword358 = 1;
        saved.label->SetPosition(Position);
        saved.label->SetCachedDraw(0, 1);
    }
    WinControl* const arrows[] = {source->PreviousButton, source->NextButton};
    for (int i = 0; i < 2; ++i)
    {
        auto& saved = subtargetButtons[i];
        saved.button = arrows[i];
        std::memcpy(saved.offset, saved.button->Offset, sizeof(saved.offset));
        std::memcpy(saved.attach, saved.button->AttachPosition, sizeof(saved.attach));
        Win3DReparent(saved.button, this);
        saved.button->AttachPosition[0] = saved.button->AttachPosition[1] = 0.0f;
        saved.button->AttachPosition[2] = -1.0f;
        saved.button->SetProperty(1, 1, 0);
    }
    owner = source;
    float const zero[] = {0, 0, 0};
    float const half[] = {0.014f, 0.014f, 0};
    teamSlot = source->CreateButtonControl("TeamWindowReserved", "interface\\hud\\HUD_targetedobject.3db",
        nullptr, "ui_item_select", nullptr, zero, nullptr, half, 0, 1, 0, 0, HudIds::TargetWindow, 0, 0);
    if (!teamSlot) { ReleaseContent(); return false; }
    teamSlot->SetProperty(1, 1, 0);
    teamSlot->Flags &= ~kWin3DPickable;
    UpdateHostButtons();
    source->LabelRefreshTimer = 1.0f;
    source->Slot15();
    FDUMP(0x100002, "HUD_TARGETING: native target labels and view attached\n");
    return true;
}

bool HUD_Targeting::CanShow() const
{
    return enabled && GetGameOption(kGameOptInterfaceGroup) && GetGameOption(kGameOptHud) &&
        !IsSpaceInitInProgress() && !NnScreenHidesFlightHud() && !IsLetterboxVisible() &&
        GetPlayerObjRW() && GetClientMouseCursorDrawFlag();
}

void HUD_Targeting::UpdateHostButtons()
{
    HudTarget* source = Source();
    if (!source || !teamSlot) return;
    WinControl* anchor = source->ContactListButton;
    bool const moving = source->ButtonMover::IsActive() || source->ButtonScaler::IsActive();
    // Preserve the tuned HUD_Target slot, including its attachment and animation,
    // for future HUD_Team. It must neither draw nor intercept clicks for now.
    std::memcpy(teamSlot->AttachPosition, anchor->AttachPosition, sizeof(anchor->AttachPosition));
    teamSlot->SetOffset(anchor->Offset[0], anchor->Offset[1], anchor->Offset[2]);
    teamSlot->SetProperty(1, 1, 0);
    source->TargetButton->SetProperty(1, 1, 0);
    if (source->bExpanded && !moving)
    {
        auto* scan = source->ScanButton;
        source->FormationButton->SetOffset(scan->Offset[0] + 0.029f, scan->Offset[1], scan->Offset[2]);
    }
}

void HUD_Targeting::Update()
{
    BindContent();
    ReconcileVisibility();
    if (ButtonMover::IsActive()) {
        FVector const home = IconHome();
        for (auto& entry : ButtonMover::Entries) {
            float* endpoint = motion == Motion::ClosingSlide ? entry.End : entry.Start;
            std::memcpy(endpoint, &home.X, sizeof(entry.Start));
        }
    }
    if (ButtonScaler::IsActive()) ButtonScaler::Update();
    else if (ButtonMover::IsActive()) ButtonMover::Update();
    ReconcileVisibility();
    UpdateButtons();
    if (HudTarget* source = Source())
    {
        if (CanShow() && windowState.targetId && !collapsed && !IsAnimating()) source->UpdateTargetingHover(viewCenter, ViewHalfWidth, ViewHalfHeight);
        else source->SubTargetId = SUBOBJ_ID_NONE;
    }
    Win3D::Update();
}

void HUD_Targeting::Draw()
{
    if (!CanShow()) return;
    if (ButtonScaler::IsActive()) background->Draw();
    else if (ButtonMover::IsActive()) openButton->Draw();
    else if (!collapsed)
    {
        background->Draw();
        if (HudTarget* source = windowState.targetId ? Source() : nullptr)
        {
            source->DrawTargetingView(viewCenter, ViewHalfWidth, ViewHalfHeight, projection);
            // Keep the native labels attached for later placement, but devote the
            // panel to the wireframe even when the pointer is over a subsystem.
        }
        for (auto* button : projections)
            if (button->Flags & kWin3DVisible) button->Draw();
        if (closeButton->Flags & kWin3DVisible) closeButton->Draw();
    }
    if (windowButton->Flags & kWin3DVisible) windowButton->Draw();
}

bool HUD_Targeting::HitTest(float const* ray)
{
    if (G_bNnScreenUp || collapsed || IsAnimating() || !windowState.targetId || !CanShow() ||
        !Source() || !ray || !std::isfinite(ray[2]) || ray[2] >= 0.0f)
        return false;
    float const x = -ray[0] / ray[2], y = -ray[1] / ray[2];
    return std::fabs(x - viewCenter.X) <= ViewHalfWidth &&
           std::fabs(y - viewCenter.Y) <= ViewHalfHeight;
}

bool HUD_Targeting::MouseEvent(FWin3DMouseEvent const* event)
{
    HudTarget* source = Source();
    return !G_bNnScreenUp && !collapsed && !IsAnimating() && windowState.targetId &&
        CanShow() && source && source->MouseEvent(event);
}

void HUD_Targeting::UpdateButtons()
{
    FVector const home = IconHome();
    windowButton->SetOffset(home.X, home.Y, 0);
    // Read session state even if the HUD already exists when another save loads.
    projection = static_cast<TargetingProjection>(GetSavedTargetingProjection());
    bool const visible = CanShow();
    bool const showButton = visible && collapsed && !IsAnimating();
    bool const expanded = visible && windowState.targetId && !collapsed && !IsAnimating();
    HudTarget* const source = Source();
    bool const hasTarget = source && source->ViewObject.target();
    HudShowPanelButton(windowButton, showButton);
    // Start on yellow when selecting a marked target or closing its panel.
    unsigned const blink = showButton && hasTarget && source->TargetingBlinkEnabled() ? windowState.targetId : 0;
    if (blink != blinkingTarget)
    {
        blinkingTarget = blink;
        blinkStart = GetClientAccumulatedTime();
    }
    bool const yellow = blink && std::fmod(GetClientAccumulatedTime() - blinkStart, 0.8) < 0.4;
    windowButton->SetProperty(0xc, yellow, 0);
    for (auto const& saved : subtargetButtons)
        if (saved.button) saved.button->SetProperty(1, 1, 0);
    for (int i = 0; i < ProjectionCount; ++i)
    {
        HudShowPanelButton(projections[i], expanded && hasTarget);
        projections[i]->SetProperty(0xc, static_cast<int>(projection) == i ? 1 : 0, 0);
    }
    openButton->SetProperty(1, visible && ButtonMover::IsActive() ? 0 : 1, 0);
    // Keep it drawable throughout the move, without accepting mouse input.
    openButton->Flags &= ~kWin3DPickable;
    HudShowPanelButton(closeButton, visible && !collapsed && !IsAnimating());
    UpdateHostButtons();
}

intptr_t HUD_Targeting::SetProperty(int msg, uintptr_t a, uintptr_t b)
{
    if (msg == 0x26 && G_bNnScreenUp) return 1;
    if (msg == 0x26 && windowButton && a == reinterpret_cast<uintptr_t>(windowButton) &&
        CanShow() && collapsed && !IsAnimating())
    {
        ReconcileVisibility();
        windowState.ToggleOpen();
        SetSavedTargetingWindowOpen(windowState.open);
        ReconcileVisibility();
        UpdateButtons();
        return 1;
    }
    if (msg == 0x26 && closeButton && a == reinterpret_cast<uintptr_t>(closeButton) &&
        CanShow() && !IsAnimating() && !collapsed)
    {
        SetWindowOpen(false);
        return 1;
    }
    if (msg == 0x26 && CanShow() && !IsAnimating())
    {
        if (!collapsed)
        {
            for (int i = 0; i < ProjectionCount; ++i)
                if (a == reinterpret_cast<uintptr_t>(projections[i]))
                {
                    SetSavedTargetingProjection(static_cast<unsigned>(i));
                    UpdateButtons();
                    return 1;
                }
        }
    }
    return WinControl::SetProperty(msg, a, b);
}
