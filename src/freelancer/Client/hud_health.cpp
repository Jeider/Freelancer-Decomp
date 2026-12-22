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
#include "globals.h"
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
    constexpr float HitSeconds = 0.45f;
    constexpr char HealthMesh[] = "interface\\hud\\HUD_targetedobject.3db";

    // Sample one private hierarchy when the player ship changes. The live
    // instances remain the keys for equipment IDs, damage colours and picking.
    using WireInstances = std::map<void*, void*>;

    void MatchWireParts(WireInstances& copies, void* live, void* copy)
    {
        auto* engine = DALib::Engine;
        copies[live] = copy;
        for (void* part = engine->GetRelatedInstance(copy, 0, G_InvalidEngineHandle);
             part != G_InvalidEngineHandle; part = engine->GetRelatedInstance(copy, 0, part))
        {
            FEngineName name;
            engine->GetInstanceName(&name, part);
            if (!name.Text) continue;
            long const original = FindChild(reinterpret_cast<long>(live), name.Text);
            if (original != -1) copies[reinterpret_cast<void*>(original)] = part;
        }
    }

    void ExtendWireWings(void* ship, void* script)
    {
        auto* anim = DALib::Anim;
        if (!anim || !script || script == G_InvalidEngineHandle) return;
        // The fold clip starts in flight pose. Launch-only ships finish there.
        bool const fold = anim->GetNamedDuration(script, "Sc_extend wing") > 0;
        if (!fold && anim->GetNamedDuration(script, "Sc_launch extend") <= 0) return;
        unsigned long const playback = anim->PlayScript(script, ship,
            fold ? "Sc_extend wing" : "Sc_launch extend", nullptr, nullptr);
        if (playback == ~0ul) return;
        if (anim->EvalPlayback(playback, fold ? 1 : 0, fold ? 0.f : -1.f, 1.f, nullptr,
                               AsOpaqueDword(1.f), AsOpaqueDword(1.f), nullptr) != ~0ul)
            anim->MixerWalk(reinterpret_cast<unsigned long>(ship), 0.f);
        anim->DestroyScript(AsOpaqueDword(playback));
    }

    bool IsForwardGun(CEGun const& gun, Archetype::Ship const& ship)
    {
        auto const* arch = gun.GunArch();
        if (!arch || arch->bAutoTurret) return false;
        auto gunType = [](unsigned type) {
            return type == HpTypeGun || (type >= HpTypeGunSpecial1 && type <= HpTypeGunSpecial10);
        };
        // Untyped weapons accept even turret and torpedo slots. In that case
        // use the actual hardpoint class declared by the ship.
        if (arch->HpGunTypesBegin == arch->HpGunTypesEnd)
        {
            auto const mount = gun.GetParentHPName();
            if (!mount.Value) return false;
            for (auto const& group : ship.LegalHps)
            {
                if (!gunType(group.Type)) continue;
                for (auto const& hp : group.Hardpoints)
                    if (_stricmp(mount.Value, hp.Value) == 0) return true;
            }
            return false;
        }
        bool forward = false;
        for (auto* entry = arch->HpGunTypesBegin; entry != arch->HpGunTypesEnd; ++entry)
        {
            unsigned const type = *entry;
            if (type == HpTypeTurret || (type >= HpTypeTurretSpecial1 && type <= HpTypeTurretSpecial10))
                return false;
            if (gunType(type)) forward = true;
        }
        return forward;
    }

    void AimWireGun(WireInstances& copies, CEGun const& gun, I3DMathEngine& math)
    {
        auto* engine = DALib::Engine;
        void* const live = reinterpret_cast<void*>(gun.GetRootIndex());
        auto const mount = copies.find(engine->GetInstanceParent(live));
        if (mount == copies.end()) return;
        auto const* joint = engine->GetInstanceRelative(live);
        if (!joint) return;

        void* const copy = engine->CreateInstance(reinterpret_cast<void*>(gun.GunArch()->get_engine_index()), nullptr);
        if (!copy || copy == G_InvalidEngineHandle) return;
        if (!engine->CreateJoint(mount->second, copy, joint))
        {
            engine->DestroyInstance(copy);
            return;
        }
        MatchWireParts(copies, live, copy);

        // CEGun's connector-local aim frame. Ship forward (-Z) transformed
        // into this frame is its negated last row. EngBase clamps both joints.
        FMatrix frame;
        auto const* parent = reinterpret_cast<FMatrix const*>(engine->GetInstanceOrientation(mount->second));
        math.MulMatrix(frame, *parent, reinterpret_cast<FMatrix const&>(gun.TurretFrame));
        // CEGun also binds a spinning barrel as Pitch. An axis parallel to
        // the bore is roll, so use the neutral gun basis and aim only in yaw.
        auto const& base = *reinterpret_cast<FMatrix const*>(engine->GetInstanceOrientation(copy));
        float const alongBore = frame.D[0][0] * base.D[0][2] + frame.D[1][0] * base.D[1][2] +
                                frame.D[2][0] * base.D[2][2];
        bool const roll = std::fabs(alongBore) > 0.999f;
        if (roll) frame = base;
        auto const& z = frame.D[2];
        float const yaw = std::atan2(z[0], z[2]);
        if (gun.Yaw.EngineIndex != -1) engine->SetJointParams(copy, 0, &yaw);
        if (roll || gun.Pitch.EngineIndex == -1) return;
        float const pitch = std::atan2(-z[1], std::hypot(z[0], z[2]));
        auto const barrel = copies.find(AsOpaqueDword(gun.Pitch.EngineIndex));
        if (barrel != copies.end()) engine->SetJointParams(barrel->second, 0, &pitch);
    }

    void SaveWirePose(FPartPose& pose, WireInstances const& copies, void* live, I3DMathEngine& math)
    {
        auto* engine = DALib::Engine;
        auto transform = [engine](void* part) {
            return *reinterpret_cast<FTransform const*>(engine->GetInstanceTransform(part));
        };
        pose[live] = transform(copies.at(live));
        // EngBase walks parents before children. Other equipment, including
        // turrets, keeps its own pose relative to the newly positioned mount.
        for (void* part = engine->GetRelatedInstance(live, 0, G_InvalidEngineHandle);
             part != G_InvalidEngineHandle; part = engine->GetRelatedInstance(live, 0, part))
        {
            auto const copy = copies.find(part);
            if (copy != copies.end())
            {
                pose[part] = transform(copy->second);
                continue;
            }
            void* const parent = engine->GetInstanceParent(part);
            auto const base = transform(parent);
            auto const child = transform(part);
            FMatrix inverse;
            FTransform local;
            math.Inverse(inverse, base.Rotation);
            math.MulMatrix(local.Rotation, inverse, child.Rotation);
            // Some launcher parts include scale. InverseTransform uses the
            // transpose, so use the same true inverse as for the orientation.
            FVector const offset = {child.Translation.X - base.Translation.X,
                                    child.Translation.Y - base.Translation.Y,
                                    child.Translation.Z - base.Translation.Z};
            math.TransformMatrix(local.Translation, inverse, offset);
            math.MulTransform(pose[part], pose.at(parent), local);
        }
    }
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
        !IsSpaceInitInProgress() && !NnScreenHidesFlightHud() && !IsLetterboxVisible() &&
        GetPlayerObjRW() && GetClientMouseCursorDrawFlag();
}

