#include "tractor_magnet.h"
#include "cargo_loading.h"
#include "solar_animation.h"
#include "tractor_magnet_math.h"
#include "common_archetype.h"
#include "common_cequip.h"
#include "common_cobject.h"
#include "common_ini.h"
#include "common_misc.h"
#include "../IVP/ivp_physics/ivp_core.h"
#include "../IVP/ivp_physics/ivp_real_object.h"
#include <map>
#include <memory>
#include <cstring>

namespace TractorMagnet
{
namespace
{
auto& Definitions()
{
    static auto* values=new std::map<Archetype::Root const*,Settings>;
    return *values;
}
V v(Vector const& a) { return {a.x,a.y,a.z}; }
Vector vec(V a) { return {float(a.x),float(a.y),float(a.z)}; }
M rotation(IVP_U_Matrix const& pose)
{
    M result;
    for (int i=0;i<3;++i) result.axes[i]={pose.rows[0].k[i],pose.rows[1].k[i],pose.rows[2].k[i]};
    return result;
}
M rotation(Matrix const& pose)
{
    M result;
    for (int i=0;i<3;++i) result.axes[i]={pose.E[0][i],pose.E[1][i],pose.E[2][i]};
    return result;
}
V RotateVector(Matrix const& m,V p)
{
    return {m.E[0][0]*p.x+m.E[0][1]*p.y+m.E[0][2]*p.z,
            m.E[1][0]*p.x+m.E[1][1]*p.y+m.E[1][2]*p.z,
            m.E[2][0]*p.x+m.E[2][1]*p.y+m.E[2][2]*p.z};
}
V cross(V a,V b) { return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x}; }
CShip* Owner(CETractor const& t)
{
    auto* o=t.GetOwner();
    return o && o->ObjectClass==CObject::ClassShip ? static_cast<CShip*>(o) : nullptr;
}
bool Traveling(CShip const* s)
{
    return s && (s->GolemController || s->is_launching() || s->is_using_tradelane() || s->is_cruise_active());
}
IVP_Core* Core(CObject const* o) { return o && o->BodyPtr ? o->BodyPtr->core : nullptr; }
bool Movable(CObject const* o)
{
    auto* c=Core(o);
    // Fixed IVP cores can retain a positive inverse mass. Register skips them,
    // so accepting one would later detach a controller that was never attached.
    return c && !o->GolemController && !(c->Flags&0x30cu) && c->InvMass>0 && std::isfinite(c->InvMass);
}
float Range(CETractor const& t)
{
    auto const& s=GetSettings(*t.TractorArch());
    return s.range>0 ? s.range : t.GetRange();
}
class Magnet;
auto& Active()
{
    static auto* values=new std::map<CETractor const*,std::unique_ptr<Magnet>>;
    return *values;
}

Result Validate(CETractor const& t,CSimple const* target,bool holding)
{
    auto availability = CanUse(t);
    if (availability != Result::Ready) return availability;
    auto const& s=GetSettings(*t.TractorArch());
    auto* owner=Owner(t);
    if (!target || !(target->get_hit_pts()>0)) return Result::NoTarget;
    if (CargoLoading::Installing(target)) return Result::Busy;
    if (target==owner || Core(target)==Core(owner)) return Result::Self;
    if (!owner->ObjectDb || !target->ObjectDb || owner->PhysicsSystemId!=target->PhysicsSystemId)
        return Result::DifferentSystem;
    if (!Movable(target) || !Core(owner)) return Result::Immovable;
    if (Core(target)->Environment!=Core(owner)->Environment) return Result::DifferentSystem;
    if (Traveling(owner) || (target->ObjectClass==CObject::ClassShip && Traveling(static_cast<CShip const*>(target))))
        return Result::Traveling;
    if (s.maxMass>0 && 1./Core(target)->InvMass>s.maxMass) return Result::TooHeavy;
    // Use current physics poses: render transforms can lag behind a fast turn.
    IVP_U_Matrix sourcePose, targetPose;
    owner->BodyPtr->get_m_world_f_object_AT(&sourcePose);
    target->BodyPtr->get_m_world_f_object_AT(&targetPose);
    Matrix rotation;
    for (int i=0;i<3;++i) for (int j=0;j<3;++j) rotation.E[i][j]=float(sourcePose.rows[i].k[j]);
    V point = V{sourcePose.vv.k[0], sourcePose.vv.k[1], sourcePose.vv.k[2]} +
        RotateVector(rotation, v(GetPoint(t, false).Translation));
    V delta = point - V{targetPose.vv.k[0], targetPose.vv.k[1], targetPose.vv.k[2]};
    double distance = Length(delta);
    if (!(Range(t)>0) || !Finite(delta) || distance>Range(t)) return Result::OutOfRange;
    // Pickup uses the generator centre. Once held, the ordinary tractor
    // break range applies to its physical bounds at either model size.
    if (!holding && target->ObjectClass==CObject::ClassLoot)
    {
        SolarAnimation::StarterConfig config;
        auto* source = CargoLoading::SourceArchetype(target);
        if (source && SolarAnimation::GetStarterConfig(source,config))
            return distance <= config.CaptureRadius ? Result::Ready : Result::OutOfRange;
    }
    Vector minimum, maximum;
    if (target->get_surface_extents(minimum, maximum))
    {
        auto const& m = targetPose.rows;
        V local{
            m[0].k[0]*delta.x + m[1].k[0]*delta.y + m[2].k[0]*delta.z,
            m[0].k[1]*delta.x + m[1].k[1]*delta.y + m[2].k[1]*delta.z,
            m[0].k[2]*delta.x + m[1].k[2]*delta.y + m[2].k[2]*delta.z};
        if (!Finite(local) || !Finite(v(minimum)) || !Finite(v(maximum)) ||
            minimum.x > maximum.x || minimum.y > maximum.y || minimum.z > maximum.z)
            return Result::Immovable;
        distance = DistanceToBox(local, v(minimum), v(maximum));
    }
    double limit = holding ? (s.breakRange>0 ? s.breakRange : (std::max)(30.f,s.captureRadius)) : s.captureRadius;
    if (distance > limit) return Result::OutOfRange;
    return Result::Ready;
}

class Magnet final : public PhySys::Controller
{
public:
    CETractor& tractor;
    FSimpleWatcher target;
    M orientation;
    V previousCentre;
    bool stopped=false;
    Magnet(CETractor& t,CSimple* object):tractor(t),target(object)
    {
        IVP_U_Matrix pose;
        object->BodyPtr->get_m_world_f_object_AT(&pose);
        orientation=rotation(pose);
        auto const& center=Core(object)->MWorldFCore.vv;
        previousCentre={center.k[0],center.k[1],center.k[2]};
        Register(this,object);
    }
    void Refresh()
    {
        if (Validate(tractor,target.get(),true)!=Result::Ready || Cores.n_elems!=1) stopped=true;
        if (!stopped) wakeup();
    }
protected:
    void core_is_going_to_be_deleted_event(IVP_Core* c) override
    {
        stopped=true;
        PhySys::Controller::core_is_going_to_be_deleted_event(c);
    }
    IVP_CONTROLLER_PRIORITY get_controller_priority() override
    {
        // After ship engines/steering, before the standard gravity impulse commit.
        return static_cast<IVP_CONTROLLER_PRIORITY>(IVP_CP_MOTION-1);
    }
    void do_simulation_controller(IVP_Event_Sim* event,IVP_U_Vector<IVP_Core>* cores) override
    {
        if (stopped || !event || !(event->delta_time>0 && event->delta_time<=.2)) return;
        auto* object=target.get();
        if (Validate(tractor,object,true)!=Result::Ready || !cores || cores->n_elems!=1 ||
            Core(object)!=cores->elems[0] || cores->elems[0]->Environment!=event->environment)
        { stopped=true; return; }
        auto* owner=Owner(tractor);
        auto* core=Core(object);
        auto* source=Core(owner);
        auto const& s=GetSettings(*tractor.TractorArch());
        float dt=event->delta_time;
        // Compose the local hardpoint+offset with the current physics pose.
        // WorldPosition is an interpolated render transform and can lag a PSI.
        IVP_U_Matrix pose;
        owner->BodyPtr->get_m_world_f_object_AT(&pose);
        Matrix shipRotation;
        for (int i=0;i<3;++i) for (int j=0;j<3;++j) shipRotation.E[i][j]=float(pose.rows[i].k[j]);
        V origin{pose.vv.k[0],pose.vv.k[1],pose.vv.k[2]};
        V point=origin+RotateVector(shipRotation,v(GetPoint(tractor,false).Translation));
        V sourceCentre{source->MWorldFCore.vv.k[0],source->MWorldFCore.vv.k[1],source->MWorldFCore.vv.k[2]};
        V centre{core->MWorldFCore.vv.k[0],core->MWorldFCore.vv.k[1],core->MWorldFCore.vv.k[2]};
        V travel=centre-previousCentre;
        previousCentre=centre;
        Vector angular=PhySys::GetAngularVelocityOS(owner);
        V pointVelocity=v(source->Speed)+v(source->SpeedChange)+cross(RotateVector(shipRotation,v(angular)),point-sourceCentre);
        V relative=v(core->Speed)+v(core->SpeedChange)-pointVelocity;
        V acceleration=Acceleration(s,point-centre,relative,dt);
        V change=v(core->SpeedChange)+acceleration*dt;
        IVP_U_Matrix objectPose;
        object->BodyPtr->get_m_world_f_object_AT(&objectPose);
        M coreRotation=rotation(core->MWorldFCore);
        V localOmega=v(core->RotSpeed)+v(core->RotSpeedChange);
        V omega=coreRotation.mul(localOmega);
        V spin=coreRotation.inv(AngularChange(s,rotation(objectPose),orientation,omega,dt));
        V inertia=v(core->RotInertia),inverse=v(core->InvRotInertia);
        if (!Finite(inertia) || !Finite(inverse) ||
            inertia.x<=0 || inertia.y<=0 || inertia.z<=0 ||
            inverse.x<=0 || inverse.y<=0 || inverse.z<=0) { stopped=true; return; }
        V impulse=TurnImpulse(s,spin,inertia,dt);
        spin={impulse.x*inverse.x,impulse.y*inverse.y,impulse.z*inverse.z};
        if (!Finite(change) || !Finite(spin)) { stopped=true; return; }
        // Pay for actual translation since the last physics step, not attempted
        // acceleration into a wall or motion of a corner during pure rotation.
        double cost=MovementEnergy(s,travel*(1/dt),dt)+TurnEnergy(s,impulse,localOmega,spin);
        if (cost>0)
        {
            if (!(owner->get_power()>=cost)) { stopped=true; return; }
            owner->set_power(float(owner->get_power()-cost));
        }
        core->SpeedChange=vec(change);
        core->RotSpeedChange=vec(v(core->RotSpeedChange)+spin);
    }
};
}

