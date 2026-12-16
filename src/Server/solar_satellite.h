#pragma once

#include "../Common/cargo_loading_native.h"
#include "cargo_loading.h"
#include "common_archetype.h"
#include "common_cequip.h"
#include "common_goods.h"
#include "common_id.h"
#include "common_misc.h"
#include "DALib.h"
#include "solar_animation.h"
#include "solar_satellite_bridge.h"
#include "common_physys.h"
#include "tractor_magnet.h"

namespace SolarSatellite {
using namespace CargoLoadingMath;

inline bool isCore(CEqObj* o) {
    SolarAnimation::StarterConfig c;
    return o && o->ObjectClass == CObject::ClassSolar &&
        SolarAnimation::GetStarterConfig(o->get_archetype(), c);
}

inline T corePose(CEqObj* obj) {
    Transform basis;
    basis.Translation = obj->WorldPosition;
    basis.Rotation = obj->Orientation;
    return frame(basis);
}

inline bool isGenerator(Archetype::Root const* arch) {
    static const unsigned id = CreateID("solar_satellite_generator");
    return arch && arch->get_id() == id;
}

// The chevrons are cut into each HpKeyA01..B02 pad. Use the same local
// dimensions as the mesh. X runs across the arrow, Y towards its point.
struct Arrow {
    int face = 0, end = 0, direction = 0;
    double scale = 1;

    T pose(T const& hub, double angle) const {
        V x = hub.r.mul({std::cos(angle),std::sin(angle),0}) * end;
        V y = hub.r.axes[2].cross(x) * direction;
        V z = hub.r.axes[2] * face;
        return {M{{x,y,z}}, hub.p + (x*5.01 + z*8.99)*scale};
    }
    V centre(T const& hub, double angle) const {
        return pose(hub,angle).point({0,1.45*scale,0});
    }
};

// Intersect the finite, visible beam with the pad plane facing its source.
// A beam that ends just short can still grab with its glowing tip.
// Scale places the contact plane and arrow centres on the mesh. Interaction
// distances, including release margins, are always expressed in metres.
inline bool projectBeam(T const& hub, V source, T const& magnet, T& contact, double scale) {
    V normal = hub.r.axes[2];
    double start = normal.dot(source-hub.p);
    double finish = normal.dot(magnet.p-hub.p);
    if (std::abs(start)<=8.99*scale || (start-finish)*start<=0) return false;
    double t = (start-std::copysign(8.99*scale,start))/(start-finish);
    contact = magnet;
    if (t<1) contact.p = source + (magnet.p-source)*t;
    return (contact.p-hub.p).length()<20;
}

inline bool clearBeam(unsigned system, CShip* ship, V source, V point) {
    V ray = point-source;
    double length = ray.length();
    // Stop just outside the pad's collision skin.
    if (length<=.4) return true;
    PhySys::RayHit hits[8];
    int count = PhySys::FindRayCollisions(system,native(source),native(point-ray*(.4/length)),hits,8);
    for (int i=0;i<count;++i) {
        auto* object = hits[i].Object;
        if (object && object!=ship && (!ship || GetRoot(object)!=ship)) return false;
    }
    return true;
}

inline Arrow closestArrow(T const& hub, V point, double radius, double scale) {
    Arrow best;
    double distance = radius;
    auto local = hub.r.inv(point-hub.p);
    if (std::abs(local.z)<8.6*scale) return best;
    for (int end : {-1,1}) {
        for (int direction : {-1,1}) {
            Arrow a{local.z>0 ? 1 : -1,end,direction,scale};
            double d = (point-a.centre(hub,0)).length();
            if (d<distance) {
                best = a;
                distance = d;
            }
        }
    }
    return best;
}

struct Switch {
    static constexpr double Stop = 1.5707963267948966;
    enum class Phase { Ready, Gripped, Stopper, Returning, Rest, Leave };
    Phase phase = Phase::Ready;
    Arrow arrow;
    double angle = 0, roll = 0, drag = 0;
    double delay = 0;
    T previous;

    // A centred beam rolls in place. An offset beam can also drag a pad
    // around the shaft. Never add both measurements of the same turn.
    double input(T const& local) {
        // Signed twist about Z. atan2 remains accurate for tiny frame steps.
        auto x = previous.r.axes[0], y = previous.r.axes[1];
        auto a = local.r.axes[0], b = local.r.axes[1];
        roll += std::atan2(x.cross(a).z+y.cross(b).z,
                          x.x*a.x+x.y*a.y+y.x*b.x+y.y*b.y);
        V from{previous.p.x,previous.p.y,0}, to{local.p.x,local.p.y,0};
        if (from.length()>2 && to.length()>2)
            drag += std::atan2(from.cross(to).z,from.dot(to));
        previous = local;
        double travel = std::abs(roll)>=std::abs(drag) ? roll : drag;
        return clamp(travel,-Stop,Stop);
    }

