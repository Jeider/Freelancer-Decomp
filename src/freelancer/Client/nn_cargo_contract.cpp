#include "nn_cargo_contract.h"
#include "nn_mission_vendor.h"
#include "cargo_route_ids.h"
#include "common_goods.h"
#include "common_universe.h"
#include "character_select_equip.h"
#include "player_spawn.h"
#include "game_options.h"
#include "hud_command_dispatch.h"
#include "nn_text_control.h"
#include "ui_scroll.h"
#include "win3d_immediate.h"
#include "win3d_render.h"
#include "star_sphere.h"
#include <windows.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

bool CargoRouteRequest(CargoRoute::Packet& Packet)
{
    if (!SinglePlayer())
        return false;
    auto Module = GetModuleHandleA("Server.dll");
    auto Call = Module ? reinterpret_cast<CargoRoute::Bridge>(GetProcAddress(Module, CargoRoute::Export)) : nullptr;
    Packet.player = GetPlayerConnectionId();
    return Call && Call(&Packet) != 0;
}

namespace
{
    // Same UI plane as the bar board. Only its illustration is replaced by a square map.
    constexpr float MapX = 0.364f, MapY = 0.166f, MapSize = 0.35f, BoardZ = -1.498f;

    void SetOffer(MissionVendorProperties& Offer, CargoRoute::Packet const& Packet)
    {
        Offer.MissionClass = 6; // Native cargo/retrieve icon in the list.
        Offer.IconTextureId = Packet.reward;
        Offer.Title.begin_mad_lib(Packet.title ? Packet.title : CargoRouteIds::Title);
        Offer.Title.end_mad_lib();
        Offer.Description.begin_mad_lib(CargoRouteIds::Contract);
        Offer.Description.end_mad_lib();
        Offer.Briefing.begin_mad_lib(Packet.description ? Packet.description : CargoRouteIds::Description);
        Offer.Briefing.end_mad_lib();
    }

    // Native Sirius texture and star meshes, with a read-only route overlay.
    // Do not touch the interactive NavMap's global filter/waypoint state.
    class SiriusMap final : public WinControl
    {
        struct Star
        {
            unsigned Id;
            float X, Y;
            bool Known;
            WinControl* Icon;
        };
        std::vector<Star> Stars;
        std::vector<std::pair<unsigned, unsigned>> Links;
        std::vector<unsigned> Route;
        WinControl* Background = nullptr;
        NnTextControl* HoverName = nullptr;
        unsigned HoverIds = 0;

        Star const* Find(unsigned Id) const
        {
            for (auto const& Item : Stars)
                if (Item.Id == Id)
                    return &Item;
            return nullptr;
        }

        WinControl* AddMesh(char const* Name, char const* Path, float X, float Y, float Size)
        {
            float const Location[3] = {X, Y, BoardZ};
            float const Zero[3] = {};
            auto* Control = CreateStaticControl(Name, Path, Location, nullptr, Zero,
                                               0, 0, 0, 1, 1, 0, 1, 0, 0, 0, Zero);
            if (!Control)
                return nullptr;
            float Half[3];
            if (WinControlHalfExtentsFromMesh(Half, &Control->MeshHolder) && Half[0] > 0 && Half[1] > 0)
            {
                float const Scale[9] = {Size / (2 * Half[0]), 0, 0,
                                       0, Size / (2 * Half[1]), 0, 0, 0, 1};
                Control->SetOrientation(Scale);
            }
            Control->Flags &= ~kWin3DPickable;
            return Control;
        }

        void DrawLink(Star const& From, Star const& To, float Width)
        {
            float const Dx = To.X - From.X, Dy = To.Y - From.Y;
            float const Length = std::sqrt(Dx * Dx + Dy * Dy);
            if (Length < 0.00001f)
                return;
            float const X = -Dy / Length * Width, Y = Dx / Length * Width;
            Win3DBegin(kWin3DQuads);
            Win3DVertex3f(From.X - X, From.Y - Y, 0);
            Win3DVertex3f(To.X - X, To.Y - Y, 0);
            Win3DVertex3f(To.X + X, To.Y + Y, 0);
            Win3DVertex3f(From.X + X, From.Y + Y, 0);
            Win3DEnd();
        }