Settings const& GetSettings(Archetype::Tractor const& arch)
{
    auto found=Definitions().find(&arch);
    static Settings const empty;
    return found==Definitions().end() ? empty : found->second;
}
Result CanUse(CETractor const& tractor)
{
    // SP shares the server's physical objects; MP snapshots cannot be controlled locally.
    if (!SinglePlayer()) return Result::Multiplayer;
    auto* owner = Owner(tractor);
    auto const& settings = GetSettings(*tractor.TractorArch());
    if (!owner || !(settings.force > 0) || tractor.IsDestroyed() || tractor.IsDisabled() ||
        !(tractor.GetHitPoints() > 0) || !(owner->get_hit_pts() > 0)) return Result::Disabled;
    if (Traveling(owner)) return Result::Traveling;
    return Result::Ready;
}
bool Read(Archetype::Tractor const& arch,INI_Reader& reader)
{
    Settings value=GetSettings(arch);
    struct Field { char const* key; float Settings::* member; float low,high; };
    static Field const fields[]={
        {"magnet_force",&Settings::force,0,10000},
        {"magnet_range",&Settings::range,0,100000},
        {"magnet_capture_radius",&Settings::captureRadius,.1f,100},
        {"magnet_break_range",&Settings::breakRange,0,100000},
        {"magnet_softening",&Settings::softening,.01f,100000},
        {"magnet_falloff",&Settings::falloff,0,4},
        {"magnet_damping",&Settings::damping,0,40},
        {"magnet_angular_damping",&Settings::angularDamping,0,40},
        {"magnet_max_speed",&Settings::maxSpeed,0,10000},
        {"magnet_max_mass",&Settings::maxMass,0,1e12f},
        {"magnet_dead_zone",&Settings::deadZone,0,100000},
        {"magnet_power_usage",&Settings::powerUsage,0,1e9f},
        {"magnet_move_power",&Settings::movePowerUsage,0,1e9f},
        {"magnet_turn_speed",&Settings::turnSpeed,1,360},
        {"magnet_turn_acceleration",&Settings::turnAcceleration,1,1440},
        {"magnet_turn_torque",&Settings::turnTorque,0,1e12f},
        {"magnet_turn_power",&Settings::turnPower,0,1e9f},
        {"magnet_effect_scale",&Settings::effectScale,.01f,100},
        {"magnet_effect_interval",&Settings::effectInterval,.05f,60}
    };
    for (auto const& f:fields) if (reader.is_value(f.key))
    {
        float n=static_cast<float>(reader.get_value_float(0));
        // Invalid numeric input disables this capability rather than producing NaN physics.
        if (!std::isfinite(n)) value.force=0;
        else value.*(f.member)=std::clamp(n,f.low,f.high);
        Definitions()[&arch]=value;
        return true;
    }
    if (reader.is_value("magnet_offset") || reader.is_value("magnet_beam_offset") ||
        reader.is_value("magnet_beam_cockpit_offset"))
    {
        float xyz[3]; bool valid=true;
        for (int i=0;i<3;++i) { xyz[i]=static_cast<float>(reader.get_value_float(i)); valid=valid && std::isfinite(xyz[i]) && std::fabs(xyz[i])<=100000; }
        float* offset=value.offset;
        if (reader.is_value("magnet_beam_offset")) offset=value.beamOffset;
        else if (reader.is_value("magnet_beam_cockpit_offset")) offset=value.cockpitBeamOffset;
        if (valid) std::memcpy(offset,xyz,sizeof(xyz));
        else value.force=0;
    }
    else if (reader.is_value("magnet_mode"))
    {
        char const* mode=reader.get_value_string(0);
        if (!_stricmp(mode,"attract")) value.mode=Mode::Attract;
        else if (!_stricmp(mode,"repel")) value.mode=Mode::Repel;
        else value.force=0;
    }
    else if (reader.is_value("magnet_effect") || reader.is_value("magnet_operating_sound"))
    {
        char const* name=reader.get_value_string(0);
        unsigned id=(!name || !name[0] || !_stricmp(name,"none")) ? 0 : CreateID(name);
        if (reader.is_value("magnet_effect")) value.effect=id;
        else value.operatingSound=id;
    }
    else return false;
    Definitions()[&arch]=value;
    return true;
}
void Forget(Archetype::Root const* arch) { Definitions().erase(arch); }
void Copy(Archetype::Equipment const& target,Archetype::Equipment const& source)
{
    if (&target==&source || target.get_class_type()!=source.get_class_type()) return;
    auto found=Definitions().find(&source);
    if (found==Definitions().end()) Definitions().erase(&target);
    else Definitions()[&target]=found->second;
}
Transform GetPoint(CETractor const& tractor,bool world)
{
    auto point=tractor.GetSourceTransform(world);
    auto const& s=GetSettings(*tractor.TractorArch());
    point.Translation=vec(v(point.Translation)+RotateVector(point.Rotation,{s.offset[0],s.offset[1],s.offset[2]}));
    return point;
}
Vector GetBeamSource(CETractor const& tractor,bool world)
{
    return GetBeamSource(tractor,world,false);
}
Vector GetBeamSource(CETractor const& tractor,bool world,bool cockpit)
{
    auto const& s=GetSettings(*tractor.TractorArch());
    auto const* offset=cockpit ? s.cockpitBeamOffset : s.beamOffset;
    V point=v(tractor.GetSourceTransform(false).Translation)+V{offset[0],offset[1],offset[2]};
    auto* owner=Owner(tractor);
    if (world && owner) point=v(owner->WorldPosition)+RotateVector(owner->Orientation,point);
    return vec(point);
}
bool GetHeldPose(CETractor const& tractor,Transform& pose,Vector& minimum,Vector& maximum)
{
    auto found=Active().find(&tractor);
    if (found==Active().end() || found->second->stopped) return false;
    auto* object=found->second->target.get();
    if (Validate(tractor,object,true)!=Result::Ready) return false;
    IVP_U_Matrix physical;
    object->BodyPtr->get_m_world_f_object_AT(&physical);
    for (int i=0;i<3;++i) for (int j=0;j<3;++j) pose.Rotation.E[i][j]=float(physical.rows[i].k[j]);
    pose.Translation={float(physical.vv.k[0]),float(physical.vv.k[1]),float(physical.vv.k[2])};
    if (!object->get_surface_extents(minimum,maximum)) {minimum={-1,-1,-1};maximum={1,1,1};}
    return true;
}
bool SetOrientation(CETractor& tractor,Matrix const& desired)
{
    auto found=Active().find(&tractor);
    if (found==Active().end() || found->second->stopped ||
        Validate(tractor,found->second->target.get(),true)!=Result::Ready) return false;
    M basis=rotation(desired);
    for (auto const& axis:basis.axes)
        if (!Finite(axis) || std::abs(Length(axis)-1)>.001) return false;
    if (Length(basis.axes[0].cross(basis.axes[1])-basis.axes[2])>.001) return false;
    found->second->orientation=basis;
    return true;
}
bool AlignSide(CETractor& tractor)
{
    auto* owner=Owner(tractor);
    if (!owner || !owner->BodyPtr) return false;
    IVP_U_Matrix ship;
    owner->BodyPtr->get_m_world_f_object_AT(&ship);
    Matrix desired;
    for (int i=0;i<3;++i)
    {
        desired.E[i][0]=-float(ship.rows[i].k[2]);
        desired.E[i][1]=float(ship.rows[i].k[1]);
        desired.E[i][2]=float(ship.rows[i].k[0]);
    }
    return SetOrientation(tractor,desired);
}
Result CanGrab(CETractor const& tractor,CSimple const* target)
{
    auto result=Validate(tractor,target,false);
    if (result!=Result::Ready) return result;
    for (auto const& entry:Active())
        if (entry.first!=&tractor && !entry.second->stopped && entry.second->target.get()==target) return Result::Busy;
    return Result::Ready;
}
Result Start(CETractor& tractor,CSimple* target)
{
    auto result=CanGrab(tractor,target);
    if (result!=Result::Ready) return result;
    Stop(tractor);
    Active()[&tractor]=std::make_unique<Magnet>(tractor,target);
    return Result::Ready;
}
void Stop(CETractor& tractor) { Active().erase(&tractor); }
unsigned GetTarget(CETractor const& tractor)
{
    auto found=Active().find(&tractor);
    if (found==Active().end() || found->second->stopped || !found->second->target.get()) return 0;
    return found->second->target.get()->Id;
}
void Update(CETractor& tractor)
{
    auto found=Active().find(&tractor);
    if (found==Active().end()) return;
    found->second->Refresh();
    if (found->second->stopped) Active().erase(found);
}
}