void HUD_Health::SetTarget(IObjRW* target)
{
    HUDItem::SetTarget(target);
    SetViewObject(target);
}

void HUD_Health::Slot16()
{
    damageState.Reset();
    hits = {};
    bSubTargetPickEnabled = 0;
    wirePose.clear();
    auto* object = GetViewCObject();
    if (!object || (object->ObjectClass & CObject::ClassShip) != CObject::ClassShip) return;
    auto* ship = static_cast<CEqObj*>(object);
    auto const* arch = static_cast<Archetype::Ship const*>(ship->get_archetype());
    if (!arch || ship->EngineInstanceId == -1) return;

    auto* engine = DALib::Engine;
    void* const copy = engine->CreateInstance(reinterpret_cast<void*>(arch->get_engine_index()), nullptr);
    if (!copy || copy == G_InvalidEngineHandle) return;
    // The Valkyrie's wire is authored with the guns at their landing mounts.
    if (arch->get_id() != CreateID("rh_elite"))
        ExtendWireWings(copy, AsOpaqueDword(arch->get_script_index()));
    engine->UpdateInstance(copy, 0, nullptr);
    void* const live = AsOpaqueDword(ship->EngineInstanceId);
    WireInstances copies;
    MatchWireParts(copies, live, copy);
    static auto* const math = Acquire3DMathEngine();
    CEquipTraverser walk(EquipTypeGun);
    while (auto* equip = ship->EquipManager.Traverse(walk))
    {
        auto const* gun = CEGun::cast(equip);
        if (gun && gun->IsConnected() && IsForwardGun(*gun, *arch))
            AimWireGun(copies, *gun, *math);
    }
    engine->UpdateInstance(copy, 0, nullptr);
    SaveWirePose(wirePose, copies, live, *math);
    engine->DestroyInstance(copy); // Includes the attached gun copies.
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
    hits = {};
}