    public:
        bool Create(Win3D* Parent, void* Data) override
        {
            SetName("CargoContractSiriusMap");
            Background = AddMesh("SiriusBackground",
                "Interface\\NeuroNet\\NavMap\\NewNavMap\\NAV_prettymap.3db", MapX, MapY, MapSize);
            float const NamePosition[3] = {MapX - MapSize / 2, MapY - MapSize / 2 + 0.028f, BoardZ};
            HoverName = static_cast<NnTextControl*>(CreateTextControl("SystemName", "NewsMission",
                NamePosition, nullptr, MapSize, 0.025f, 1.5f, 0, 1, 0, 1));
            if (!Background || !HoverName)
                return false;
            HoverName->Flags &= ~kWin3DPickable;
            if (!Win3D::Create(Parent, Data))
                return false;
            Flags &= ~kWin3DPickable;
            return true;
        }

        void Refresh(CargoRoute::Packet const& Packet)
        {
            // Reuse cached controls when reopening. Never reveal or mark a system visited.
            for (auto const& Item : Stars)
                if (Item.Icon)
                    Item.Icon->SetProperty(1, 1, 0);
            Stars.clear();
            Links.clear();
            Route.assign(Packet.routeSystems, Packet.routeSystems + (std::min)(Packet.routeCount, 32u));
            HoverIds = 0;
            HoverName->SetIds(0);
            for (auto* System = Universe::GetFirstSystem(); System; System = Universe::GetNextSystem())
            {
                unsigned char Visit = 0;
                GetPlayerVisitFlagsRetail(System->NicknameId, &Visit, 0, 0);
                bool const Known = ((Visit | System->GetVisit()) & 1) != 0;
                auto const* Position = System->GetPos();
                // Native universe positions: the 0..15 sector grid inside +/-112000 extents.
                float const X = MapX + (Position->x / 15.f * 200000.f - 100000.f) / 224000.f * MapSize;
                float const Y = MapY - (Position->y / 15.f * 200000.f - 95000.f) / 224000.f * MapSize;
                if (X < MapX - MapSize / 2 || X > MapX + MapSize / 2 ||
                    Y < MapY - MapSize / 2 || Y > MapY + MapSize / 2)
                    continue;
                WinControl* Icon = nullptr;
                if (Known)
                {
                    char Name[32];
                    std::snprintf(Name, sizeof(Name), "System_%u", System->NicknameId);
                    Icon = static_cast<WinControl*>(FindChild(Name));
                    if (!Icon)
                        Icon = AddMesh(Name, "Interface\\NeuroNet\\NavMap\\NewNavMap\\SpaceObjects\\NAV_star.3db",
                                       X, Y, 0.008f);
                    if (Icon)
                    {
                        Icon->SetProperty(3, System->StridName, 0);
                        Icon->SetProperty(1, 0, 0);
                    }
                    for (int Index = 0; Index < System->GetConnectionCount(); ++Index)
                    {
                        Universe::FSystemConnection Connection{};
                        System->GetConnection(Index, &Connection);
                        unsigned char LinkVisit = 0;
                        GetPlayerVisitFlagsRetail(Connection.ObjectId, &LinkVisit, 0, 0);
                        if ((LinkVisit | Connection.Visit) & 1)
                            Links.push_back({System->NicknameId, Connection.GotoSystemId});
                    }
                }
                Stars.push_back({System->NicknameId, X, Y, Known, Icon});
            }
        }

        void Update() override
        {
            Win3D::Update();
            float Ray[3];
            Win3DGetMouseRay(Ray);
            unsigned Ids = 0;
            float Nearest = 0.012f * 0.012f;
            if (Ray[2] < -0.0001f)
            {
                float const X = Ray[0] * BoardZ / Ray[2], Y = Ray[1] * BoardZ / Ray[2];
                for (auto const& Item : Stars)
                {
                    float const Dx = Item.X - X, Dy = Item.Y - Y;
                    float const Distance = Dx * Dx + Dy * Dy;
                    if (Item.Known && Item.Icon && Distance < Nearest)
                    {
                        Nearest = Distance;
                        Ids = Item.Icon->ToolTipIds;
                    }
                }
            }
            if (Ids != HoverIds)
            {
                HoverIds = Ids;
                HoverName->SetIds(Ids);
            }
        }

