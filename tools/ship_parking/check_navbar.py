"""Exercise the actual NavBar filters with a local room and a simulated server."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

nav = (CLIENT / 'nav_bar.cpp').read_text(encoding='utf-8-sig')
start = nav.index('if (!BaseInteriors::ServiceAllowed', nav.index('void NavBar::Rebuild()'))
filters = nav[start:nav.index('if (Hotspot->Behavior == 2)', start)]
park = (CLIENT / 'nn_ship_park.cpp').read_text(encoding='utf-8-sig')
available = park[park.index('bool ShipParkAvailable('):park.index('void ShipParkOpen(')]

source = r'''
#include <cassert>
#include <cstring>
#include <string>
struct ShipParkingStatus { unsigned BaseId, SellerId; };
constexpr int ParkingOk = 0;
ShipParkingStatus server{10, 123};
struct ApiStub {
    int Status(unsigned, ShipParkingStatus* out) const { *out = server; return ParkingOk; }
} api;
ApiStub* CacheApi() { return &api; }
unsigned GetPlayerConnectionId() { return 1; }
bool SinglePlayer() { return true; }
bool allowed = true;
namespace BaseInteriors {
    bool ServiceAllowed(unsigned, unsigned, char const*) { return allowed; }
}
unsigned room = 1;
unsigned GetClientLocationCurrentRoom() { return room; }
unsigned MakeLocationID(unsigned, char const*) { return 2; }
''' + available + r'''
bool visible(std::string VirtualRoom, char const* binding = nullptr) {
    struct Room { unsigned BaseId = 10; } base;
    struct Button {
        int Behavior = 13;
        char const *SetVirtualRoom = nullptr, *RoomSwitch = nullptr, *VirtualRoom = nullptr;
    } button;
    button.VirtualRoom = binding;
    auto Data = &base;
    auto Hotspot = &button;
    unsigned Ship = 3;
    do {
''' + filters + r'''
        return true;
    } while (false);
    return false;
}
int main() {
    for (auto tab : {"", "Deck", "Equipment", "Trader", "Planetscape", "Bar"}) {
        assert(!visible(tab));
        assert(!visible(tab, "ShipDealer"));
    }
    assert(visible("ShipDealer"));
    assert(visible("ShipDealer", "ShipDealer"));
    room = 2;
    assert(visible(""));
    assert(!visible("Trader"));
    allowed = false;
    assert(!visible("") && !visible("ShipDealer"));
    allowed = true;
    server.SellerId = 0;
    assert(!visible("") && !visible("ShipDealer"));
    server = {20, 123};
    assert(!visible("") && !visible("ShipDealer"));
}
'''

compiler, env = compiler_env()
with tempfile.TemporaryDirectory() as work:
    path = Path(work)
    (path / 'test.cpp').write_text(source, encoding='utf-8')
    subprocess.run([str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', 'test.cpp'],
                   cwd=work, env=env, check=True)
    subprocess.run([str(path / 'test.exe')], cwd=work, check=True)
print('PASS: parking only at the physical or virtual ship dealer with a matching seller.')
