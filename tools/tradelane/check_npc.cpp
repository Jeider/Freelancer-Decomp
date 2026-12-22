// Stand-ins for the world, physics and controller callbacks. No game process required.
#include "train_joint_math.h"
#include <cassert>
#include <cstdio>
#include <list>
#include <map>
#include <vector>

using uint = unsigned;
struct Vector { float x, y, z; };
struct IVP_U_Point { double x, y, z; };
struct Body {
    IVP_U_Point center;
    float radius;
    void get_core_position_ws(IVP_U_Point* p) const { *p = center; }
    float get_upper_limit_radius() const { return radius; }
};
struct CObject { Body* BodyPtr; bool trailer = false; };
namespace CmnTrain {
    struct Train { std::vector<CObject*> objects; };
    std::map<CObject const*, Train*> entries;
    auto& registry() { return entries; }
    bool IsTrailer(CObject const* o) { return o && o->trailer; }
    TrainJoint::V vec(Vector v) { return {v.x, v.y, v.z}; }
    TrainJoint::V vec(IVP_U_Point v) { return {v.x, v.y, v.z}; }
}

struct IObjRW {
    bool player = false;
    unsigned type = 0x100000;
    CObject* object = nullptr;
    bool is_player() const { return player; }
    CObject const* cobject() const { return object; }
};
using IObjInspect = IObjRW;
unsigned GetObjectTypeOrZero(IObjRW* o) { return o->type; }
struct SystemManager {
    struct { IObjRW* Iface; Vector CachedPos; } SelfTarget;
    struct {
        bool locked = false;
        bool FollowerDirectiveGateA() const { return locked; }
    } GunConvergenceStateBytes;
    struct {
        IObjRW* target;
        int AttackState = 0;
        IObjRW* GetTarget() { return target; }
    } Targeting;
};
struct BuzzBehavior {
    SystemManager* NavHelper;
    int ModeSelector0xc = 0, Flag29 = 0;
    float HeadAwayElapsed = 0, MaxTimeToHeadAway = 10;
    int EvaluateReadiness();
};
using Watchable = IObjRW;
IObjRW* ObjRwFromWatchable(Watchable* o) { return o; }
bool IsWithinInterceptRangeOfIface(void*, IObjRW*, float) { return false; }
struct DockBehavior {
    SystemManager* Field24;
    Vector DestPoint3cc{257.39f, 0, 0}, Facing38c{0, 0, -1};
    int ModeState320 = 2, StateFlags32c = 0x80, Flag39a = 0, ApproachClearedFlag334 = 0;
    struct { Watchable const* target() { return nullptr; } } Watcher324;
    void NavHelperRefreshLeadPoint() {}
    bool CheckCanProceed();
};
bool FrontJumpHoleApproach(DockBehavior const&) { return false; }
float DockingRequestRange(DockBehavior const&) { return 1000; }

namespace pub::AI {
    struct DirectiveCancelOp {};
    int cancellations = 0;
    void SubmitDirective(unsigned, DirectiveCancelOp*) { ++cancellations; }
}
struct FSpaceObjCombatStateMsg { uint Type, Param1, Param2, SystemId; };
namespace pub::Controller {
    enum class EMessage { CombatState };
    int notifications = 0;
    void _SendMessage(uint, EMessage, FSpaceObjCombatStateMsg*) { ++notifications; }
}
struct FContentShipBase;
struct FObjListDirective {
    int refs = 2;
    void Release() { assert(refs > 0); --refs; }
    virtual bool Execute(FContentShipBase*) { return true; }
};
struct FObjListDelay : FObjListDirective {};
struct FObjListAmbushDelay : FObjListDelay { bool Execute(FContentShipBase*) override; };
struct FContentShipBase {
    uint SpaceObjId = 12;
    bool bInCombat = false;
    struct { std::list<FObjListDirective*> Items; } Directives;
    std::list<FObjListDirective*>::iterator CurrentDirective;
    FObjListDirective* ActiveDirective = nullptr;
    void CancelDirectives();
    void ReleaseActiveDirective();
};
struct Patrol { int starts = 0; void Start() { ++starts; } };
enum CSNType { CSNType0 = 0, CSNType2 = 2, CSNType4 = 4 };
struct FContentNpcShip : FContentShipBase {
    Patrol* Guide;
    uint SystemId = 9;
    FContentNpcShip* GetSystem() { return this; }
    void combat_state_notification(CSNType, uint, uint);
};

