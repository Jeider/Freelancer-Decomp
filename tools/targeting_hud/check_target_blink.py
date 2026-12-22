"""Exercise the archetype flag and real collapsed targeting button with a recording control."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools/nebula_control'))
from build_asf_hq import compiler_env

client = root / 'src/freelancer/Client'
panel = (client / 'hud_target_panel.cpp').read_text()
hud = (client / 'hud_targeting.cpp').read_text()
header = (root / 'src/include/common_archetype.h').read_text()
ships = (root / 'src/Common/common_archetype_ships.cpp').read_text()


def method(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2] + '\n'


reader = method(ships, 'bool EqObj::read(')
code = r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
struct Ini {
    bool value;
    bool is_value(const char* key) { return !strcmp(key, "targeting_blink"); }
    bool get_value_bool(int index) { assert(index == 0); return value; }
};
namespace Archetype {
struct Root {};
struct EqObj : Root {
'''
fields = header.index('        bool bTargetingBlink ')
code += header[fields:header.index('        struct DockingSphere', fields)]
code += '    bool read(Ini Reader) {\n'
flag = reader.index('        if (Reader.is_value("targeting_blink"))')
code += reader[flag:reader.index('        if (Reader.is_value("docking_camera"))', flag)]
code += r'''
        return false;
    }
};
}
struct CObject {
    enum {ClassShip = 0x503, ClassSolar = 0x303};
    int type = ClassShip;
    Archetype::Root* arch = nullptr;
    Archetype::Root* get_archetype() { return arch; }
};
bool IsClass(CObject* obj, int type) { return (obj->type & type) == type; }
struct Part { bool bVulnerable; };
struct CArchGroup { Part* Arch; int State; float HitPts; };
struct CArchGrpTraverser { int index = 0; };
struct CEqObj : CObject {
    struct {
        CArchGroup parts[2] = {};
        CArchGroup* Traverse(CArchGrpTraverser& it) {
            return it.index < 2 ? &parts[it.index++] : nullptr;
        }
    } ArchGroups;
};
struct WinControl {
    bool hidden = false, selected = false;
    unsigned Flags = 0;
    float Offset[3] = {}, AttachPosition[3] = {};
    void SetOffset(float x, float y, float z) { Offset[0] = x; Offset[1] = y; Offset[2] = z; }
    void SetProperty(int key, int value, int) {
        if (key == 1) hidden = value != 0;
        if (key == 0xc) selected = value != 0;
    }
};
void HudShowPanelButton(WinControl* button, bool visible) { button->SetProperty(1, !visible, 0); }
struct ButtonMover { static bool IsActive() { return false; } };
struct ButtonScaler { static bool IsActive() { return false; } };
struct HudTarget : ButtonMover, ButtonScaler {
    bool bExpanded = true;
    WinControl list, target, scan, formation;
    WinControl *ContactListButton = &list, *TargetButton = &target, *ScanButton = &scan, *FormationButton = &formation;
    struct { CObject* obj = nullptr; CObject* target() const { return obj; } } ViewObject;
    CObject* GetViewCObject() const { return ViewObject.target(); }
    bool TargetingBlinkEnabled() const;
};
constexpr unsigned kWin3DPickable = 1;
enum class TargetingProjection { Vanilla };
unsigned GetSavedTargetingProjection() { return 0; }
double now = 0;
double GetClientAccumulatedTime() { return now; }
struct FVector { float X, Y, Z; };
struct HUD_Targeting {
    WinControl icon, other, team;
    WinControl *windowButton = &icon, *openButton = &other, *closeButton = &other, *teamSlot = &team;
    struct { WinControl* button = nullptr; } subtargetButtons[1];
    static constexpr int ProjectionCount = 1;
    WinControl* projections[1] = { &other };
    TargetingProjection projection = TargetingProjection::Vanilla;
    struct { unsigned targetId = 1; } windowState;
    unsigned blinkingTarget = 0;
    double blinkStart = 0;
    HudTarget* owner = nullptr;
    bool collapsed = true, animating = false, shown = true;
    bool CanShow() const { return shown; }
    bool IsAnimating() const { return animating; }
    HudTarget* Source() const { return owner; }
    FVector IconHome() const { return {}; }
    void UpdateHostButtons();
    void UpdateButtons();
    void check(bool yellow, bool hidden = false) {
        UpdateButtons();
        assert(icon.selected == yellow && icon.hidden == hidden);
        if (owner) assert(team.hidden && !owner->list.hidden && owner->target.hidden);
    }
};
'''
code += method(panel, 'bool HudTarget::TargetingBlinkEnabled() const')
code += method(hud, 'void HUD_Targeting::UpdateHostButtons()')
code += method(hud, 'void HUD_Targeting::UpdateButtons()')
code += r'''
int main() {
    HUD_Targeting hud;
    HudTarget target;
    hud.check(false);
    hud.owner = &target;
    hud.check(false);
    CEqObj object;
    target.ViewObject.obj = &object;
    hud.check(false);
    Archetype::EqObj ship, solar;
    object.arch = &ship;
    Part normal{false}, weak{true};
    object.ArchGroups.parts[0] = {&normal, 1, 100};
    auto& part = object.ArchGroups.parts[1];
    hud.check(false);
    part = {&weak, 1, 50};
    hud.check(true);
    now = 0.41;
    hud.check(false);
    now = 0.81;
    hud.check(true);
    part.HitPts = 0;
    hud.check(false);
    part = {&weak, 2, 50};
    hud.check(false);
    part.State = 1;
    assert(ship.read({false}));
    hud.check(false);
    object.type = CObject::ClassSolar;
    object.arch = &solar;
    hud.check(false);
    part = {};
    assert(solar.read({true}));
    hud.check(true);
    now = 1.3;
    hud.check(false);
    ++hud.windowState.targetId;
    hud.check(true);
    hud.collapsed = false;
    hud.check(false, true);
    hud.collapsed = true;
    hud.animating = true;
    hud.check(false, true);
    hud.animating = false;
    hud.shown = false;
    hud.check(false, true);
    hud.shown = true;
    hud.check(true);
    hud.windowState.targetId = 0;
    hud.check(false);
    hud.windowState.targetId = 3;
    object.type = CObject::ClassShip;
    object.arch = &ship;
    assert(ship.read({true}));
    hud.check(true);
    object.type = 1;
    hud.check(false);
    target.ViewObject.obj = nullptr;
    hud.check(false);
    puts("PASS: ship vulnerable groups, solar opt-in, overrides, timing, switching and visibility");
}
'''

compiler, env = compiler_env()
with tempfile.TemporaryDirectory(prefix='target_blink_') as folder:
    work = Path(folder)
    (work / 'check.cpp').write_text(code)
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/W4', '/WX', '/EHsc',
                    '/MT', 'check.cpp', '/Fecheck.exe'], cwd=work, env=env, check=True)
    subprocess.run([work / 'check.exe'], cwd=work, check=True)
