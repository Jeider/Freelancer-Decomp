// Port radar with vector geometry extracted from the Beta radar ring.
#include "hud_radar.h"
#include "runtime_hitch_log.h"
#include "native_subtitles.h"
#include "radar_projection.h"
#include "radar_frame.h"
#include "radar_contacts.h"
#include "radar_symbols.h"
#include "radar_danger.h"
#include "player_spawn.h"
#include "missile_marks.h"
#include "hud_status_core.h"
#include "globals.h"
#include "input_manager.h"
#include "nn_button_control.h"
#include "hud_interface_ids.h"

#include "common_cequip.h"
#include "common_cobject.h"
#include "common_cobjdb.h"
#include "common_csys.h"
#include "common_iface.h"
#include "common_ini.h"
#include "sensor_detection.h"
#include "common_spatial.h"
#include "DALib.h"
#include "engine/engbase.h"
#include "game_options.h"
#include "nn_modal.h"
#include "player_behavior.h"
#include "space_camera.h"
#include "space_letterbox.h"
#include "star_sys.h"
#include "win3d.h"
#include "win3d_render.h"
#include "win3d_renderables.h"
#include "render/IRenderPipeline.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include "radar_wireframe.h"
#include "radar_passages.h"

namespace
{
    HUDFACTORY<HUD_Radar> RadarFactory("Radar");
    HUD_Radar* ActiveRadar = nullptr;
    RadarProjection::BatchSpace DrawSpace = {};
    RadarWireframe::Layer WireframeLayer;

    bool IsParentedSolar(CObject const* object)
    {
        return object && (object->ObjectClass & CObject::ClassSolar) == CObject::ClassSolar &&
            !static_cast<CSolar const*>(object)->GetParentNickname().IsEmpty();
    }

    Archetype::Solar const* SolarArch(CObject const* object)
    {
        return object && (object->ObjectClass & CObject::ClassSolar) == CObject::ClassSolar
            ? static_cast<CSolar const*>(object)->solararch() : nullptr;
    }

    bool ValuableInRange(IObjRW* contact,CEScanner const* scanner,Vector const& origin,float range)
    {
        if (!contact || !scanner || !scanner->IsFunctioning()) return false;
        float const interference = (std::max)(scanner->Owner->get_scanner_interference(), contact->get_scanner_interference());
        float const reach = (std::min)(range, SensorDetection::EffectiveRange(
            scanner->ScannerArch()->GetValuableDetectionRange(), interference));
        return SensorDetection::InRange(origin,contact->get_position(),reach) &&
            SensorDetection::IsValuable(contact->cobject());
    }

    bool MiningInRange(IObjRW* contact,CEScanner const* scanner,Vector const& origin,float range,
                       SensorDetection::Radar const& radar)
    {
        auto const* arch=contact ? SolarArch(contact->cobject()) : nullptr;
        if(!arch || arch->bRadarHidden ||
           IsParentedSolar(contact->cobject()) || contact->is_dying()) return false;
        if (ValuableInRange(contact,scanner,origin,range)) return true;
        if (!arch->bRadarMining) return false;
        // Unlike the shared CEScanner filter this deliberately accepts explicitly
        // tagged NON_TARGETABLE solars. Detection distance/interference still apply.
        float const detection=radar.AtTarget(contact->get_scanner_interference());
        if(!std::isfinite(detection) || detection<=0) return false;
        double const reach=(std::min)(range,detection);
        Vector const& pos=contact->get_position();
        double const x=double(pos.x)-origin.x,y=double(pos.y)-origin.y,z=double(pos.z)-origin.z;
        return x*x+y*y+z*z<=reach*reach;
    }

    struct Blip
    {
        RadarProjection::Contact point;
        unsigned color;
        bool selected;
        RadarSymbols::Kind kind;
        float physicalRadius;
        bool incoming;
        bool hostile;
        unsigned id;
        bool marked;
        RadarProjection::Direction direction;
    };

    bool BlipBefore(Blip const& a,Blip const& b)
    {
        if(a.incoming!=b.incoming) return a.incoming;
        if(a.marked!=b.marked) return a.marked;
        if(a.selected!=b.selected) return a.selected;
        return a.point.distanceSquared<b.point.distanceSquared;
    }

    bool IsRadarTorpedo(Archetype::Munition const* ammo)
    {
        if (!ammo) return false;
        if (ammo->HpType == HpTypeTorpedo || ammo->HpType == HpTypeTorpedoSpecial1 ||
            ammo->HpType == HpTypeTorpedoSpecial2) return true;

        // The gunboat and player torpedoes also use hp_gun. They share the
        // torpedoes model directory, even when mission marking is switched off.
        char const* path = ammo->DaArchetype.Value;
        if (!path) return false;
        for (auto p = path; *p; ++p)
        {
            if (p != path && p[-1] != '\\' && p[-1] != '/') continue;
            if (!_strnicmp(p, "torpedoes", 9) && (p[9] == '\\' || p[9] == '/')) return true;
        }
        return false;
    }

