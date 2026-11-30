#include "hud_interface_ids.h"
#include "hud_health.h"
#include "hud_status_core.h"
#include "wing_anim.h"
#include "common_ini.h"
#include "common_cobject.h"
#include "common_cequip.h"
#include "common_archetype.h"
#include "common_id.h"
#include "common_csys.h"
#include "common_iface.h"
#include "common_misc.h"
#include "game_options.h"
#include "input_manager.h"
#include "nn_button_control.h"
#include "nn_text_control.h"
#include <cwchar>
#include "hud_weapon_groups.h"
#include "nn_modal.h"
#include "nn_tooltip.h"
#include "player_behavior.h"
#include "player_spawn.h"
#include "cli_projectile_fx.h"
#include "space_letterbox.h"
#include "win3d_immediate.h"
#include "win3d_render.h"
#include "DALib.h"
#include "engine/engbase.h"
#include <algorithm>
#include <cmath>
#include <cstring>

namespace
{
    HUDFACTORY<HUD_Health> HealthFactory("Health");
    HUD_Health* ActiveHealth = nullptr;
    constexpr float PanelHalfWidth = 0.0923861f;
    constexpr float AnimSeconds = 0.3f;
    constexpr char HealthMesh[] = "interface\\hud\\HUD_targetedobject.3db";


}

bool HealthIsDamageMessage(unsigned messageId)
{
    static unsigned const messages[] = {
        CreateID("hull_breach_imminent"), CreateID("engine_critical"),
        CreateID("weapon_expired"), CreateID("cargo_expired"),
        CreateID("thruster_destroyed"), CreateID("engine_destroyed"),
        CreateID("mine_dropper_destroyed"), CreateID("countermeasure_dropper_destroyed"),
        CreateID("gun_destroyed"), CreateID("launcher_destroyed"), CreateID("turret_destroyed"),
        CreateID("radiation_damage_detected")
    };
    for (unsigned id : messages) if (messageId == id) return true;
    return false;
}

bool HealthTracksEquipment(unsigned type)
{
    // Shield charge, failure and loss must never request the damage window.
    return (type & (EquipTypeShield | EquipTypeShieldGen)) == 0;
}

void HealthNotifyDamageMessage(unsigned messageId)
{
    if (ActiveHealth && GetPlayerObjRW() && HealthIsDamageMessage(messageId))
        ActiveHealth->NotifyDamage();
}

bool HealthOwnsShipView(HUD_Status const* source)
{
    return ActiveHealth && ActiveHealth->Owns(source);
}

bool HealthWindowOpen() { return ActiveHealth && ActiveHealth->WindowOpen(); }
void HealthSetWindowOpen(bool open)
{
    if (ActiveHealth) ActiveHealth->SetWindowOpen(open);
}

HUD_Health::HUD_Health(INI_Reader& reader)
{
    HUDItem::Name = "Health";
    Win3D::SetName("HUD_Health");
    ClassName = "HUD_Health";
    while (reader.read_value())
    {
        if (reader.is_value("enabled")) enabled = reader.get_value_bool(0);
        else if (reader.is_value("position"))
        {
            float const x = static_cast<float>(reader.get_value_float(0));
            float const y = static_cast<float>(reader.get_value_float(1));
            if (std::isfinite(x)) center.X = (std::max)(-0.39f, (std::min)(0.39f, x));
            if (std::isfinite(y)) center.Y = (std::max)(-0.30f, (std::min)(0.30f, y));
        }
    }
    // Fill the former gauge strip; reserve only the bottom for the next toolbar.
    HitCenter = center;
    HitCenter.Y += 0.0115f;
    HitHalfWidth = PanelHalfWidth - 0.008f;
    HitHalfHeight = 0.0615f;
    bExpanded = 0;
}

HUD_Health::~HUD_Health() { ReleaseHost(); }
void HUD_Health::Destroy() { ReleaseHost(); WinControl::Destroy(); }

HUD_Status* HUD_Health::Source() const { return owner && owner == GetHudStatus() ? owner : nullptr; }
bool HUD_Health::Owns(HUD_Status const* source) const { return source && Source() == source; }

void HUD_Health::ReleaseHost()
{
    ButtonMover::bActive = ButtonScaler::bActive = false;
    ButtonMover::Entries.clear();
    ButtonScaler::Entries.clear();
    if (ActiveHealth == this) ActiveHealth = nullptr;
    // All controls belong to this panel now; its WinControl tree deletes them.
    for (int i = 0; i < 16; ++i)
        if (normalized[i]) static_cast<NnButtonControl*>(normalized[i])->MontageTile = originalTiles[i];
    for (auto& control : normalized) control = nullptr;
    owner = nullptr;
}

