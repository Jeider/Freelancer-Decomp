#include "ship_cache.h"
#include "common_misc.h"
#include "common_id.h"
#include <cassert>
#include <cctype>
#include <cstdlib>
#include <cstring>
#include <set>

#include "transfer_equipment.inc"

static void __cdecl Dump(int, char const*, ...) {}

int main(int argc, char** argv) {
    _set_error_mode(_OUT_TO_STDERR);
    _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
    FDUMP = Dump;
    char const sample[] =
        "[Player]\n"
        "ship_cache = 3016410702, cargo_transport_ship, 3074863431, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 3163859918, HpDrive01, 1, 1, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 2378355718, BAY, 1, 1, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 3201566336, BAY, 1, 1, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 3214687375, BAY, 1, 1, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 2695435142, HpThruster01, 0.75, 1, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 2695435142, HpThruster02, 1, 1, 1, 0, 0\n"
        "ship_cache_equip = 3016410702, 2911012559, BAY, 1, 2, 0, 1, 5\n";
    INI_Reader reader;
    if (argc == 2) assert(reader.open(argv[1], false));
    else assert(reader.open_memory(sample, sizeof(sample) - 1));
    std::vector<ShipCacheRecord> records;
    ShipParkingSave parking;
    assert(reader.read_header());
    while (reader.read_value()) assert(ShipCache_TryRead(records, parking, reader));
    assert(records.size() == 1 && records.front().ShipArchetype == 3074863431u);
    auto const& saved = records.front().Equipment;
    if (argc == 1) assert(saved.Items.size() == 7);
    EquipDescVector before(saved);
    for (auto* item = before.Begin; item != before.End; ++item)
        assert(item->Id == SUBOBJ_ID_NONE);

    // Cancelled preparation must leave the original cache and player counter intact.
    SubObjectID::EquipIdMaker active, pending;
    active.CreateEquipID();
    pending = active;
    EquipDescList target = saved;
    assert(PrepareTransferEquipment(target, pending));
    EquipDescVector client(target);
    pending = active;
    target = saved;
    assert(PrepareTransferEquipment(target, pending));
    active = pending;
    assert(client.End - client.Begin == before.End - before.Begin);
    std::set<unsigned short> ids;
    bool foundTractor = false;
    for (auto* item = client.Begin; item != client.End; ++item) {
        auto const& original = before.Begin[item - client.Begin];
        assert(SubObjectID::IsEquipID(item->Id) && ids.insert(item->Id).second);
        auto const* server = target.find_equipment_item(item->Id);
        assert(server && server->ArchId == original.ArchId && item->ArchId == original.ArchId);
        assert(!strcmp(item->Hardpoint, original.Hardpoint) && item->Health == original.Health);
        assert(item->Count == original.Count && item->bEquipped == original.bEquipped);
        assert(item->Owner == original.Owner && item->bMission == original.bMission);
        if (item->ArchId == CreateID("tractor01")) foundTractor = true;
    }
    assert(foundTractor && !ids.count(active.CreateEquipID()));
    assert(saved.Items.front().Id == SUBOBJ_ID_NONE);

    // Returning again without reloading must keep live IDs, including mounted pods.
    pending = active;
    assert(PrepareTransferEquipment(target, pending));
    assert(pending.CreateEquipID() == active.CreateEquipID());
    auto* entry = client.Begin;
    for (auto const& item : target.Items) assert(item.Id == (entry++)->Id);
    pending.Reset();
    auto last = --target.Items.end();
    last->set_id(pending.CreateEquipID());
    target.Items.front().set_id(SUBOBJ_ID_NONE);
    pending.Reset();
    assert(PrepareTransferEquipment(target, pending));
    assert(last->Id == 0x22 && target.Items.front().Id != last->Id);
    printf("PASS: %zu cached items, zero IDs before transfer, %zu unique IDs after, tractor01 resolved, retry and live transfer stable\n",
           saved.Items.size(), ids.size());
}
