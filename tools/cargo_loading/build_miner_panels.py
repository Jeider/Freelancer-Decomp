"""Repair the miner's existing panel part and root SUR, entirely offline.

The loadout change is a one-time review patch, never a Pythonlancer build hook.
"""
import copy
import difflib
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import struct
import sys

import numpy as np
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools/procedural_ships"))
import full_ship_audit as audit
import train_sur.build as sur
from valensia_optimize import leaves
from tradelane.docking_surface import parts as read_sur
from inspect_miner_sur import draw_view

DATA = Path("D:/Games/FL_MOD/DATA")
OUT = ROOT / "out/cargo_loading/miner_panel_fix"
SOURCE = OUT / "source"
ASSETS = OUT / "assets"
PANEL_PART = "mining_panels_lod1"
MINING = "SHIPS/UTILITY/MINING/"
mesh = audit.m


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pin(relative):
    source = DATA / relative
    target = SOURCE / Path(relative).name
    if not target.exists():
        shutil.copyfile(source, target)
    return target


def components(nodes):
    result = {}
    for entry in mesh.child(nodes[0], "Cmpnd").children:
        if entry.name.lower() == "cons":
            continue
        name = mesh.string(mesh.child(entry, "Object name").blob)
        result[name] = mesh.string(mesh.child(entry, "File name").blob)
    return result


def groups(nodes, part):
    library = {mesh.crc(n.name): audit.decode(mesh.child(n, "VMeshData").blob)
               for n in mesh.child(nodes[0], "VMeshLibrary").children}
    result = []
    for path, node in mesh.walk([part]):
        if path.lower().endswith("/vmeshref"):
            result.extend(audit.a.extract(node.blob, library))
    return result


def salt_resources(nodes, prefix="miner"):
    salt = secrets.token_hex(6)
    mapping = {}
    for index, node in enumerate(mesh.child(nodes[0], "VMeshLibrary").children):
        name = f"{prefix}_{index:02}_{salt}.vms"
        mapping[node.name] = name
        node.name = name
    crcs = {mesh.crc(old): mesh.crc(new) for old, new in mapping.items()}
    for path, node in mesh.walk(nodes):
        if path.lower().endswith(("/vmeshref", "/vwiredata")):
            raw = bytearray(node.blob)
            old = struct.unpack_from("<I", raw, 4)[0]
            struct.pack_into("<I", raw, 4, crcs[old])
            node.blob = bytes(raw)
    for entry in mesh.child(nodes[0], "Cmpnd").children:
        if entry.name.lower() == "cons":
            continue
        ref = mesh.child(entry, "File name")
        old = mesh.string(ref.blob)
        semantic = mesh.string(mesh.child(entry, "Object name").blob)
        name = f"{semantic}_{salt}.3db"
        assert len(name) < 64
        mesh.child(nodes[0], old).name = name
        ref.blob = name.encode("ascii") + b"\0"
        mapping[old] = name
    return salt, mapping


def panel_hulls(triangles):
    """Short vertical slabs retain the curved walls and their separate lower lips."""
    hulls = []
    # The upper return changes direction at Y=-2.596. Keep that corner:
    # a hull spanning straight across it intrudes into the top cargo mounts.
    cuts = [-62, -60, -58, -56, -51, -46, -41, -36, -31, -26, -21, -16,
            -11, -6, -2.596, -1.396, 0]
    for side in (-1, 1):
        selected = triangles[triangles.mean(1)[:, 0] * side > 0]
        for low, high in zip(cuts, cuts[1:]):
            points = []
            for triangle in selected:
                polygon = sur.clip(triangle, 1, low, True)
                if len(polygon):
                    polygon = sur.clip(polygon, 1, high, False)
                points.extend(polygon)
            if len(points) >= 4:
                hulls.append(sur.make_hull(points, mesh.crc(PANEL_PART)))
    return hulls