    bool MissileBlip(IObjRW* contact,IObjDB* db,SensorDetection::Radar const& radar,IObjRW* player,
                     IObjRW* selected,float range,RadarProjection::Layout const& layout,float phase,Blip& blip)
    {
        auto const* object=contact ? contact->cobject() : nullptr;
        if(!object || object->ObjectClass!=CObject::ClassGuided || contact->is_dying() ||
           !contact->is_targetable()) return false;
        auto const* missile=static_cast<CGuided const*>(object);
        if(!missile->is_alive()) return false;
        float const detection=radar.AtTarget(contact->get_scanner_interference());
        if(!std::isfinite(detection)||detection<=0) return false;
        auto const& transform=player->get_transform();
        auto const& position=contact->get_position();
        RadarProjection::Contact point;
        // Detection and zoom both restrict visibility; project using the displayed scale.
        if(!RadarProjection::Project({position.x,position.y,position.z},
            {transform.Translation.x,transform.Translation.y,transform.Translation.z},
            transform.Rotation.E,range,layout,point) ||
            point.distanceSquared>double(detection)*detection) return false;
        IObjRW* target=nullptr;
        if (contact->get_target(target) != 0) target = nullptr;
        bool const incoming=target && target->get_id()==player->get_id();
        unsigned const ownerId=missile->get_owner();
        int const attitude=ownerId==player->get_id() ? 1 : GetAttitudeClass(player,db->FindById(&ownerId));
        blip={point,RadarSymbols::MissileColor(attitude,incoming,phase),contact==selected,
              RadarSymbols::Kind::Missile,0,incoming,incoming || attitude == -1,0,false,{}};
        blip.marked = IsAutoMarkedMissile(contact);
        if (blip.marked && !incoming)
            blip.color = 0xffe35bu;
        if (IsRadarTorpedo(missile->munitionarch()))
        {
            blip.kind = RadarSymbols::Kind::Torpedo;
            if (target && !target->is_dying())
            {
                auto const& aim = target->get_position();
                blip.direction = RadarProjection::ProjectDirection(
                    {aim.x-position.x, aim.y-position.y, aim.z-position.z}, transform.Rotation.E, layout);
            }
            if (blip.direction.x == 0 && blip.direction.y == 0)
            {
                auto const velocity = contact->get_velocity();
                blip.direction = RadarProjection::ProjectDirection(
                    {velocity.x, velocity.y, velocity.z}, transform.Rotation.E, layout);
            }
        }
        return true;
    }

    int CollectMissiles(IObjDB* db,SensorDetection::Radar const& radar,IObjRW* player,IObjRW* selected,
                        float range,RadarProjection::Layout const& layout,float phase,Blip* blips,int capacity)
    {
        if(!db || radar.range<=0 || range<=0 || capacity<=0) return 0;
        // A dedicated walk avoids the shared 256-contact cache hiding incoming missiles.
        // Keep only the best `capacity` contacts, with bounded storage even in large battles.
        struct {void* cursor;void* head;unsigned mask;} iter={nullptr,nullptr,RadarSymbols::MissileMask};
        int used=0;
        for(auto* contact=db->GetNext(&iter);contact;contact=db->GetNext(&iter))
        {
            Blip blip;
            if(!MissileBlip(contact,db,radar,player,selected,range,layout,phase,blip)) continue;
            if(used<capacity)
            {
                blips[used++]=blip;
                std::push_heap(blips,blips+used,BlipBefore);
            }
            else if(BlipBefore(blip,blips[0]))
            {
                std::pop_heap(blips,blips+used,BlipBefore);
                blips[used-1]=blip;
                std::push_heap(blips,blips+used,BlipBefore);
            }
        }
        return used;
    }

    struct MissionRadarFilter : ScanList::Filter
    {
        IObjRW* player;
        SensorDetection::Radar const& radar;

        MissionRadarFilter(IObjRW* player, SensorDetection::Radar const& radar)
            : player(player), radar(radar) {}

        bool add_obj(IObjRW* contact) override
        {
            if (!contact || contact->get_id()==player->get_id() ||
                !contact->is_targetable() || contact->is_dying()) return false;
            float const reach=radar.AtTarget(contact->get_scanner_interference());
            return SensorDetection::InRange(player->get_position(),contact->get_position(),reach);
        }
    };

