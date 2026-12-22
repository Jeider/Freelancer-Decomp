#include "hud_skills.h"
#include "cargo_bar_control.h"
#include "hud_status_core.h"
#include "hud_element_list.h"
#include "hud_interface_ids.h"
#include "player_turret_hud.h"
#include "common_archetype.h"
#include "common_cequip.h"
#include "common_cobject.h"
#include "common_iface.h"
#include "cli_projectile_fx.h"
#include "game_options.h"
#include "input_manager.h"
#include "nn_button_control.h"
#include "nn_montage_draw.h"
#include "nn_text_control.h"
#include "nn_tooltip.h"
#include "nn_modal.h"
#include "player_behavior.h"
#include "player_spawn.h"
#include "player_magnet.h"
#include "player_magnet_controls.h"
#include "player_cargo_loading.h"
#include "nomad_config.h"
#include "space_letterbox.h"
#include "space_camera.h"
#include "win3d_engine_submit.h"
#include "wire_controls.h"
#include "hud_widescreen.h"
#include "hud_tilt.h"
#include "DALib.h"
#include "engine/engbase.h"
#include <algorithm>
#include <cmath>
#include <cwchar>
#include <cstring>
#include <string>

namespace HudSkills
{
namespace
{
    class HUD_Skills;
    HUD_Skills* ActivePanel = nullptr;
    enum class Kind { Cloak, RepairDroid, Magnet };
    struct Definition { Kind kind; char const* name; char const* mesh; unsigned tooltip; float iconRadius, iconY; };
    // Order is stable, from right to left. Missing hardware consumes no slot.
    constexpr Definition Definitions[] = {
        {Kind::Cloak, "HardwareCloak", "INTERFACE\\HUD\\EXTRA\\HUD_DefCloak.3db", 0x7f5306, CloakIconRadius, CloakIconY},
        {Kind::RepairDroid, "HardwareRepairDroid", "Interface\\NeuroNet\\Inventory\\boosters.3db", 0x7f5307, RepairDroidIconRadius, RepairDroidIconY},
        {Kind::Magnet, "HardwareMagnet", "interface\\hud\\HUD_tractorbeam2.3db", 0x7f5308, MagnetIconRadius, MagnetIconY}
    };
    enum class Phase { Ready, Active, Transition, Cooldown, Unavailable };
    struct State
    {
        unsigned ship = 0;
        unsigned short equipment = 0;
        bool present = false, usable = false, selected = false;
        Phase phase = Phase::Ready;
        int counter = -1;
    };

    bool Visible()
    {
        return GetGameOption(kGameOptInterfaceGroup) && GetGameOption(kGameOptHud) &&
            GetGameOption(kGameOptNeuronet) && GetGameOption(kGameOptDrawButtonControls) &&
            !IsSpaceInitInProgress() && !NnScreenHidesFlightHud() && !IsLetterboxVisible() &&
            GetClientMouseCursorDrawFlag() && GetPlayerObjRW();
    }

    CEqObj* PlayerShip()
    {
        auto* player = static_cast<IObjRW*>(GetPlayerObjRW());
        auto* object = player ? static_cast<IObjInspectImpl*>(player)->Object : nullptr;
        return object && (static_cast<unsigned>(object->ObjectClass) & 0x503u) == 0x503u
            ? static_cast<CEqObj*>(object) : nullptr;
    }

    CEquip* Find(CEqObj* ship, Kind kind)
    {
        if (!ship) return nullptr;
        if (kind == Kind::Magnet) return PlayerMagnet::Find(ship);
        if (kind == Kind::Cloak) return ship->EquipManager.FindFirst(EquipTypeCloak);
        CEquipTraverser walk(EquipTypeRepairDroid);
        for (auto* item = ship->EquipManager.Traverse(walk); item; item = ship->EquipManager.Traverse(walk))
        {
            auto* droid = CERepairDroid::cast(item);
            // Quest keys use the same archetype class, but do not repair anything.
            if (droid && droid->RepairDroidArch()->RepairRate > 0) return droid;
        }
        return nullptr;
    }