void HUD_Health::NormalizeIcon(WinControl* control, int index, float radius)
{
    auto* button = static_cast<NnButtonControl*>(control);
    normalized[index] = control;
    originalTiles[index] = button->MontageTile;
    if (button->MontageTile)
    {
        tiles[index] = *button->MontageTile;
        tiles[index].Scale = radius;
        button->MontageTile = &tiles[index];
    }
    if (ClientMeshHolderHasInstance(&control->MeshHolder))
    {
        float extent = 0, unused[3] = {};
        DALib::Engine->GetInstanceExtent(control->MeshHolder.EngineInstance, 1, &extent, unused);
        if (std::isfinite(extent) && extent > 0)
        {
            float orientation[9];
            for (int i = 0; i < 9; ++i) orientation[i] = control->Orientation[i] * radius / extent;
            control->SetOrientation(orientation);
        }
    }
}

bool HUD_Health::Init()
{
    if (!enabled || ActiveHealth) return false;
    float const zero[3] = {}, half[3] = {0.014f, 0.014f, 0};
    ViewPanel = CreateStaticControl("HealthBackground", "Interface\\hud\\hud_target2.cmp",
        &center.X, nullptr, zero, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, zero);
    if (!ViewPanel || !ClientMeshHolderHasInstance(&ViewPanel->MeshHolder)) return false;
    slideIcon = CreateButtonControl("HealthSlide", HealthMesh, nullptr, nullptr, nullptr,
        zero, nullptr, half, 0, 1, 0, 0, 0, 0, 0);
    if (!slideIcon) return false;
    NormalizeIcon(slideIcon, 4, 0.022f);
    char const* const names[] = {"HealthWingPlay", "HealthWingPause", "HealthTop", "HealthLeft"};
    char const* const meshes[] = {"interface\\hud\\HUD_health_wing.3db",
        "interface\\hud\\HUD_health_pause.3db",
        "interface\\hud\\HUD_target_view1.3db", "interface\\hud\\HUD_target_view2.3db"};
    int const tips[] = {HudIds::WingPlay, HudIds::WingPause, HudIds::HealthTop, HudIds::HealthLeft};
    float const toolbarHalf[] = {0.013f, 0.016f, 0};
    for (int i = 0; i < 4; ++i)
    {
        // Original bottom row: animation/groups on the left, views opposite them.
        float const pos[] = {center.X + (i < 2 ? (i - 2) * 0.026f : (i - 1) * 0.026f),
                             center.Y - 0.070f, 0};
        toolbar[i] = CreateButtonControl(names[i], meshes[i], nullptr, "ui_item_select", nullptr,
            pos, nullptr, toolbarHalf, 0, 1, 0, 0, tips[i], 0, 0);
        if (!toolbar[i]) return false;
        NormalizeIcon(toolbar[i], i + 5, i < 2 ? 0.008f : 0.016f);
    }
    // Weapon groups replace the animation slots at the bottom left when selected.
    for (int i = 0; i < 3; ++i)
    {
        char name[40], mesh[80];
        sprintf_s(name, "HealthWeaponGroup%d", i + 1);
        sprintf_s(mesh, "interface\\hud\\HUD_weaponsgroup%d.3db", i + 1);
        float const pos[] = {center.X + (i - 2) * 0.026f, center.Y - 0.070f, 0};
        float const groupHalf[] = {0.0115f, 0.014f, 0};
        weaponGroups[i] = CreateButtonControl(name, mesh, nullptr, "ui_item_select", nullptr,
            pos, nullptr, groupHalf, 0, 1, 0, 0, HudIds::WeaponGroup1 + i, 0, 0);
        if (!weaponGroups[i]) return false;
        NormalizeIcon(weaponGroups[i], 12 + i, 0.014f);
    }
    float const closeHalf[] = {0.012f, 0.012f, 0.0f};
    float const closePos[] = {center.X - PanelHalfWidth + 0.014f, center.Y + 0.068f, 0.0f};
    closeButton = CreateButtonControl("HealthClose", "interface\\NeuroNet\\Inventory\\x.3db",
        nullptr, "ui_select_item", nullptr, closePos, nullptr, closeHalf, 0, 1, 0, 0,
        HudIds::HealthClose, 0, 0);
    if (!closeButton) return false;
    NormalizeIcon(closeButton, 1, 0.012f);
    closeButton->HalfExtents[0] = closeButton->HalfExtents[1] = 0.012f;
    // Only the closed window shows its bottom toggle; the open window uses X.
    FVector const home = IconHome();
    float const windowPos[] = {home.X, home.Y, 0};
    float const windowHalf[] = {0.012f, 0.014f, 0};
    windowButton = CreateButtonControl("HealthWindow", HealthMesh, nullptr, "ui_item_select",
        nullptr, windowPos, nullptr, windowHalf, 0, 1, 0, 0, HudIds::HealthWindow, 0, 0);
    if (!windowButton) return false;
    NormalizeIcon(windowButton, 0, 0.022f);
    ViewPanel->Flags &= ~kWin3DPickable;
    slideIcon->Flags &= ~kWin3DPickable;
    SetOffset(0, 0, -1);
    SetPosition(Position);
    if (!Win3D::Create(nullptr, nullptr)) return false;
    RestoreSavedState();
    open = windowState.open;
    ActiveHealth = this;
    BindHost();
    UpdateVisibility();
    FDUMP(0x100002, "HUD_HEALTH Init position=%.3f,%.3f\n", center.X, center.Y);
    return true;
}