    int CollectContacts(IObjRW* player, CShip const* ship, CEScanner* scanner, float displayRange,
                        RadarProjection::Layout layout, bool showSolars, int maxContacts,
                        float missileBlinkPhase, Blip* blips, MissionRadar::View const& mission)
    {
        SensorDetection::Radar const radar(scanner, mission.detection);
        float const range = RadarDanger::ScanRange(radar.range, displayRange, layout);
        if (range <= 0) return 0;
        unsigned const mask = RadarSymbols::ShipMask | RadarSymbols::LootMask | (showSolars ? RadarSymbols::SolarMask : 0);
        int used = 0;
        IObjRW* selected = nullptr;
        player->get_target(selected);
        Transform const& transform = player->get_transform();
        unsigned const playerId = player->get_id();
        auto append=[&](IObjRW* contact,bool mining)
        {
            if (!contact || IsParentedSolar(contact->cobject()))
                return;
            for (auto const& zone : mission.contacts)
                if (contact->get_id() == zone.id) return;
            auto const* solar=SolarArch(contact->cobject());
            if(solar && (solar->GetRadarWireframe() || solar->bRadarHidden || (!mining && solar->bRadarMining))) return;
            bool const valuable = ValuableInRange(contact,scanner,transform.Translation,range);
            unsigned type = 0;
            if (contact->get_type(type) != 0 ||
                !RadarProjection::Accept(contact->get_id(), playerId, type, mining ? ~0u : mask,
                                         mining || contact->is_targetable(), contact->is_dying(),valuable))
                return;
            // Ordinary targetable solars already come through the native scan.
            // Avoid a second marker when the dedicated mining/value pass sees them.
            if (mining)
                for (int i=0;i<used;++i)
                    if (blips[i].id == contact->get_id()) return;
            auto const kind=valuable ? RadarSymbols::Kind::Valuable :
                mining ? RadarSymbols::Kind::Triangle : RadarSymbols::Classify(type);
            float physicalRadius=0;
            Vector position = contact->get_position();
            if(kind==RadarSymbols::Kind::Planet)
            {
                Vector center;
                if(contact->get_physical_radius(physicalRadius,center)!=0 ||
                    !std::isfinite(physicalRadius) || physicalRadius<=0) return;
                position=center; // Physical centre is world-space, including the model offset.
            }
            RadarProjection::Contact point;
            if (!RadarProjection::Project({position.x,position.y,position.z},
                                          {transform.Translation.x,transform.Translation.y,transform.Translation.z},
                                          transform.Rotation.E, range, layout, point,physicalRadius))
                return;
            // Match native HUD: the contact's attitude towards the player matters.
            int const attitude = mining ? 0 : GetAttitudeClass(player, contact);
            unsigned const color = RadarSymbols::ContactColor(kind,attitude);
            blips[used++] = {point, color, contact == selected, kind,physicalRadius,false,attitude == -1,contact->get_id(),false,{}};
        };
        auto appendScan=[&](ScanList const& scans)
        {
            for (int i=0; i<scans.Count && i<256; ++i)
                append(ObjRwFromWatchable(const_cast<Watchable*>(scans.Entries[i].target())),false);
        };
        if (mission.detection > 0 && ship->ObjectDb)
        {
            // Keep mission-only contacts out of the scanner cache shared by other HUDs.
            MissionRadarFilter filter(player,radar);
            ScanList scan;
            scan.add_in_range(transform.Translation,range,ship->ObjectDb,mask,&filter);
            appendScan(scan);
        }
        else
        {
            scanner->scan_for_types(mask);
            appendScan(scanner->Scans);
        }
        if(showSolars && range>0 && ship->ObjectDb)
        {
            auto* bucket=static_cast<ISpatialPartition*>(ship->ObjectDb->GetBucket(0xfdffu));
            if(bucket)
            {
                Geometry::Sphere sphere;
                sphere.Center=transform.Translation;
                sphere.Radius=range;
                FSpatialQueryResult query;
                query.Capacity=0x800;query.Count=0;
                if(bucket->QuerySphere(&sphere,&query))
                    for(unsigned i=0;i<(std::min)(query.Count,query.Capacity);++i)
                    {
                        auto* contact=static_cast<IObjRW*>(query.Items[i]);
                        if(MiningInRange(contact,scanner,sphere.Center,range,radar)) append(contact,true);
                    }
            }
        }
        used+=CollectMissiles(ship->ObjectDb,radar,player,selected,range,layout,missileBlinkPhase,
                              blips+used,maxContacts);
        return used;
    }

    float DisplayRange(CEScanner const* scanner, MissionRadar::View const& mission, float factor)
    {
        if (mission.range > 0) return RadarProjection::EffectiveRange(mission.range, factor);
        return scanner && scanner->IsFunctioning() ? RadarProjection::EffectiveRange(scanner->GetRadarRange(),factor) : 0;
    }

    std::vector<RadarDanger::Zone> ProjectZones(IObjRW* player, MissionRadar::View const& mission,
                                                float range, RadarProjection::Layout const& layout)
    {
        std::vector<RadarDanger::Zone> zones;
        if (mission.contacts.empty()) return zones;
        auto const& transform = player->get_transform();
        auto const& p = transform.Translation;
        zones.reserve(mission.contacts.size());
        for (auto const& contact : mission.contacts)
        {
            RadarDanger::Zone zone;
            if (RadarDanger::Project(contact,{p.x,p.y,p.z},transform.Rotation.E,range,layout,zone))
                zones.push_back(zone);
        }
        return zones;
    }