    bool HasSkills()
    {
        auto* ship = PlayerShip();
        for (auto const& definition : Definitions)
            if (Find(ship, definition.kind)) return true;
        return false;
    }

    int Seconds(float value)
    {
        return std::isfinite(value) ? static_cast<int>(std::ceil((std::max)(0.f,
            (std::min)(value, 999999.f)))) : 0;
    }

    State Read(CEqObj* ship, Kind kind)
    {
        State state;
        auto* item = Find(ship, kind);
        if (!item) return state;
        state.ship = ship->Id;
        state.equipment = item->GetID();
        state.present = true;
        if (kind == Kind::Cloak)
        {
            auto* cloak = static_cast<CECloakingDevice*>(item);
            state.usable = !cloak->IsDestroyed() && cloak->CanToggle();
            state.selected = cloak->IsActive() && !cloak->IsDestroyed();
            if (cloak->IsDestroyed()) state.phase = Phase::Unavailable;
            else if (cloak->CloakArch()->GetSettings().enabled)
            {
                if (cloak->FadeTarget != cloak->BaselineState) state.phase = Phase::Transition;
                else if (cloak->IsActive())
                {
                    state.phase = Phase::Active;
                    state.counter = cloak->GetDurationRemaining() < 0 ? -1 : Seconds(cloak->GetDurationRemaining());
                }
                else if (cloak->GetCooldownRemaining() > 0)
                {
                    state.phase = Phase::Cooldown;
                    state.counter = Seconds(cloak->GetCooldownRemaining());
                }
            }
            else if (state.selected) state.phase = Phase::Active;
        }
        else if (kind == Kind::Magnet)
        {
            auto* tractor = static_cast<CETractor*>(item);
            auto reason = PlayerMagnet::Availability(*tractor);
            state.usable = reason == TractorMagnet::Result::Ready;
            state.selected = PlayerMagnet::IsActive(*tractor);
            state.counter = static_cast<int>(reason);
            state.phase = !state.usable ? Phase::Unavailable : state.selected ? Phase::Active : Phase::Ready;
        }
        else
        {
            double const maximum = item->GetMaxHitPoints(), remaining = item->GetHitPoints();
            state.counter = maximum > 0 && std::isfinite(maximum) && std::isfinite(remaining)
                ? static_cast<int>((std::max)(0.0, (std::min)(100.0, 100.0 * remaining / maximum))) : 0;
            state.usable = !item->IsDestroyed() && !item->IsDisabled() && remaining > 0;
            state.selected = item->IsFunctioning();
            state.phase = !state.usable ? Phase::Unavailable : state.selected ? Phase::Active : Phase::Ready;
        }
        return state;
    }

    std::wstring Counter(State const& state, Kind kind)
    {
        bool const ru = _stricmp(NomadLegacyLanguage(), "ru") == 0;
        wchar_t const* off = ru ? L"\u0412\u044b\u043a\u043b" : L"OFF";
        if (kind == Kind::Magnet) return state.selected ?
            (ru ? L"\u0412\u043a\u043b" : L"ON") : off;
        if (kind == Kind::RepairDroid) return std::to_wstring(state.counter) + L"%";
        if (state.phase == Phase::Transition) return L"...";
        if (state.phase == Phase::Active && state.counter < 0) return L"\u221e";
        if (state.counter >= 0) return std::to_wstring(state.counter);
        return off;
    }

    class SkillIcon : public NnButtonControl
    {
        FButtonMontageTile tile = {};
        FButtonMontageTile* originalTile = nullptr;
    public:
        ~SkillIcon() override { MontageTile = originalTile; }
        void Normalize(float radius)
        {
            originalTile = MontageTile;
            if (originalTile)
            {
                tile = *originalTile;
                // ButtonDrawBody multiplies Scale by sqrt(2), then the quad
                // projection halves it. Convert our visible half extent back
                // to that convention so layout padding matches the image.
                tile.Scale = radius * 1.41421356237f;
                MontageTile = &tile;
            }
            if (ClientMeshHolderHasInstance(&MeshHolder))
            {
                float extent = 0, unused[3] = {};
                DALib::Engine->GetInstanceExtent(MeshHolder.EngineInstance, 1, &extent, unused);
                if (std::isfinite(extent) && extent > 0)
                {
                    float orientation[9];
                    for (int i = 0; i < 9; ++i) orientation[i] = Orientation[i] * radius / extent;
                    SetOrientation(orientation);
                }
            }
        }
    };

