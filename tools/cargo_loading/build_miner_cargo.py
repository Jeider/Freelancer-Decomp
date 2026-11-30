"""Put cargo mounts on the two miners. Offline assets only; no DATA writes."""
import copy
import json
from pathlib import Path
import shutil
import struct

import build_miner_panels as panels

ROOT = panels.ROOT
DATA = panels.DATA
OUT = ROOT / "out/cargo_loading/miner_cargo"
SOURCE = OUT / "source"
ASSETS = OUT / "assets"
mesh = panels.mesh


def pin(relative):
    target = SOURCE / Path(relative).name
    if not target.exists():
        shutil.copyfile(DATA / relative, target)
    return target


def hardpoints(part):
    return {p.split("/Hardpoints/", 1)[1]: n.blob
            for p, n in mesh.walk([part]) if "/Hardpoints/" in p and n.blob is not None}


def add_cargo(model, donor, offset, count):
    header, nodes = mesh.read_tree(model.read_bytes())
    before = copy.deepcopy(nodes)
    names = panels.components(nodes)
    root = mesh.child(nodes[0], names["Root"])
    fixed = mesh.child(mesh.child(root, "Hardpoints"), "Fixed")
    _, cargo = mesh.read_tree(donor.read_bytes())
    mounts = [n for n in mesh.child(mesh.child(cargo[0], "Hardpoints"), "Fixed").children
              if n.name.lower().startswith("hpcargo")]
    assert len(mounts) == count
    existing = {p.split("/")[-2].lower() for p, n in mesh.walk(nodes)
                if "/hardpoints/" in p.lower() and p.lower().endswith("/position")}
    added = {}
    for mount in mounts:
        assert mount.name.lower() not in existing, mount.name
        placed = copy.deepcopy(mount)
        position = mesh.child(placed, "Position")
        original = struct.unpack("<3f", position.blob)
        position.blob = struct.pack("<3f", *(a + b for a, b in zip(original, offset)))
        fixed.children.append(placed)
        added[placed.name] = list(struct.unpack("<3f", position.blob))
    salt, mapping = panels.salt_resources(nodes)
    target = ASSETS / model.name
    target.write_bytes(mesh.write_tree(header, nodes))
    _, reopened = mesh.read_tree(target.read_bytes())
    final_names = panels.components(reopened)
    for name, file in names.items():
        old = mesh.child(before[0], file)
        new = mesh.child(reopened[0], final_names[name])
        old_hp, new_hp = hardpoints(old), hardpoints(new)
        assert all(new_hp[key] == value for key, value in old_hp.items())
        assert len(new_hp) == len(old_hp) + (count * 2 if name == "Root" else 0)
        old_groups, new_groups = panels.groups(before, old), panels.groups(reopened, new)
        assert len(old_groups) == len(new_groups)
        for a, b in zip(old_groups, new_groups):
            assert a["material"] == b["material"]
            assert panels.np.array_equal(a["corners"], b["corners"])
    old_flat = {p.lower(): n.blob for p, n in mesh.walk(before)}
    new_flat = {p.lower(): n.blob for p, n in mesh.walk(reopened)}
    for path, blob in old_flat.items():
        if "/animation/" in path or "/cmpnd/cons/" in path:
            assert new_flat[path] == blob
    return dict(source=str(model), donor=str(donor), offset=offset, mounts=added,
                export_salt=salt, resource_mapping=mapping,
                original_hardpoints_geometry_uv_animation_preserved=True)


def main():
    assert shutil.disk_usage(ROOT).free > 256 * 1024**2
    SOURCE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(exist_ok=True)
    ore = panels.ASSETS / "mining_with_panels.cmp"
    ore_sur = ore.with_suffix(".sur")
    gas = pin("solar/dockable/gas_miner_b_lod.cmp")
    gas_sur = pin("solar/dockable/gas_miner_b_lod.sur")
    ore_donor = pin("SHIPS/UTILITY/MINING/mining_cargo.3db")
    gas_donor = pin("solar/dockable/gas_miner_cargo.3db")
    models = [add_cargo(ore, ore_donor, (0, 5, 0), 28),
              add_cargo(gas, gas_donor, (0, -60, 0), 15)]
    for path in (ore_sur, gas_sur):
        shutil.copyfile(path, ASSETS / path.name)
    inputs = [ore, ore_sur, gas, gas_sur, ore_donor, gas_donor, Path(__file__)]
    report = dict(models=models, inputs={str(p): panels.digest(p) for p in inputs},
                  assets={str(p): panels.digest(p) for p in ASSETS.iterdir()}, installed=False)
    (OUT / "models.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Prepared: ore miner 28 mounts, gas miner 15 mounts; original geometry and mounts preserved")


if __name__ == "__main__":
    main()
