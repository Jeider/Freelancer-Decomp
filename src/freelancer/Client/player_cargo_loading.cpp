#include "player_cargo_loading.h"
#include "cargo_loading_bridge.h"
#include "cargo_loading_ids.h"
#include "nn_cargo_contract.h"
#include "ids_strings.h"
#include "../../Common/cargo_loading_native.h"
#include "common_misc.h"
#include "port_config.h"
#include "player_spawn.h"
#include "game_options.h"
#include "globals.h"
#include "space_letterbox.h"
#include "effect_base.h"
#include "effect_type_list.h"
#include "space_camera.h"
#include "texture_shapes.h"
#include "win3d_immediate.h"
#include "win3d_render.h"
#include "nn_arrival_text.h"
#include "menu_ui_init.h"
#include "client_cliobj.h"
#include "common_cequip.h"
#include "client_gameobj.h"
#include "client_objdb.h"
#include "hud_status_core.h"
#include "nn_text_control.h"
#include "player_behavior.h"
#include "player_magnet.h"
#include "common_iface.h"
#include <algorithm>
#include <windows.h>
#include <new>
#include <cwchar>
#include <map>

namespace PlayerCargoLoading {
namespace {
using namespace CargoLoadingMath;
CargoLoadingTest::Packet status;
CargoRoute::Packet routeStatus;
bool requested=false;
constexpr float GuidanceRange = 80;
constexpr float WireWidthScale = 4;
constexpr float LineWidthScale = 3;
char const* const GuidanceNames[] = {"CargoGuideRight", "CargoGuideUp", "CargoGuideForward"};
unsigned long const GuidanceColors[] = {0xff5588ff, 0xff66ee66, 0xffffbb66};

bool guidance(M& axes, V& delta)
{
    if (!status.cargo || !status.zoneCount || status.zones[0].distance > GuidanceRange) return false;
    if (status.status == CargoLoadingTest::Status::Aligning || status.status == CargoLoadingTest::Status::Seating ||
        status.status == CargoLoadingTest::Status::Delivering) return false;
    auto* player = static_cast<IObjRW*>(GetPlayerObjRW());
    if (!player) return false;
    Transform ship;
    ship.Rotation = player->get_orientation();
    ship.Translation = player->get_position();
    axes = frame(ship).r;
    delta = axes.inv(v(status.zones[0].entry.Translation) - v(status.cargoPose.Translation));
    return finite(delta);
}
CargoLoadingTest::Bridge bridge() {
    auto module=GetModuleHandleW(L"Server.dll");
    return module?reinterpret_cast<CargoLoadingTest::Bridge>(GetProcAddress(module,CargoLoadingTest::Export)):nullptr;
}
struct Guide final:FEffectBase {
    Guide():FEffectBase(0x2d){}
    void Kill() override {Flags08|=2;}
    unsigned char IsAlive() override {return (Flags08&2)==0;}
    unsigned char TickDraw(float,FSpaceCamera*) override {return 1;}
    float GetWorldPos(FVector* out) override {
        Vector p=status.cargo?status.cargoPose.Translation:Vector{0,0,0};
        *out={p.x,p.y,p.z};return 500;
    }
    unsigned char UpdateVisibility(float,FSpaceCamera* camera) override {
        return status.cargo&&EffectInCameraView(this,camera);
    }
    unsigned char BuildGeometry(FSpaceCamera* camera) override {
        if(!status.cargo || IsLetterboxVisible())return 0;
        auto* shape=G_EffectShapeDB.Find("line");if(!shape)return 0;
        FWin3DFuzzyLine line={};line.Texture=shape->Texture;line.SideScale=1;
        auto* eye=AsCamera(camera)->GetPosition();for(int i=0;i<3;++i)line.EyePos[i]=eye[i];
        Win3DEnable(kWin3DDepthTest);Win3DSetDepthWrite(0);Win3DDisable(kWin3DCullFace);
        Win3DApplyCamera(AsCamera(camera));
        auto edge=[&](V a,V b,float width) {
            line.Width=width*LineWidthScale;line.Start[0]=float(a.x);line.Start[1]=float(a.y);line.Start[2]=float(a.z);
            line.End[0]=float(b.x);line.End[1]=float(b.y);line.End[2]=float(b.z);
            Win3DDrawFuzzyLine(&line);
        };
        auto box = [&](T const& pose, float width, bool dashed) {
            width *= WireWidthScale;
            V corners[8];
            for (int i = 0; i < 8; ++i)
                corners[i] = corner(pose, v(status.cargoMin), v(status.cargoMax), i);
            for (int i = 0; i < 8; ++i)
                for (int bit : {1, 2, 4})
                {
                    if (i & bit) continue;
                    V start = corners[i], end = corners[i | bit];
                    if (!dashed)
                    {
                        edge(start, end, width);
                        continue;
                    }
                    double length = (end - start).length();
                    if (length < .001) continue;
                    V direction = (end - start) * (1 / length);
                    // Four metres of line, four metres of gap, fixed to the cargo.
                    for (double distance = 0; distance < length; distance += 8)
                        edge(start + direction * distance,
                             start + direction * (std::min)(distance + 4, length), width);
                }
        };

        // The carried container and its destination use the same physical bounds.
        if (status.status != CargoLoadingTest::Status::Delivering) {
            line.Color[0] = 1; line.Color[1] = .65f; line.Color[2] = .12f;
            box(frame(status.cargoPose), .45f, true);
        }
        for (unsigned n = 0; n < status.zoneCount && n < 3; ++n)
        {
            auto const& zone = status.zones[n];
            line.Color[0] = zone.ready ? .25f : .15f;
            line.Color[1] = zone.highlighted ? 1.f : .4f;
            line.Color[2] = zone.ready ? .3f : (zone.highlighted ? 1.f : .5f);
            box(frame(zone.entry), zone.highlighted ? .45f : .2f, false);
        }

        if (status.delivery) {
            // The path passes through the rear mouth and ends inside the miner.
            // Keep it visible through the hull, separately from placement arrows.
            Win3DDisable(kWin3DDepthTest);
            line.Color[0] = .2f; line.Color[1] = 1.f; line.Color[2] = .45f;
            for (unsigned i = 0; i < 3; ++i) {
                V from=v(status.deliveryPath[i]),to=v(status.deliveryPath[i+1]),left,right;
                edge(from,to,.3f);
                if (arrowHead(from,to,{eye[0],eye[1],eye[2]},left,right)) {
                    edge(to,left,.6f);edge(to,right,.6f);
                }
            }
            Win3DEnable(kWin3DDepthTest);
        }

        M axes;
        V delta;
        if (guidance(axes, delta))
        {
            // A dashed overlay remains readable behind the load or wagon.
            // Each leg and its HUD value use the player's movement axes.
            Win3DDisable(kWin3DDepthTest);
            T cargo = frame(status.cargoPose), destination = frame(status.zones[0].entry);
            // Magenta distinguishes the placement overlay from the load,
            // wagon slots and RGB movement/rotation axes, even through geometry.
            line.Color[0] = 1.f; line.Color[1] = .3f; line.Color[2] = .85f;
            for (int i = 0; i < 8; ++i)
            {
                V from = corner(cargo, v(status.cargoMin), v(status.cargoMax), i);
                V to = corner(destination, v(status.cargoMin), v(status.cargoMax), i);
                V left, right;
                if (!arrowHead(from, to, {eye[0], eye[1], eye[2]}, left, right)) continue;
                edge(from, to, .4f);
                edge(to, left, .6f);
                edge(to, right, .6f);
            }
            double components[] = {delta.x, delta.y, delta.z};
            V start = v(status.cargoPose.Translation);
            for (int axis = 0; axis < 3; ++axis)
            {
                auto color = GuidanceColors[axis];
                for (int i = 0; i < 3; ++i) line.Color[i] = ((color >> (8*i)) & 255) / 255.f;
                V end = start + axes.axes[axis] * components[axis];
                int count = (std::clamp)(int(std::abs(components[axis]) / 2) + 1, 1, 64);
                for (int step = 0; step < count; ++step)
                {
                    V a = start + (end - start) * (double(step) / count);
                    V b = start + (end - start) * ((step + .55) / count);
                    edge(a, b, .3f);
                }
                if (std::abs(components[axis]) > 1)
                {
                    V back = axes.axes[axis] * (components[axis] > 0 ? -2 : 2);
                    V wing = axes.axes[(axis + 1) % 3];
                    edge(end, end + back + wing, .3f);
                    edge(end, end + back - wing, .3f);
                }
                start = end;
            }
            line.Color[0] = 1.f; line.Color[1] = .3f; line.Color[2] = .85f;
            box(frame(status.zones[0].entry), .12f, false);
            Win3DEnable(kWin3DDepthTest);
        }
        Win3DSetDepthWrite(1);Win3DEnable(kWin3DCullFace);Win3DDisable(kWin3DBlend);return 1;
    }
};
Guide* guide=nullptr;
std::map<unsigned short,long> boundInstances;
void refreshEquipment() {
    auto* host=ClientObjDb_FindObject(status.carrier,0);
    auto* object=host?host->cobject():nullptr;
    if(!object||(object->ObjectClass!=CObject::ClassShip && object->ObjectClass!=CObject::ClassSolar))return;
    auto* ship=static_cast<CEqObj*>(const_cast<CObject*>(object));
    CEquipTraverser walk(EquipTypeCargoPod);
    for(auto* item=ship->EquipManager.Traverse(walk);item;item=ship->EquipManager.Traverse(walk)) {
        auto* pod=CECargoPod::cast(item);
        if(!pod||!pod->IsConnected())continue;
        auto old=boundInstances.find(pod->GetID());
        if(old!=boundInstances.end()&&old->second==pod->GetRootIndex())continue;
        // SP shares the server equipment. CargoPod has no client FX wrapper;
        // only its new render instance needs material binding, exactly once.
        Archetype::HookUpInstanceTreeMaterials(pod->GetRootIndex());
        boundInstances[pod->GetID()]=pod->GetRootIndex();
    }
}
void showCaption(unsigned ids) {
    wchar_t text[256]{};
    GetIdsStringWWithRawFallback(ids,text,256);
    NnArrivalTextShowCaption(text);
}
void caption(CargoLoadingTest::Status value) {
    using CargoLoadingTest::Status;
    unsigned ids=0;
    switch(value) {
    case Status::Releasing: ids=CargoLoadingIds::Releasing;break;
    case Status::Released: ids=CargoLoadingIds::Released;break;
    case Status::SlowDown: ids=CargoLoadingIds::SlowDown;break;
    case Status::Aligning: ids=CargoLoadingIds::Aligning;break;
    case Status::Cancelled: ids=CargoLoadingIds::Cancelled;break;
    case Status::Failed: ids=CargoLoadingIds::Failed;break;
    case Status::Delivering: ids=CargoLoadingIds::Delivering;break;
    case Status::DeliveryRejected: ids=CargoLoadingIds::DeliveryRejected;break;
    case Status::Delivered: {
        wchar_t format[128]{},text[160]{};
        GetIdsStringWWithRawFallback(CargoLoadingIds::Delivered,format,128);
        swprintf_s(text,format,status.delivered);
        NnArrivalTextShowCaption(text);
        break;
    }
    case Status::Mounted: {
        wchar_t format[128]{},text[160]{};
        GetIdsStringWWithRawFallback(CargoLoadingIds::Mounted,format,128);
        swprintf_s(text,format,status.mounted,status.total);
        NnArrivalTextShowCaption(text);
        break;
    }
    default: break;
    }
    if(ids)showCaption(ids);
    if(value==Status::Released || value==Status::Mounted || value==Status::Delivered)
        PlayOrRewindUiSoundSlot(FindUiSoundSlot("ui_equip_mount04"));
}
}
void Reset() {
    if(guide){EffectTypeListUnlinkAndRelease(guide);guide->Release();guide=nullptr;}
    if(requested&&SinglePlayer())if(auto fn=bridge()) {
        CargoLoadingTest::Packet p;p.player=GetPlayerConnectionId();p.revision=GetGameSessionLoadRevision();p.reset=1;fn(&p);
    }
    requested=false;status={};routeStatus={};boundInstances.clear();NnCargoContractClose();
}
bool Service(CargoLoadingTest::Packet& request) {
    if (!SinglePlayer() || !PortConfigInt("CargoLoadingTest","enabled",0)) return false;
    auto fn=bridge();if (!fn) return false;
    request.player=GetPlayerConnectionId();request.revision=GetGameSessionLoadRevision();
    return fn(&request)!=0 && request.service!=0;
}
void Tick(float dt,bool docking) {
    if(!SinglePlayer())return;
    routeStatus={};bool route=CargoRouteRequest(routeStatus) && routeStatus.active;
    if(!route && !PortConfigInt("CargoLoadingTest","enabled",0))return;
    auto fn=bridge();if(!fn)return;
    CargoLoadingTest::Packet p;p.player=GetPlayerConnectionId();p.revision=GetGameSessionLoadRevision();
    p.dt=dt;p.suspended=docking||IsLetterboxVisible();
    auto* player = static_cast<IObjRW*>(GetPlayerObjRW());
    auto* object = player ? static_cast<IObjInspectImpl*>(player)->Object : nullptr;
    CETractor* magnet = nullptr;
    if (object && object->ObjectClass == CObject::ClassShip)
        magnet = PlayerMagnet::Find(static_cast<CShip*>(object));
    if(route && routeStatus.restoreControl && routeStatus.magnetEnabled && magnet) {
        if(!PlayerMagnet::IsActive(*magnet))PlayerMagnet::Toggle(*magnet);
        if(PlayerMagnet::IsActive(*magnet)) {
            CargoRoute::Packet restore;restore.command=CargoRoute::Command::RestoreControl;restore.magnet=magnet->GetID();
            CargoRouteRequest(restore);
        }
    }
    if(route && routeStatus.restoreControl && object && !magnet) {
        CargoRoute::Packet restore;restore.command=CargoRoute::Command::RestoreControl;
        CargoRouteRequest(restore);
    }
    if (magnet && PlayerMagnet::IsActive(*magnet)) p.magnet = magnet->GetID();
    if(!fn(&p)){status.zoneCount=0;status.cargo=0;return;}
    requested=true;bool created=p.carrier&&!status.carrier;
    auto old=status.status;unsigned event=status.event,delivered=status.delivered;
    if(status.carrier!=p.carrier)boundInstances.clear();
    status=p;
    if(status.carrier)refreshEquipment();
    if(!guide) {
        void* memory=EffectAlloc(sizeof(Guide));
        if(memory){guide=::new(memory) Guide;EffectTypeListLink(guide);}
    }
    if(created && !route) {
        showCaption(PortConfigInt("CargoDeliveryTest","enabled",0) ? CargoLoadingIds::DeliveryReady :
            status.source?CargoLoadingIds::ReadyAtSource:CargoLoadingIds::Ready);
    } else if(status.delivered>delivered)caption(CargoLoadingTest::Status::Delivered);
    else if(old!=status.status||event!=status.event)caption(status.status);
}
void UpdateHud(WinControl* host, bool visible)
{
    M axes;
    V delta;
    bool show = visible && guidance(axes, delta) &&
        status.status != CargoLoadingTest::Status::Aligning &&
        status.status != CargoLoadingTest::Status::Seating;
    bool ru = _stricmp(PortLanguage(), "ru") == 0;
    wchar_t const* positive[] = {ru ? L"\u0412\u043f\u0440\u0430\u0432\u043e" : L"Right", ru ? L"\u0412\u0432\u0435\u0440\u0445" : L"Up", ru ? L"\u041d\u0430\u0437\u0430\u0434" : L"Back"};
    wchar_t const* negative[] = {ru ? L"\u0412\u043b\u0435\u0432\u043e" : L"Left", ru ? L"\u0412\u043d\u0438\u0437" : L"Down", ru ? L"\u0412\u043f\u0435\u0440\u0451\u0434" : L"Forward"};
    double components[] = {delta.x, delta.y, delta.z};
    for (int axis = 0; axis < 3; ++axis)
    {
        auto* label = static_cast<NnTextControl*>(host->FindChild(GuidanceNames[axis]));
        if (!label && show)
        {
            float position[3] = {.19f, .10f - axis * .028f, 0};
            label = static_cast<NnTextControl*>(host->CreateTextControl(GuidanceNames[axis],
                "HudSmall", position, nullptr, .29f, .025f, 1, 0, 0, 0, 1));
        }
        if (!label) continue;
        label->SetProperty(1, !show, 0);
        label->Flags &= ~(kWin3DPickable | kWin3DActive);
        if (!show) continue;
        wchar_t text[96];
        double distance = std::abs(components[axis]);
        swprintf_s(text, L"%ls: %.1f %ls", components[axis] >= 0 ? positive[axis] : negative[axis],
                   distance < .05 ? 0 : distance, ru ? L"\u043c" : L"m");
        label->SetText(text);
        label->SetProperty(0x33, reinterpret_cast<uintptr_t>(&GuidanceColors[axis]), 1);
    }
}

void DrawHud(WinControl* host)
{
    for (auto* name : GuidanceNames)
        if (auto* label = host->FindChild(name)) label->Draw();
}
}