        void Draw() override
        {
            Background->Draw();
            float const Transform[12] = {1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, BoardZ};
            Win3DBindModelview(nullptr, Transform);
            Win3DDisable(kWin3DTexture2D);
            Win3DDisable(kWin3DDepthTest);
            Win3DColor4f(0.35f, 0.65f, 0.8f, 1);
            for (auto const& Link : Links)
            {
                auto* From = Find(Link.first);
                auto* To = Find(Link.second);
                if (From && To && From->Known && To->Known)
                    DrawLink(*From, *To, 0.0005f);
            }
            Win3DColor4f(1, 0.85f, 0.1f, 1);
            for (size_t Index = 1; Index < Route.size(); ++Index)
            {
                auto* From = Find(Route[Index - 1]);
                auto* To = Find(Route[Index]);
                if (From && To)
                    DrawLink(*From, *To, 0.0012f);
            }
            Win3DEnable(kWin3DTexture2D);
            Win3DEnable(kWin3DDepthTest);
            for (auto const& Item : Stars)
                if (Item.Known && Item.Icon)
                    Item.Icon->Draw();
            HoverName->Draw();
        }
    };

    class ContractWindow;
    ContractWindow* Window = nullptr;

    class ContractWindow final : public NnMissionVendor
    {
        SiriusMap* Map = nullptr;
        unsigned Terminal = 0, Revision = 0;
        bool IsOpen = false, CanAccept = false;

        void Accept()
        {
            if (!IsOpen || !CanAccept || Selected != 0)
                return;
            CargoRoute::Packet Packet;
            Packet.target = Terminal;
            Packet.command = CargoRoute::Command::Accept;
            if (CargoRouteRequest(Packet) && Packet.result == CargoRoute::Result::Granted)
                Close();
        }

    public:
        ~ContractWindow() override
        {
            Close();
            if (Window == this)
                Window = nullptr;
        }

        bool Create(Win3D* Parent, void* Data) override
        {
            ClassName = "NN_CargoContract";
            SetName("NN_CargoContract");
            MissionVendorProperties Offer;
            CargoRoute::Packet Packet;
            SetOffer(Offer, Packet);
            if (!CreateBoard(Parent, Data, &Offer, 1))
                return false;

            // Keep the actual bar board controls. Enlarge only the right illustration
            // vertically to fit Sirius, and place the native accept button below it.
            auto* Frame = FindChild("MissionVendorVideoFrame")->AsWinControl();
            float const FramePosition[3] = {MapX, MapY, BoardZ};
            float const FrameScale[9] = {1, 0, 0, 0, 1.31f, 0, 0, 0, 1};
            Frame->SetProperty(6, reinterpret_cast<uintptr_t>(FramePosition), 0);
            Frame->SetOrientation(FrameScale);
            FindChild("MissionVendorVideoScreen")->AsWinControl()->SetProperty(1, 1, 0);
            float const ButtonPosition[3] = {0.37f, -0.067f, BoardZ};
            float const CaptionPosition[3] = {0.237f, -0.040f, BoardZ};
            AcceptButton->SetProperty(6, reinterpret_cast<uintptr_t>(ButtonPosition), 0);
            FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(6, reinterpret_cast<uintptr_t>(CaptionPosition), 0);
            // Payment remains in the selected row; this duplicate occupied the new button.
            MissionReward->SetProperty(1, 1, 0);
            Title->SetProperty(0x1e, CargoRouteIds::Contract, 0);

            Map = new SiriusMap;
            if (!Map->Create(this, nullptr))
            {
                delete Map;
                Map = nullptr;
                return false;
            }
            SetProperty(1, 1, 0);
            return true;
        }