bool HUD_Health::BindHost()
{
    if (Source()) return true;
    if (owner || !GetHudStatus()) return false;
    owner = GetHudStatus();
    return true;
}

bool HUD_Health::CanShow() const
{
    return enabled && GetGameOption(kGameOptInterfaceGroup) && GetGameOption(kGameOptHud) &&
        !IsSpaceInitInProgress() && !G_bNnScreenUp && !IsLetterboxVisible() &&
        GetPlayerObjRW() && GetClientMouseCursorDrawFlag();
}

void HUD_Health::SetTarget(IObjRW* target)
{
    auto const* previous = ViewObject.target();
    HUDItem::SetTarget(target);
    SetViewObject(target);
    if (previous != ViewObject.target()) damageState.Reset();
}

void HUD_Health::RestoreSavedState()
{
    unsigned const revision = GetGameSessionLoadRevision();
    if (savedStateRevision == revision) return;
    savedStateRevision = revision;
    windowState = {};
    windowState.SetLocked(GetSavedHealthWindowLocked());
    windowState.open = GetSavedHealthWindowOpen();
    viewLeft = GetSavedHealthViewLeft();
    damageState.Reset();
}

void HUD_Health::NotifyDamage()
{
    RestoreSavedState();
    windowState.SetLocked(GetSavedHealthWindowLocked());
    windowState.Damage();
    SetSavedHealthWindowOpen(windowState.open);
}

void HUD_Health::ObserveDamage()
{
    CObject* object = GetViewCObject();
    if (!object || (static_cast<unsigned>(object->ObjectClass) & 0x503u) != 0x503u)
    {
        damageState.Reset();
        return;
    }
    auto* ship = static_cast<CEqObj*>(object);
    damageState.Begin();
    damageState.Sample(0, ship->get_relative_health());
    CArchGrpTraverser groupsWalk;
    for (CArchGroup* group = ship->ArchGroups.Traverse(groupsWalk); group;
         group = ship->ArchGroups.Traverse(groupsWalk))
        damageState.Sample(0x10000u | group->GetID(), group->GetRelativeHealth(),
                           group->Arch && group->Arch->bVulnerable, group->State != 1);
    CEquipTraverser equipWalk(0x1fe0);
    for (CEquip* equip = ship->EquipManager.Traverse(equipWalk); equip;
         equip = ship->EquipManager.Traverse(equipWalk))
        if (HealthTracksEquipment(equip->GetType()))
            damageState.Sample(0x20000u | equip->GetID(), equip->GetRelativeHealth(), false, equip->IsDestroyed());
    if (damageState.Finish()) NotifyDamage();
}

FVector HUD_Health::IconHome() const
{
    auto* source = Source();
    float expanded = source && (source->bExpanded || source->ButtonScaler::IsActive()) ? 1.f : 0.f;
    if (source && source->ButtonMover::IsActive())
        expanded = (std::max)(0.f, (std::min)(1.f,
            (source->ToggleButton->Offset[0] - source->HomePosition.X) / (.371f - source->HomePosition.X)));
    return {.261f - .031f * expanded, -.370f, 0};
}

void HUD_Health::SetWindowOpen(bool value)
{
    RestoreSavedState();
    windowState.SetLocked(GetSavedHealthWindowLocked());
    windowState.open = value;
    windowState.automaticOpening = false;
    SetSavedHealthWindowOpen(value);
    SyncPanel();
}

void HUD_Health::TogglePanel()
{
    RestoreSavedState();
    windowState.ToggleOpen();
    SetSavedHealthWindowOpen(windowState.open);
    SyncPanel();
}

