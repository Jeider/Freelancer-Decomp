"""Compile the production zone, cruise controller and IVP limit code in a standalone x86 test."""
from pathlib import Path
import subprocess
import sys
import tempfile

from check_zone_drag import ROOT, function

sys.path.insert(0, str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


STUB = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <vector>

struct Vector { float x=0, y=0, z=0; };
struct TestReader {
    double value;
    bool is_value(const char* key) const { return std::strcmp(key, "cruise_speed_limit")==0; }
    double get_value_float(unsigned) const { return value; }
};
namespace Universe {
struct ISystem { virtual ~ISystem() = default; };
struct IZone {
    float x, radius;
    bool InZone(Vector const& v,float margin) const {
        assert(margin==0);
        return (v.x-x)*(v.x-x)+v.y*v.y+v.z*v.z <= radius*radius;
    }
};
}
namespace CmnUniverse {
struct CruiseLimitZone { Universe::IZone const* Zone; float Speed; };
struct SYSTEM : Universe::ISystem {
    std::vector<CruiseLimitZone> CruiseLimits;
    float GetCruiseSpeedLimit(Vector const&) const;
};
}
struct DB {
    Universe::ISystem* system;
    Universe::ISystem* GetZoneDb() const { return system; }
};
struct IVP_Core {
    float LinearSpeedLimit = 0;
    Vector Speed, RotSpeed, PosWorldFCore, DeltaWorldFCore;
    struct { float time_base=0, time_offset=0; } TimeOfLastPsi;
    struct Matrix {
        struct Point {
            float k[3]={};
            void set(float x,float y,float z){ k[0]=x; k[1]=y; k[2]=z; }
        } vv;
    } MWorldFCore;
    struct { void set_matrix(Matrix*){} } QWorldFCoreNext;
    unsigned MovementState=0, PendingImpactCount=0;
    void commit_speed_changes(){}
    void apply_velocity_damping(float,const Vector*,float);
};
struct IVP_Event_Sim { float delta_time; };
template<class T> struct IVP_U_Vector {};
namespace EngineEquipConsts {
constexpr float CRUISING_SPEED=300, CRUISE_ACCEL_TIME=2, CRUISE_DISRUPT_TIME=3;
}
namespace Archetype {
struct Engine {
    float cruise=500, CruiseChargeTime=2, ThrustMultiplier=80, ReverseFraction=.5f;
    float CruisePowerUsage=1, PowerDrawFactor=1;
};
}
float ModEngineCruiseSpeed(Archetype::Engine const* e){return e->cruise;}
struct Body { IVP_Core* core; };
struct CShip {
    DB* ObjectDb=nullptr;
    Body* BodyPtr=nullptr;
    Vector WorldPosition;
    bool player=true,lane=false;
    float Power=10000,Throttle=1,drag=1;
    struct {float E[3][3]={{1,0,0},{0,1,0},{0,0,1}};} Orientation;
    bool is_player() const {return player;}
    bool is_using_tradelane() const {return lane;}
    double get_linear_drag() const {return drag;}
    void set_throttle(float v){Throttle=v;}
};
CShip* OwnerShipOrNull(CShip* s){return s;}
namespace INotify {constexpr int EngineCruiseStateChanged=1;}
struct CEEngine {
    CShip* Owner;
    Archetype::Engine* Arch;
    bool bCruiseActive=false,enabled=true;
    float CruiseChargeRate=0,CruiseChargeTimeElapsed=0,impulse=0;
    Archetype::Engine const* EngineArch() const{return Arch;}
    bool IsFunctioning() const{return enabled;}
    bool IsActive() const{return enabled;}
    void Notify(int,int*){}
    void wakeup(){}
    void push(Vector const& v,float n){impulse=v.z*n;}
    bool EngageCruise(bool,bool);
    float GetCruiseThrust(float) const;
    void do_simulation_controller(IVP_Event_Sim*,IVP_U_Vector<IVP_Core>*);
};
'''

CHECK = r'''
bool near(double a,double b){return std::fabs(a-b)<.002;}
int main() {
    CmnUniverse::SYSTEM system, empty;
    Universe::IZone large{0,100}, small{0,10}, adjacent{25,30};
    DB db{&system};
    IVP_Core core;
    Body body{&core};
    CShip ship{&db,&body,{}};
    Archetype::Engine arch;
    CEEngine engine{&ship,&arch};
    IVP_Event_Sim event{.02f};
    const float top=CruiseSpeed(&arch,0);
    for(double invalid:{-1.,0.,std::numeric_limits<double>::quiet_NaN(),
                        std::numeric_limits<double>::infinity(),1.e60})
        add_zone(system,&large,{invalid});
    assert(system.CruiseLimits.empty());
    add_zone(system,&large,{220.5});
    add_zone(system,&adjacent,{150});
    add_zone(system,&small,{185});
    assert(system.GetCruiseSpeedLimit({0,0,0})==150);
    assert(system.GetCruiseSpeedLimit({-8,0,0})==185);
    assert(system.GetCruiseSpeedLimit({-80,0,0})==220.5f);
    assert(system.GetCruiseSpeedLimit({0,101,0})==0);
    std::reverse(system.CruiseLimits.begin(),system.CruiseLimits.end());
    assert(system.GetCruiseSpeedLimit({0,0,0})==150);

    auto step=[&](float x) {
        core.PosWorldFCore.x=x;
        IVP_Simulation_Unit_Psi_Core_Step(&core,0,0);
        engine.impulse=0;
        engine.do_simulation_controller(&event,nullptr);
        Vector noRotation;
        core.apply_velocity_damping(event.delta_time,&noRotation,ship.drag);
        core.Speed.z+=engine.impulse;
        finish(&core);
    };
    assert(engine.EngageCruise(true,false));
    assert(near(engine.CruiseChargeRate,2.*80/150));
    assert(near(engine.GetCruiseThrust(.5f),75));
    core.Speed.x=400;
    step(0);
    assert(core.LinearSpeedLimit==0 && core.Speed.x>150 && near(engine.impulse,-80*.02));
    engine.CruiseChargeTimeElapsed=arch.CruiseChargeTime;
    engine.CruiseChargeRate=2;
    ship.WorldPosition.x=200; // Physics has already entered the zone.
    core.Speed={300,-400,0};
    ship.Throttle=0;
    step(0);
    assert(near(core.Speed.x,90) && near(core.Speed.y,-120) && core.Speed.z==0);
    core.Speed={3,4,0};
    step(0);
    assert(near(core.Speed.x,2.94) && near(core.Speed.y,3.92));
    ship.Throttle=1;
    ship.WorldPosition.x=0;
    for(float drag:{1.f,2.f,5.f}){
        ship.drag=drag;
        core.Speed={};
        for(int i=0;i<800;++i){
            step(0);
            assert(RealLength(core.Speed)<=150.0001);
        }
        assert(near(core.Speed.z,-150));
        assert(near(engine.GetCruiseThrust(1),150*drag));
    }
    step(-8);
    assert(core.LinearSpeedLimit==185 && -core.Speed.z>150);
    step(120);
    assert(core.LinearSpeedLimit==0 && near(engine.impulse,-top*ship.drag*.02));
#ifdef FREELANCER_MOD_PLUGINS
    arch.cruise=100;
    assert(near(engine.GetCruiseThrust(1),100*ship.drag));
    core.Speed={};
    for(int i=0;i<200;++i) step(0);
    assert(near(core.Speed.z,-100));
    arch.cruise=top;
#endif
    for(int mode=0;mode<5;++mode){
        step(0);
        assert(core.LinearSpeedLimit==150);
        ship.player=mode!=0;
        ship.lane=mode==1;
        db.system=mode==2?&empty:&system;
        ship.ObjectDb=mode==3?nullptr:&db;
        engine.enabled=mode!=4;
        core.Speed={0,0,-400};
        step(0);
        assert(core.LinearSpeedLimit==0 && -core.Speed.z>150);
        if(engine.enabled) assert(near(engine.impulse,-top*ship.drag*.02));
        ship.player=true;ship.lane=false;db.system=&system;ship.ObjectDb=&db;engine.enabled=true;
    }
    step(0);
    assert(!engine.EngageCruise(false,false));
    core.Speed={0,0,-400};
    step(0);
    assert(core.LinearSpeedLimit==0 && -core.Speed.z>150 && near(engine.impulse,-80*.02));
    assert(engine.EngageCruise(true,true));
    ship.Power=0;
    step(0);
    assert(core.LinearSpeedLimit==150 && near(core.Speed.z,-150));
    std::printf("PASS cruise %.0f: parser, overlaps, charge, 500 -> 150, drag, exit, NPC, lane, disengage\n",top);
}
'''


def source():
    ivp = '../IVP/ivp_physics/'
    solver = ivp+'ivp_calc_next_psi_solver.cpp'
    universe = 'common_universe.cpp'
    code = STUB + 'namespace CmnUniverse {\n'
    code += function('common_universe_system.cpp', 'float SYSTEM::GetCruiseSpeedLimit(')
    code += '}\nvoid add_zone(CmnUniverse::SYSTEM& System, Universe::IZone* Inserted, TestReader Reader){\n'
    code += 'float CruiseSpeedLimit=0;\n'
    code += function(universe, 'if (Reader.is_value("cruise_speed_limit"))')
    loader = (ROOT/'src/Common'/universe).read_text(encoding='utf-8-sig')
    start = loader.index('if (CruiseSpeedLimit > 0.0f)')
    code += loader[start:loader.index(';',start)+1] + '\n}\n'
    for signature in ('float PlayerCruiseLimit(', 'float CruiseSpeed(', 'bool CEEngine::EngageCruise(',
                      'float CEEngine::GetCruiseThrust(', 'void CEEngine::do_simulation_controller('):
        code += function('common_ceengine.cpp',signature)
    code += function(ivp+'ivp_simulation_unit.cpp','static uint32_t IVP_Simulation_Unit_Psi_Core_Step(')
    code += function(ivp+'ivp_core.cpp','void IVP_Core::apply_velocity_damping(')
    for signature in ('double QuadLength(', 'double RealLength(', 'void LimitLinearSpeed('):
        code += function(solver,signature)
    solve = function(solver,'void IVP_Calc_Next_PSI_Solver::calc_next_PSI_matrix(')
    start = solve.index('if (Core->LinearSpeedLimit')
    assert start < solve.index('Core->Margin =') < solve.index('Core->DeltaWorldFCore.z =')
    code += 'void finish(IVP_Core* Core){\n' + solve[start:solve.index(';',start)+1] + '\n}\n'
    return code + CHECK


def main():
    compiler, env = compiler_env()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        (path/'cruise.cpp').write_text(source(), encoding='utf-8')
        for plugin in (False, True):
            flags = ['/DFREELANCER_MOD_PLUGINS'] if plugin else []
            subprocess.run([compiler/'cl.exe','/nologo','/std:c++17','/W4','/WX','/EHsc','/utf-8',
                            '/MT',*flags,'cruise.cpp'],cwd=path,env=env,check=True)
            subprocess.run([path/'cruise.exe'],cwd=path,check=True)


if __name__ == '__main__':
    main()
