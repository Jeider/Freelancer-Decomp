#include "nn_cargo_contract.h"
#include "nn_mission_vendor.h"
#include "input_manager.h"
#include "ship_view_control.h"
#include "cargo_route_ids.h"
#include "common_goods.h"
#include "common_archetype.h"
#include "common_id.h"
#include "common_misc.h"
#include "common_ini.h"
#include "nomad_config.h"
#include "client_cliobj.h"
#include <io.h>
#include "common_universe.h"
#include "character_select_equip.h"
#include "player_spawn.h"
#include "game_options.h"
#include "globals.h"
#include "hud_command_dispatch.h"
#include "hud_maneuvers.h"
#include "nn_text_control.h"
#include "font.h"
#include "nn_dropdown.h"
#include "wire_controls.h"
#include "rich_text_win.h"
#include "ids_strings.h"
#include "misc_util.h"
#include "ui_scroll.h"
#include "win3d_immediate.h"
#include "win3d_render.h"
#include "star_sphere.h"
#include "text_win.h"
#include "win3d_renderables.h"
#include "DALib.h"
#include <windows.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <set>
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

static void FoldSearch(std::wstring& Text)
{
    if (!Text.empty()) CharLowerBuffW(Text.data(), DWORD(Text.size()));
    std::replace(Text.begin(), Text.end(), L'\u0451', L'\u0435');
}

static std::wstring TypedCharacters(unsigned Key)
{
    BYTE State[256]{};
    if (!GetKeyboardState(State) || (State[VK_CONTROL] & 0x80) || (State[VK_MENU] & 0x80)) return {};
    auto Layout = GetKeyboardLayout(0);
    wchar_t Buffer[8]{};
    int Count = ToUnicodeEx(Key, MapVirtualKeyExW(Key, MAPVK_VK_TO_VSC, Layout), State, Buffer, 8, 4, Layout);
    if (Count <= 0 || Buffer[0] < L' ') return {};
    return {Buffer, size_t(Count)};
}

namespace
{
    // Same UI plane as the bar board. The map and the ship preview share the same frame.
    constexpr float MapX = 0.364f, MapY = 0.120f, ShipY = 0.184f, MapSize = 0.32f, BoardZ = -1.498f;
    constexpr float SystemIconSize = 0.032f;
    constexpr float StripeSpacing = 0.040f;
    constexpr char SpaceObjectsMaterial[] = "Interface\\NeuroNet\\NavMap\\NewNavMap\\SpaceObjects\\spaceobjects.mat";

    using MapScissor = void(__cdecl*)(void*, int, int, int, int, int);
    MapScissor GetMapScissor()
    {
        auto Module = GetModuleHandleA("RP9.dll");
        return Module ? reinterpret_cast<MapScissor>(GetProcAddress(Module, "Rp9SetScissor")) : nullptr;
    }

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

    bool PlayerVisitedSystem(unsigned Id)
    {
        if (Id == GetPlayerStarSystemIdRetail())
            return true;
        // A system can be visible on the public NavMap before the player's first visit.
        unsigned char Visit = 0;
        GetPlayerVisitFlagsRetail(Id, &Visit, 0, 0);
        return (Visit & 1) != 0;
    }

    // Native Sirius texture and star meshes, with a read-only route overlay.
    // Do not touch the interactive NavMap's global filter/waypoint state.
    class SiriusMap final : public WinControl
    {
        struct Point { float X, Y; };
        struct Segment { Point From, To; };
        struct Landmark : Point { unsigned Name; WinControl* Icon; };
        struct Star : Point
        {
            unsigned Id;
            bool Known;
            WinControl* Icon;
        };
        CargoRoute::Itinerary Trip;
        unsigned LocalSystem = 0;
        std::vector<Segment> Lanes, Path;
        std::vector<Landmark> Landmarks;
        std::vector<Star> Stars;
        std::vector<std::pair<unsigned, unsigned>> Links;
        std::vector<unsigned> Route;
        WinControl* Background = nullptr;
        WinControl* StartShip = nullptr;
        WinControl* FinishDiamond = nullptr;
        NnTextControl* HoverName = nullptr;
        unsigned HoverIds = 0;
        float BackgroundHalf[3] = {};

        Star const* Find(unsigned Id) const
        {
            for (auto const& Item : Stars)
                if (Item.Id == Id)
                    return &Item;
            return nullptr;
        }

