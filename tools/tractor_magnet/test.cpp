using TractorMagnet::Result;
using TractorMagnet::V;
using TractorMagnet::Length;
#include "magnet_rotation_drag.h"
bool near(double a,double b,double epsilon=1e-4){return std::fabs(a-b)<epsilon;}
void config(CETractor& t,char const* key,std::initializer_list<char const*> values){
    INI_Reader r;r.key=key;for(auto* value:values)r.values.emplace_back(value);
    assert(TractorMagnet::Read(t.arch,r));
}
void position(CSimple& object,IVP_Core& core,V p){
    object.WorldPosition={float(p.x),float(p.y),float(p.z)};core.MWorldFCore.vv={{p.x,p.y,p.z}};
    for(int i=0;i<3;++i)for(int j=0;j<3;++j)core.MWorldFCore.rows[i].k[j]=object.Orientation.E[i][j];
}
void step(IVP_Core& core,int* env,float dt=.025f){
    IVP_Event_Sim event;event.delta_time=dt;event.environment=env;
    for(auto* c:PhySys::controllers)c->do_simulation_controller(&event,&c->Cores);
    core.Speed.x+=core.SpeedChange.x;core.Speed.y+=core.SpeedChange.y;core.Speed.z+=core.SpeedChange.z;core.SpeedChange={};
    core.RotSpeed.x+=core.RotSpeedChange.x;core.RotSpeed.y+=core.RotSpeedChange.y;core.RotSpeed.z+=core.RotSpeedChange.z;core.RotSpeedChange={};
    core.MWorldFCore.vv.k[0]+=core.Speed.x*dt;core.MWorldFCore.vv.k[1]+=core.Speed.y*dt;core.MWorldFCore.vv.k[2]+=core.Speed.z*dt;
}
int main(){
    int env=1;IVP_Core source,target;
    source.Environment=target.Environment=&env;
    for(int i=0;i<3;++i)source.MWorldFCore.rows[i].k[i]=target.MWorldFCore.rows[i].k[i]=1;
    IVP_Real_Object sourceBody{&source},targetBody{&target};
    CShip ship,npc;ship.BodyPtr=&sourceBody;npc.BodyPtr=&targetBody;npc.Id=2;
    CETractor tractor;tractor.owner=&ship;
    position(npc,target,{0,0,-800});
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Disabled);
    config(tractor,"magnet_force",{"200"});config(tractor,"magnet_offset",{"0","0","-300"});
    assert(TractorMagnet::CanUse(tractor)==Result::Ready);
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::OutOfRange);
    npc.hasBounds=true;
    position(npc,target,{0,0,-315});
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Ready); // 5 m from the near face.
    position(npc,target,{0,0,-315.1});
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::OutOfRange);
    position(npc,target,{0,0,-310});
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
    position(npc,target,{0,0,-339.9});
    TractorMagnet::Update(tractor);
    assert(TractorMagnet::GetTarget(tractor)==2); // Within 30 m of the surface.
    position(npc,target,{0,0,-340.1});
    npc.WorldPosition={0,0,-310}; // Stale renderer pose must not conceal separation.
    target.Speed={7,8,9};step(target,&env);
    assert(!TractorMagnet::GetTarget(tractor));
    assert(near(target.Speed.x,7)&&near(target.Speed.y,8)&&near(target.Speed.z,9));
    TractorMagnet::Update(tractor);assert(PhySys::controllers.empty());
    position(npc,target,{0,0,-310});
    TractorMagnet::Update(tractor);assert(!TractorMagnet::GetTarget(tractor)); // No automatic regrab.
    config(tractor,"magnet_break_range",{"12"});
    assert(tractor.GetRange()==1500&&TractorMagnet::Start(tractor,&npc)==Result::Ready);
    position(npc,target,{0,0,-322.1});TractorMagnet::Update(tractor);
    assert(!TractorMagnet::GetTarget(tractor)&&PhySys::controllers.empty());
    config(tractor,"magnet_break_range",{"0"});target.Speed={};
    npc.minimum={-20,-2,-3};npc.maximum={20,2,3};
    npc.Orientation={{{0,0,1},{0,1,0},{-1,0,0}}};
    position(npc,target,{0,0,-325});
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Ready); // Rotated long side.
    position(npc,target,{9,0,-300});
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::OutOfRange);
    npc.hasBounds=false;npc.Orientation=Matrix{};
    config(tractor,"magnet_capture_radius",{"100"});
    position(npc,target,{0,0,-350});
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Ready);
    CargoLoading::installing=&npc;
    assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Busy);
    assert(TractorMagnet::Start(tractor,&npc)==Result::Busy&&PhySys::controllers.empty());
    CargoLoading::installing=nullptr;
    assert(TractorMagnet::CanGrab(tractor,nullptr)==Result::NoTarget);
    assert(TractorMagnet::CanGrab(tractor,&ship)==Result::Self);
    singlePlayer=false;assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Multiplayer);singlePlayer=true;
    // Static asteroids and parked trains still have a positive InvMass.
    for(unsigned flags:{0x4u,0x8u,0xcu,0x100u,0x200u}) {
        target.Flags=flags;
        assert(target.InvMass>0&&TractorMagnet::CanGrab(tractor,&npc)==Result::Immovable);
        assert(TractorMagnet::Start(tractor,&npc)==Result::Immovable);
        TractorMagnet::Update(tractor);TractorMagnet::Stop(tractor);
        assert(!TractorMagnet::GetTarget(tractor)&&PhySys::controllers.empty());
    }
    target.Flags=0;
    target.InvMass=0;assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Immovable);target.InvMass=.01f;
    npc.PhysicsSystemId=2;assert(TractorMagnet::CanGrab(tractor,&npc)==Result::DifferentSystem);npc.PhysicsSystemId=1;
    npc.cruise=true;assert(TractorMagnet::CanGrab(tractor,&npc)==Result::Traveling);npc.cruise=false;
    config(tractor,"magnet_max_mass",{"50"});assert(TractorMagnet::CanGrab(tractor,&npc)==Result::TooHeavy);
    config(tractor,"magnet_max_mass",{"0"});
    position(npc,target,{0,0,-2000});assert(TractorMagnet::CanGrab(tractor,&npc)==Result::OutOfRange);
    // Hardpoint orientation matters even before the ship's own rotation is applied.
    tractor.local.Rotation={{{0,0,1},{0,1,0},{-1,0,0}}};tractor.local.Translation={10,20,30};
    auto point=TractorMagnet::GetPoint(tractor,false);
    assert(near(point.Translation.x,-290)&&near(point.Translation.y,20)&&near(point.Translation.z,30));
    tractor.world.Rotation={{{0,0,-1},{0,1,0},{1,0,0}}};tractor.world.Translation={100,200,300};
    point=TractorMagnet::GetPoint(tractor,true);
    assert(near(point.Translation.x,400)&&near(point.Translation.y,200)&&near(point.Translation.z,300));
    config(tractor,"magnet_beam_offset",{"0","-12","0"});
    auto beam=TractorMagnet::GetBeamSource(tractor,false);
    assert(near(beam.x,10)&&near(beam.y,8)&&near(beam.z,30)); // Ship axes, not the rotated tractor HP.
    ship.Orientation={{{0,-1,0},{1,0,0},{0,0,1}}};ship.WorldPosition={100,200,300};
    beam=TractorMagnet::GetBeamSource(tractor,true);
    assert(near(beam.x,92)&&near(beam.y,210)&&near(beam.z,330));
    config(tractor,"magnet_beam_offset",{"0","0","0"});
    config(tractor,"magnet_beam_cockpit_offset",{"0","-12","0"});
    // Camera switches affect only the displayed origin, including a banked ship.
    for (bool cockpit:{false,true,false,true}) {
        beam=TractorMagnet::GetBeamSource(tractor,false,cockpit);
        assert(near(beam.x,10)&&near(beam.y,cockpit?8:20)&&near(beam.z,30));
        beam=TractorMagnet::GetBeamSource(tractor,true,cockpit);
        assert(near(beam.x,cockpit?92:80)&&near(beam.y,210)&&near(beam.z,330));
        point=TractorMagnet::GetPoint(tractor,false);
        assert(near(point.Translation.x,-290)&&near(point.Translation.y,20)&&near(point.Translation.z,30));
    }
    point=TractorMagnet::GetPoint(tractor,false);
    assert(near(point.Translation.x,-290)&&near(point.Translation.y,20)); // Gravity point is unchanged.
    ship.Orientation=Matrix{};ship.WorldPosition={};
    tractor.local=tractor.world=Transform{};
    position(npc,target,{0,0,-350});
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
    assert(TractorMagnet::GetTarget(tractor)==2&&PhySys::controllers.size()==1);
    CETractor other;other.owner=&ship;config(other,"magnet_force",{"100"});
    config(other,"magnet_capture_radius",{"100"});
    assert(TractorMagnet::CanGrab(other,&npc)==Result::Busy);
    target.RotSpeed={1,0,0};
    for(int n=0;n<1000;++n){
        TractorMagnet::Update(tractor);step(target,&env);
        position(npc,target,{target.MWorldFCore.vv.k[0],target.MWorldFCore.vv.k[1],target.MWorldFCore.vv.k[2]});
        assert(std::fabs(target.Speed.z)<=150.001f);
        assert(source.SpeedChange.x==0&&source.SpeedChange.y==0&&source.SpeedChange.z==0);
    }
    assert(std::fabs(npc.WorldPosition.z+300)<2&&std::fabs(target.Speed.z)<.1);
    assert(std::fabs(target.RotSpeed.x)<.001);
    // The target follows the velocity of the offset point, including ship rotation.
    source.Speed={30,0,0};ship.angular={0,1,0};step(target,&env);
    assert(target.Speed.x<0); // omega cross (0,0,-300) = (-300,0,0), plus 30 m/s.
    source.Speed={};ship.angular={};
    TractorMagnet::Stop(tractor);assert(PhySys::controllers.empty());
    config(tractor,"magnet_mode",{"repel"});target.Speed={};position(npc,target,{0,0,-350});
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);step(target,&env);assert(target.Speed.z<0);
    ship.cruise=true;TractorMagnet::Update(tractor);assert(!TractorMagnet::GetTarget(tractor)&&PhySys::controllers.empty());ship.cruise=false;
    config(tractor,"magnet_mode",{"attract"});config(tractor,"magnet_power_usage",{"20"});
    // Optional zero cost keeps the lightweight/free-turn configuration available.
    config(tractor,"magnet_turn_power",{"0"});
    ship.power=0;target.Speed={};position(npc,target,{0,0,-300});
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
    assert(TractorMagnet::AlignSide(tractor));step(target,&env);
    assert(TractorMagnet::GetTarget(tractor)==2&&ship.power==0&&std::abs(target.RotSpeed.y)>0);
    TractorMagnet::Stop(tractor);target.RotSpeed={};position(npc,target,{0,0,-350});
    ship.power=100;
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
    for (int i=0;i<8;++i) {
        position(npc,target,{0,0,-350});target.Speed={}; // A wall prevents actual translation.
        step(target,&env);
    }
    assert(ship.power==100);TractorMagnet::Stop(tractor);
    position(npc,target,{0,0,-350});target.Speed={};ship.power=0;
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);step(target,&env);step(target,&env);
    assert(!TractorMagnet::GetTarget(tractor));TractorMagnet::Update(tractor);
    ship.power=.6f;target.Speed={};assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
    step(target,&env);assert(near(ship.power,.6)); // Charge the travelled distance on the next step.
    step(target,&env);assert(near(ship.power,.1));
    step(target,&env);assert(!TractorMagnet::GetTarget(tractor));TractorMagnet::Update(tractor);assert(PhySys::controllers.empty());
    config(tractor,"magnet_power_usage",{"0"});
    config(tractor,"magnet_move_power",{"4"});
    auto energy=TractorMagnet::GetSettings(tractor.arch);
    for (double dt:{.01,.025,.05}) {
        assert(near(TractorMagnet::MovementEnergy(energy,{10,0,0},dt),40*dt));
        assert(TractorMagnet::MovementEnergy(energy,{},dt)==0);
        assert(TractorMagnet::MovementEnergy(energy,{.01,0,0},dt)==0);
    }
    config(tractor,"magnet_move_power",{"0"});
    {
        // Same aim and torque budget: a high-inertia hull responds much more
        // slowly. Check the production controller, not just a formula fixture.
        position(npc,target,{0,0,-300});target.Speed={};target.RotSpeed={};ship.power=100;
        config(tractor,"magnet_turn_torque",{"10000"});
        config(tractor,"magnet_turn_power",{"0.001"});
        target.RotInertia={1000,1000,1000};target.InvRotInertia={.001f,.001f,.001f};
        assert(TractorMagnet::Start(tractor,&npc)==Result::Ready && TractorMagnet::AlignSide(tractor));
        step(target,&env);
        double lightSpin=std::abs(target.RotSpeed.y);
        assert(lightSpin>0 && ship.power<100 && ship.power>99);
        TractorMagnet::Stop(tractor);target.RotSpeed={};ship.power=100;
        target.RotInertia={1e8f,1e8f,1e8f};target.InvRotInertia={1e-8f,1e-8f,1e-8f};
        assert(TractorMagnet::Start(tractor,&npc)==Result::Ready && TractorMagnet::AlignSide(tractor));
        step(target,&env);
        assert(std::abs(target.RotSpeed.y)<lightSpin/10000);
        assert(near(std::abs(target.RotSpeed.y)*1e8/.025,10000,.01));
        TractorMagnet::Stop(tractor);target.RotSpeed={};ship.power=0;
        target.RotInertia={1000,1000,1000};target.InvRotInertia={.001f,.001f,.001f};
        assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
        step(target,&env);assert(TractorMagnet::GetTarget(tractor)==2 && ship.power==0); // Idle costs zero.
        assert(TractorMagnet::AlignSide(tractor));step(target,&env);
        assert(!TractorMagnet::GetTarget(tractor) && Length({target.RotSpeed.x,target.RotSpeed.y,target.RotSpeed.z})==0);
        TractorMagnet::Stop(tractor);
        auto const& settings=TractorMagnet::GetSettings(tractor.arch);
        V impulse=TractorMagnet::TurnImpulse(settings,{1,1,0},{1000,100000,1000},.025);
        assert(near(Length(impulse),250) && near(impulse.y/impulse.x,100));
        assert(TractorMagnet::TurnEnergy(settings,{-1,0,0},{1,0,0},{-.1,0,0})>0); // Braking is paid.
        assert(TractorMagnet::TurnEnergy(settings,{},{},{})==0);
        puts("PASS: real torque limit, inertia-dependent response, rotation work, braking and zero-power idle");
    }
    position(npc,target,{0,0,-350});
    assert(TractorMagnet::Start(tractor,&npc)==Result::Ready);
    target.Flags=0x200;step(target,&env);TractorMagnet::Update(tractor);assert(PhySys::controllers.empty());target.Flags=0;
    // Deleted watched targets do not survive through a reused object id.
    auto object=std::make_unique<CSimple>();object->BodyPtr=&targetBody;object->Id=45;object->WorldPosition={0,0,-350};
    assert(TractorMagnet::Start(tractor,object.get())==Result::Ready);object.reset();
    assert(!TractorMagnet::GetTarget(tractor));TractorMagnet::Update(tractor);assert(PhySys::controllers.empty());
    config(tractor,"magnet_force",{"nan"});assert(TractorMagnet::GetSettings(tractor.arch).force==0);
    config(tractor,"magnet_force",{"300"});config(tractor,"magnet_effect",{"lapa_flash"});
    TractorMagnet::Copy(other.arch,tractor.arch);
    assert(TractorMagnet::GetSettings(other.arch).force==300&&TractorMagnet::GetSettings(other.arch).effect==CreateID("lapa_flash"));
    assert(TractorMagnet::GetSettings(other.arch).beamOffset[1]==0&&TractorMagnet::GetSettings(other.arch).cockpitBeamOffset[1]==-12);
    TractorMagnet::Forget(&other.arch);assert(TractorMagnet::GetSettings(other.arch).force==0);
    for(double dt:{.01,.025,.05}){
        auto settings=TractorMagnet::GetSettings(tractor.arch);settings.damping=0;settings.falloff=0;
        auto a=TractorMagnet::Acceleration(settings,{10000,0,0},{},dt);assert(near(Length(a),300));
        settings.force=150;a=TractorMagnet::Acceleration(settings,{10000,0,0},{},dt);assert(near(Length(a),150));
        settings.falloff=2;a=TractorMagnet::Acceleration(settings,{10000,0,0},{},dt);assert(Length(a)<1);
        a=TractorMagnet::Acceleration(settings,{0,0,0},{},dt);assert(Length(a)==0);
    }
    for (int axis=0;axis<3;++axis) for (double angle:{-1.5707963268,1.5707963268,3.141592653589793})
        for (double dt:{.01,.025,.05}) {
            MagnetRotation::Drag rotation;rotation.axis=axis;rotation.angle=angle;
            auto desired=rotation.Orientation();TrainJoint::M actual;V omega;
            auto settings=TractorMagnet::GetSettings(tractor.arch);
            for (int i=0;i<int(8/dt);++i) {
                omega=omega+TractorMagnet::AngularChange(settings,actual,desired,omega,dt);
                double speed=Length(omega);
                assert(speed<=settings.turnSpeed*MagnetRotation::Pi/180+.001);
                if (speed>1e-10) {
                    V direction=omega*(std::sin(speed*dt*.5)/speed);
                    auto change=CargoLoadingMath::rotation({std::cos(speed*dt*.5),direction.x,direction.y,direction.z});
                    for (auto& column:actual.axes) column=change.mul(column);
                }
                assert(TractorMagnet::MovementEnergy(settings,{},dt)==0);
            }
            for (int i=0;i<3;++i) assert(Length(actual.axes[i]-desired.axes[i])<.001);
            assert(Length(omega)<.001);
        }
    {
        using namespace MagnetRotation;
        double fraction=0,angle=0;
        assert(near(SegmentDistance({5,3},{0,0},{10,0},fraction),3)&&near(fraction,.5));
        assert(PlaneAngle({0,0,10},{1,0,-10},{},M{},2,angle)&&near(angle,0));
        assert(!PlaneAngle({0,0,10},{1,0,0},{},M{},2,angle));
        Drag rotation;rotation.axis=2;rotation.plane=true;rotation.previousAngle=179*Pi/180;
        rotation.Move({},true,-179*Pi/180,false);assert(near(rotation.angle,2*Pi/180));
        rotation.Move({},true,-175*Pi/180,true);assert(near(rotation.angle,3*Pi/180));
        rotation.Reset();rotation.axis=0;rotation.plane=false;rotation.previous={};rotation.tangent={100,0};
        rotation.Move({50,0},false,0,false);assert(near(rotation.angle,.5));
        rotation.angle=0;rotation.previous={};rotation.tangent={};
        rotation.Move({50,0},false,0,false);assert(near(rotation.angle,.5)); // Edge-on endpoint remains usable.
        rotation.Reset();assert(rotation.axis==-1);
    }
    TractorMagnet::Forget(&tractor.arch);
    puts("PASS: production parsing, strength/mode/falloff, local/world HP offsets, physical attraction/repulsion, convergence, speed/spin limits, no recoil, travel/range/mass/energy/remote guards, exclusivity, deletion and definition lifecycle");
}
