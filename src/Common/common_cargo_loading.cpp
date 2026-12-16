#include "cargo_loading.h"
#include "cargo_loading_native.h"
#include "cargo_avoidance.h"
#include "common_cobjdb.h"
#include "common_iface.h"
#include "common_spatial.h"
#include "common_train.h"
#include "common_archetype.h"
#include "common_cequip.h"
#include "common_misc.h"
#include "DALib.h"
#include "common_phyarch.h"
#include "../IVP/ivp_physics/ivp_core.h"
#include "../IVP/ivp_physics/ivp_real_object.h"
#include "../IVP/ivp_physics/ivp_surman_polygon.h"
#include "../IVP/ivp_collision/ivp_compact_surface.h"
#include "../IVP/ivp_compact_builder/ivp_compact_ledge.h"
#include <map>
#include <memory>
#include <cstdio>
#include "common_ini.h"
#include "common_id.h"

namespace CargoLoading {
using namespace CargoLoadingMath;
namespace {
std::map<unsigned, CarrierSettings>& carriers() {
    static std::map<unsigned, CarrierSettings> settings;
    return settings;
}
struct Record {
    FSimpleWatcher object;
    FSimpleWatcher returnCarrier;
    Archetype::Root* sourceArchetype = nullptr;
    float mass=100;
    bool pending=true,installing=false,committed=false,sourceReleased=false;
    ~Record() { if (sourceArchetype) sourceArchetype->Release(); }
};
auto& records() {static auto* r=new std::map<unsigned,std::unique_ptr<Record>>;return *r;}
Record* record(CSimple const* o) {
    if(!o)return nullptr;
    auto it=records().find(o->Id);
    return it!=records().end()&&!it->second->pending&&it->second->object.get()==o?it->second.get():nullptr;
}
void hpName(unsigned index,char (&name)[32]) {std::snprintf(name,sizeof(name),"HpCargo%02u",index);}
bool mountPoint(CEqObj* carrier, unsigned index, MountPoint& result) {
    if (!carrier || !index) return false;
    auto const& settings = Settings(carrier->get_archetype()->get_id());
    if (!settings.mounts.empty()) {
        if (index > settings.mounts.size()) return false;
        result = settings.mounts[index-1];
        return true;
    }
    if (!CmnTrain::IsTrailer(carrier) || index > 40) return false;
    char name[32]; hpName(index, name);
    result.hardpoint = name;
    result.approach = {0, index % 2 ? 1.f : -1.f, 0};
    return true;
}
T instance(long id) {return frame(*reinterpret_cast<Transform const*>(DALib::Engine->GetInstanceTransform((void*)id)));}
bool alive(CSimple* o) {return o&&o->BodyPtr&&o->EngineInstanceId!=-1&&o->get_hit_pts()>0;}
void discard(CEqObj* carrier,unsigned short id) {
    auto* item=carrier->EquipManager.FindByID(id);
    if(!item)return;
    if(auto* attached=CAttachedEquip::cast(item))attached->SetFate(DamageEntry::SubObjFate::HealthProxy);
    item->Destroy();carrier->EquipManager.RemoveDestroyedEquipment(id);
}
}
CarrierSettings const& Settings(unsigned archetype) {
    static CarrierSettings const empty;
    auto found = carriers().find(archetype);
    return found == carriers().end() ? empty : found->second;
}
bool IsTransport(CObject const* object) {
    return object && object->ObjectClass==CObject::ClassShip &&
        (CmnTrain::IsLocomotive(object) || Settings(object->get_archetype()->get_id()).boardingSolar!=0);
}
bool ReadSettings(unsigned archetype, INI_Reader& reader) {
    if (reader.is_value("boarding_ship"))
        carriers()[archetype].boardingShip = CreateID(reader.get_value_string(0));
    else if (reader.is_value("boarding_solar"))
        carriers()[archetype].boardingSolar = CreateID(reader.get_value_string(0));
    else if (reader.is_value("boarding_loadout"))
        carriers()[archetype].loadout = CreateID(reader.get_value_string(0));
    else if (reader.is_value("boarding_trailer"))
        carriers()[archetype].trailer = CreateID(reader.get_value_string(0));
    else if (reader.is_value("cargo_mount")) {
        MountPoint point;
        point.hardpoint = reader.get_value_string(0);
        point.approach = {float(reader.get_value_float(1)), float(reader.get_value_float(2)), float(reader.get_value_float(3))};
        V direction = v(point.approach);
        if (point.hardpoint.empty() || !finite(direction) || direction.length() < .001) return true;
        point.approach = native(direction * (1 / direction.length()));
        if (reader.get_num_parameters() > 4) {
            float distance = float(reader.get_value_float(4));
            if (std::isfinite(distance) && distance >= 0) point.entryDistance = distance;
        }
        auto& mounts = carriers()[archetype].mounts;
        for (auto& existing : mounts) if (_stricmp(existing.hardpoint.c_str(), point.hardpoint.c_str()) == 0) {
            existing = point;
            return true;
        }
        if (mounts.size() < 40) mounts.push_back(point);
    } else return false;
    return true;
}
void Prepare(unsigned id,float mass) {
    if(!SinglePlayer()||!id||!std::isfinite(mass)||mass<=0)return;
    auto r=std::make_unique<Record>();r->mass=mass;records()[id]=std::move(r);
}
float SpawnMass(unsigned id,float fallback) {
    auto it=records().find(id);
    return SinglePlayer()&&it!=records().end()&&it->second->pending?it->second->mass:fallback;
}
bool Bind(CLoot* o) {
    if(!o)return false;
    auto it=records().find(o->Id);
    if(it==records().end()||!it->second->pending||!o->BodyPtr)return false;
    it->second->object.watch(o);it->second->pending=false;return true;
}
bool Managed(CSimple const* o) {return record(o)!=nullptr;}
Archetype::Root* SourceArchetype(CSimple const* o) {
    auto* r = record(o);
    return r ? r->sourceArchetype : nullptr;
}
bool Installing(CSimple const* o) {auto* r=record(o);return r&&(r->installing||r->committed);}
bool ReturnBlocked(CSimple const* o) {auto* r=record(o);return r && r->returnCarrier.get();}
void RestoreLoose(CLoot* o, Archetype::Root* appearance, CEqObj* returnCarrier) {
    auto* r=record(o);if(!r)return;
    if(appearance)appearance->AddRef();
    if(r->sourceArchetype)r->sourceArchetype->Release();
    r->sourceArchetype=appearance;r->returnCarrier.watch(returnCarrier);r->sourceReleased=true;
}
bool HoldShip(CShip* ship, Transform const& pose) {
    if(!SinglePlayer() || !alive(ship) || !finite(v(pose.Translation)))return false;
    for(int i=0;i<3;++i)if(!finite(frame(pose).r.axes[i]))return false;
    auto* core=ship->BodyPtr->core;
    core->Speed={0,0,0};core->SpeedChange={0,0,0};
    core->RotSpeed={0,0,0};core->RotSpeedChange={0,0,0};
    ship->set_throttle(0);
    PhySys::BeamR(ship,pose.Translation,pose.Rotation,false);
    return true;
}
void SetInstalling(CLoot* o,bool value) {if(auto* r=record(o))r->installing=value;}
bool MoveInstalling(CLoot* o,Transform const& pose) {
    if (!Installing(o) || !o->BodyPtr || o->EngineInstanceId==-1 || !finite(v(pose.Translation))) return false;
    for (int i=0;i<3;++i) if (!finite(frame(pose).r.axes[i])) return false;
    auto* core=o->BodyPtr->core;
    // AddToVelocity queues an impulse for the next PSI. Repeating -GetVelocity
    // per render frame overcorrects at high FPS and retains pending magnet forces.
    core->Speed={0,0,0};core->SpeedChange={0,0,0};
    core->RotSpeed={0,0,0};core->RotSpeedChange={0,0,0};
    PhySys::BeamR(o,pose.Translation,pose.Rotation,false);
    return true;
}
void Forget(unsigned id) {records().erase(id);}
void Clear() {records().clear();}
bool Pose(CObject const* o,Transform& result) {
    if(!o||!o->BodyPtr)return false;
    IVP_U_Matrix p;o->BodyPtr->get_m_world_f_object_AT(&p);
    for(int i=0;i<3;++i)for(int j=0;j<3;++j)result.Rotation.E[i][j]=float(p.rows[i].k[j]);
    result.Translation={float(p.vv.k[0]),float(p.vv.k[1]),float(p.vv.k[2])};
    return finite(v(result.Translation));
}
// FindSphereCollisions stops at depth four. A station's group sphere can span
// the whole berth, so continue to the individual convex hulls for ship exits.
static bool exitHullOverlaps(IVP_Compact_Ledgetree_Node const* node, V position, double radius)
{
    V delta = position - V{node->center[0], node->center[1], node->center[2]};
    double reach = radius + node->radius;
    if (delta.dot(delta) > reach * reach) return false;
    if (node->offset_right_node) {
        return exitHullOverlaps(node->left_son(), position, radius) ||
               exitHullOverlaps(node->right_son(), position, radius);
    }

    auto* ledge = node->get_compact_ledge();
    if (!ledge || !ledge->GetNTriangles()) return true;
    auto* points = ledge->GetPointArray();
    auto* triangles = ledge->GetFirstTriangle();
    int count = ledge->GetNTriangles();
    auto vertex = [&](int face, int corner) {
        auto& p = points[triangles[face].GetEdge(corner)->GetStartPointIndex()];
        return V{p.X, p.Y, p.Z};
    };

    // Orient each plane away from a point inside the hull, regardless of winding.
    V inside{};
    for (int i = 0; i < count; ++i)
        inside = inside + vertex(i, 0) + vertex(i, 1) + vertex(i, 2);
    inside = inside * (1.0 / (3 * count));
    for (int i = 0; i < count; ++i) {
        V a = vertex(i, 0);
        V normal = (vertex(i, 1) - a).cross(vertex(i, 2) - a);
        if (normal.dot(inside - a) > 0) normal = -normal;
        if (normal.dot(position - a) > radius * normal.length()) return false;
    }
    return true;
}

bool BlocksExit(CObject const* object, Vector const& position, float radius)
{
    Transform pose;
    if (!Pose(object, pose)) return true;
    auto* manager = object->BodyPtr->surface_manager;
    if (!manager || manager->get_type() != 0) return true;
    auto* surface = static_cast<IVP_SurfaceManager_Polygon*>(manager)->compact_surface;
    if (!surface) return true;
    V local = frame(pose).inverse().point(v(position));
    return exitHullOverlaps(surface->get_compact_ledge_tree_root(), local, radius);
}

bool ReadPod(CEqObj* source, unsigned short equipment, Pod& result)
{
    if (!alive(source)) return false;
    auto* pod = CECargoPod::cast(source->EquipManager.FindByID(equipment));
    if (!pod || pod->IsDestroyed() || !pod->IsConnected() || !(pod->GetHitPoints() > 0)) return false;
    auto* contents = pod->GetContents();
    if (!contents || contents->IsDestroyed() || !contents->Count || !(contents->GetHitPoints() > 0)) return false;
    auto* shell = dynamic_cast<Archetype::CargoPod*>(pod->Arch);
    if (!shell || pod->GetRootIndex() == -1) return false;
    FEngineName name;
    DALib::Engine->GetInstanceName(&name, (void*)pod->GetRootIndex());
    auto* part = shell->get_phy_part(name.Crc);
    if (!part || !part->Surface) return false;
    result.equipment = equipment;
    result.contents = contents->GetID();
    result.shell = shell;
    result.commodity = contents->Arch;
    result.hardpoint = pod->GetParentHPName();
    result.count = contents->Count;
    result.shellHealth = pod->GetHitPoints();
    result.contentsHealth = contents->GetHitPoints();
    result.mission = pod->IsTemporary() || contents->IsTemporary();
    result.pose = native(instance(pod->GetRootIndex()));
    result.minimum = part->ExtentsMin;
    result.maximum = part->ExtentsMax;
    pod->GetVelocity(result.velocity);
    return finite(v(result.pose.Translation)) && finite(v(result.minimum)) && finite(v(result.maximum)) &&
        result.minimum.x <= result.maximum.x && result.minimum.y <= result.maximum.y && result.minimum.z <= result.maximum.z;
}
bool FindPod(CEqObj* source, Vector const& point, float radius, Pod& result)
{
    if (!alive(source) || !finite(v(point)) || !std::isfinite(radius) || radius <= 0) return false;
    bool found = false;
    double nearest = radius;
    CEquipTraverser walk(EquipTypeCargoPod);
    for (auto* item = source->EquipManager.Traverse(walk); item; item = source->EquipManager.Traverse(walk))
    {
        Pod pod;
        if (!ReadPod(source, item->GetID(), pod)) continue;
        V local = frame(pod.pose).inverse().point(v(point));
        V closest{clamp(local.x, pod.minimum.x, pod.maximum.x),
                  clamp(local.y, pod.minimum.y, pod.maximum.y),
                  clamp(local.z, pod.minimum.z, pod.maximum.z)};
        double distance = (local - closest).length();
        if (distance > nearest) continue;
        nearest = distance;
        result = pod;
        found = true;
    }
    return found;
}
bool ReleasePod(CEqObj* source, Pod const& pod, CLoot* replacement)
{
    Pod current;
    auto* transfer = record(replacement);
    if (!SinglePlayer() || !ReadPod(source, pod.equipment, current) || !alive(replacement) ||
        !transfer || transfer->sourceReleased || Installing(replacement) || source->PhysicsSystemId != replacement->PhysicsSystemId ||
        current.contents != pod.contents || current.shell != pod.shell || current.commodity != pod.commodity ||
        current.count != pod.count || current.shellHealth != pod.shellHealth || current.contentsHealth != pod.contentsHealth ||
        replacement->container_arch() != pod.shell || replacement->ContentsArch != pod.commodity ||
        replacement->Units != pod.count || replacement->get_hit_pts() != pod.shellHealth ||
        replacement->ContentsHitPts != pod.contentsHealth) return false;
    // No damage event, explosion, automatic loot drop or reputation penalty.
    // Empty the native link before removing its shell. There is only one free copy.
    discard(source, pod.contents);
    discard(source, pod.equipment);
    // Spawning over the attached shell may leave the replacement in IVP's
    // overlap phantom. The old shell is gone; restore solid contact now,
    // before the magnet can pull the new body through neighboring containers.
    replacement->CollisionStateMgr->enable_collisions(true, false);
    transfer->sourceArchetype = source->get_archetype();
    transfer->sourceArchetype->AddRef();
    transfer->sourceReleased = true;
    transfer->returnCarrier.watch(source);
    return true;
}
bool RestorePod(CEqObj* source, Pod const& data)
{
    if (!SinglePlayer() || !alive(source) || !data.shell || !data.commodity || !data.count ||
        !data.hardpoint.Value || source->EquipManager.FindByHardpoint(data.hardpoint) ||
        source->EquipManager.FindByID(data.equipment) || source->EquipManager.FindByID(data.contents)) return false;
    auto* pod = new CECargoPod(source, data.equipment, data.shell, data.mission);
    pod->SetHitPoints(data.shellHealth);
    if (!pod->Connect(data.hardpoint.Value) || !pod->IsConnected() || !source->EquipManager.AddNewEquipment(pod))
    {
        pod->SetFate(DamageEntry::SubObjFate::HealthProxy);
        delete pod;
        return false;
    }
    auto* contents = new CECargo(source, data.contents, data.commodity, data.mission);
    float maximum = contents->GetMaxHitPoints();
    contents->Init(maximum > 0 ? data.contentsHealth / maximum : 1.f, data.count, data.hardpoint);
    if (pod->GetContents() != contents || !source->EquipManager.AddNewEquipment(contents))
    {
        delete contents;
        discard(source, data.equipment);
        return false;
    }
    return true;
}
bool ReplacePod(CEqObj* source, Pod const& original, Pod const* replacement) {
    Pod current;
    if(!ReadPod(source,original.equipment,current) || current.contents!=original.contents ||
        current.shell!=original.shell || current.commodity!=original.commodity || current.count!=original.count)return false;
    discard(source,current.contents);discard(source,current.equipment);
    if(!replacement || RestorePod(source,*replacement))return true;
    if(!RestorePod(source,current))
        FDUMP(0x100001,"CARGO_LOADING replacement rollback failed source=%u pod=%hu",source->Id,current.equipment);
    return false;
}
static bool describeSlot(CEqObj* carrier,unsigned index,CLoot* cargo,float height,Slot& out,bool occupied=false) {
    MountPoint point;
    if(!alive(carrier)||!alive(cargo)||!Managed(cargo)||!mountPoint(carrier,index,point)||
       carrier->PhysicsSystemId!=cargo->PhysicsSystemId||!std::isfinite(height))return false;
    auto* arch=dynamic_cast<Archetype::CargoPod*>(cargo->container_arch());
    if(!arch||!arch->HpChild.Value||!*arch->HpChild.Value)return false;
    char const* hp=point.hardpoint.c_str();
    CacheString name={StringAlloc(hp,false)};
    if(!occupied && carrier->EquipManager.FindByHardpoint(name))return false;
    long found=-1,child=-1;HardpointInfo parentInfo,childInfo;
    if(!FindHardpoint_OS(carrier->EngineInstanceId,hp,found,parentInfo)||
       !FindHardpoint_PS(cargo->EngineInstanceId,arch->HpChild.Value,child,childInfo))return false;
    CObject* body=nullptr;
    for(void* p=(void*)found;p!=(void*)-1;p=DALib::Engine->GetInstanceParent(p)) {
        auto* o=static_cast<CObject*>(DALib::Engine->GetInstanceUserData(p));
        if(o&&(o==carrier||CmnTrain::IsWagon(o))&&o->BodyPtr) {body=o;break;}
        if((long)p==carrier->EngineInstanceId)break;
    }
    Transform physical;
    if(!body||!Pose(body,physical))return false;
    Transform h,c;h.Rotation=parentInfo.Orient;h.Translation=parentInfo.Position;
    c.Rotation=childInfo.Orient;c.Translation=childInfo.Position;
    T b=frame(physical);
    T mount=b*instance(body->EngineInstanceId).inverse()*instance(found)*frame(h);
    T seated=mount*frame(c).inverse();
    T reversed=mount*halfTurn()*frame(c).inverse();
    Transform cargoPose;
    if (!Pose(cargo, cargoPose)) return false;
    M orientation = frame(cargoPose).r;
    if (orientationCosine(orientation, reversed.r) > orientationCosine(orientation, seated.r))
        seated = reversed;
    T entry=seated;
    // Project the hull and container onto the authored approach direction.
    // Train pairs retain their existing upper/lower approaches.
    Vector wagonMin, wagonMax, cargoMin, cargoMax;
    if (!body->get_surface_extents(wagonMin, wagonMax) ||
        !cargo->get_surface_extents(cargoMin, cargoMax)) return false;
    T relative = b.inverse() * seated;
    V direction = v(point.approach);
    double lower = 1e30, rim = -1e30;
    for (int i = 0; i < 8; ++i)
    {
        V corner{i & 1 ? cargoMax.x : cargoMin.x,
                 i & 2 ? cargoMax.y : cargoMin.y,
                 i & 4 ? cargoMax.z : cargoMin.z};
        lower = (std::min)(lower, relative.point(corner).dot(direction));
        V hull{i & 1 ? wagonMax.x : wagonMin.x,
               i & 2 ? wagonMax.y : wagonMin.y,
               i & 4 ? wagonMax.z : wagonMin.z};
        rim = (std::max)(rim, hull.dot(direction));
    }
    // Stop just outside the wagon's actual rim, on the appropriate side.
    // Height is an additional clearance, rather than a long staging flight.
    double clearance = rim - lower;
    double travel = (std::max)(0., clearance) + (std::max)(0.f, height);
    if (point.entryDistance >= 0) travel = point.entryDistance;
    entry.p = entry.p + b.r.mul(direction) * travel;
    // Wire volumes and acceptance use the same centre and orientation.
    // Root origin is the seating datum (HpChild offset is already applied).
    out.seated=native(seated);out.entry=native(entry);
    // Broad approach volume, scaled for other container sizes too.
    out.halfExtents={(std::max)(12.f, (cargoMax.x-cargoMin.x)*.75f),
                     (std::max)(8.f, (cargoMax.y-cargoMin.y)*.75f),
                     (std::max)(12.f, (cargoMax.z-cargoMin.z)*.5f)};
    out.body=body;
    auto* core=body->BodyPtr->core;
    V center{core->MWorldFCore.vv.k[0],core->MWorldFCore.vv.k[1],core->MWorldFCore.vv.k[2]};
    V omega=b.r.mul(v(PhySys::GetAngularVelocityOS(body)));
    out.velocity=native(v(core->Speed)+v(core->SpeedChange)+omega.cross(entry.p-center));
    return true;
}
bool GetSlot(CEqObj* carrier,unsigned index,CLoot* cargo,float height,Slot& out) {
    auto* r=record(cargo);
    if (r && r->returnCarrier.get()==carrier) return false;
    return describeSlot(carrier,index,cargo,height,out);
}
void UpdateReturnBlocks(float height,float clearance) {
    if (!std::isfinite(clearance) || clearance<0) return;
    for (auto& item:records()) {
        auto& r=*item.second;
        auto* source=static_cast<CEqObj*>(r.returnCarrier.get());
        if (!source || r.pending || r.installing || r.committed) continue;
        auto* cargo=static_cast<CLoot*>(r.object.get());
        if (!alive(source) || !alive(cargo)) {r.returnCarrier.watch(nullptr);continue;}
        Transform pose;Vector low,high;
        if (!Pose(cargo,pose) || !cargo->get_surface_extents(low,high)) continue;
        bool withinSource=false;
        for (unsigned index=1;index<=40 && !withinSource;++index) {
            Slot slot;
            if (!describeSlot(source,index,cargo,height,slot,true)) continue;
            T relative=frame(slot.entry).inverse()*frame(pose);
            V minimum{1e30,1e30,1e30},maximum{-1e30,-1e30,-1e30};
            for (int i=0;i<8;++i) {
                V point=corner(relative,v(low),v(high),i);
                minimum={(std::min)(minimum.x,point.x),(std::min)(minimum.y,point.y),(std::min)(minimum.z,point.z)};
                maximum={(std::max)(maximum.x,point.x),(std::max)(maximum.y,point.y),(std::max)(maximum.z,point.z)};
            }
            V half=v(slot.halfExtents)+V{clearance,clearance,clearance};
            withinSource=minimum.x<=half.x && maximum.x>=-half.x && minimum.y<=half.y && maximum.y>=-half.y &&
                minimum.z<=half.z && maximum.z>=-half.z;
        }
        if (!withinSource) r.returnCarrier.watch(nullptr);
    }
}
bool Mount(CEqObj* carrier,unsigned index,CLoot* cargo,unsigned short podId,unsigned short contentsId) {
    auto* r=record(cargo);Slot slot;
    if(!r||r->committed||!podId||!contentsId||podId==contentsId||!GetSlot(carrier,index,cargo,40,slot)||
       carrier->EquipManager.FindByID(podId)||carrier->EquipManager.FindByID(contentsId)||
       !cargo->ContentsArch||!cargo->Units||!std::isfinite(cargo->ContentsHitPts)||cargo->ContentsHitPts<0)return false;
    MountPoint point;if(!mountPoint(carrier,index,point))return false;
    char const* hp=point.hardpoint.c_str();CacheString name={StringAlloc(hp,false)};
    auto* arch=static_cast<Archetype::CargoPod*>(cargo->container_arch());
    // The symmetric shell follows the nearest orientation during approach.
    // Replacement with native equipment snaps it to the authored HP orientation
    // in the commit frame, without animating an unnecessary half turn.
    auto* pod=new CECargoPod(carrier,podId,arch,cargo->is_loot_temporary());
    pod->SetHitPoints(cargo->get_hit_pts());
    bool connected=pod->Connect(hp)&&pod->IsConnected();
    auto* physical=connected?pod->GetPhysicsOwner():nullptr;
    // A physical attachment returns its equipment object, whose IVP core is
    // welded to the wagon. Pointer equality with the wagon is not meaningful.
    if(!physical||!physical->BodyPtr||physical->BodyPtr->core!=slot.body->BodyPtr->core) {
        pod->SetFate(DamageEntry::SubObjFate::HealthProxy);delete pod;return false;
    }
    if(!carrier->EquipManager.AddNewEquipment(pod)) {
        pod->SetFate(DamageEntry::SubObjFate::HealthProxy);delete pod;return false;
    }
    auto* contents=new CECargo(carrier,contentsId,cargo->ContentsArch,cargo->is_loot_temporary());
    float maximum=contents->GetMaxHitPoints();
    contents->Init(maximum>0?cargo->ContentsHitPts/maximum:1.f,cargo->Units,name);
    if(pod->GetContents()!=contents||!carrier->EquipManager.AddNewEquipment(contents)) {
        delete contents;discard(carrier,podId);return false;
    }
    if(contents->Count!=cargo->Units||pod->GetContents()!=contents||!pod->IsConnected()) {
        discard(carrier,contentsId);discard(carrier,podId);return false;
    }
    r->committed=true;
    return true;
}
// Preserve the existing Common exports used by the train prototype.
bool GetSlot(CShip* carrier,unsigned index,CLoot* cargo,float height,Slot& out) {
    return GetSlot(static_cast<CEqObj*>(carrier),index,cargo,height,out);
}
bool Mount(CShip* carrier,unsigned index,CLoot* cargo,unsigned short podId,unsigned short contentsId) {
    return Mount(static_cast<CEqObj*>(carrier),index,cargo,podId,contentsId);
}
}