    void Line(float ax, float ay, float bx, float by, unsigned color, float width = 1.0f)
    {
        float a[3], b[3];
        RadarProjection::ToBatch(DrawSpace, ax, ay, a);
        RadarProjection::ToBatch(DrawSpace, bx, by, b);
        // Same pixel-space, feathered line batch used by native target brackets.
        // It owns state setup/restore and capacity flushing; no raw RP9 state.
        Win3DImmedDrawLine(a, b, color, color & 0xffffffu, width);
    }

    void DrawBlip(Blip const& b, float alpha, float size,float range,RadarProjection::Layout const& layout)
    {
        if (b.marked) size *= 1.7f;
        RadarSymbols::Emit(b.point,b.kind,b.physicalRadius,range,layout,b.color,b.selected,alpha,size,Line,b.direction);
    }
}

HUD_Radar::~HUD_Radar()
{
    WireframeLayer.Clear();
    if (ActiveRadar==this) ActiveRadar=nullptr;
}

bool RadarMessageAnchor(float& x, float& y)
{
    return ActiveRadar && ActiveRadar->MessageAnchor(x,y);
}

bool RadarIsEnabled()
{
    return ActiveRadar && ActiveRadar->IsOpen();
}

bool HUD_Radar::MessageAnchor(float& x, float& y) const
{
    auto* camera=Win3DGetCamera();
    auto const* view=camera ? camera->GetViewport() : nullptr;
    RadarProjection::Layout layout={};
    if (!enabled || !IsOpen() || !view || camera->XScale<=0 || camera->YScale==0 ||
        !RadarProjection::MakeLayout({view[0],view[1],view[2],view[3]},
                                     centerX,centerY,radius,ellipse,elevation,layout,GetSavedRadarTopView())) return false;
    x=(layout.x-camera->ScreenCenterX)/camera->XScale;
    y=(layout.y-layout.radius*layout.ellipse-camera->ScreenCenterY)/camera->YScale+.045f;
    return true;
}

HUD_Radar::HUD_Radar(INI_Reader& reader)
{
    HUDItem::Name = "Radar";
    while (reader.read_value())
    {
        if (reader.is_value("enabled")) enabled = reader.get_value_bool(0);
        else if (reader.is_value("show_solars")) showSolars = reader.get_value_bool(0);
        else if (reader.is_value("center")) { centerX = reader.get_value_float(0); centerY = reader.get_value_float(1); }
        else if (reader.is_value("radius")) radius = reader.get_value_float(0);
        else if (reader.is_value("ellipse")) ellipse = reader.get_value_float(0);
        else if (reader.is_value("elevation")) elevation = reader.get_value_float(0);
        else if (reader.is_value("sweep_speed")) sweepSpeed = reader.get_value_float(0);
        else if (reader.is_value("opacity")) opacity = reader.get_value_float(0);
        else if (reader.is_value("range_index")) rangeIndex = reader.get_value_int(0);
        else if (reader.is_value("range_scales"))
            for (int i = 0; i < 3; ++i) ranges[i] = reader.get_value_float(i);
        else if (reader.is_value("max_contacts")) maxContacts = reader.get_value_int(0);
    }
    rangeIndex = (std::max)(0, (std::min)(2, rangeIndex));
    defaultRangeIndex = static_cast<unsigned>(rangeIndex);
    maxContacts = (std::max)(1, (std::min)(256, maxContacts));
    opacity = RadarProjection::Bounded(opacity, 0, 1, 0.8f);
    sweepSpeed = RadarProjection::Bounded(sweepSpeed, 0, 180, 45);
    for (float& value : ranges) value = RadarProjection::Bounded(value, .01f, 1.f, 1.f);
    std::sort(ranges, ranges + 3);
}