def write_sur(source, new_hulls):
    original = read_sur(source.read_bytes())
    root_id = mesh.crc("Root")
    panel_id = mesh.crc(PANEL_PART)
    output = bytearray(b"vers" + struct.pack("<f", 2))
    root_hulls = []
    for part, chunks in original:
        assert part != panel_id
        if part == root_id:
            root_hulls = leaves(dict(chunks)[b"surf"])
            payload, low, high = sur.encode_surface(root_hulls + new_hulls)
            chunks = [(tag, payload if tag == b"surf" else
                       struct.pack("<6f", *low, *high) if tag == b"exts" else blob)
                      for tag, blob in chunks]
        output.extend(struct.pack("<II", part, len(chunks)))
        for tag, blob in chunks:
            output.extend(tag)
            if tag == b"surf":
                output.extend(struct.pack("<I", len(blob)))
            elif tag == b"hpid":
                output.extend(struct.pack("<I", len(blob) // 4))
            output.extend(blob)
    # The existing fixed Cons part is physically carried in Root. No new !fxd body.
    local = [sur.Hull(h.points + [0, 0, 1.5], h.faces, h.hull_id) for h in new_hulls]
    payload, low, high = sur.encode_surface(local)
    output.extend(struct.pack("<II", panel_id, 2))
    output.extend(b"exts" + struct.pack("<6f", *low, *high))
    output.extend(b"surf" + struct.pack("<I", len(payload)) + payload)
    target = ASSETS / source.name
    target.write_bytes(output)

    revised = dict(read_sur(target.read_bytes()))
    for part, chunks in original:
        if part != root_id:
            assert chunks == revised[part], "Unrelated SUR part changed"
        else:
            assert dict(chunks)[b"hpid"] == dict(revised[part])[b"hpid"]
    rebuilt = leaves(dict(revised[root_id])[b"surf"])
    # Tree ordering can change. Compare every original triangle by owner.
    def hull_key(h):
        triangles = h.points[h.faces].astype("<f4")
        return h.hull_id, tuple(sorted(tuple(sorted(tuple(v) for v in t)) for t in triangles))
    assert {hull_key(h) for h in root_hulls} <= {hull_key(h) for h in rebuilt}
    return root_hulls, rebuilt


def separation(a, b):
    """Positive means disjoint convex bodies; negative means penetration (SAT)."""
    def axes(h):
        triangles = h.points[h.faces]
        edges = (np.roll(triangles, -1, axis=1) - triangles).reshape(-1, 3)
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        return edges, normals
    ae, an = axes(a)
    be, bn = axes(b)
    candidates = np.concatenate([an, bn, np.cross(ae[:, None], be).reshape(-1, 3)])
    length = np.linalg.norm(candidates, axis=1)
    candidates = candidates[length > 1e-7] / length[length > 1e-7, None]
    candidates = np.unique(np.round(candidates, 7), axis=0)
    ap, bp = a.points @ candidates.T, b.points @ candidates.T
    return float(np.maximum(ap.min(0) - bp.max(0), bp.min(0) - ap.max(0)).max())


def check_cargo(new_hulls, cargo_path, pod_path):
    _, nodes = mesh.read_tree(cargo_path.read_bytes())
    flat = {p.lower(): n.blob for p, n in mesh.walk(nodes)}
    _, pod_nodes = mesh.read_tree(pod_path.read_bytes())
    pod_flat = {p.lower(): n.blob for p, n in mesh.walk(pod_nodes)}
    connect = next(np.frombuffer(b, "<f4") for p, b in pod_flat.items()
                   if p.endswith("/hpconnect/position"))
    pod_hulls = leaves(dict(read_sur(pod_path.with_suffix(".sur").read_bytes())[0][1])[b"surf"])
    rows = []
    for path, blob in flat.items():
        if "/hpcargo" not in path or not path.endswith("/position"):
            continue
        position = np.frombuffer(blob, "<f4").astype(float) + [0, 5, 0]
        rotation = np.frombuffer(flat[path.rsplit("/", 1)[0] + "/orientation"], "<f4").reshape(3, 3)
        gaps = []
        for h in pod_hulls:
            placed = sur.Hull((h.points - connect) @ rotation.T + position, h.faces, h.hull_id)
            gaps.extend(separation(placed, wall) for wall in new_hulls)
        gap = min(gaps)
        rows.append({"hardpoint": path.split("/")[-2], "separating_gap_m": gap})
    assert len(rows) == 28
    assert min(r["separating_gap_m"] for r in rows) > 0, rows
    return rows


def main():
    assert shutil.disk_usage(ROOT).free > 256 * 1024**2
    SOURCE.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(exist_ok=True)
    source_cmp = pin(MINING + "mining_with_panels.cmp")
    source_sur = pin(MINING + "mining_with_panels.sur")
    panels_path = pin(MINING + "mining_panels.3db")
    cargo_path = pin(MINING + "mining_cargo.3db")
    pod_path = pin("Equipment/models/commodities/crates_old/pod_rawmats.3db")
    pin("Equipment/models/commodities/crates_old/pod_rawmats.sur")
    loadout_path = pin("SOLAR/loadouts.ini")
    header, nodes = mesh.read_tree(source_cmp.read_bytes())
    before = copy.deepcopy(nodes)
    names = components(nodes)
    panel = mesh.child(nodes[0], names[PANEL_PART])
    _, donor_nodes = mesh.read_tree(panels_path.read_bytes())
    panel_groups = groups(donor_nodes, donor_nodes[0])
    triangles = np.concatenate([g["corners"][..., :3] for g in panel_groups])
    assert len(triangles) == 360
    flat = {p.lower(): n.blob for p, n in mesh.walk(nodes)}
    transforms = audit.matrices(audit.constructs(flat))
    rotation, origin = transforms[PANEL_PART.lower()]
    assert np.array_equal(rotation, np.eye(3)) and np.array_equal(origin, [0, 0, -1.5])

    ref = copy.deepcopy(mesh.child(mesh.child(donor_nodes[0], "VMeshPart"), "VMeshRef"))
    crc = struct.unpack_from("<I", ref.blob, 4)[0]
    donor = next(n for n in mesh.child(donor_nodes[0], "VMeshLibrary").children if mesh.crc(n.name) == crc)
    imported = copy.deepcopy(donor)
    imported.name = "integrated_mining_panels.vms"
    mesh.child(nodes[0], "VMeshLibrary").children.append(imported)
    raw = bytearray(ref.blob)
    struct.pack_into("<I", raw, 4, mesh.crc(imported.name))
    ref.blob = bytes(raw)
    mesh.child(panel, "VMeshPart").children = [ref]
    salt, mapping = salt_resources(nodes)
    target_cmp = ASSETS / source_cmp.name
    target_cmp.write_bytes(mesh.write_tree(header, nodes))
    _, revised = mesh.read_tree(target_cmp.read_bytes())
    revised_names = components(revised)

    for name, file in names.items():
        old, new = mesh.child(before[0], file), mesh.child(revised[0], revised_names[name])
        old_hp = [(p.split("/Hardpoints/", 1)[1], n.blob) for p, n in mesh.walk([old]) if "/Hardpoints/" in p]
        new_hp = [(p.split("/Hardpoints/", 1)[1], n.blob) for p, n in mesh.walk([new]) if "/Hardpoints/" in p]
        assert old_hp == new_hp
        expected = panel_groups if name == PANEL_PART else groups(before, old)
        actual = groups(revised, new)
        assert len(expected) == len(actual)
        for a, b in zip(expected, actual):
            assert a["material"] == b["material"] and np.array_equal(a["corners"], b["corners"])
    for path, node in mesh.walk(before):
        if "/animation/" in path.lower() or "/cmpnd/cons/" in path.lower():
            assert dict((p, n.blob) for p, n in mesh.walk(revised))[path] == node.blob

    world_triangles = triangles + origin
    hulls = panel_hulls(world_triangles)
    old_hulls, all_hulls = write_sur(source_sur, hulls)
    # Check points on edges and face interiors, not only hull vertices.
    samples = np.concatenate([world_triangles.reshape(-1, 3), world_triangles.mean(1),
                              ((world_triangles + np.roll(world_triangles, 1, axis=1)) * .5).reshape(-1, 3)])
    covered = np.zeros(len(samples), dtype=bool)
    for hull in hulls:
        equations = ConvexHull(hull.points).equations
        covered |= np.all(samples @ equations[:, :3].T + equations[:, 3] < 5e-4, axis=1)
    assert covered.all(), "Panel surface is outside collision"
    clearances = check_cargo(hulls, cargo_path, pod_path)

    text = loadout_path.read_text(encoding="utf-8-sig")
    lines = text.splitlines(keepends=True)
    removed = [line for line in lines if line.strip().lower() == "equip = attached_mining_panels, hproot"]
    assert len(removed) == 6
    revised_lines = [line for line in lines if line not in removed]
    patch = difflib.unified_diff(lines, revised_lines, fromfile="a/DATA/SOLAR/loadouts.ini",
                                tofile="b/DATA/SOLAR/loadouts.ini")
    (OUT / "loadouts.ini.patch").write_text("".join(patch), encoding="utf-8")
    manifest = {
        "source": {str(p): digest(p) for p in SOURCE.iterdir() if p.is_file()},
        "assets": {str(p): digest(p) for p in ASSETS.iterdir() if p.is_file()},
        "export_salt": salt, "resource_mapping": mapping,
        "semantic_panel_part": PANEL_PART, "panel_origin": origin.tolist(),
        "panel_triangles": len(triangles), "new_panel_hulls": len(hulls),
        "preserved_root_hulls": len(old_hulls), "root_hulls": len(all_hulls),
        "old_other_sur_parts_byte_identical": True,
        "all_other_render_lods_uv_and_hardpoints_preserved": True,
        "cons_and_animation_byte_identical": True,
        "panel_surface_samples_covered": len(samples), "cargo_clearances": clearances,
        "loadout_attachment_lines_to_remove": len(removed),
        "installed": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    view = draw_view((1400, 850), (-103, 103, -68, 42), np.empty((0, 3, 3)), world_triangles,
                     [h.points[h.faces] for h in all_hulls])
    view.save(OUT / "collision.png")
    print(f"Prepared CMP/SUR: {len(hulls)} panel hulls; all 28 cargo mounts clear; "
          f"minimum separating gap {min(r['separating_gap_m'] for r in clearances):.3f} m")


if __name__ == "__main__":
    main()