    class SkillButton final : public PatternWireButtonControl
    {
        Definition const& definition;
        State shown;
        SkillIcon* icon = nullptr;
        NnTextControl* counter = nullptr;
        std::wstring caption;
    public:
        explicit SkillButton(Definition const& def) : definition(def) {}
        bool InitSkill(WinControl* host)
        {
            if (!Create(host, nullptr)) return false;
            SetName(definition.name);
            float const zero[3] = {}, half[3] = {HalfWidth, HalfHeight, 0};
            Init("ui_item_select", zero, half, 0, 0, definition.tooltip, 0, 0xf);
            float const iconHalf[3] = {definition.iconRadius, definition.iconRadius, 0};
            icon = new SkillIcon;
            if (!icon->Create(this, nullptr)) { delete icon; icon = nullptr; return false; }
            icon->SetName("SkillIcon");
            icon->Init(definition.mesh, nullptr, nullptr, nullptr, zero, nullptr, iconHalf, 0, 0, 0, 0, 0, 0, 0);
            icon->Flags &= ~kWin3DPickable;
            icon->SetProperty(0x36, 0, 0);
            icon->Normalize(definition.iconRadius);
            counter = static_cast<NnTextControl*>(CreateTextControl("SkillCounter", "SubHeader",
                zero, nullptr, CounterWidth, CounterHeight, 1, 0, 1, 0, 1));
            if (!counter) return false;
            counter->Flags &= ~(kWin3DPickable | kWin3DActive);
            // Local offsets; SetOffset on the frame propagates its delta through
            // the native AttachPosition chain (including the host's Z placement).
            icon->SetOffset(0, definition.iconY, 0);
            counter->SetOffset(-CounterWidth * .5f, CounterY, 0);
            SetProperty(1, 1, 0);
            return true;
        }
        void Refresh(CEqObj* ship, bool visible, int& slot, float rowY)
        {
            State const next = Read(ship, definition.kind);
            bool const replaced = shown.ship != next.ship || shown.equipment != next.equipment;
            bool const interactive = visible && !G_bNnScreenUp;
            if ((ButtonState & 1) && (replaced || !interactive || !next.present || !next.usable))
            {
                Win3DRemoveCapture(this);
                ButtonState &= ~1u;
                WireState &= ~4u;
            }
            if (replaced || !interactive || !next.present)
            {
                if (WireState & 3) NnToolTipHideGlobal();
                WireState &= ~7u;
            }
            shown = next;
            bool const show = visible && shown.present;
            SetProperty(1, !show, 0);
            if (interactive) Flags |= kWin3DPickable;
            else Flags &= ~kWin3DPickable;
            if (!show) return;
            float const x = Right - HalfWidth - Step * slot++;
            SetOffset(x, rowY, 0);
            SetProperty(0xc, shown.selected, 0);
            icon->SetProperty(0xc, shown.selected, 0);
            unsigned char const grey[4] = {128, 128, 128, 255};
            SetProperty(0x33, reinterpret_cast<uintptr_t>(grey), !shown.usable);
            icon->SetProperty(0x33, reinterpret_cast<uintptr_t>(grey), !shown.usable);
            auto const text = Counter(shown, definition.kind);
            if (text != caption) { counter->SetText(text.c_str()); caption = text; }
            counter->SetProperty(1, 0, 0);
            // A passive NnTextControl otherwise renders every caption grey.
            // Override colour without enabling its input handling: OFF is grey,
            // active timers/reserve and cloak transition/cooldown stay legible.
            unsigned long const textColour = shown.phase == Phase::Ready || shown.phase == Phase::Unavailable
                ? 0xff808080ul : counter->TextColour;
            counter->SetProperty(0x33, reinterpret_cast<uintptr_t>(&textColour), 1);
            counter->Flags &= ~(kWin3DPickable | kWin3DActive);
        }
        bool MouseEvent(FWin3DMouseEvent const* event) override
        {
            // Consume disabled-slot clicks too; do not fire the ship's guns through the HUD.
            if (G_bNnScreenUp || !shown.usable) return true;
            return WireButtonControl::MouseEvent(event);
        }
        void Activate() override
        {
            if (!(Flags & kWin3DVisible) || !Visible() || HudIsMousePickBlocked()) return;
            auto* ship = PlayerShip();
            auto const now = Read(ship, definition.kind);
            // A click queued before transfer/removal must not activate different hardware.
            if (!now.present || !now.usable || now.ship != shown.ship || now.equipment != shown.equipment) return;
            auto* item = Find(ship, definition.kind);
            if (definition.kind == Kind::Magnet)
            {
                PlayerMagnet::Toggle(*static_cast<CETractor*>(item));
                return;
            }
            unsigned short const id = item->GetID();
            CliShipActivateEquip(static_cast<IObjAffect*>(static_cast<IObjRW*>(GetPlayerObjRW())), &id,
                item->IsActive() ? 0 : 1, static_cast<int>(GetPlayerConnectionId()));
        }
        void Draw() override
        {
#ifdef FREELANCER_WIDESCREEN_SUPPORT
            FWidescreenHudShiftScope const shift(WidescreenHudShiftPixelsFor(this), true);
            HudTilt::DrawScope const tilt(this);
#endif
            if (Visible()) PatternWireButtonControl::Draw();
        }
        void ShowToolTip() override
        {
            if (G_bNnScreenUp || !Visible() || !(Flags & kWin3DVisible)) return;
            bool const ru = _stricmp(NomadLegacyLanguage(), "ru") == 0;
            std::wstring text;
            if (definition.kind == Kind::Cloak)
            {
                text = ru ? L"\u041d\u0435\u0432\u0438\u0434\u0438\u043c\u043e\u0441\u0442\u044c: \u0432\u043a\u043b/\u0432\u044b\u043a\u043b" : L"Cloaking: on/off";
                if (shown.phase == Phase::Transition)
                    text += ru ? L". \u041f\u0435\u0440\u0435\u0445\u043e\u0434..." : L". Transition...";
                else if (shown.phase == Phase::Cooldown)
                    text += (ru ? L". \u041f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a\u0430: " : L". Cooldown: ") +
                        std::to_wstring(shown.counter) + (ru ? L" \u0441" : L" s");
                else if (shown.phase == Phase::Active)
                    text += (ru ? L". \u041e\u0441\u0442\u0430\u043b\u043e\u0441\u044c: " : L". Remaining: ") + Counter(shown, definition.kind) +
                        (shown.counter < 0 ? L"" : ru ? L" \u0441" : L" s");
                else if (shown.phase == Phase::Ready)
                    text += ru ? L". \u0413\u043e\u0442\u043e\u0432\u043e" : L". Ready";
            }
            else if (definition.kind == Kind::Magnet)
            {
                if (auto* tractor = PlayerMagnet::Find(PlayerShip()))
                    text = PlayerMagnet::Tooltip(*tractor, ru);
            }
            else
            {
                text = ru ? L"\u0420\u0435\u043c\u043e\u043d\u0442\u043d\u044b\u0439 \u0434\u0440\u043e\u0438\u0434: \u0432\u043a\u043b/\u0432\u044b\u043a\u043b. \u0420\u0435\u0441\u0443\u0440\u0441: " : L"Repair droid: on/off. Reserve: ";
                text += Counter(shown, definition.kind);
                text += shown.selected ? (ru ? L". \u0412\u043a\u043b\u044e\u0447\u0451\u043d" : L". On") : (ru ? L". \u0412\u044b\u043a\u043b\u044e\u0447\u0435\u043d" : L". Off");
            }
            if (shown.phase == Phase::Unavailable && definition.kind != Kind::Magnet)
                text += ru ? L". \u041d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e" : L". Unavailable";
            FToolTipHoverInfo info;
            ToolTipHoverInit(&info);
            // Native tooltip caching keys on Ids/position, not caption text. Include the
            // state/counter so a hovered cooldown or reserve cannot display stale text.
            info.Ids = 0x71000000 + (static_cast<int>(definition.kind) << 24) +
                (static_cast<int>(shown.phase) << 20) + shown.counter + 1;
            ToolTipHoverSetCaption(&info, text.c_str());
            for (int i = 0; i < 3; ++i)
            {
                info.WorldPos[i] = Position[i] + Offset[i];
                info.HalfExtents[i] = HalfExtents[i];
            }
            // Anchor the caption above the frame, independently of cursor position.
            // Project the top edge itself so HUD tilt cannot move the tip into the icon.
            info.WorldPos[1] += HalfExtents[1];
            info.bLive = kToolTipAnchorAbove;
            HudTilt::InputScope const input(this);
#ifdef FREELANCER_WIDESCREEN_SUPPORT
            float const shift = WidescreenHudShiftPixelsFor(this);
            FWidescreenHudShiftScope const tooltipScope(0.f, false);
            auto const* camera = GetWin3DSceneCamera();
            if (camera && camera->XScale > 0.f)
                info.WorldPos[0] += shift * -info.WorldPos[2] / camera->XScale;
#endif
            HudTilt::ProjectTooltip(info.WorldPos);
            NnToolTipFeedHover(&info);
        }
    };