void HUD_Health::SyncPanel()
{
    if (IsAnimating() || windowState.open == open || !CanShow()) return;
    SubTargetId = SUBOBJ_ID_NONE;
    NnToolTipHideGlobal();
    if (!open)
    {
        motion = Motion::OpeningSlide;
        FVector const home = IconHome();
        float const middle[] = {center.X, center.Y, 0};
        slideIcon->SetOffset(home.X, home.Y, 0);
        ButtonMover::Start(AnimSeconds);
        ButtonMover::AddButton(slideIcon, &home.X, middle);
    }
    else
    {
        motion = Motion::ClosingScale;
        ButtonScaler::Start(AnimSeconds);
        ButtonScaler::AddButton(ViewPanel, 1, 0.1f);
    }
    UpdateVisibility();
}

void HUD_Health::OnScaleFinished()
{
    if (motion == Motion::ClosingScale)
    {
        motion = Motion::ClosingSlide;
        float const middle[] = {center.X, center.Y, 0};
        FVector const home = IconHome();
        slideIcon->SetOffset(middle[0], middle[1], 0);
        ButtonMover::Start(AnimSeconds);
        ButtonMover::AddButton(slideIcon, middle, &home.X);
    }
    else if (motion == Motion::OpeningScale)
    {
        open = true;
        windowState.Opened();
        motion = Motion::None;
    }
}

void HUD_Health::OnMoveFinished()
{
    if (motion == Motion::OpeningSlide)
    {
        motion = Motion::OpeningScale;
        ButtonScaler::Start(AnimSeconds);
        ButtonScaler::AddButton(ViewPanel, 0.1f, 1);
        // Apply the small scale before this frame can draw the fresh full-size mesh.
        ButtonScaler::Update();
    }
    else if (motion == Motion::ClosingSlide) { open = false; motion = Motion::None; }
}

void HUD_Health::UpdateVisibility()
{
    FVector const home = IconHome();
    windowButton->SetOffset(home.X, home.Y, 0);
    windowButton->SetProperty(1, !(CanShow() && !open && !IsAnimating()), 0);
    windowButton->SetProperty(0xc, windowState.open, 0);
    bExpanded = CanShow() && open && !IsAnimating();
    closeButton->SetProperty(1, bExpanded ? 0 : 1, 0);
    slideIcon->SetProperty(1, CanShow() && ButtonMover::IsActive() ? 0 : 1, 0);
    // NnButtonControl only draws active controls; exclude mouse picking instead.
    slideIcon->Flags &= ~kWin3DPickable;
    bool const wing = WingAnimAvailable();
    bool const paused = WingAnimPaused();
    toolbar[0]->SetProperty(3, paused ? HudIds::WingResume : HudIds::WingPlay, 0);
    toolbar[1]->SetProperty(3, paused ? HudIds::WingResume : HudIds::WingPause, 0);
    bool const animationButtons = bExpanded && ViewObject.target() && !GetShowWeaponGroups();
    bool const selected[] = {wing && WingAnimDisplayState() == 2 && !paused, paused,
                             !viewLeft, viewLeft};
    for (int i = 0; i < 4; ++i)
    {
        toolbar[i]->SetProperty(1, (i < 2 ? animationButtons : bExpanded && ViewObject.target()) ? 0 : 1, 0);
        toolbar[i]->SetProperty(0xc, selected[i] ? 1 : 0, 0);
        auto* button = static_cast<NnButtonControl*>(toolbar[i]);
        bool const usable = i >= 2 || (wing && (i != 1 || WingAnimCanPause()));
        button->SetFlags331(static_cast<unsigned char>((button->GetFlags331() & ~2u) | (usable ? 2u : 0u)));
    }
    bool const showGroups = bExpanded && ViewObject.target() && GetShowWeaponGroups();
    for (int i = 0; i < 3; ++i)
    {
        weaponGroups[i]->SetProperty(1, !showGroups, 0);
        weaponGroups[i]->SetProperty(0xc, G_WeaponGroups.GetCurrent() == i, 0);
    }
}

void HUD_Health::Update()
{
    BindHost();
    RestoreSavedState();
    SetTarget(static_cast<IObjRW*>(GetPlayerObjRW()));
    windowState.SetLocked(GetSavedHealthWindowLocked());
    ObserveDamage();
    if (ButtonMover::IsActive()) {
        FVector const home = IconHome();
        for (auto& entry : ButtonMover::Entries) {
            float* endpoint = motion == Motion::ClosingSlide ? entry.End : entry.Start;
            std::memcpy(endpoint, &home.X, sizeof(entry.Start));
        }
    }
    if (ButtonScaler::IsActive()) ButtonScaler::Update();
    else if (ButtonMover::IsActive()) ButtonMover::Update();
    SyncPanel();
    UpdateVisibility();
    Win3D::Update();
    if (bExpanded) UpdateSubTargetToolTip();
    else SubTargetId = SUBOBJ_ID_NONE;
}

