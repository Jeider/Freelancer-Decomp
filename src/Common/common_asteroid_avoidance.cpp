#include "common_asteroid_avoidance.h"
#include "asteroid_avoidance_math.h"
#include "common_iface.h"
#include "common_cobject.h"
#include "common_physys.h"
#include "common_server_asteroid.h"
#include <algorithm>
#include <map>
#include <vector>

namespace {
struct AvoidanceEntry {
    unsigned system=0;
    AsteroidAvoidance::Memory memory;
    StrafeDir strafe=StrafeNone;
    bool manual=false;
};
std::map<void const*,AvoidanceEntry> avoidanceEntries;

AsteroidAvoidance::Bounds CollisionBounds(CObject const* object, Vector& centre) {
    AsteroidAvoidance::Bounds bounds;
    Vector low{},high{};
    if (!object->get_surface_extents(low,high)) return bounds;
    double lo[]={low.x,low.y,low.z},hi[]={high.x,high.y,high.z};
    Matrix const& rotation=object->get_orientation();
    Vector origin=object->get_position();
    AsteroidAvoidance::Vec world{origin.x,origin.y,origin.z};
    for (unsigned i=0;i<3;++i) {
        if (!std::isfinite(lo[i]) || !std::isfinite(hi[i]) || hi[i]<=lo[i]) return {};
        bounds.axes[i]={rotation.E[0][i],rotation.E[1][i],rotation.E[2][i]};
        bounds.half[i]=(hi[i]-lo[i])*.5;
        world=AsteroidAvoidance::Add(world,AsteroidAvoidance::Mul(bounds.axes[i],(lo[i]+hi[i])*.5));
    }
    centre=Vector{float(world.x),float(world.y),float(world.z)};
    bounds.valid=true;
    return bounds;
}

void ClearStrafe(void const* owner, IObjRW* ship) {
    if (!owner) return;
    auto found=avoidanceEntries.find(owner);
    if (found==avoidanceEntries.end()) return;
    AvoidanceEntry& entry=found->second;
    if (ship && entry.strafe!=StrafeNone) {
        StrafeDir current=StrafeNone;
        // Do not cancel a newer manual/AI strafe that replaced ours.
        if (ship->get_strafe_dir(current)!=0 || current==entry.strafe)
            ship->set_strafe_dir(StrafeNone);
    }
    entry.strafe=StrafeNone;
}

void UpdateStrafe(void const* owner, IObjRW* ship, AsteroidAvoidance::Strafe wanted) {
    if (!owner) return;
    AvoidanceEntry& entry=avoidanceEntries[owner];
    StrafeDir current=StrafeNone;
    if (ship->get_strafe_dir(current)!=0) return;
    if (current!=StrafeNone && current!=entry.strafe) {
        entry.strafe=StrafeNone; // A newer manual/AI command owns the thrusters.
        return;
    }
    static_assert(int(AsteroidAvoidance::Left)==int(StrafeLeft) &&
        int(AsteroidAvoidance::Right)==int(StrafeRight) && int(AsteroidAvoidance::Up)==int(StrafeUp) &&
        int(AsteroidAvoidance::Down)==int(StrafeDown),"Native strafe directions");
    StrafeDir direction=static_cast<StrafeDir>(wanted);
    if (current!=direction) {
        // JFLP combines two perpendicular commands; clear ours before switching.
        if (current!=StrafeNone) ship->set_strafe_dir(StrafeNone);
        if (direction!=StrafeNone) ship->set_strafe_dir(direction);
    }
    entry.strafe=direction;
}
}

void ResetServerAsteroidAvoidance(void const* owner, IObjRW* ship) {
    if (!owner) return;
    ClearStrafe(owner,ship);
    auto found=avoidanceEntries.find(owner);
    if (ship && found!=avoidanceEntries.end() && found->second.manual) {
        found->second.memory={};
        return;
    }
    avoidanceEntries.erase(owner);
}

void SetServerAsteroidManualStrafe(void const* owner, IObjRW* ship, bool active) {
    if (!owner || !ship || !ship->is_player()) return;
    // Drop our command before native input applies its direction, including
    // when the key requests the same side. Do not combine into a JFLP diagonal.
    ResetServerAsteroidAvoidance(owner,ship);
    if (active) avoidanceEntries[owner].manual=true;
    else avoidanceEntries.erase(owner);
}