        void Open(unsigned Object)
        {
            CargoRoute::Packet Packet;
            Packet.target = Object;
            if (!CargoRouteRequest(Packet) || Packet.result != CargoRoute::Result::Ready)
                return;
            Close();
            Terminal = Object;
            Revision = GetGameSessionLoadRevision();
            CanAccept = Packet.canAccept != 0;
            SetOffer(Offers[0], Packet);
            ScrollOffset = 0;
            Selected = 0;
            Clicked = 0;
            Hovered = -1;
            RefreshRows();
            ShowSelected();
            Map->Refresh(Packet);
            AcceptButton->SetProperty(2, !CanAccept, 0);
            FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(2, !CanAccept, 0);
            IsOpen = true;
            SetProperty(1, 0, 0);
            HudPushInputFocus(AsHudCmdHandler());
            HudPushCancelHandler(AsHudCmdHandler(), 0);
            CaptureMouse();
        }

        void Close()
        {
            if (!IsOpen)
                return;
            IsOpen = false;
            SetProperty(1, 1, 0);
            HudPopInputFocus(AsHudCmdHandler());
            HudRemoveCancelHandler(AsHudCmdHandler(), 0);
            for (auto* Capture = Win3DGetCapture(); Capture && (Capture == this || Capture->IsDescendantOf(this));
                 Capture = Win3DGetCapture())
                Win3DRemoveCapture(Capture);
            // Removing the stack entry alone leaves WinControl::bCaptured set.
            // Native HUD buttons test that flag even on hidden cached windows.
            ReleaseMouse();
        }

        bool OnEvent(unsigned Message) override
        {
            if (!IsOpen)
                return false;
            if (Message == 0x10)
                Close();
            else if (Message == 0xf)
                Accept();
            return true;
        }

        bool MouseEvent(FWin3DMouseEvent const*) override { return IsOpen; }

        void Update() override
        {
            Win3D::Update();
            if (!IsOpen)
                return;
            CargoRoute::Packet Packet;
            Packet.target = Terminal;
            if (Revision != GetGameSessionLoadRevision() || !CargoRouteRequest(Packet) || Packet.result != CargoRoute::Result::Ready)
            {
                Close();
                return;
            }
            CanAccept = Packet.canAccept != 0;
            AcceptButton->SetProperty(2, !CanAccept, 0);
            FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(2, !CanAccept, 0);
        }

        intptr_t SetProperty(int Message, uintptr_t A, uintptr_t B) override
        {
            if (Message == 0x4e)
            {
                Close();
                return 1;
            }
            if ((Message == 0x2c || Message == 0x2d) && IsOpen)
            {
                if (A == reinterpret_cast<uintptr_t>(IconFrames[0]) || A == reinterpret_cast<uintptr_t>(SummaryBoxes[0]))
                {
                    Hovered = Message == 0x2c ? 0 : -1;
                    IconFrames[0]->SetProperty(Message, 0, 0);
                    SummaryBoxes[0]->SetProperty(Message, 0, 0);
                }
                return 1;
            }
            if (Message == 0x26 && IsOpen)
            {
                if (A == reinterpret_cast<uintptr_t>(CloseButton))
                    Close();
                else if (A == reinterpret_cast<uintptr_t>(AcceptButton))
                    Accept();
                // The only offer is selected on open, exactly like the bar board.
                return 1;
            }
            // Cargo accepts use the route bridge. Never send the bar's MissionResponse
            // or reveal unknown systems through NnMissionVendor::SetProperty.
            return WinControl::SetProperty(Message, A, B);
        }

        void Draw() override
        {
            if (IsOpen)
                NnMissionVendor::Draw();
        }
    };
}

void NnCargoContractPrepare()
{
    if (Window)
        return;
    Window = new ContractWindow;
    if (!Window->Create(nullptr, nullptr))
    {
        Win3DDeleteTree(Window);
        Window = nullptr;
    }
}

void NnCargoContractOpen(unsigned Terminal) { NnCargoContractPrepare(); if (Window) Window->Open(Terminal); }
void NnCargoContractClose() { if (Window) Window->Close(); }
