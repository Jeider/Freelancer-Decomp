"""Game model of the approved twelve-section Insane. Build offline first."""
from collections import Counter
import json
from pathlib import Path
import struct
import uuid

import numpy as np

from ice_insane_study import OUT as STUDY, MODEL, a, check_crossings, check_shell, load_levels
from ice_super_model import child, contract, inside, make_cmp, normals, sur_parts, triangle_surface, unwrap_distant, verify

OUT = STUDY / "release"
BLEND = STUDY / "ice_ast_insane_12.blend"
SUR = MODEL.with_suffix(".sur")
NAMES = [f"ast{i:02}_lod1" for i in range(1, 13)]


def check_level(points, centers, faces, owners, outer, uv):
    check_shell(points, faces[outer])
    for i, center in enumerate(centers):
        patch = faces[owners == i]
        check_shell(points, patch)
        assert inside(points[patch], center)
    cuts = Counter(tuple(sorted(f)) for f in faces[~outer])
    assert set(cuts.values()) == {2}
    check_crossings(points, faces)
    assert np.min(np.abs(np.linalg.det(uv[:, 1:] - uv[:, :1]))) > 1e-8


def levels():
    source = json.loads((STUDY / "study.json").read_text())
    parts = source["parts"]
    points = np.asarray(source["vertices"])
    centers = np.array([part["center"] for part in parts], dtype="<f4")
    faces = np.concatenate([p["faces"] for p in parts])
    charts = np.concatenate([p["uv"] for p in parts])
    owners = np.repeat(np.arange(len(parts)), [len(p["faces"]) for p in parts])
    outer = np.concatenate([np.arange(len(p["faces"])) < p["skin"] for p in parts])
    result = []
    # Keep both tips and the two supports under the shoulder and lower notch.
    # Removing either support can fold the outer skin through a neighbouring cut.
    pinned = (201, 177, 350, 263)
    for limit, minimum in [(1670, 24), (1248, 24), (778, 22), (520, 20), (326, 16), (202, 10), (158, 8)]:
        while len(faces) > limit:
            faces, owners, outer, charts = contract(points, faces, owners, outer, charts, centers, minimum, pinned)
        print("LOD", len(result), len(faces), np.bincount(owners), int(outer.sum()), flush=True)
        check_level(points, centers, faces, owners, outer, charts)
        result.append((faces, owners, outer, charts))
    return points, centers, result


def mesh_levels(points, centers, meshes):
    groups = {name: [] for name in NAMES}
    for level, (faces, owners, outer, uv) in enumerate(meshes):
        triangles = points[faces]
        # The approved Insane has flat crystalline facets on both the skin and cuts.
        shading = np.repeat(normals(triangles)[:, None], 3, axis=1)
        if level:
            uv = unwrap_distant(triangles, uv, outer, skin_density=1/112., cut_density=1/106.)
        for i, name in enumerate(NAMES):
            mask = owners == i
            rows = np.concatenate([triangles[mask] - centers[i], shading[mask], uv[mask]], axis=2)
            groups[name].append(dict(material=a.crc("ast_icecrystal2"), corners=rows.astype("<f4")))
    return groups


def make_sur(groups):
    raw = SUR.read_bytes()
    root, chunks = sur_parts(raw)[0]
    assert root == a.crc("Root") and list(dict(chunks)) == [b"!fxd", b"exts", b"surf"]
    surface = dict(chunks)[b"surf"]
    assert raw[56:56+len(surface)] == surface
    result = bytearray(raw[:56+len(surface)])
    # Keep Insane's invisible root at Y=-700. Round the quantized Y bound outwards.
    node = struct.unpack_from("<I", surface, 32)[0]
    assert surface[node+24:node+27] == bytes([167, 83, 167])
    result[56+node+25] = 84
    for name in NAMES:
        result += triangle_surface(name, groups[name][0]["corners"][..., :3])
    return bytes(result)


def validate(cmp_path, sur_path):
    record = verify(cmp_path, sur_path, STUDY, NAMES)
    _, roots, parts = load_levels(cmp_path)
    root = roots[0]
    entries = child(root, "Cmpnd").children
    assert [n.name for n in entries] == ["Cons", "Root", *["Part_" + name for name in NAMES]]
    base = child(root, parts[0]["owner"])
    fixed = child(child(base, "Hardpoints"), "Fixed")
    for hp in fixed.children:
        assert child(hp, "Orientation").blob == np.eye(3, dtype="<f4").tobytes()
    source = json.loads((STUDY / "study.json").read_text())
    for i, part in enumerate(source["parts"], 1):
        assert np.array_equal(record["fixed"][f"HpFX{i:02}"], np.float32(part["center"]))
    switches = [child(child(child(root, p["owner"]), "MultiLevel"), "Switch2").blob for p in parts]
    assert len(set(switches)) == 1
    record["switch2"] = list(struct.unpack("<8f", switches[0]))
    record["lod_counts"] = {p["name"]: [len(g[0]["corners"]) for g in p["levels"]] for p in parts[1:]}
    return record


def main():
    OUT.mkdir(exist_ok=True)
    assert not (OUT / "installed.json").exists(), "Start a new revision after installation"
    source = json.loads((STUDY / "checks.json").read_text())["source_hashes"]
    source[str(BLEND)] = "59e0436a94cae0de9e6bb365a52e623522832dfe6af4d0c7dfb4602e4b982ce4"
    source[str(STUDY / "study.json")] = "22f3a4bd9a29b513d2ab79f739dc1ba21fa6815304c74743e1bfe3a3a5e14e36"
    for path, digest in source.items():
        assert a.digest(Path(path).read_bytes()) == digest, path
    points, centers, meshes = levels()
    groups = mesh_levels(points, centers, meshes)
    salt = uuid.uuid4().hex[:12]
    cmp, mapping = make_cmp(centers, groups, salt, MODEL)
    cmp_path = OUT / MODEL.name
    sur_path = OUT / SUR.name
    cmp_path.write_bytes(cmp)
    sur_path.write_bytes(make_sur(groups))
    record = validate(cmp_path, sur_path)
    _, roots, original = load_levels(MODEL)
    _, published, parts = load_levels(cmp_path)
    assert record["triangles"] == [len(mesh[0]) for mesh in meshes]
    for old in original:
        switch = child(child(child(roots[0], old["owner"]), "MultiLevel"), "Switch2").blob
        assert list(struct.unpack("<8f", switch)) == record["switch2"]
    for part in parts:
        name = part["name"]
        for level, (group,) in enumerate(part["levels"]):
            expected = groups[name][level] if name != "Root" else original[0]["groups"][0]
            assert group["material"] == expected["material"]
            assert np.array_equal(group["corners"], expected["corners"])
    record["salt"] = salt
    record["resources"] = mapping
    record["source"] = source
    record["export"] = {p.name: a.digest(p.read_bytes()) for p in (cmp_path, sur_path)}
    (OUT / "model.json").write_text(json.dumps(record, indent=2))
    print("Verified", record["triangles"], salt)


if __name__ == "__main__":
    main()