bool HUD_Radar::Init()
{
    // With no section the factory is never invoked; a disabled section creates
    // no active item, scanner work, assets or rendering work.
    FDUMP(0x100002, "HUD_RADAR Init path='%s' enabled=%d center=%.3f,%.3f radius=%.3f opacity=%.3f\n",
          GetHudIniPath(), enabled ? 1 : 0, centerX, centerY, radius, opacity);
    if (!enabled)
        return false;
    SetOffset(0.0f, 0.0f, -1.0f);
    SetPosition(Position);
    Win3D::SetName("HUD_Radar");
    ClassName = "HUD_Radar";
    Flags &= ~kWin3DPickable;
    // Register in the same late Win3D pass as DamageIndicator/CruiseProgress.
    // HUDItem::Render remains a no-op; no immediate early-camera flush occurs.
    if (!Win3D::Create(nullptr, nullptr)) return false;
    float const zero[3] = {}, half[3] = {.022f,.022f,0};
    float const rangeHalf[3] = {RadarProjection::RangeButtonHalfWidth,.022f,0};
    background=CreateStaticControl("RadarBackground", "Interface\\HUD\\HUD_radar_background.3db",
        zero,nullptr,zero,0,0,0,1,0,0,1,0,0,0,zero);
    if (!background || !ClientMeshHolderHasInstance(&background->MeshHolder)) return false;
    background->Flags &= ~kWin3DPickable;
    char const* const paths[] = {"Interface\\HUD\\HUD_radar_range1.3db",
                                "Interface\\HUD\\HUD_radar_range2.3db",
                                "Interface\\HUD\\HUD_radar_range3.3db",
                                "Interface\\HUD\\HUD_radar.3db",
                                "Interface\\HUD\\HUD_target_view1.3db",
                                "Interface\\HUD\\HUD_target_view2.3db"};
    char const* const names[] = {"RadarRange1", "RadarRange2", "RadarRange3", "RadarToggle", "RadarProjection1", "RadarProjection2"};
    int const tips[] = {0, 0, 0, 1444, HudIds::TargetVanilla, HudIds::TargetTop};
    for (int i=0;i<6;++i)
    {
        auto* control = CreateButtonControl(names[i],
            paths[i], nullptr, "ui_select_item", nullptr, zero, nullptr, i<3 ? rangeHalf : half,
            0, 0, 0, 0, tips[i], 0, 0);
        if (!control) return false;
        if (i<3) rangeButtons[i]=control;
        else if(i==3) toggleButton=control;
        else projectionButtons[i-4]=control;
        auto* button = static_cast<NnButtonControl*>(control);
        button->SetMesh(paths[i], nullptr);
        button->MontageTile = nullptr;
        if (i!=3) button->SetProperty(0x36,0,0);
        if (ClientMeshHolderHasInstance(&button->MeshHolder))
        {
            float extent=0, origin[3]={};
            DALib::Engine->GetInstanceExtent(button->MeshHolder.EngineInstance,1,&extent,origin);
            if (std::isfinite(extent) && extent>0)
            {
                float orientation[9];
                for(int axis=0;axis<9;++axis) orientation[axis]=button->Orientation[axis]*.022f/extent;
                button->SetOrientation(orientation);
            }
        }
    }
    ActiveRadar=this;
    UpdateButtons();
    return true;
}

bool HUD_Radar::IsOpen() const
{
    return GetSavedRadarEnabled() ||
        (autoRevision == GetGameSessionLoadRevision() && GetSavedRadarAutoMode() && autoState.Open());
}

void HUD_Radar::UpdateAutoVisibility(float dt)
{
    unsigned const mode = GetSavedRadarAutoMode(), revision = GetGameSessionLoadRevision();
    if (mode != autoMode || revision != autoRevision)
    {
        if (revision != autoRevision) deployment = {};
        autoMode = mode; autoRevision = revision;
        autoState = {}; autoPoll = 0;
    }
    if (!mode || !CanShow()) { autoState = {}; autoPoll = 0; return; }
    if (!std::isfinite(dt) || dt <= 0) return;
    autoPoll -= dt;
    if (autoPoll <= 0)
    {
        autoPoll = .2f;
        autoState.match = false;
        auto* player = static_cast<IObjRW*>(GetPlayerObjRW());
        auto const* object = player && player != reinterpret_cast<IObjRW*>(static_cast<intptr_t>(-0xc)) ?
            player->cobject() : nullptr;
        auto* camera = Win3DGetCamera();
        auto const* view = camera ? camera->GetViewport() : nullptr;
        RadarProjection::Layout layout;
        if (object && (object->ObjectClass & CObject::ClassShip) == CObject::ClassShip && view &&
            RadarProjection::MakeLayout({view[0],view[1],view[2],view[3]},centerX,centerY,radius,ellipse,elevation,layout,GetSavedRadarTopView()))
        {
            auto const* ship = static_cast<CShip const*>(object);
            auto* scanner = CEScanner::cast(const_cast<CEquip*>(ship->EquipManager.FindFirst(EquipTypeScanner)));
            float const range = DisplayRange(scanner,missionRadar,ranges[rangeIndex]);
            autoState.match = !ProjectZones(player,missionRadar,range,layout).empty();
            Blip blips[256+0x800+256];
            int const count = CollectContacts(player,ship,scanner,range,layout,showSolars,maxContacts,missileBlinkPhase,blips,missionRadar);
            for (int i=0; i<count; ++i)
                if (mode == 1 || blips[i].hostile || blips[i].marked) { autoState.match = true; break; }
            // A manual close lasts through a reload until the contacts clear.
            if (GetSavedRadarSuppressed())
            {
                if (autoState.match) autoState.Close();
                else if (range > 0) SetSavedRadarEnabled(false);
            }
        }
    }
    autoState.Step(dt);
}