        WinControl* AddMesh(char const* Name, char const* Path, float X, float Y, float Size,
                            char const* Material = nullptr)
        {
            float const Location[3] = {X, Y, BoardZ};
            float const Zero[3] = {};
            auto* Control = CreateStaticControl(Name, nullptr, Location, nullptr, Zero,
                                               0, 0, 0, 1, 1, 0, 1, 0, 0, 0, Zero);
            if (!Control)
                return nullptr;
            Control->SetMesh(Path, Material);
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

        // Emit a complete link or one bright moving section of it.
        void DrawBand(float X1, float Y1, float X2, float Y2, float SideX, float SideY)
        {
            Win3DVertex3f(X1 - SideX, Y1 - SideY, 0);
            Win3DVertex3f(X2 - SideX, Y2 - SideY, 0);
            Win3DVertex3f(X2 + SideX, Y2 + SideY, 0);
            Win3DVertex3f(X1 + SideX, Y1 + SideY, 0);
        }

        void DrawStarCore(Point const& Star, float Radius)
        {
            Win3DVertex3f(Star.X, Star.Y - Radius, 0);
            Win3DVertex3f(Star.X + Radius, Star.Y, 0);
            Win3DVertex3f(Star.X, Star.Y + Radius, 0);
            Win3DVertex3f(Star.X - Radius, Star.Y, 0);
        }

        float DrawLink(Point const& From, Point const& To, bool IsRoute, float StripeOffset = 0)
        {
            float const Dx = To.X - From.X, Dy = To.Y - From.Y;
            float const Length = std::sqrt(Dx * Dx + Dy * Dy);
            if (Length < 0.00001f)
                return 0;
            float const UnitX = Dx / Length, UnitY = Dy / Length;
            float const Width = IsRoute ? 0.0024f : 0.001f;
            float const SideX = -UnitY * Width, SideY = UnitX * Width;
            Win3DBegin(kWin3DQuads);
            if (IsRoute)
                Win3DColor4f(0.82f, 0.52f, 0.06f, 1);
            else
                Win3DColor4f(0.35f, 0.65f, 0.8f, 1);
            DrawBand(From.X, From.Y, To.X, To.Y, SideX, SideY);
            if (IsRoute)
            {
                Win3DColor4f(1, 0.94f, 0.48f, 1);
                float const Phase = std::fmod(StripeOffset, StripeSpacing);
                for (float Pos = Phase - StripeSpacing; Pos < Length; Pos += StripeSpacing)
                {
                    float const Start = (std::max)(Pos, 0.f);
                    float const End = (std::min)(Pos + 0.014f, Length);
                    if (Start < End)
                        DrawBand(From.X + UnitX * Start, From.Y + UnitY * Start,
                                 From.X + UnitX * End, From.Y + UnitY * End, SideX, SideY);
                }
            }
            Win3DEnd();
            return Length;
        }

        void PlaceRouteMarker(WinControl* Marker, Point const* Item, float OffsetY)
        {
            bool const Visible = Item && std::abs(Item->X - MapX) < MapSize / 2 &&
                                         std::abs(Item->Y - MapY) < MapSize / 2;
            Marker->SetProperty(1, !Visible, 0);
            if (Visible)
            {
                if (Item->Y + OffsetY + 0.018f > MapY + MapSize / 2)
                    OffsetY = -OffsetY;
                Marker->SetOffset(Item->X, Item->Y + OffsetY, BoardZ);
            }
        }

    public:
        bool Create(Win3D* Parent, void* Data) override
        {
            SetName("CargoContractSiriusMap");
            Background = AddMesh("SiriusBackground",
                "Interface\\NeuroNet\\NavMap\\NewNavMap\\NAV_prettymap.3db", MapX, MapY, MapSize);
            StartShip = AddMesh("RouteStartShip",
                "Interface\\NeuroNet\\NavMap\\NewNavMap\\SpaceObjects\\NNM_SM_INFO_POSITION.3db",
                MapX, MapY, 0.034f, SpaceObjectsMaterial);
            FinishDiamond = AddMesh("RouteFinishDiamond",
                "Interface\\NeuroNet\\NavMap\\NewNavMap\\SpaceObjects\\NAV_waypointdiamond.3db",
                MapX, MapY, 0.044f, SpaceObjectsMaterial);
            float const NamePosition[3] = {MapX - MapSize / 2, MapY - MapSize / 2 + 0.028f, BoardZ};
            HoverName = static_cast<NnTextControl*>(CreateTextControl("SystemName", "NewsMission",
                NamePosition, nullptr, MapSize, 0.025f, 1.5f, 0, 1, 0, 1));
            if (!Background || !StartShip || !FinishDiamond || !HoverName)
                return false;
            if (!WinControlHalfExtentsFromMesh(BackgroundHalf, &Background->MeshHolder) ||
                BackgroundHalf[0] <= 0 || BackgroundHalf[1] <= 0)
                return false;
            HoverName->Flags &= ~kWin3DPickable;
            if (!Win3D::Create(Parent, Data))
                return false;
            Flags &= ~kWin3DPickable;
            return true;
        }

        void Refresh(CargoRoute::Packet const& Packet, CargoRoute::Itinerary const& Stops = {})
        {
            Trip = Stops;
            // Reuse cached controls when reopening. Never reveal or mark a system visited.
            for (auto const& Item : Stars)
                if (Item.Icon)
                    Item.Icon->SetProperty(1, 1, 0);
            Stars.clear();
            Links.clear();
            Route.assign(Packet.routeSystems, Packet.routeSystems + (std::min)(Packet.routeCount, 32u));
            for (auto* System = Universe::GetFirstSystem(); System; System = Universe::GetNextSystem())
            {
                bool const Known = PlayerVisitedSystem(System->NicknameId);
                auto const* Position = System->GetPos();
                // Native universe positions: the 0..15 sector grid inside +/-112000 extents.
                float const X = (Position->x / 15.f * 200000.f - 100000.f) / 224000.f;
                float const Y = -(Position->y / 15.f * 200000.f - 95000.f) / 224000.f;
                Stars.push_back({{X, Y}, System->NicknameId, Known, nullptr});
                if (Known)
                {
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
            }
            // Fit every route point, including unknown systems, without revealing it.
            float LowX = 0, LowY = 0, HighX = 0, HighY = 0;
            bool Found = false;
            for (auto Id : Route)
                if (auto* Item = Find(Id))
                {
                    if (!Found)
                    {
                        LowX = HighX = Item->X;
                        LowY = HighY = Item->Y;
                    }
                    LowX = (std::min)(LowX, Item->X);
                    HighX = (std::max)(HighX, Item->X);
                    LowY = (std::min)(LowY, Item->Y);
                    HighY = (std::max)(HighY, Item->Y);
                    Found = true;
                }
            float CentreX = 0, CentreY = 0, Zoom = 1;
            if (Found && GetMapScissor())
            {
                CentreX = (LowX + HighX) / 2;
                CentreY = (LowY + HighY) / 2;
                float const Span = (std::max)(0.1f, (std::max)(HighX - LowX, HighY - LowY));
                Zoom = 0.78f / Span;
            }
            float const Scale[9] = {MapSize * Zoom / (2 * BackgroundHalf[0]), 0, 0,
                                   0, MapSize * Zoom / (2 * BackgroundHalf[1]), 0, 0, 0, 1};
            Background->SetOrientation(Scale);
            Background->SetOffset(MapX - CentreX * MapSize * Zoom, MapY - CentreY * MapSize * Zoom, BoardZ);
            for (auto& Item : Stars)
            {
                Item.X = MapX + (Item.X - CentreX) * MapSize * Zoom;
                Item.Y = MapY + (Item.Y - CentreY) * MapSize * Zoom;
                if (!Item.Known || std::abs(Item.X - MapX) > (MapSize - SystemIconSize) / 2 ||
                    std::abs(Item.Y - MapY) > (MapSize - SystemIconSize) / 2)
                    continue;
                char Name[32];
                std::snprintf(Name, sizeof(Name), "System_%u", Item.Id);
                Item.Icon = static_cast<WinControl*>(FindChild(Name));
                if (!Item.Icon)
                    Item.Icon = AddMesh(Name, "Interface\\NeuroNet\\NavMap\\NewNavMap\\SpaceObjects\\NAV_star.3db",
                                        Item.X, Item.Y, SystemIconSize, SpaceObjectsMaterial);
                if (Item.Icon)
                {
                    Item.Icon->SetOffset(Item.X, Item.Y, BoardZ);
                    Item.Icon->SetProperty(3, Universe::get_system(Item.Id)->GetStridName(), 0);
                }
            }
            ShowSector();
            if (Route.size() == 1 && Trip.count > 1)
                ShowSystem(Route.front());
        }

        bool IsLocal() const { return LocalSystem != 0; }

        void ShowSector()
        {
            LocalSystem = 0;
            for (auto const& Mark : Landmarks)
                if (Mark.Icon)
                    Mark.Icon->SetProperty(1, 1, 0);
            Landmarks.clear();
            HoverIds = 0;
            HoverName->SetIds(0);
            Background->SetProperty(1, 0, 0);
            for (auto const& Item : Stars)
                if (Item.Icon)
                    Item.Icon->SetProperty(1, 0, 0);
            auto const* Start = Route.empty() ? nullptr : Find(Route.front());
            auto const* Finish = Route.empty() ? nullptr : Find(Route.back());
            PlaceRouteMarker(StartShip, Start && Start->Known ? Start : nullptr, 0.026f);
            PlaceRouteMarker(FinishDiamond, Finish && Finish->Known ? Finish : nullptr, 0);
        }

    private:
        void AddLandmark(Universe::FSystemObject const& Object, Point P)
        {
            auto const* Arch = Archetype::GetSolar(Object.ArchetypeId);
            if (!Arch || !Arch->Companion || (!(Arch->ObjectType & 7) && !Object.BaseId && !Object.Goto))
                return;
            unsigned const ObjectId = CreateID(Object.Nickname.Data);
            unsigned char Visit = 0;
            GetPlayerVisitFlagsRetail(ObjectId, &Visit, 0, 0);
            if (!((Visit | Object.Visit) & 1))
                return;
            char Name[32];
            std::snprintf(Name, sizeof(Name), "Local_%u", ObjectId);
            auto* Icon = static_cast<WinControl*>(FindChild(Name));
            if (!Icon)
            {
                char PathName[260], FullPath[260];
                std::snprintf(PathName, sizeof(PathName),
                    "Interface\\NeuroNet\\NavMap\\NewNavMap\\SpaceObjects\\%s.3db",
                    Archetype::CliSolarShapeName(Arch->Companion));
                GetFileSysPath(FullPath, PathName, DALib::Data);
                if (_access(FullPath, 0) != 0)
                    return;
                Icon = AddMesh(Name, PathName, P.X, P.Y, 0.020f, SpaceObjectsMaterial);
            }
            if (Icon)
            {
                Icon->SetOffset(P.X, P.Y, BoardZ);
                Icon->SetProperty(1, 0, 0);
                Landmarks.push_back({P, unsigned(Object.IdsName), Icon});
            }
        }

    public:
        void ShowSystem(unsigned Id)
        {
            auto* Item = Find(Id);
            if (IsLocal() || !Item || !Item->Known)
                return;
            auto Module = GetModuleHandleA("Content.dll");
            auto Preview = Module ? reinterpret_cast<CargoRoute::Preview>(
                GetProcAddress(Module, CargoRoute::PreviewExport)) : nullptr;
            auto const* System = Universe::get_system(Id);
            if (!System)
                return;
            Lanes.clear();
            Path.clear();
            if (!Preview || !Preview(Id, &Trip, AddSegment, this))
                return;

            LocalSystem = Id;
            Background->SetProperty(1, 1, 0);
            for (auto const& Star : Stars)
                if (Star.Icon)
                    Star.Icon->SetProperty(1, 1, 0);
            for (unsigned i = 0; i < Trip.count; ++i)
            {
                auto const& Stop = Trip.stops[i];
                if (Stop.system == Id)
                    Landmarks.push_back({{Stop.position.x, -Stop.position.z}, Stop.name, nullptr});
            }

            FrameSystem(System);
            PlaceRouteMarker(StartShip, Path.empty() ? nullptr : &Path.front().From, 0);
            PlaceRouteMarker(FinishDiamond, Path.empty() ? nullptr : &Path.back().To, 0);
            HoverIds = System->GetStridName();
            HoverName->SetIds(HoverIds);
        }

    private:
        void FrameSystem(Universe::ISystem const* System)
        {
            // Use the unzoomed NavMap grid. Changing contracts never moves the system origin.
            float const NavScale = System->GetNavMapScale();
            float const Scale = MapSize * (NavScale > 0 ? NavScale : 1.f) / (2 * 112000.f);
            auto Project = [&](Point& P) {
                P.X = MapX + P.X * Scale;
                P.Y = MapY + P.Y * Scale;
            };
            for (auto* Lines : {&Lanes, &Path})
                for (auto& Line : *Lines)
                {
                    Project(Line.From);
                    Project(Line.To);
                }
            for (auto& Mark : Landmarks)
                Project(Mark);

            // Match NavMap's shape_name meshes and visit flags. Contract terminals
            // already have their own markers, independent of the station's icon.
            unsigned const Count = System->GetObjectCount();
            for (unsigned i = 0; i < Count; ++i)
            {
                Universe::FSystemObject Object{};
                if (!System->GetSystemObject(i, &Object) || Object.IdsName <= 0)
                    continue;
                Point P{Object.Pos.x, -Object.Pos.z};
                Project(P);
                if (std::abs(P.X - MapX) > MapSize / 2 - 0.012f ||
                    std::abs(P.Y - MapY) > MapSize / 2 - 0.012f)
                    continue;
                AddLandmark(Object, P);
            }
        }

        static void __cdecl AddSegment(void* Context, Vector const& A, Vector const& B, bool IsRoute)
        {
            auto& Map = *static_cast<SiriusMap*>(Context);
            auto& Lines = IsRoute ? Map.Path : Map.Lanes;
            Lines.push_back({{A.x, -A.z}, {B.x, -B.z}});
        }

    public:
        unsigned UnderMouse() const
        {
            float Ray[3];
            Win3DGetMouseRay(Ray);
            if (Ray[2] >= -0.0001f)
                return 0;
            float const X = Ray[0] * BoardZ / Ray[2], Y = Ray[1] * BoardZ / Ray[2];
            float Nearest = SystemIconSize * SystemIconSize / 4;
            unsigned Hit = 0;
            auto Test = [&](Point P, unsigned Id) {
                float const Dx = P.X - X, Dy = P.Y - Y;
                float const Distance = Dx * Dx + Dy * Dy;
                if (Distance < Nearest)
                {
                    Nearest = Distance;
                    Hit = Id;
                }
            };
            if (IsLocal())
            {
                for (auto const& Mark : Landmarks)
                    Test(Mark, Mark.Name);
            }
            else
            {
                for (auto const& Item : Stars)
                    if (Item.Icon)
                        Test(Item, Item.Id);
            }
            return Hit;
        }

        void Update() override
        {
            Win3D::Update();
            unsigned Ids = UnderMouse();
            if (IsLocal() && !Ids)
                Ids = Universe::get_system(LocalSystem)->GetStridName();
            else if (!IsLocal() && Ids)
                Ids = Find(Ids)->Icon->ToolTipIds;
            if (Ids != HoverIds)
            {
                HoverIds = Ids;
                HoverName->SetIds(Ids);
            }
        }

        void DrawSystem()
        {
            float const Half = MapSize / 2;
            Win3DBegin(kWin3DQuads);
            Win3DColor4f(0.025f, 0.055f, 0.102f, 1);
            DrawBand(MapX - Half, MapY, MapX + Half, MapY, 0, Half);
            Win3DColor4f(0.075f, 0.16f, 0.23f, 1);
            for (int i = 1; i < 8; ++i)
            {
                float const Offset = i * MapSize / 8 - Half;
                DrawBand(MapX - Half, MapY + Offset, MapX + Half, MapY + Offset, 0, 0.0005f);
                DrawBand(MapX + Offset, MapY - Half, MapX + Offset, MapY + Half, -0.0005f, 0);
            }
            Win3DEnd();
            for (auto const& Lane : Lanes)
                DrawLink(Lane.From, Lane.To, false);

            float Phase = static_cast<float>(std::fmod(GetClientElapsedTime(), 1.0)) * StripeSpacing;
            for (auto const& Line : Path)
                Phase -= DrawLink(Line.From, Line.To, true, Phase);
            Win3DBegin(kWin3DQuads);
            Win3DColor4f(0.56f, 0.88f, 1, 1);
            for (auto const& Lane : Lanes)
            {
                DrawStarCore(Lane.From, 0.0028f);
                DrawStarCore(Lane.To, 0.0028f);
            }
            Win3DColor4f(1, 0.94f, 0.48f, 1);
            for (auto const& Mark : Landmarks)
                if (!Mark.Icon)
                    DrawStarCore(Mark, 0.006f);
            Win3DEnd();
        }

        void DrawSector()
        {
            for (auto const& Link : Links)
            {
                auto* From = Find(Link.first);
                auto* To = Find(Link.second);
                if (From && To && From->Known && To->Known)
                    DrawLink(*From, *To, false);
            }
            // Carry the stripe phase around corners at a constant speed on the map.
            float StripeOffset = static_cast<float>(std::fmod(GetClientElapsedTime(), 1.0)) * StripeSpacing;
            for (size_t Index = 1; Index < Route.size(); ++Index)
            {
                auto* From = Find(Route[Index - 1]);
                auto* To = Find(Route[Index]);
                if (From && To)
                    StripeOffset -= DrawLink(*From, *To, true, StripeOffset);
            }
            // The native stars have translucent rays. A luminous centre keeps those rays
            // bright on dark clouds, and the dark rim separates the icon from the route.
            Win3DBegin(kWin3DQuads);
            for (auto const& Item : Stars)
            {
                if (!Item.Icon)
                    continue;
                Win3DColor4f(0.06f, 0.12f, 0.19f, 1);
                DrawStarCore(Item, 0.012f);
                Win3DColor4f(0.86f, 0.97f, 1, 1);
                DrawStarCore(Item, 0.008f);
            }
            Win3DEnd();
        }

        void Draw() override
        {
            auto SetScissor = GetMapScissor();
            Win3DFlushBeforeOverlayDraw();
            if (SetScissor)
            {
                float const TopLeft[3] = {MapX - MapSize / 2, MapY + MapSize / 2, BoardZ};
                float const BottomRight[3] = {MapX + MapSize / 2, MapY - MapSize / 2, BoardZ};
                float Left, Top, Right, Bottom;
                TextWinProjectPoint(TopLeft, &Left, &Top);
                TextWinProjectPoint(BottomRight, &Right, &Bottom);
                int const X = int(std::floor(Left)), Y = int(std::floor(Top));
                SetScissor(DALib::Pipeline, 1, X, Y, int(std::ceil(Right)) - X, int(std::ceil(Bottom)) - Y);
            }
            if (!IsLocal())
                Background->Draw();
            float const Transform[12] = {1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, BoardZ};
            Win3DBindModelview(nullptr, Transform);
            Win3DDisable(kWin3DTexture2D);
            Win3DDisable(kWin3DDepthTest);
            if (IsLocal())
                DrawSystem();
            else
                DrawSector();
            Win3DEnable(kWin3DTexture2D);
            Win3DEnable(kWin3DDepthTest);
            if (IsLocal())
            {
                for (auto const& Mark : Landmarks)
                    if (Mark.Icon)
                        Mark.Icon->Draw();
            }
            else
            {
                for (auto const& Item : Stars)
                    if (Item.Icon)
                        Item.Icon->Draw();
            }
            if (FinishDiamond->Flags & kWin3DVisible)
                FinishDiamond->Draw();
            if (StartShip->Flags & kWin3DVisible)
                StartShip->Draw();
            Win3DFlushBeforeOverlayDraw();
            if (SetScissor)
                SetScissor(DALib::Pipeline, 0, 0, 0, 0, 0);
            HoverName->Draw();
        }
    };

    class ContractWindow;
    ContractWindow* Window = nullptr;

    class ContractWindow final : public NnMissionVendor
    {
        SiriusMap* Map = nullptr;
        ShipViewControl* ShipView = nullptr;
        ShipViewControl* WagonView = nullptr;
        NnTextControl* WagonCount = nullptr;
        float WagonBand = 0;
        wchar_t Multiplier = 0;
        unsigned PreviewShip = 0, WaitingForShip = 0;
        bool Dragging = false;
        WinControl* BackButton = nullptr;
        unsigned Terminal = 0, Revision = 0;
        bool IsOpen = false, CanAccept = false;

        static constexpr int VisibleRows = sizeof(SummaryBoxes) / sizeof(SummaryBoxes[0]);
        struct Contract
        {
            CargoRoute::Packet Packet;
            CargoRoute::BoardInfo Info;
            std::wstring Keywords;
            unsigned Jumps() const { return Packet.routeCount ? Packet.routeCount - 1 : 0; }
        };
        std::vector<Contract> Contracts;

        enum Field { Search, Range, Cargo, Work, Sort, Reset, FieldCount };
        struct Filter
        {
            float Left, Width;
            unsigned Label;
            WinControl* Button = nullptr;
            NnTextControl* Text = nullptr;
            std::vector<unsigned> Choices;
            unsigned Value = 0;
        };
        static constexpr float FilterY = .314f;
        Filter Filters[FieldCount] = {
            {-.565f, .236f, CargoRouteIds::Search},
            {-.320f, .175f, CargoRouteIds::Distance},
            {-.136f, .186f, CargoRouteIds::AllCargo},
            { .059f, .191f, CargoRouteIds::AllWork},
            { .259f, .208f, CargoRouteIds::Sort},
            { .476f, .048f, CargoRouteIds::Reset}
        };
        NnDropdownPopup* Popup = nullptr;
        WinControl* BriefFrame = nullptr;
        int ActiveField = -1;
        bool Editing = false, Lowered = false;
        std::wstring Query;
        std::vector<int> Visible;

        static std::wstring Label(unsigned Id)
        {
            wchar_t Text[1024] = {};
            if (Id) GetIdsStringWWithRawFallback(Id, Text, 1024);
            return Text;
        }

        bool CreateFilters()
        {
            using namespace CargoRouteIds;
            for (int I = 0; I < FieldCount; ++I)
            {
                Filter& F = Filters[I];
                float const Center[3] = {F.Left + F.Width / 2, FilterY, BoardZ};
                float const Half[3] = {F.Width / 2, .019f, 0};
                float const Pos[3] = {F.Left + .008f, FilterY + .013f, BoardZ};
                char Name[32];
                sprintf_s(Name, "FreightFilter%d", I);
                F.Button = CreateWireButtonControl(Name, "ui_select_item", Center, Half, 0, 0,
                                                    I == Search ? SearchHint : F.Label, 0, 0);
                sprintf_s(Name, "FreightFilterText%d", I);
                F.Text = static_cast<NnTextControl*>(CreateTextControl(Name, "NewsMission", Pos, nullptr,
                    F.Width - (I == Search || I == Reset ? .016f : .032f), .027f, 1.5f, 0, I == Reset, 0, 1));
                if (!F.Button || !F.Text) return false;
                F.Text->Flags &= ~kWin3DPickable;
            }
            Filters[Reset].Text->SetIds(CargoRouteIds::ClearMark);
            Filters[Range].Choices = {Distance, Local, Nearby, Regional, LongHaul};
            Filters[Sort].Choices = {CargoRouteIds::Sort, Nearest, BestPay, PayPerStop, Largest, FewestStops};
            Popup = CreateNnDropdownPopup(this);
            return Popup != nullptr;
        }

        void Layout()
        {
            bool const List = !ChoosingShip;
            if (List != Lowered)
            {
                float const Delta = List ? -.064f : .064f;
                auto Shift = [Delta](WinControl* C) {
                    C->SetOffset(C->Offset[0], C->Offset[1] + Delta, C->Offset[2]);
                };
                for (int I = 0; I < VisibleRows; ++I)
                {
                    Shift(SummaryIcons[I]); Shift(IconFrames[I]); Shift(SummaryBoxes[I]);
                    Shift(SummaryDests[I]); Shift(SummaryTitles[I]); Shift(SummaryRewards[I]);
                }
                Shift(FindChild("MissionVendorHeadlinesFrame")->AsWinControl());
                Shift(FindChild("MissionVendorVideoFrame")->AsWinControl());
                Shift(AcceptButton);
                Shift(FindChild("MissionVendorAcceptText")->AsWinControl());
                Shift(BackButton);
                SummaryScroll->Offset[1] += Delta;
                SummaryScroll->SetPosition(Position);
                Lowered = List;
            }
            FindChild("MissionVendorStoryFrame")->AsWinControl()->SetProperty(1, List, 0);
            BriefFrame->SetProperty(1, !List, 0);
            for (auto& F : Filters)
            {
                F.Button->SetProperty(1, !List, 0);
                F.Text->SetProperty(1, !List, 0);
            }
        }

        void SearchFocus(bool Active)
        {
            Editing = Active;
            Filters[Search].Button->SetProperty(0xc, Editing, 0);
            auto Text = Query;
            if (Editing) Text += L"|";
            auto* Font = Filters[Search].Text->GetFontString();
            if (!Text.empty() && Font->FontIface && Font->ScaleKey > 0)
            {
                std::wstring FromEnd(Text.rbegin(), Text.rend());
                int const Fit = Font->FontIface->ProbeString(Font->ScaleKey, FromEnd.c_str(), int(Text.size()));
                if (Fit < int(Text.size())) Text = L"\u2026" + Text.substr(Text.size() - (std::max)(0, Fit - 2));
            }
            if (Text.empty()) Filters[Search].Text->SetIds(CargoRouteIds::Search);
            else Filters[Search].Text->SetText(Text.c_str());
        }

        void ClearFilters()
        {
            Query.clear();
            SearchFocus(false);
            for (int I = Range; I <= Sort; ++I)
            {
                Filters[I].Value = Filters[I].Label;
                Filters[I].Text->SetIds(Filters[I].Label);
            }
        }

        void OpenFilter(int Index)
        {
            auto& F = Filters[Index];
            std::vector<std::wstring> Items;
            int Current = 0;
            for (unsigned Id : F.Choices)
            {
                if (Id == F.Value) Current = int(Items.size());
                Items.push_back(Label(Id));
            }
            ActiveField = Index;
            // The vendor's children sit on the HUD plane, the owner itself is at zero.
            float const Plane[3] = {Position[0], Position[1], Position[2] + BoardZ};
            Popup->WinControl::SetPosition(Plane);
            Popup->Open(F.Left, FilterY + .011f, F.Width, Items, Current);
        }

        bool Matches(Contract const& Entry, std::wstring const& Words) const
        {
            using namespace CargoRouteIds;
            auto const& Info = Entry.Info;
            unsigned const Jumps = Entry.Jumps();
            unsigned const Band = Jumps == 0 ? Local : Jumps == 1 ? Nearby : Jumps <= 3 ? Regional : LongHaul;
            if (Filters[Range].Value != Distance && Filters[Range].Value != Band) return false;
            if (Filters[Cargo].Value != AllCargo && Filters[Cargo].Value != Info.cargoType) return false;
            switch (Filters[Work].Value)
            {
                case AllWork: break;
                case FullLoad: if (!Info.peak || Info.peak != Info.capacity) return false; break;
                case ManyStops: if (Info.trip.count < 4) return false; break;
                case ReturnTrip: if (!Info.returns) return false; break;
                default: if (Filters[Work].Value != Info.workType) return false;
            }
            size_t Start = Words.find_first_not_of(L' ');
            while (Start != std::wstring::npos)
            {
                auto End = Words.find(L' ', Start);
                if (Entry.Keywords.find(Words.substr(Start, End - Start)) == std::wstring::npos) return false;
                Start = Words.find_first_not_of(L' ', End);
            }
            return true;
        }

        void FilterList()
        {
            unsigned const Previous = Selected >= 0 && Selected < int(Visible.size())
                ? Contracts[Visible[Selected]].Packet.offer : 0;
            auto Words = Query;
            FoldSearch(Words);
            Visible.clear();
            for (int I = 0; I < int(Contracts.size()); ++I)
                if (Matches(Contracts[I], Words)) Visible.push_back(I);
            auto Order = [&](int I, int J) {
                auto const& A = Contracts[I];
                auto const& B = Contracts[J];
                switch (Filters[Sort].Value)
                {
                    case CargoRouteIds::Nearest: return A.Jumps() < B.Jumps();
                    case CargoRouteIds::BestPay: return A.Packet.reward > B.Packet.reward;
                    case CargoRouteIds::PayPerStop:
                        return int64_t(A.Packet.reward) * B.Info.trip.count > int64_t(B.Packet.reward) * A.Info.trip.count;
                    case CargoRouteIds::Largest: return A.Info.peak > B.Info.peak;
                    case CargoRouteIds::FewestStops: return A.Info.trip.count < B.Info.trip.count;
                    default: return false;
                }
            };
            if (Filters[Sort].Value != CargoRouteIds::Sort)
                std::stable_sort(Visible.begin(), Visible.end(), Order);
            OfferCount = int(Visible.size());
            delete[] Offers;
            Offers = new MissionVendorProperties[OfferCount];
            int Initial = 0;
            for (int Row = 0; Row < OfferCount; ++Row)
            {
                auto const& Entry = Contracts[Visible[Row]];
                SetOffer(Offers[Row], Entry.Packet);
                if (Previous && Entry.Packet.offer == Previous) Initial = Row;
            }
            Hovered = Clicked = Selected = -1;
            ScrollOffset = (std::max)(0, Initial - VisibleRows + 1);
            SummaryScroll->SetProperty(0x37, 0, (std::max)(0, OfferCount - 1));
            SummaryScroll->SetProperty(0x38, ScrollOffset, 0);
            Map->SetProperty(1, !OfferCount, 0);
            FindChild("MissionVendorVideoFrame")->AsWinControl()->SetProperty(1, !OfferCount, 0);
            if (OfferCount) SelectOffer(Initial);
            else
            {
                StatusText.begin_mad_lib(CargoRouteIds::NoMatches);
                StatusText.end_mad_lib();
                RefreshList();
                ShowSelected();
                BackButton->SetProperty(1, 1, 0);
                HideHeading();
            }
            AcceptButton->SetProperty(2, !OfferCount || !CanAccept, 0);
            FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(2, !OfferCount || !CanAccept, 0);
        }

        void HideHeading()
        {
            MissionIcon->SetProperty(1, 1, 0);
            MissionTitle->SetProperty(1, 1, 0);
            MissionDest->SetProperty(1, 1, 0);
            MissionReject->SetProperty(1, 1, 0);
            MissionReward->SetProperty(1, 1, 0);
        }


        bool ChoosingShip = false;
        CargoRoute::ShipList Fleet;

        void CreateWagonPreview()
        {
            INI_Reader In;
            std::string const Path = std::string(NomadExeDirectory()) + "..\\DATA_EXTRA\\TRADE\\shipyard.ini";
            if (!In.open(Path.c_str(), false))
                return;
            std::string Model, Material;
            float Ypr[3] = {};
            float Size = 0;
            while (In.read_header())
            {
                if (!In.is_header("WagonPreview"))
                    continue;
                while (In.read_value())
                {
                    if (In.is_value("model")) Model = In.get_value_string();
                    else if (In.is_value("material")) Material = In.get_value_string();
                    else if (In.is_value("multiplier")) Multiplier = In.get_value_string(0)[0];
                    else if (In.is_value("size")) Size = float(In.get_value_float(0));
                    else if (In.is_value("band")) WagonBand = float(In.get_value_float(0));
                    else if (In.is_value("rotate") && In.get_num_parameters() == 3)
                        for (unsigned i = 0; i < 3; ++i) Ypr[i] = float(In.get_value_float(i));
                }
            }
            if (Model.empty() || Material.empty() || !Multiplier ||
                !(Size > 0 && Size < .5f && WagonBand > 0 && WagonBand < .5f))
                return;

            float const Side = MapSize * Size;
            float const Right = MapX + MapSize / 2;
            float const Bottom = ShipY - MapSize / 2;
            float const CenterY = Bottom + Side / 2;
            float const Still[3] = {};
            float const Position[3] = {Right - Side / 2, CenterY, BoardZ};
            float const Half[3] = {Side / 2, -Side / 2, 0};
            unsigned const Color = 0xffffffffu;
            WagonView = static_cast<ShipViewControl*>(CreateShipViewControl(
                "CargoWagonPreview", Still, Position, Ypr, Half, nullptr, false, false, &Color, &Color));
            if (!WagonView)
                return;
            WagonView->Flags &= ~kWin3DPickable;
            WagonView->SetProperty(1, 1, 0);
            WagonView->FovY = ShipView->FovY;
            if (!WagonView->LoadMesh(Model.c_str(), Material.c_str(), false, false))
                return;
            WagonView->MeasureHull();
            WagonView->SetObjectYpr(Ypr);

            float const CountPos[3] = {Right - Side - MapSize / 4, CenterY + .013f, BoardZ};
            WagonCount = static_cast<NnTextControl*>(CreateTextControl("CargoWagonCount", "NewsMission",
                CountPos, nullptr, MapSize / 4, .026f, 1.5f, 0, 1, 0, 1));
            if (WagonCount)
            {
                WagonCount->Flags &= ~kWin3DPickable;
                WagonCount->SetProperty(1, 1, 0);
            }
        }

        void ShowWagons(unsigned Count)
        {
            if (Count && !WagonView)
                CreateWagonPreview();
            if (!WagonCount)
                return;
            WagonView->SetProperty(1, Count == 0, 0);
            WagonCount->SetProperty(1, Count == 0, 0);
            if (Count)
                WagonCount->SetText((std::to_wstring(Count) + L" " + Multiplier).c_str());

            float const Lift = Count ? MapSize * WagonBand / 2 : 0;
            ShipView->ViewOffset[1] = ShipY + Lift;
            float const Size[3] = {MapSize / 2, -MapSize / 2 + Lift, 0};
            ShipView->SetViewSize(Size);
        }

        bool ReadShips()
        {
            CargoRoute::Packet Packet;
            Packet.command = CargoRoute::Command::Ships;
            Packet.target = Terminal;
            Packet.buffer = reinterpret_cast<char*>(&Fleet);
            Packet.bufferSize = sizeof(Fleet);
            if (!CargoRouteRequest(Packet) || Packet.result != CargoRoute::Result::Ready ||
                !Fleet.count || Fleet.count > std::size(Fleet.ships))
                return false;

            ShipView->FovY = Fleet.preview.fov * .5f; // SpaceCamera takes the half-angle.
            OfferCount = static_cast<int>(Fleet.count);
            delete[] Offers;
            Offers = new MissionVendorProperties[OfferCount];
            for (int Row = 0; Row < OfferCount; ++Row)
            {
                auto const& Ship = Fleet.ships[Row];
                auto& Offer = Offers[Row];
                Offer.MissionClass = 6;
                Offer.IconTextureId = 0;
                Offer.Title.begin_mad_lib(Ship.title);
                if (Ship.wagons)
                    Offer.Title.append_int(Ship.wagons);
                Offer.Title.end_mad_lib();
                Offer.Description.begin_mad_lib(CargoRouteIds::Capacity);
                Offer.Description.append_int(Ship.capacity);
                Offer.Description.end_mad_lib();
                Offer.Briefing.begin_mad_lib(Ship.wagons ? CargoRouteIds::TrainInfo : CargoRouteIds::TransportInfo);
                Offer.Briefing.end_mad_lib();
            }
            return true;
        }

        bool ReadOffers()
        {
            Contracts.clear();
            Visible.clear();
            std::set<unsigned> Seen;
            unsigned Id = 0;
            do
            {
                Contract Entry;
                auto& Packet = Entry.Packet;
                Packet.target = Terminal;
                Packet.offer = Id;
                Packet.buffer = reinterpret_cast<char*>(&Entry.Info);
                Packet.bufferSize = sizeof(Entry.Info);
                if (!CargoRouteRequest(Packet) || Packet.result != CargoRoute::Result::Ready ||
                    (Id && Packet.offer != Id))
                    return false;
                if (Packet.routeCount > std::size(Packet.routeSystems) ||
                    Entry.Info.trip.count > std::size(Entry.Info.trip.stops)) return false;
                if (!Seen.insert(Packet.offer).second)
                    break;
                Packet.buffer = nullptr;
                Packet.bufferSize = 0;
                Contracts.push_back(Entry);
                Id = Packet.alternative;
            } while (Id);


            using namespace CargoRouteIds;
            Filters[Cargo].Choices = {AllCargo};
            Filters[Work].Choices = {AllWork, FullLoad, ManyStops};
            bool HasReturn = false;
            for (auto& Entry : Contracts)
            {
                auto Add = [&](int Index, unsigned Id) {
                    auto& Items = Filters[Index].Choices;
                    if (Id && std::find(Items.begin(), Items.end(), Id) == Items.end()) Items.push_back(Id);
                };
                Add(Cargo, Entry.Info.cargoType);
                Add(Work, Entry.Info.workType);
                auto const& P = Entry.Packet;
                if (Entry.Info.returns) HasReturn = true;
                Entry.Keywords = Label(P.title) + L" " + Label(P.description) + L" " +
                                 Label(Entry.Info.cargoType) + L" " + Label(Entry.Info.workType);
                for (unsigned I = 0; I < P.routeCount; ++I)
                {
                    if (!PlayerVisitedSystem(P.routeSystems[I])) continue;
                    if (auto* System = Universe::get_system(P.routeSystems[I]))
                        Entry.Keywords += L" " + Label(System->GetStridName());
                }
                FoldSearch(Entry.Keywords);
            }
            std::sort(Filters[Cargo].Choices.begin() + 1, Filters[Cargo].Choices.end());
            std::sort(Filters[Work].Choices.begin() + 3, Filters[Work].Choices.end());
            if (HasReturn) Filters[Work].Choices.push_back(ReturnTrip);
            return !Contracts.empty();
        }

        // Keep the right end of each line clear for the reward. The complete
        // localized title is available on hover, in either language.
        void FitRow(WinControl* Control)
        {
            auto* Label = static_cast<NnTextControl*>(Control);
            auto* Font = Label->GetFontString();
            if (!Font->Text || !Font->FontIface || Font->ScaleKey <= 0) return;
            int const Width = int(.72f * Font->ScaleKey);
            int const Length = int(wcslen(Font->Text));
            int const Fit = Font->FontIface->ProbeString(Width, Font->Text, Length);
            if (Fit < Length)
            {
                std::wstring Line(Font->Text, (std::max)(0, Fit - 2));
                Line += L"\u2026";
                Label->SetText(Line.c_str());
            }
        }

        void RefreshList()
        {
            RefreshRows();
            if (!ChoosingShip)
            {
                for (int I = 0; I < VisibleRows && ScrollOffset + I < OfferCount; ++I)
                {
                    auto const& Entry = Contracts[Visible[ScrollOffset + I]];
                    FmtStr Stats;
                    Stats.begin_mad_lib(CargoRouteIds::TripStats);
                    Stats.append_int(Entry.Jumps());
                    Stats.append_int(Entry.Info.trip.count);
                    Stats.end_mad_lib();
                    wchar_t Text[1024] = {};
                    FmtStrSprintf(&Stats, Text, 1024);
                    auto Line = Label(Entry.Info.cargoType);
                    if (!Line.empty()) Line += L"  \u00b7  ";
                    Line += Text;
                    SummaryTitles[I]->SetProperty(0x1d, reinterpret_cast<uintptr_t>(Line.c_str()), 0);
                    SummaryBoxes[I]->SetProperty(3, Entry.Packet.title, 0);
                    FitRow(SummaryDests[I]);
                    FitRow(SummaryTitles[I]);
                }
            }
            if (ChoosingShip)
                for (auto* Reward : SummaryRewards)
                    Reward->SetProperty(1, 1, 0);
        }

        void SelectOffer(int Row)
        {
            Selected = Row;
            Clicked = Selected - ScrollOffset;
            RefreshList();
            ShowSelected();
            if (ChoosingShip)
            {
                // Each train shares its locomotive. Keep the view angle when only the length changes.
                ShowWagons(Fleet.ships[Row].wagons);
                unsigned const Hull = Fleet.ships[Row].ship;
                if (Hull != PreviewShip)
                {
                    auto* Ship = Archetype::GetShip(Hull);
                    if (Ship && ShipView->LoadShip(&Ship->Nickname, false, false))
                    {
                        ShipView->MeasureHull();
                        ShipView->SetObjectYpr(Fleet.preview.ypr);
                        ShipView->SetDragYpr(Fleet.preview.ypr);
                        PreviewShip = Hull;
                    }
                    ShipView->SetProperty(1, PreviewShip != Hull, 0);
                }
                BackButton->SetProperty(1, 1, 0);
                return;
            }
            ShowWagons(0);
            HideHeading();
            auto const& Entry = Contracts[Visible[Row]];
            Map->Refresh(Entry.Packet, Entry.Info.trip);
            BackButton->SetProperty(1, !Map->IsLocal(), 0);
        }

        void Accept()
        {
            if (!IsOpen || WaitingForShip || !CanAccept || Selected < 0 || Selected >= OfferCount)
                return;
            CargoRoute::Packet Packet;
            Packet.target = Terminal;
            if (ChoosingShip)
            {
                Packet.command = CargoRoute::Command::SelectShip;
                Packet.offer = Fleet.ships[Selected].id();
                bool const Sent = CargoRouteRequest(Packet);
                if (Sent && Packet.result == CargoRoute::Result::Exchanging)
                    WaitingForShip = Packet.offer;
                else if (Sent && Packet.result == CargoRoute::Result::Granted)
                    Open(Terminal);
                else
                    MissionReject->SetProperty(0x1e, CargoRouteIds::ShipUnavailable, 0);
                return;
            }
            Packet.offer = Contracts[Visible[Selected]].Packet.offer;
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
            MissionVendorProperties Row;
            SetOffer(Row, CargoRoute::Packet{});
            if (!CreateBoard(Parent, Data, &Row, 1))
                return false;

            // Fit the native frame tightly around the map and lift its accept button.
            auto* Frame = FindChild("MissionVendorVideoFrame")->AsWinControl();
            float const FramePosition[3] = {MapX, ShipY, BoardZ};
            Frame->SetProperty(6, reinterpret_cast<uintptr_t>(FramePosition), 0);
            float Half[3];
            if (WinControlHalfExtentsFromMesh(Half, &Frame->MeshHolder) && Half[0] > 0 && Half[1] > 0)
            {
                float const FrameScale[9] = {(MapSize + 0.016f) / (2 * Half[0]), 0, 0,
                                            0, (MapSize + 0.016f) / (2 * Half[1]), 0, 0, 0, 1};
                Frame->SetOrientation(FrameScale);
            }
            FindChild("MissionVendorVideoScreen")->AsWinControl()->SetProperty(1, 1, 0);
            float const ButtonPosition[3] = {0.37f, -0.021f, BoardZ};
            float const CaptionPosition[3] = {0.237f, 0.006f, BoardZ};
            AcceptButton->SetProperty(6, reinterpret_cast<uintptr_t>(ButtonPosition), 0);
            FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(6, reinterpret_cast<uintptr_t>(CaptionPosition), 0);
            // Payment remains in the selected row; this duplicate occupied the new button.
            MissionReward->SetProperty(1, 1, 0);
            Title->SetProperty(0x1e, CargoRouteIds::Contract, 0);

            float const BackPosition[3] = {0.561f, 0.263f, BoardZ};
            float const BackHalf[3] = {0.020f, 0.020f, 0};
            BackButton = CreateButtonControl("RouteMapBack", "interface\\NeuroNet\\icons\\NN_Map.3db",
                nullptr, "ui_select_item", nullptr, BackPosition, nullptr, BackHalf, 0, 0, 0, 0, 0x219c, 0, 0);
            if (!BackButton)
                return false;
            Map = new SiriusMap;
            if (!Map->Create(this, nullptr))
            {
                delete Map;
                Map = nullptr;
                return false;
            }
            float const Still[3] = {};
            float const Size[3] = {MapSize / 2, -MapSize / 2, 0};
            unsigned const Color = 0xffffffffu;
            ShipView = static_cast<ShipViewControl*>(CreateShipViewControl(
                "CargoTransportPreview", Still, FramePosition, Still, Size, nullptr, false, false, &Color, &Color));
            if (!ShipView)
                return false;
            ShipView->Flags &= ~kWin3DPickable;
            // The story mesh contains a horizontal separator for the duplicate title.
            float const Panel[3] = {-.006f, -.285f, BoardZ};
            BriefFrame = CreateStaticControl("CargoBriefFrame", "Interface\\NeuroNet\\NewsVendor\\NEWS_headlineframe.3db",
                Panel, nullptr, Still, 0, 0, 0, 1, 1, 0, 1, 0, 0, 0, Still);
            if (!BriefFrame || !CreateFilters()) return false;
            if (WinControlHalfExtentsFromMesh(Half, &BriefFrame->MeshHolder) && Half[0] > 0 && Half[1] > 0)
            {
                float const Scale[9] = {.56f / Half[0], 0, 0, 0, .145f / Half[1], 0, 0, 0, 1};
                BriefFrame->SetOrientation(Scale);
            }
            BriefFrame->Flags &= ~kWin3DPickable;
            SetProperty(1, 1, 0);
            return true;
        }

        void Open(unsigned Object, bool Ships = false)
        {
            Close();
            Terminal = Object;
            ChoosingShip = Ships;
            WaitingForShip = 0;
            Dragging = false;
            Map->SetProperty(1, ChoosingShip, 0);
            ShipView->SetProperty(1, !ChoosingShip, 0);
            Layout();
            ClearFilters();
            MissionDest->SetProperty(1, !Ships, 0);
            MissionTitle->SetProperty(1, !Ships, 0);
            MissionReject->SetProperty(1, !Ships, 0);
            FindChild("MissionVendorVideoFrame")->AsWinControl()->SetProperty(1, 0, 0);
            if (!(ChoosingShip ? ReadShips() : ReadOffers()))
                return;
            if (auto* Maneuvers = GetHudManeuvers())
                Maneuvers->StopForMenu();
            Title->SetProperty(0x1e, ChoosingShip ? CargoRouteIds::Ships : CargoRouteIds::Contract, 0);
            Revision = GetGameSessionLoadRevision();
            CanAccept = ChoosingShip || Contracts[0].Packet.canAccept != 0;
            Hovered = -1;
            if (ChoosingShip)
            {
                int Initial = 0;
                for (int Row = 0; Row < OfferCount; ++Row)
                    if (Fleet.ships[Row].id() == Fleet.selected)
                        Initial = Row;
                ScrollOffset = (std::max)(0, Initial - VisibleRows + 1);
                SummaryScroll->SetProperty(0x37, 0, OfferCount - 1);
                SummaryScroll->SetProperty(0x38, ScrollOffset, 0);
                SelectOffer(Initial);
                AcceptButton->SetProperty(2, 0, 0);
                FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(2, 0, 0);
            }
            else
            {
                Selected = -1;
                FilterList();
                RegisterEvent(1);
                Win3DSetKeyFocus(this);
            }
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
            if (!ChoosingShip)
            {
                Popup->Close();
                UnregisterEvent(1);
                Win3DSetKeyFocus(nullptr);
            }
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

        void BackToSector()
        {
            Map->ShowSector();
            BackButton->SetProperty(1, 1, 0);
        }


        bool KeyEvent(unsigned Key, unsigned char* Modifiers) override
        {
            if (!IsOpen || ChoosingShip) return false;
            if (Popup->IsOpen()) return Popup->KeyEvent(Key, Modifiers);
            if (!(*Modifiers & 2)) return false;
            if (Key == VK_F4 && (*Modifiers & 16)) return false;
            if (Key == VK_ESCAPE && !Editing)
            {
                if (OfferCount && Map->IsLocal()) BackToSector();
                else Close();
                return true;
            }
            if (Key == 'F' && (*Modifiers & 8))
            {
                SearchFocus(true);
                return true;
            }
            if (!Editing) return false;
            if (Key == 13 || Key == 27 || Key == 9)
            {
                SearchFocus(false);
                return true;
            }
            if (Key == 8)
            {
                if (!Query.empty()) Query.pop_back();
            }
            else if (Key == 46)
                Query.clear();
            else
            {
                auto Text = TypedCharacters(Key);
                if (Text.empty() || Query.size() + Text.size() > 48) return true;
                Query += Text;
            }
            SearchFocus(true);
            FilterList();
            return true;
        }

        bool OnEvent(unsigned Message) override
        {
            if (!IsOpen)
                return false;
            if (Message == 1 && !ChoosingShip)
                return Win3DDispatchKey(HudCommandRecord());
            if ((Message == 0x10 || Message == 0xf) && Popup->IsOpen())
                Popup->Close();
            else if ((Message == 0x10 || Message == 0xf) && Editing)
                SearchFocus(false);
            else if (Message == 0x10 && !ChoosingShip && OfferCount && Map->IsLocal())
                BackToSector();
            else if (Message == 0x10)
                Close();
            else if (Message == 0xf)
                Accept();
            // USER_CANCEL pops its handler before sending 0x10. A nested view
            // may have closed while the board still owns the next cancel.
            if (Message == 0x10 && IsOpen)
                HudPushCancelHandler(AsHudCmdHandler(), 0);
            return true;
        }

        bool MouseEvent(FWin3DMouseEvent const* Event) override
        {
            if (IsOpen && Editing && Event->Field1 == 2) SearchFocus(false);
            if (IsOpen && OfferCount && !ChoosingShip && !Map->IsLocal() && Event->Field0 == -1 && Event->Field1 == 2)
            {
                if (unsigned Id = Map->UnderMouse())
                {
                    Map->ShowSystem(Id);
                    BackButton->SetProperty(1, !Map->IsLocal(), 0);
                }
            }
            return IsOpen;
        }

        void Update() override
        {
            Win3D::Update();
            if (!IsOpen)
                return;
            CargoRoute::Packet Packet;
            Packet.target = Terminal;
            CargoRoute::TerminalActions Actions;
            Packet.buffer = reinterpret_cast<char*>(&Actions);
            Packet.bufferSize = sizeof(Actions);
            if (Revision != GetGameSessionLoadRevision() || !CargoRouteRequest(Packet) || Packet.result != CargoRoute::Result::Ready)
            {
                Close();
                return;
            }
            if (WaitingForShip && !Actions.exchanging)
            {
                if (Actions.selectedShip == WaitingForShip)
                {
                    Open(Terminal);
                    return;
                }
                WaitingForShip = 0;
                MissionReject->SetProperty(0x1e, CargoRouteIds::ShipUnavailable, 0);
            }
            if (ChoosingShip)
            {
                ShipView->CenterHullCamera(Fleet.preview.margin);
                if (WagonCount && (WagonView->Flags & kWin3DVisible))
                    WagonView->CenterHullCamera(Fleet.preview.margin);
                float Ray[3];
                Win3DGetMouseRay(Ray);
                bool const Rotate = (GetClientMouseButtons() & 3) && ShipView->HitTest(Ray);
                if (Rotate)
                    ShipView->DragRotate(!Dragging);
                Dragging = Rotate;
            }
            CanAccept = ChoosingShip ? Actions.ships : Packet.canAccept != 0;
            bool const Disabled = !CanAccept || !OfferCount;
            AcceptButton->SetProperty(2, Disabled, 0);
            FindChild("MissionVendorAcceptText")->AsWinControl()->SetProperty(2, Disabled, 0);
        }

        intptr_t SetProperty(int Message, uintptr_t A, uintptr_t B) override
        {
            if (Message == 0x4e)
            {
                Close();
                return 1;
            }

            if (IsOpen && !ChoosingShip && Message == 0x3e && A == reinterpret_cast<uintptr_t>(Popup))
            {
                if (ActiveField >= Range && ActiveField <= Sort)
                {
                    Filter& F = Filters[ActiveField];
                    if (B < F.Choices.size())
                    {
                        F.Value = F.Choices[B];
                        F.Text->SetIds(F.Value);
                        if (ActiveField == Sort) Selected = -1;
                        FilterList();
                    }
                }
                ActiveField = -1;
                return 1;
            }
            if (IsOpen && !ChoosingShip && Message == 0x26)
            {
                if (Editing) SearchFocus(false);
                for (int I = 0; I < FieldCount; ++I)
                {
                    if (A != reinterpret_cast<uintptr_t>(Filters[I].Button)) continue;
                    if (I == Search) SearchFocus(true);
                    else if (I == Reset)
                    {
                        ClearFilters();
                        Selected = -1;
                        FilterList();
                    }
                    else OpenFilter(I);
                    return 1;
                }
            }
            if (WaitingForShip && IsOpen && (Message == 0x3e ||
                (Message == 0x26 && A != reinterpret_cast<uintptr_t>(CloseButton))))
                return 1;
            if (Message == 0x3e && IsOpen && A == reinterpret_cast<uintptr_t>(SummaryScroll))
            {
                int const Last = (std::max)(OfferCount - VisibleRows, 0);
                ScrollOffset = std::clamp(static_cast<int>(B), 0, Last);
                Hovered = -1;
                Clicked = Selected - ScrollOffset;
                if (Clicked < 0 || Clicked >= VisibleRows)
                    Clicked = -1;
                RefreshList();
                return 1;
            }
            if ((Message == 0x2c || Message == 0x2d) && IsOpen)
            {
                for (int Row = 0; Row < VisibleRows && ScrollOffset + Row < OfferCount; ++Row)
                {
                    if (A != reinterpret_cast<uintptr_t>(IconFrames[Row]) && A != reinterpret_cast<uintptr_t>(SummaryBoxes[Row]))
                        continue;
                    Hovered = Message == 0x2c ? ScrollOffset + Row : -1;
                    IconFrames[Row]->SetProperty(Message, 0, 0);
                    SummaryBoxes[Row]->SetProperty(Message, 0, 0);
                    break;
                }
                return 1;
            }
            if (Message == 0x26 && IsOpen)
            {
                if (A == reinterpret_cast<uintptr_t>(CloseButton))
                    Close();
                else if (A == reinterpret_cast<uintptr_t>(BackButton))
                    BackToSector();
                else if (A == reinterpret_cast<uintptr_t>(AcceptButton))
                    Accept();
                else
                {
                    for (int Row = 0; Row < VisibleRows && ScrollOffset + Row < OfferCount; ++Row)
                        if (A == reinterpret_cast<uintptr_t>(IconFrames[Row]) || A == reinterpret_cast<uintptr_t>(SummaryBoxes[Row]))
                            SelectOffer(ScrollOffset + Row);
                }
                return 1;
            }
            // Cargo accepts use the route bridge. Never send the bar's MissionResponse
            // or reveal unknown systems through NnMissionVendor::SetProperty.
            return WinControl::SetProperty(Message, A, B);
        }

        void Draw() override
        {
            if (!IsOpen) return;
            bool const OpenList = Popup->IsOpen();
            if (OpenList) Popup->Flags &= ~kWin3DVisible;
            NnMissionVendor::Draw();
            if (!ChoosingShip)
                for (int I = Range; I <= Sort; ++I)
                    DrawNnDropdownCaret(static_cast<WireButtonControl*>(Filters[I].Button));
            if (OpenList)
            {
                Popup->Flags |= kWin3DVisible;
                Popup->Draw();
            }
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

void NnCargoShipOpen(unsigned Terminal) { NnCargoContractPrepare(); if (Window) Window->Open(Terminal, true); }
void NnCargoContractOpen(unsigned Terminal) { NnCargoContractPrepare(); if (Window) Window->Open(Terminal); }
void NnCargoContractClose() { if (Window) Window->Close(); }