void HUD_Health::DrawShip()
{
    IObjRW* const view = ObjRwFromWatchable(const_cast<Watchable*>(ViewObject.target()));
    if (!view) return;
    int viewport[4];
    Win3DGetViewport(0xba2, viewport);
    SetupViewCamera(true, 0);
    if (viewLeft)
    {
        // Port side: the opposite camera to Targeting's starboard view.
        auto const& object = *reinterpret_cast<FTransform const*>(&view->get_transform());
        for (int row = 0; row < 3; ++row)
        {
            ViewCamera.World[row * 3] = object.Rotation.D[row][2];
            ViewCamera.World[row * 3 + 1] = object.Rotation.D[row][1];
            ViewCamera.World[row * 3 + 2] = -object.Rotation.D[row][0];
        }
        ViewCamera.bViewDirty = 1;
    }
    ColourViewParts();
    FitDetachedView(true);
    PartCacheDraw(&PartCache, AsCamera(&ViewCamera), reinterpret_cast<FTransform const*>(&view->get_transform()));
    Win3DApplyCamera(AsCamera(Win3DGetCamera()));
    Win3DSetViewportRect(viewport[0], viewport[1], viewport[2], viewport[3], __FILE__, __LINE__);
}

void HUD_Health::Draw()
{
    if (!CanShow()) return;
    if (ButtonScaler::IsActive()) ViewPanel->Draw();
    else if (ButtonMover::IsActive()) slideIcon->Draw();
    else if (open)
    {
        ViewPanel->Draw();
        DrawShip();
        for (auto* button : toolbar)
            if (button->Flags & kWin3DVisible) button->Draw();
        for (auto* button : weaponGroups)
            if (button->Flags & kWin3DVisible) button->Draw();
        if (closeButton->Flags & kWin3DVisible) closeButton->Draw();
    }
    if (windowButton->Flags & kWin3DVisible) windowButton->Draw();
}

bool HUD_Health::HitTest(float const* ray)
{
    if (!CanShow() || !open || IsAnimating() || !ViewObject.target() || !ray ||
        !std::isfinite(ray[2]) || ray[2] >= 0) return false;
    return std::fabs(-ray[0] / ray[2] - HitCenter.X) <= HitHalfWidth &&
           std::fabs(-ray[1] / ray[2] - HitCenter.Y) <= HitHalfHeight;
}

bool HUD_Health::MouseEvent(FWin3DMouseEvent const* event)
{
    if (!CanShow() || !open || IsAnimating() || !event) return false;
    if (event->Field0 == -1 && event->Field1 == 2 && SubTargetId != SUBOBJ_ID_NONE && Source())
    {
        NnToolTipHideGlobal();
        Source()->ToggleLauncher(SubTargetId);
    }
    return true;
}

intptr_t HUD_Health::SetProperty(int msg, uintptr_t a, uintptr_t b)
{
    if (msg == 0x26 && windowButton && a == reinterpret_cast<uintptr_t>(windowButton) &&
        CanShow() && !open && !IsAnimating())
    {
        TogglePanel();
        UpdateVisibility();
        return 1;
    }
    if (msg == 0x26 && closeButton && a == reinterpret_cast<uintptr_t>(closeButton) &&
        CanShow() && open && !IsAnimating())
    {
        SetWindowOpen(false);
        return 1;
    }
    if (msg == 0x26 && CanShow() && open && !IsAnimating())
    {
        for (int i = 0; i < 3; ++i)
            if (Source() && GetShowWeaponGroups() && a == reinterpret_cast<uintptr_t>(weaponGroups[i]))
                return Source()->OnEvent(0x91 + i);
        for (int i = 0; i < 4; ++i)
            if (a == reinterpret_cast<uintptr_t>(toolbar[i]))
            {
                if (i == 0) WingAnimRequestToggle();
                else if (i == 1) WingAnimTogglePause();
                else
                {
                    viewLeft = i == 3;
                    SetSavedHealthViewLeft(viewLeft);
                    SubTargetId = SUBOBJ_ID_NONE;
                }
                UpdateVisibility();
                return 1;
            }
    }
    return WinControl::SetProperty(msg, a, b);
}