void HUD_Radar::Update()
{
    if (IsSpaceInitInProgress() || WireframeLayer.system != StarSysGetActiveSystemId()) WireframeLayer.Clear();
    float const dt=static_cast<float>(GetClientFrameTimeCapped());
    auto* player=static_cast<IObjRW*>(GetPlayerObjRW());
    auto const* object=player && player!=reinterpret_cast<IObjRW*>(static_cast<intptr_t>(-0xc))
        ? player->cobject() : nullptr;
    float const previousRange = missionRadar.range;
    MissionRadar::Read(GetPlayerConnectionId(), object ? player->get_id() : 0, StarSysGetActiveSystemId(), missionRadar);
    if (missionRadar.range <= 0)
        rangeIndex = static_cast<int>(GetSavedRadarRange(defaultRangeIndex));
    else if (missionRadar.range != previousRange || autoRevision != GetGameSessionLoadRevision())
        rangeIndex = 2;
    UpdateAutoVisibility(dt);
    deployment.Step(IsOpen(), dt);
    bool const running=deployment.Running(IsOpen());
    if(std::isfinite(dt) && dt>0) missileBlinkPhase=std::fmod(missileBlinkPhase+dt,.5f);
    if (running) sweepAngle = std::fmod(sweepAngle + sweepSpeed * 0.01745329252f *
                         dt, 6.28318530718f);
    if (running && object && (object->ObjectClass & CObject::ClassShip)==CObject::ClassShip && !IsSpaceInitInProgress())
    {
        unsigned const system=StarSysGetActiveSystemId();
        bool const inLane=static_cast<CShip const*>(object)->is_using_tradelane();
        if ((lastSystem && system!=lastSystem) || (inLane && !wasInLane))
        {
            ringMotion.ship=player->get_id();
            ringMotion.FaceForward();
        }
        lastSystem=system;
        wasInLane=inLane;
        // Native angular velocity is world-space; steering uses ship-local X/Y.
        Vector const velocity=player->get_angular_velocity();
        auto const& r=player->get_transform().Rotation.E;
        float const pitch=velocity.x*r[0][0]+velocity.y*r[1][0]+velocity.z*r[2][0];
        float const yaw=velocity.x*r[0][1]+velocity.y*r[1][1]+velocity.z*r[2][1];
        bool const steeringActive=!inLane && (IsMouseFlightLocked() || IsMouseFlightHoldThresholdReached());
        ringMotion.Step(player->get_id(),inLane ? 0 : pitch,inLane ? 0 : yaw,player->get_angular_speed_XY(1,0),
                        player->get_angular_speed_XY(0,1),dt,steeringActive);
    }
    else ringMotion.rate=0;
    UpdateButtons();
    Win3D::Update();
}

bool HUD_Radar::CanShow() const
{
    return enabled && GetGameOption(kGameOptInterfaceGroup) && GetGameOption(kGameOptHud) &&
        !NnScreenHidesFlightHud() && !IsLetterboxVisible() && !IsSpaceInitInProgress() &&
        GetClientMouseCursorDrawFlag() && GetPlayerObjRW();
}

void HUD_Radar::UpdateButtons()
{
    // Re-read after loading another save even if this HUD instance survived.
    if (missionRadar.range <= 0) rangeIndex = static_cast<int>(GetSavedRadarRange(defaultRangeIndex));
    auto* camera = Win3DGetCamera();
    RadarProjection::Layout layout = {};
    auto const* view = camera ? camera->GetViewport() : nullptr;
    bool const visible = CanShow() && view && camera->XScale>0 && camera->YScale!=0 &&
        RadarProjection::MakeLayout({view[0],view[1],view[2],view[3]},
                                    centerX,centerY,radius,ellipse,elevation,layout,GetSavedRadarTopView());
    bool const on=IsOpen();
    if (visible) deployment.Apply(layout, view[3]);
    if(toggleButton)
    {
        HudShowPanelButton(toggleButton, visible);
        toggleButton->SetProperty(0xc,on ? 1 : 0,0);
        // In the gap between Targeting and HUD_Core's 100% indicator.
        toggleButton->SetOffset(-.189f,-.37f,0);
    }
    if (background)
    {
        background->SetProperty(1,visible && deployment.Visible() ? 0 : 1,0);
        if (visible)
        {
            float const scale=layout.radius*.93f/camera->XScale;
            float const vertical=layout.radius*.93f*layout.ellipse/std::fabs(camera->YScale);
            float const orientation[9]={scale,0,0,0,vertical,0,0,0,1};
            background->SetOrientation(orientation);
            background->SetOffset((layout.x-camera->ScreenCenterX)/camera->XScale,
                                  (layout.y-camera->ScreenCenterY)/camera->YScale,-1.0f);
        }
    }
    for(int i=0;i<3;++i)
    {
        auto* button = rangeButtons[i];
        if (!button) continue;
        HudShowPanelButton(button, visible && deployment.Running(on));
        button->SetProperty(0xc,rangeIndex==i,0);
        if (!visible) continue;
        float const x=RadarProjection::RangeButtonX(layout,camera->XScale,i);
        float const y=layout.y+layout.radius*(layout.topDown ? .55f : layout.ellipse);
        button->SetOffset((x-camera->ScreenCenterX)/camera->XScale,
                          (y-camera->ScreenCenterY)/camera->YScale,0);
    }
    for (int i=0;i<2;++i)
    {
        auto* button=projectionButtons[i];
        if (!button) continue;
        HudShowPanelButton(button, visible && deployment.Running(on));
        button->SetProperty(0xc,GetSavedRadarTopView()==(i==1) ? 1 : 0,0);
        if (!visible) continue;
        // Keep compact-view controls beside the circle, above HUD_Core's bars.
        float const x=layout.x-layout.radius*(layout.topDown ? 1.26f : .63f)+(i==0 ? -camera->XScale*.045f : 0);
        float const y=layout.y+layout.radius*(layout.topDown ? .55f : layout.ellipse);
        button->SetOffset((x-camera->ScreenCenterX)/camera->XScale,
                          (y-camera->ScreenCenterY)/camera->YScale,0);
    }
}