namespace CargoAvoidance {
using namespace CargoLoadingMath;

static bool isTerminal(unsigned archetype) {
    static const unsigned terminals[] = {
        CreateID("depot_terminal"), CreateID("depot_terminal_a"), CreateID("depot_terminal_b"),
        CreateID("depot_terminal_c"), CreateID("depot_terminal_d")
    };
    for (unsigned id : terminals)
        if (archetype == id) return true;
    return false;
}

bool FindBypass(IObjRW* ship, IObjDB* db, unsigned target, Vector const& goal, Vector& point) {
    auto* object = ship->cobject();
    if (!object || object->ObjectClass != CObject::ClassShip || !db) return false;
    auto* body = static_cast<CShip const*>(object);
    if (body->is_using_tradelane() || body->is_jumping() || body->is_launching()) return false;

    float radius = 0;
    Vector center = ship->get_position();
    ship->get_physical_radius(radius, center);
    V origin = v(center);
    V velocity = v(ship->get_velocity());
    V destination = v(goal) - origin;
    if (goal.x == 0 && goal.y == 0 && goal.z == 0)
        destination = velocity * 15;
    if (!finite(destination) || !finite(velocity) || destination.length() < 1) return false;
    Course course(destination, velocity);

    auto* solars = static_cast<ISpatialPartition*>(db->GetBucket(0xfdff));
    if (solars) {
        Geometry::Sphere query;
        query.Center = center;
        query.Radius = float(course.reach + TerminalRadius + radius);
        FSpatialQueryResult nearby;
        nearby.Capacity = 0x800;
        nearby.Count = 0;
        solars->QuerySphere(&query, &nearby);
        for (unsigned i = 0; i < nearby.Count; ++i) {
            auto* candidate = static_cast<IObjRW*>(nearby.Items[i]);
            auto* solar = candidate->cobject();
            if (!solar || solar->ObjectClass != CObject::ClassSolar || candidate->get_id() == target) continue;
            if (isTerminal(solar->get_archetype()->get_id()))
                course.addTerminal(v(candidate->get_position()) - origin, radius);
        }
    }

    // Track loose cargo also outside the depot, including a pod under the magnet.
    for (auto const& entry : CargoLoading::records()) {
        auto const& record = *entry.second;
        if (record.pending || record.committed) continue;
        auto* cargo = record.object.get();
        if (!cargo || !cargo->BodyPtr || cargo->PhysicsSystemId != object->PhysicsSystemId) continue;
        course.addContainer(v(cargo->WorldPosition) - origin, v(cargo->get_velocity()), radius);
    }

    V heading;
    if (!course.bypass(heading)) return false;
    point = native(origin + heading * course.reach);
    return true;
}
}