    // True exactly once per complete manual stroke.
    bool step(CSolar* solar, T const& hub, T const* magnet, double radius, float dt, Guide& guide) {
        bool hit = false;
        if (phase==Phase::Leave) {
            if (!magnet || !closestArrow(hub,magnet->p,radius,guide.scale).face) phase=Phase::Ready;
            return false;
        }
        if (phase==Phase::Ready) {
            if (!magnet) { delay = 0; return false; }
            auto next = closestArrow(hub,magnet->p,radius,guide.scale);
            if (!next.face) {
                delay = 0;
                return false;
            }
            if (arrow.face!=next.face || arrow.end!=next.end)
                delay = 0;
            arrow = next;
            guide.aiming = true;
            guide.arrow = native(arrow.pose(hub,0));
            delay += dt;
            if (delay < .15) return false;
            previous = hub.inverse() * *magnet;
            angle = roll = drag = delay = 0;
            phase = Phase::Gripped;
        }
        if (phase==Phase::Gripped) {
            if (!magnet || (magnet->p-arrow.centre(hub,angle)).length()>13 ||
                hub.r.inv(magnet->p-hub.p).z*arrow.face < 6*arrow.scale) {
                phase = Phase::Returning;
            } else {
                angle = input(hub.inverse() * *magnet);
                if (std::abs(angle)>=Stop-.00001) {
                    angle = std::copysign(Stop,angle);
                    phase = Phase::Stopper;
                    delay = .22;
                    hit = true;
                }
            }
        } else if (phase==Phase::Stopper) {
            delay -= dt;
            if (delay<=0) phase=Phase::Returning;
        } else if (phase==Phase::Rest) {
            // Keep the channel through one AnimDB update at exactly zero.
            SolarAnimation::ReleaseStarter(solar);
            phase = Phase::Leave;
            return false;
        }
        if (phase==Phase::Returning) {
            angle -= clamp(angle,-dt*Stop/.48,dt*Stop/.48);
            if (std::abs(angle)<.00001) {
                angle = 0;
                phase = Phase::Rest;
            }
        }
        if (!SolarAnimation::SetStarterAngle(solar,float(angle))) {
            phase = Phase::Leave;
            return false;
        }
        if (phase==Phase::Gripped || phase==Phase::Stopper) {
            guide.attached = true;
            guide.arrow = native(arrow.pose(hub,angle));
        }
        return hit;
    }
};

struct Socket {
    const char* name;
    const char* outside;
    T seat, entry;

    bool locate(CSolar* solar) {
        long handle = -1;
        HardpointInfo hp;
        if (!FindHardpoint_OS(solar->EngineInstanceId,name,handle,hp)) return false;
        HardpointToWorld(handle,hp);
        Transform pose;
        pose.Rotation = hp.Orient;
        pose.Translation = hp.Position;
        seat = frame(pose);
        if (!FindHardpoint_OS(solar->EngineInstanceId,outside,handle,hp)) return false;
        HardpointToWorld(handle,hp);
        entry = seat;
        entry.p = v(hp.Position);
        return (entry.p-seat.p).length() > 0;
    }

    CExternalEquip* equipment(CSolar* solar) const {
        CacheString hp = {StringAlloc(name,false)};
        return solar->EquipManager.FindByHardpoint(hp);
    }

    bool mount(CSolar* solar, Archetype::CargoPod const* arch, float health, bool mission) const {
        if (equipment(solar) || !isGenerator(arch) || !(health>0)) return false;
        SubObjectID::EquipIdMaker ids;
        unsigned short id = ids.CreateEquipID();
        while (id!=SUBOBJ_ID_NONE && solar->EquipManager.FindByID(id)) id = ids.CreateEquipID();
        if (id==SUBOBJ_ID_NONE) return false;
        auto* pod = new CECargoPod(solar,id,arch,mission);
        pod->SetHitPoints(health);
        if (pod->Connect(name) && pod->IsConnected() && pod->GetPhysicsOwner() &&
            solar->EquipManager.AddNewEquipment(pod)) return true;
        pod->SetFate(DamageEntry::SubObjFate::HealthProxy);
        delete pod;
        return false;
    }

    bool detach(CSolar* solar, CECargoPod* pod) const {
        if (!pod || equipment(solar)!=pod || pod->GetContents() || !isGenerator(pod->Arch)) return false;
        auto id = pod->GetID();
        pod->SetFate(DamageEntry::SubObjFate::HealthProxy);
        pod->Destroy();
        solar->EquipManager.RemoveDestroyedEquipment(id);
        return equipment(solar)==nullptr;
    }