void HUD_Health::NotifyDamage()
{
    RestoreSavedState();
    windowState.SetLocked(GetSavedHealthWindowLocked());
    windowState.Damage();
    SetSavedHealthWindowOpen(windowState.open);
}

void HUD_Health::NotifyProjectileHit(IObjRW* ship, FVector const& point, bool shield)
{
    auto* panel = ActiveHealth;
    if (!panel || panel->ViewObject.target() != static_cast<Watchable*>(ship)) return;

    // Keep the contact on the ship as it moves or the player switches projection.
    auto const& transform = *reinterpret_cast<FTransform const*>(&ship->get_transform());
    double const now = GetClientAccumulatedTime();
    // Keep blinking during a burst instead of restarting the yellow phase on every shot.
    auto const& last = panel->hits[(panel->nextHit + panel->hits.size() - 1) % panel->hits.size()];
    if (last.expires <= now) panel->flashStart = now;
    auto& hit = panel->hits[panel->nextHit];
    HudInverseTransformPoint(&transform, &hit.local, &point);
    hit.shield = shield;
    hit.expires = now + HitSeconds;
    panel->nextHit = (panel->nextHit + 1) % panel->hits.size();
}

bool HUD_Health::HitFlash() const
{
    double const now = GetClientAccumulatedTime();
    auto const& last = hits[(nextHit + hits.size() - 1) % hits.size()];
    return now < last.expires && std::fmod(now - flashStart, 0.24) < 0.14;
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
    return {.253f - .031f * expanded, -.370f, 0};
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
    HudShowPanelButton(windowButton, CanShow() && !open && !IsAnimating());
    // Native selected colour is yellow. Only the collapsed button is visible here.
    windowButton->SetProperty(0xc, !open && HitFlash(), 0);
    bExpanded = CanShow() && open && !IsAnimating();
    HudShowPanelButton(closeButton, bExpanded);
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
        HudShowPanelButton(toolbar[i], i < 2 ? animationButtons : bExpanded && ViewObject.target());
        toolbar[i]->SetProperty(0xc, selected[i] ? 1 : 0, 0);
        auto* button = static_cast<NnButtonControl*>(toolbar[i]);
        bool const usable = i >= 2 || (wing && (i != 1 || WingAnimCanPause()));
        button->SetFlags331(static_cast<unsigned char>((button->GetFlags331() & ~2u) | (usable ? 2u : 0u)));
    }
    bool const showGroups = bExpanded && ViewObject.target() && GetShowWeaponGroups();
    for (int i = 0; i < 3; ++i)
    {
        HudShowPanelButton(weaponGroups[i], showGroups);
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

void HUD_Health::DrawProjectileHits(FTransform const& ship)
{
    if (!PartCache.TotalVertices) return;
    auto const* viewport = ViewCamera.Viewport;
    float const width = float(viewport[2] - viewport[0] + 1);
    float const height = float(viewport[3] - viewport[1] + 1);
    if (width < 8 || height < 8) return;

    double const now = GetClientAccumulatedTime();
    bool drawing = false;
    // Oldest first, so the latest shot stays visible during a burst.
    for (unsigned i = 0; i < hits.size(); ++i)
    {
        auto const& hit = hits[(nextHit + i) % hits.size()];
        double const remaining = hit.expires - now;
        if (remaining <= 0 || remaining > HitSeconds) continue;

        FVector world;
        HudTransformPoint(&ship, &world, &hit.local);
        float screen[3];
        if (!AsCamera(&ViewCamera)->ProjectVec(screen, &world.X)) continue;
        if (!std::isfinite(screen[0]) || !std::isfinite(screen[1])) continue;
        // The fitted viewport hugs the wire. Shield contacts can lie outside it.
        float const x = (std::clamp)(screen[0] - viewport[0], 3.f, width - 3.f);
        float const y = (std::clamp)(screen[1] - viewport[1], 3.f, height - 3.f);
        if (!drawing)
        {
            Win3DDisable(kWin3DTexture2D);
            Win3DDisable(kWin3DDepthTest);
            Win3DDisable(kWin3DCullFace);
            Win3DSetOrtho2DForCamera(&ViewCamera);
            Win3DEnable(kWin3DBlend);
            Win3DSetBlendFunc(kWin3DBlendSrcAlpha, kWin3DBlendInvSrcAlpha);
            Win3DBegin(kWin3DTriangles);
            drawing = true;
        }

        // A cyan wave on the shield, a compact hot spot on the hull.
        float const fade = float(remaining / HitSeconds);
        float const radius = height * (hit.shield ? .14f - .09f * fade : .045f + .035f * fade);
        float const ridge = hit.shield ? .78f : .28f;
        auto vertex = [&](float dx, float dy, float scale, float alpha) {
            if (hit.shield) Win3DColor4f(.08f, .8f, 1.f, alpha * fade);
            else Win3DColor4f(1.f, .28f, .04f, alpha * fade);
            Win3DVertex3f(x + dx * scale, y + dy * scale, 0.f);
        };
        float ax = radius, ay = 0.f;
        for (int step = 1; step <= 16; ++step)
        {
            float const angle = 6.2831853f * step / 16.f;
            float const bx = radius * std::cos(angle), by = radius * std::sin(angle);
            if (hit.shield) Win3DColor4f(.65f, .95f, 1.f, fade * fade);
            else Win3DColor4f(1.f, .9f, .5f, fade);
            Win3DVertex3f(x, y, 0.f);
            vertex(ax, ay, ridge, .85f);
            vertex(bx, by, ridge, .85f);

            vertex(ax, ay, ridge, .85f);
            vertex(ax, ay, 1.f, 0.f);
            vertex(bx, by, 1.f, 0.f);
            vertex(bx, by, 1.f, 0.f);
            vertex(bx, by, ridge, .85f);
            vertex(ax, ay, ridge, .85f);
            ax = bx;
            ay = by;
        }
    }
    if (drawing)
    {
        Win3DEnd();
        Win3DDisable(kWin3DBlend);
        Win3DColor4f(1.f, 1.f, 1.f, 1.f);
    }
}

void HUD_Health::DrawShip()
{
    if (!ViewObject.target()) return;
    FTransform const& ship = ViewModelTransform();
    int viewport[4];
    Win3DGetViewport(0xba2, viewport);
    SetupViewCamera(true, 0);
    if (viewLeft)
    {
        // Port side: the opposite camera to Targeting's starboard view.
        for (int row = 0; row < 3; ++row)
        {
            ViewCamera.World[row * 3] = ship.Rotation.D[row][2];
            ViewCamera.World[row * 3 + 1] = ship.Rotation.D[row][1];
            ViewCamera.World[row * 3 + 2] = -ship.Rotation.D[row][0];
        }
        ViewCamera.bViewDirty = 1;
    }
    ColourViewParts();
    // A wide wing can almost reach a 70-degree side camera. Keep just enough
    // depth to separate port and starboard while fitting the complete wire.
    FitDetachedView(true, viewLeft ? 2.0f : 35.0f);
    PartCacheDraw(&PartCache, AsCamera(&ViewCamera), &ship);
    DrawProjectileHits(ship);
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
    if (G_bNnScreenUp || !CanShow() || !open || IsAnimating() || !ViewObject.target() || !ray ||
        !std::isfinite(ray[2]) || ray[2] >= 0) return false;
    return std::fabs(-ray[0] / ray[2] - HitCenter.X) <= HitHalfWidth &&
           std::fabs(-ray[1] / ray[2] - HitCenter.Y) <= HitHalfHeight;
}

bool HUD_Health::MouseEvent(FWin3DMouseEvent const* event)
{
    if (G_bNnScreenUp || !CanShow() || !open || IsAnimating() || !event) return false;
    if (event->Field0 == -1 && event->Field1 == 2 && SubTargetId != SUBOBJ_ID_NONE && Source())
    {
        NnToolTipHideGlobal();
        Source()->ToggleLauncher(SubTargetId);
    }
    return true;
}

intptr_t HUD_Health::SetProperty(int msg, uintptr_t a, uintptr_t b)
{
    if (msg == 0x26 && G_bNnScreenUp) return 1;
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