intptr_t HUD_Radar::SetProperty(int msg, uintptr_t a, uintptr_t b)
{
    if (msg==0x26 && CanShow() && !HudIsMousePickBlocked())
    {
        if (a && a==reinterpret_cast<uintptr_t>(toggleButton))
        {
            bool const open = IsOpen();
            if (open) autoState.Close();
            SetSavedRadarEnabled(!open, open && GetSavedRadarAutoMode() != 0);
            UpdateButtons();
            return 1;
        }
        if (deployment.Running(IsOpen()))
        {
            for (int i=0;i<2;++i)
                if (a && a==reinterpret_cast<uintptr_t>(projectionButtons[i]))
                {
                    SetSavedRadarTopView(i==1);
                    UpdateButtons();
                    return 1;
                }
            for (int i=0;i<3;++i)
                if (a && a==reinterpret_cast<uintptr_t>(rangeButtons[i]))
                {
                    rangeIndex=i;
                    if (missionRadar.range <= 0) SetSavedRadarRange(static_cast<unsigned>(i));
                    autoPoll=0;
                    UpdateButtons();
                    return 1;
                }
        }
    }
    return WinControl::SetProperty(msg,a,b);
}

void HUD_Radar::ReportOnce(unsigned bit, char const* reason)
{
    if (!(reportedReasons & bit))
    {
        reportedReasons |= bit;
        FDUMP(0x100002, "HUD_RADAR %s\n", reason);
    }
}