    // Acquire the replacement at the mounted pose before committing the detach.
    // No scripted translation or collision-free interval on the way out.
    bool take(CSolar* solar, CECargoPod* pod, CLoot* cargo, CETractor& tractor) const {
        if (TractorMagnet::GetTarget(tractor)) return false;
        CargoLoading::RestoreLoose(cargo,solar->get_archetype(),nullptr);
        if (TractorMagnet::Start(tractor,cargo)!=TractorMagnet::Result::Ready) return false;
        if (!detach(solar,pod)) {
            TractorMagnet::Stop(tractor);
            return false;
        }
        cargo->CollisionStateMgr->enable_collisions(true,false);
        return true;
    }
};

inline Socket socket(unsigned i) {
    static const char* names[] = {"HpGen01","HpGen02","HpGen03"};
    static const char* outside[] = {"HpGen01_out","HpGen02_out","HpGen03_out"};
    return {names[i],outside[i]};
}

// Check the actual attachments at the end of the stroke, including loadout pods.
inline bool generatorsReady(CSolar* solar) {
    for (unsigned i=0;i<3;++i) {
        auto* pod = CECargoPod::cast(socket(i).equipment(solar));
        if (!pod || !isGenerator(pod->Arch) || !pod->IsConnected() ||
            pod->IsDestroyed() || !(pod->GetHitPoints()>0)) return false;
    }
    return true;
}

inline V receiveBounds(double radius) {
    return {.8*radius,.8*radius,radius};
}

// Keep the just-vacated mouth blocked until the load has cleared the
// entire receiving volume, with a margin for IVP jitter.
inline bool clearedMouth(T const& entry, V centre, SolarAnimation::StarterConfig const& config) {
    return !inside(entry,centre,receiveBounds(config.ReceiveRadius)+V{2,2,2});
}

inline void entrances(CSolar* solar, V centre, unsigned blocked, CargoLoadingTest::Packet& load,
                      double radius) {
    load.zoneCount = 0;
    for (unsigned i=0;i<3;++i) {
        auto rail = SolarSatellite::socket(i);
        if (!rail.locate(solar) || rail.equipment(solar)) continue;
        auto& z = load.zones[load.zoneCount++];
        z.slot = i;
        z.entry = native(rail.entry);
        z.seated = native(rail.seat);
        z.halfExtents = native(receiveBounds(radius));
        z.distance = float((rail.entry.p-centre).length());
        z.highlighted = 0;
        z.ready = i!=blocked && inside(rail.entry,centre,v(z.halfExtents));
        if (z.distance<load.zones[0].distance) std::swap(z,load.zones[0]);
    }
    if (load.zoneCount && load.zones[0].slot!=blocked)
        load.zones[0].highlighted = 1;
}

struct Transfer {
    FSimpleWatcher source, block;
    unsigned slot = 0;
    float elapsed = 0;
    T start, outside;

    void begin(CSolar* solar, unsigned i, CLoot* cargo, T pose, T entry) {
        source.watch(solar);
        block.watch(cargo);
        slot = i;
        elapsed = 0;
        start = pose;
        outside = entry;
        CargoLoading::SetInstalling(cargo,true);
        PhySys::SetCollisionState(cargo,false);
    }

    void release() {
        auto* cargo = static_cast<CLoot*>(block.get());
        if (cargo && cargo->BodyPtr) {
            CargoLoading::MoveInstalling(cargo,native(outside));
            CargoLoading::SetInstalling(cargo,false);
            cargo->CollisionStateMgr->enable_collisions(true,false);
        }
        block.watch(nullptr);
        source.watch(nullptr);
    }

    // Nonzero only after a successful mount. The server can then consume this loose ID.
    unsigned advance(float dt) {
        auto* solar = static_cast<CSolar*>(source.get());
        auto* cargo = static_cast<CLoot*>(block.get());
        auto rail = SolarSatellite::socket(slot);
        if (!solar || !solar->BodyPtr || !(solar->get_hit_pts()>0) || !cargo || !cargo->BodyPtr ||
            !(cargo->get_hit_pts()>0) || !rail.locate(solar) || rail.equipment(solar)) {
            release();
            return 0;
        }
        elapsed += dt;
        outside = rail.entry;
        T pose;
        if (elapsed < .55f) pose = blend(start,rail.entry,elapsed/.55);
        else pose = blend(rail.entry,rail.seat,(elapsed-.55)/.65);
        if (!CargoLoading::MoveInstalling(cargo,native(pose))) {
            release();
            return 0;
        }
        if (elapsed < 1.2f) return 0;
        auto* arch = dynamic_cast<Archetype::CargoPod const*>(cargo->container_arch());
        if (!rail.mount(solar,arch,cargo->get_hit_pts(),cargo->is_loot_temporary())) {
            release();
            return 0;
        }
        // Only consume the loose object once the native attachment is in place.
        unsigned id = cargo->Id;
        block.watch(nullptr);
        source.watch(nullptr);
        return id;
    }
};
}