    float ToolbarSlide(HUD_Status* host)
    {
        return (std::max)(0.f, (std::min)(1.f,
            (-.371f - host->RepairButton->Offset[1]) / .029f));
    }

    float SkillRowY()
    {
        // The minimized toolbar slides below the screen while the panel opens.
        // Use its progress to move the row between the two visible positions.
        auto* host = GetHudStatus();
        if (!host) return ExpandedRowY;
        if (host->ButtonMover::IsActive())
            return CollapsedRowY + (ExpandedRowY - CollapsedRowY) * ToolbarSlide(host);
        if (host->ButtonScaler::IsActive() || host->bExpanded) return ExpandedRowY;
        return CollapsedRowY;
    }

    // Only the equipment and magnet controls follow Status. Loading guidance stays fixed.
    class HUD_Skills final : public HUDItem, public WinControl
    {
    public:
        bool open = false;

        HUD_Skills()
        {
            HUDItem::Name = "Skills";
            Win3D::SetName("HUD_Skills");
            ClassName = "HUD_Skills";
            Flags &= ~kWin3DPickable; // Invisible foundation, not a screen-sized input blocker.
        }
        ~HUD_Skills() override { if (ActivePanel == this) ActivePanel = nullptr; }
        void Destroy() override
        {
            if (ActivePanel == this) ActivePanel = nullptr;
            WinControl::Destroy();
        }
        bool Init() override
        {
            for (auto const& definition : Definitions)
            {
                auto* button = new SkillButton(definition);
                if (!button->InitSkill(this)) { button->Destroy(); delete button; return false; }
            }
            if (!PlayerMagnetControls::InitHud(this)) return false;
            SetOffset(0, 0, -1);
            SetPosition(Position);
            return Win3D::Create(nullptr, nullptr);
        }
        void Update() override
        {
            auto* ship = PlayerShip();
            bool const visible = Visible() && open;
            float const rowY = SkillRowY();
            PlayerCargoLoading::UpdateHud(this, visible);
            PlayerMagnetControls::UpdateHud(this, visible && PlayerMagnet::Find(ship) != nullptr, rowY);
            int slot = 0;
            for (auto const& definition : Definitions)
                if (auto* button = static_cast<SkillButton*>(FindChild(definition.name)))
                    button->Refresh(ship, visible, slot, rowY);
            Win3D::Update();
        }
        void Draw() override
        {
            if (Visible() && open) Win3D::Draw();
        }
        void Toggle()
        {
            open = !open;
            NnToolTipHideGlobal();
            Update(); // Release pressed/hovered children immediately when closing.
        }
    };