#include "npc_decisions.inl"

void lanes() {
    IObjRW ship;
    SystemManager sys{};
    sys.SelfTarget.Iface = &ship;
    DockBehavior dock{&sys};
    auto& pos = sys.SelfTarget.CachedPos;
    for (float distance : {800.f, 990.f, 999.9f, 1049.99f, 1051.f}) {
        for (int angle = 0; angle < 360; ++angle) {
            double a = angle * 3.14159265359 / 180;
            pos = {dock.DestPoint3cc.x + float(distance * sin(a)), 0, float(distance * cos(a))};
            dock.ModeState320 = 2;
            assert(dock.CheckCanProceed() == (distance < 1050));
            for (int state : {3, 6}) {
                dock.ModeState320 = state;
                assert(dock.CheckCanProceed() == (distance < 1050 && pos.z > 0));
            }
        }
    }
    pos = {257.39f, 0, 990};
    ship.player = true;
    assert(!dock.CheckCanProceed()); // Uses the original range test.
    ship.player = false;
    dock.StateFlags32c = 0x40;
    assert(!dock.CheckCanProceed());
}

void ambush() {
    FObjListAmbushDelay wait;
    FObjListDelay script;
    Patrol patrol;
    FContentNpcShip npc;
    npc.Guide = &patrol;
    npc.ActiveDirective = &wait;
    npc.Directives.Items.push_back(&wait);
    assert(wait.Execute(&npc));
    for (auto state : {CSNType2, CSNType4, CSNType0})
        npc.combat_state_notification(state, 12, 0);
    assert(wait.refs == 2 && patrol.starts == 0);
    npc.combat_state_notification(CSNType0, 12, 19);
    assert(!wait.Execute(&npc) && !npc.ActiveDirective && npc.Directives.Items.empty());
    assert(wait.refs == 0 && patrol.starts == 1);
    npc.ActiveDirective = &script;
    npc.Directives.Items.push_back(&script);
    npc.combat_state_notification(CSNType0, 12, 20);
    assert(script.Execute(&npc) && script.refs == 2 && patrol.starts == 1);
    assert(pub::AI::cancellations == 1 && pub::Controller::notifications == 5);
}

void train() {
    Body front{{0,0,0},50}, rear{{0,0,1150},65};
    CObject engine{&front}, wagon{&rear,true}, normal{&front};
    CmnTrain::Train train{{&engine,&wagon}};
    CmnTrain::entries[&engine] = CmnTrain::entries[&wagon] = &train;
    IObjRW target{true,0x100000,&engine};
    SystemManager sys{};
    sys.Targeting.target = &target;
    BuzzBehavior buzz{&sys};
    assert(buzz.EvaluateReadiness() == 1);
    sys.Targeting.AttackState = 2;
    assert(buzz.EvaluateReadiness() == 2);
    sys.Targeting.AttackState = 0;
    sys.GunConvergenceStateBytes.locked = true;
    assert(buzz.EvaluateReadiness() == 2);
    sys.GunConvergenceStateBytes.locked = false;
    target.player = false;
    assert(buzz.EvaluateReadiness() == 2);
    target.player = true;
    target.object = &normal;
    assert(buzz.EvaluateReadiness() == 2);
    target.type = 0x10000;
    assert(buzz.EvaluateReadiness() == 1);
    assert(CmnTrain::WithinHullRange(&engine, {215,0,0}, 165));
    assert(!CmnTrain::WithinHullRange(&engine, {550,0,0}, 165));
    assert(CmnTrain::WithinHullRange(&engine, {0,0,1380}, 165));
    assert(!CmnTrain::WithinHullRange(&engine, {0,0,1381}, 165));
    rear.center = {400,0,740};
    assert(CmnTrain::WithinHullRange(&engine, {400,0,800}, 165));
    train.objects.pop_back();
    assert(!CmnTrain::WithinHullRange(&engine, {400,0,800}, 165));
}

int main() {
    lanes();
    ambush();
    train();
    puts("PASS NPC lane range, approach side, ambush and mission waits, train attack and hull clearance");
}
