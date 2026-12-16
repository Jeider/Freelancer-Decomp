// Run the actual client refresh loop with a recording material loader.
#include "cargo_route_bridge.h"
#include <map>
#include <vector>

namespace PodVisuals {
namespace Archetype {
struct Materials {
    bool available = true;
    unsigned loads = 0;
    bool Load(int mode) { assert(mode == 1); ++loads; return available; }
};
struct Equipment {
    Materials* Companion;
    unsigned id;
    unsigned get_id() const { return id; }
};
}

struct CECargoPod {
    Archetype::Equipment* Arch;
    bool connected = true;
    long root = 15;
    static CECargoPod* cast(CECargoPod* pod) { return pod; }
    bool IsConnected() const { return connected; }
    long GetRootIndex() const { return root; }
    unsigned short GetID() const { return 7; }
    struct Name { const char* Value; };
    Name GetParentHPName() const { return {"HpCargo01"}; }
    CECargoPod* GetContents() { return this; }
};
Archetype::Materials stock, gas;
Archetype::Equipment rawmats{&stock,1}, transparts{&gas,2};
CECargoPod mounted{&rawmats};
unsigned bindings = 0;
namespace Archetype {
void HookUpInstanceTreeMaterials(long root) {
    assert(root == mounted.root && mounted.Arch->Companion->loads);
    ++bindings;
}
}

constexpr int EquipTypeCargoPod = 1;
struct CEquipTraverser {
    explicit CEquipTraverser(int type) { assert(type == EquipTypeCargoPod); }
    bool visited = false;
};
struct CObject { enum { ClassShip, ClassSolar } ObjectClass = ClassSolar; };
struct CEqObj : CObject {
    struct {
        CECargoPod* FindByID(unsigned short id) { return id == mounted.GetID() ? &mounted : nullptr; }
        CECargoPod* Traverse(CEquipTraverser& walk) {
            if (walk.visited) return nullptr;
            walk.visited = true;
            return &mounted;
        }
    } EquipManager;
    CObject const* cobject() { return this; }
} miner;
CEqObj* ClientObjDb_FindObject(unsigned, int) { return &miner; }
namespace CargoLoading {
struct Pod { int pose, minimum, maximum; };
bool ReadPod(CEqObj*, unsigned short, Pod&) { return false; }
}
CargoRoute::Manifest manifest;
struct { unsigned carrier; } status;
struct { unsigned station; } satellite;
std::vector<CargoLoading::Pod> unloadBoxes;

#include "pod_visuals.inl"

void check() {
    manifest.unloadSource = 42;
    refreshEquipment(42, sourcePods);
    assert(stock.loads == 1 && bindings == 1);
    // Same equipment ID and engine handle. Only the shell changed.
    mounted.Arch = &transparts;
    gas.available = false;
    refreshEquipment(42, sourcePods);
    assert(bindings == 1 && sourcePods.empty());
    gas.available = true;
    refreshEquipment(42, sourcePods);
    refreshEquipment(42, sourcePods);
    assert(gas.loads == 2 && bindings == 2);
    mounted.connected = false;
    refreshEquipment(42, sourcePods);
    assert(sourcePods.empty());
    mounted.connected = true;
    ++mounted.root;
    refreshEquipment(42, sourcePods);
    assert(gas.loads == 3 && bindings == 3);
    std::puts("PASS: cold gas shell loaded before binding, reused IDs, retry, stable frame and remount.");
}
}