bool FindServerAsteroidAvoidance(void const* owner, IObjRW* ship, unsigned system, Vector const& goal,
                                 Vector& point, float& scale, bool& brakeCruise) {
    brakeCruise=false;
    if (!ship || !system || !ship->is_player()) { ResetServerAsteroidAvoidance(owner,ship);return false; }
    auto input=avoidanceEntries.find(owner);
    if (input!=avoidanceEntries.end() && input->second.manual) return false;
    CObject const* raw=ship->cobject();
    if (!raw || raw->ObjectClass!=CObject::ClassShip ||
        static_cast<CShip const*>(raw)->is_using_tradelane()) {
        ResetServerAsteroidAvoidance(owner,ship);
        return false;
    }
    Vector centre=ship->get_position();
    float shipRadius=0;
    shipRadius=raw->CObject::get_physical_radius_r(centre);
    auto bounds=CollisionBounds(raw,centre);
    Vector velocity=ship->get_velocity();
    float speed=std::sqrt(velocity.x*velocity.x+velocity.y*velocity.y+velocity.z*velocity.z);
    auto* body=static_cast<CShip const*>(raw);
    double mass=(std::max)(.01,double(ship->get_mass()));
    bool cruise=body->is_cruise_active();
    double dragRate=body->get_linear_drag()/mass;
    AsteroidAvoidance::Handling handling{
        (std::max)(1.0,double(ship->get_speed(1,cruise ? IObject::ThrustEquipCruise : IObject::ThrustEquipEngine))),
        (std::max)(.01,dragRate),
        (std::max)(0.0,double(body->shiparch()->StrafeForce)/mass),cruise};
    // Predict the current engine mode; a sideways maneuver need not drop cruise.
    // Physical queries remain local and use real asteroid sizes/velocities.
    float reach=shipRadius+static_cast<float>((std::max)(350.0,
        (std::max)(double(speed),handling.speed)*AsteroidAvoidance::MaxLookAhead));
    std::vector<CObject*> candidates(64);
    int count;
    for (;;) {
        count=PhySys::FindSphereCollisions(system,centre,reach,candidates.data(),static_cast<int>(candidates.size()));
        if (count<static_cast<int>(candidates.size()) || candidates.size()>=4096) break;
        candidates.resize(candidates.size()*2);
    }
    std::vector<AsteroidAvoidance::Rock> rocks;
    auto vec=[](Vector v) { return AsteroidAvoidance::Vec{v.x,v.y,v.z}; };
    for (int i=0;i<count;++i) {
        CObject* object=candidates[i];
        if (!object || object->ObjectClass!=CObject::ClassSolar || object->PhysicsSystemId!=system ||
            !IsServerAsteroidType(static_cast<CSolar*>(object)->TypeBits) ||
            !PhySys::GetCollisionState(object)) continue;
        Vector rockCentre{};
        float radius=object->get_physical_radius_r(rockCentre);
        auto rockBounds=CollisionBounds(object,rockCentre);
        rocks.push_back({vec(rockCentre),vec(object->get_velocity()),radius,
                         static_cast<CSolar*>(object)->get_id(),rockBounds});
    }
    if (rocks.empty()) { ResetServerAsteroidAvoidance(owner,ship);return false; }

    AsteroidAvoidance::Memory localMemory;
    AsteroidAvoidance::Memory* memory=&localMemory;
    if (owner) {
        auto found=avoidanceEntries.find(owner);
        if (found!=avoidanceEntries.end() && found->second.system!=system)
            ResetServerAsteroidAvoidance(owner,ship);
        AvoidanceEntry& entry=avoidanceEntries[owner];
        if (!entry.system) entry.system=system;
        memory=&entry.memory;
    }
    Matrix const& orient=ship->get_orientation();
    StrafeDir current=StrafeNone;
    StrafeDir owned=owner ? avoidanceEntries[owner].strafe : StrafeNone;
    if ((ship->get_strafe_dir(current)==0 && current!=StrafeNone && current!=owned) ||
        body->ThrustPower<body->shiparch()->StrafePowerUsage*.1f)
        handling.strafeAcceleration=0; // Do not plan with unavailable thrusters.
    AsteroidAvoidance::Result result;
    if (!AsteroidAvoidance::Choose(vec(centre),vec(velocity),vec(goal),
            {orient.E[0][0],orient.E[1][0],orient.E[2][0]},
            {orient.E[0][1],orient.E[1][1],orient.E[2][1]},shipRadius,handling,
            rocks.data(),static_cast<unsigned>(rocks.size()),result,memory,bounds)) {
        ResetServerAsteroidAvoidance(owner,ship);
        return false;
    }
    UpdateStrafe(owner,ship,result.strafe);
    auto toGoal=AsteroidAvoidance::Sub(vec(goal),vec(centre));
    double distance=std::sqrt(AsteroidAvoidance::Dot(toGoal,toGoal));
    auto target=AsteroidAvoidance::Add(vec(centre),AsteroidAvoidance::Mul(result.direction,distance));
    point=Vector{float(target.x),float(target.y),float(target.z)};
    scale=static_cast<float>(result.speedScale);
    brakeCruise=result.brakeCruise;
    return true;
}