void HUD_Radar::Draw()
{
    if (!CanShow()) return;
    RuntimeHitchScope RadarTime("hud_phase", "radar", 0.1);
    if (toggleButton && (toggleButton->Flags & kWin3DVisible)) toggleButton->Draw();
    // The model slides below the screen; only the toggle remains when closed.
    if (!deployment.Visible()) return;
    bool const running=deployment.Running(IsOpen());
    if (background && (background->Flags & kWin3DVisible)) background->Draw();
    FSpaceCamera* const camera = Win3DGetCamera();
    if (!camera || !DALib::Pipeline)
    { ReportOnce(1, "skip: UI camera/pipeline unavailable"); return; }
    if (!G_ImmedBatchB.Vb || !G_ImmedBatchB.Ib || !G_ImmedBatchB.Draw || !G_ImmedBatchB.VertCursor)
    { ReportOnce(4, "skip: native HUD batch unavailable"); return; }
    IObjRW* const player = static_cast<IObjRW*>(GetPlayerObjRW());
    if (!player || player == reinterpret_cast<IObjRW*>(static_cast<intptr_t>(-0xc)))
    { ReportOnce(8, "skip: player unavailable"); return; }
    CObject const* const object = player->cobject();
    if (!object || (object->ObjectClass & CObject::ClassShip) != CObject::ClassShip)
    { ReportOnce(16, "skip: player is not a ship"); return; }
    CShip const* const ship = static_cast<CShip const*>(object);
    CEScanner* const scanner = CEScanner::cast(const_cast<CEquip*>(ship->EquipManager.FindFirst(EquipTypeScanner)));
    float const range = DisplayRange(scanner,missionRadar,ranges[rangeIndex]);
    if (range <= 0)
        ReportOnce(32, "scanner absent/suppressed: drawing empty dimmed frame");
    float const frameOpacity = opacity * deployment.Opacity() * (range > 0 ? 1.0f : 0.55f);
    int const* const view = camera->GetViewport();
    if (!view)
    { ReportOnce(64, "skip: camera viewport unavailable"); return; }
    RadarProjection::Layout layout;
    if (!RadarProjection::MakeLayout({view[0],view[1],view[2],view[3]}, centerX, centerY, radius, ellipse, elevation, layout,GetSavedRadarTopView()))
    { ReportOnce(128, "skip: invalid viewport/layout"); return; }
    deployment.Apply(layout, view[3]);
    NativeSubtitles::SetRadarPosition(layout.x, layout.y - layout.radius * layout.ellipse);

    // Keep the frame and button anchors fixed. The mission map ends at the grid rim.
    auto const frameLayout = layout;
    if (missionRadar.range > 0 || !missionRadar.contacts.empty()) layout.radius *= RadarFrame::GridRadius;
    // Both collectors assign complete records. Leave the unused tail untouched.
    RuntimeHitchScope ScanTime("hud_phase", "radar scan", 0.1);
    Blip blips[256+0x800+256];
    int used = running ? CollectContacts(player,ship,scanner,range,layout,showSolars,
                                         maxContacts,missileBlinkPhase,blips,missionRadar) : 0;
    std::sort(blips, blips + used, BlipBefore);
    used = (std::min)(used, maxContacts);
    ScanTime.Stop();
    float const blipSize = (std::max)(2.0f, layout.radius * 0.022f);
    // The shared line batch uses Win3D camera's zero-origin ortho, whereas its
    // device viewport can have an offset or different size. Convert absolute
    // pixels into that ortho. Draw now runs inside Win3DDrawAll, which owns the
    // normal frame reset/flush; no private flush can be overwritten by that pass.
    FSpaceCamera* const batchCamera = Win3DGetCamera();
    if (!batchCamera)
        return;
    int const* const ortho = batchCamera->GetViewport();
    int left=0, top=0, width=0, height=0;
    if (!ortho || DALib::Pipeline->GetViewportRect(&left,&top,&width,&height)!=0 || width<=0 || height<=0 || width>32768 || height>32768 ||
        !RadarProjection::MakeBatchSpace({left,top,left+width-1,top+height-1}, {ortho[0],ortho[1],ortho[2],ortho[3]}, DrawSpace))
    { ReportOnce(256, "skip: device viewport/batch mapping invalid"); return; }
    auto const zones = running ? ProjectZones(player,missionRadar,range,layout) : std::vector<RadarDanger::Zone>{};
    // Back-to-front within each layer; incoming/selected/nearest blips draw last.
    if (running)
    {
        // Interference affects ordinary contacts, never the explicit architecture layer.
        // Keep the displayed scale when usable; fall back to raw scanner scale when jammed.
        float const wireRange = range > 0 ? range : scanner
            ? RadarProjection::EffectiveRange(scanner->ScannerArch()->RadarRange, ranges[rangeIndex])
            : RadarProjection::EffectiveRange(10000.f, ranges[rangeIndex]);
        auto const& transform = player->get_transform();
        auto const& p = transform.Translation;
        for (auto const& field : RadarPassages::Fields)
            field.Draw({p.x,p.y,p.z}, transform.Rotation.E, wireRange, layout, opacity * deployment.Opacity(), Line);
        for (auto const& zone : zones)
            RadarDanger::Emit(zone,layout,frameOpacity,Line);
        WireframeLayer.Draw(ship->ObjectDb, transform, StarSysGetActiveSystemId(),
                            wireRange, layout, opacity * deployment.Opacity(), Line);
    }
    else WireframeLayer.Clear();
    for (int i = used - 1; i >= 0; --i)
        if (blips[i].point.below) DrawBlip(blips[i], frameOpacity * 0.72f, blipSize,range,layout);

    RadarFrame::Emit(frameLayout, rangeIndex, frameOpacity, Line, sweepAngle, layout.topDown ? 0.f : ringMotion.angle, running);
    if (!zones.empty())
    {
        IObjRW* selected = nullptr;
        player->get_target(selected);
        for (auto const& zone : zones)
            RadarSymbols::Emit(zone.point,RadarSymbols::Kind::Diamond,0,range,layout,zone.color,
                               selected && selected->get_id()==zone.id,frameOpacity,blipSize*1.6f,Line);
    }
    for (int i = used - 1; i >= 0; --i)
        if (!blips[i].point.below) DrawBlip(blips[i], frameOpacity, blipSize,range,layout);
    if (!reportedDraw)
    {
        reportedDraw = true;
        FDUMP(0x100002, "HUD_RADAR first UI draw: contacts=%d scanner=%d range=%.1f viewport=%d,%d,%d,%d center=%.1f,%.1f radius=%.1f queued_vertices=%d\n",
              used, scanner ? 1 : 0, range, left, top, width, height, layout.x, layout.y, layout.radius, G_ImmedBatchB.VertCount);
    }
    for (auto* button : rangeButtons)
        if (button && (button->Flags & kWin3DVisible)) button->Draw();
    for (auto* button : projectionButtons)
        if (button && (button->Flags & kWin3DVisible)) button->Draw();
    // Do not retain engine object pointers between frames or system loads.
}