    class SkillsMenuButton final : public SkillIcon
    {
    public:
        void Refresh(bool visible)
        {
            if (!visible || G_bNnScreenUp)
            {
                if (GetFlags330() & 1) NnToolTipHideGlobal();
                Win3DRemoveCapture(this);
                SetFlags330(static_cast<unsigned char>(GetFlags330() & ~0x17u));
            }
            HudShowPanelButton(this, visible);
            SetProperty(0xc, ActivePanel && ActivePanel->open, 0);
        }
        void Activate() override
        {
            if ((Flags & kWin3DVisible) && ActivePanel && Visible() && HasSkills() && !HudIsMousePickBlocked())
            {
                ActivePanel->Toggle();
                SetProperty(0xc, ActivePanel->open, 0);
            }
        }
        void ShowToolTip() override
        {
            if (G_bNnScreenUp || !Visible() || !(Flags & kWin3DVisible)) return;
            FToolTipHoverInfo info;
            ToolTipHoverInit(&info);
            info.Ids = info.IdsAlt = HudIds::SpecialEquipment;
            for (int i = 0; i < 3; ++i)
            {
                info.WorldPos[i] = Position[i] + Offset[i];
                info.HalfExtents[i] = HalfExtents[i];
            }
            info.WorldPos[1] += HalfExtents[1];
            info.bLive = kToolTipAnchorAbove;
            HudTilt::InputScope const input(this);
#ifdef FREELANCER_WIDESCREEN_SUPPORT
            float const shift = WidescreenHudShiftPixelsFor(this);
            FWidescreenHudShiftScope const tooltipScope(0.f, false);
            auto const* camera = GetWin3DSceneCamera();
            if (camera && camera->XScale > 0.f)
                info.WorldPos[0] += shift * -info.WorldPos[2] / camera->XScale;
#endif
            HudTilt::ProjectTooltip(info.WorldPos);
            NnToolTipFeedHover(&info);
        }
    };
}

HUDItem* CreatePanel()
{
    if (ActivePanel || !GetHudStatus()) return nullptr;
    auto* panel = new HUD_Skills;
    if (!panel->Init()) { panel->Destroy(); delete panel; return nullptr; }
    ActivePanel = panel;
    panel->Update();
    return panel;
}

bool InitHostButton(HUD_Status* host)
{
    auto* button = new SkillsMenuButton;
    if (!button->Create(host, nullptr)) { delete button; return false; }
    button->SetName("SkillsWindow");
    float const zero[3] = {}, half[3] = {.014f, .014f, 0};
    button->Init("Interface\\NeuroNet\\Inventory\\equipmenticon.3db", nullptr, "ui_item_select",
        nullptr, zero, nullptr, half, 0, 1, 0, 0, HudIds::SpecialEquipment, 0, 0);
    button->Normalize(.022f);
    button->Refresh(false);
    return true;
}

void UpdateHostButton(HUD_Status* host)
{
    auto* button = static_cast<SkillsMenuButton*>(host->FindChild("SkillsWindow"));
    if (!button) return;
    bool const visible = Visible();
    button->Refresh(visible && ActivePanel && HasSkills() && !host->ButtonScaler::IsActive());

    // Skills stay at the right edge in both layouts. Consumables start at the
    // left; all three follow the native minimized toolbar's slide together.
    float skillsX, repairX, batteryX, y, countY;
    if (host->ButtonMover::IsActive())
    {
        float const slide = ToolbarSlide(host);
        skillsX = .449f;
        repairX = .344f;
        batteryX = .396f;
        y = -.371f - .029f * slide;
        countY = -.360f - .040f * slide;
    }
    else
    {
        bool const expanded = host->bExpanded != 0;
        skillsX = .449f;
        repairX = expanded ? .304f : .344f;
        batteryX = expanded ? .355f : .396f;
        y = expanded ? -.171f : -.371f;
        countY = y + .011f;
    }
    PlayerTurretHud::Update(host, host->RepairButton->AttachPosition, visible, repairX + .068f, y);
    std::memcpy(button->AttachPosition, host->RepairButton->AttachPosition, sizeof(button->AttachPosition));
    button->SetOffset(skillsX, y, 0);
    host->RepairButton->SetOffset(repairX, y, 0);
    host->RepairCountText->SetOffset(repairX + .010f, countY, 0);
    host->UseBatteryButton->SetOffset(batteryX, y, 0);
    host->BatteryCountText->SetOffset(batteryX + .010f, countY, 0);
}
}
