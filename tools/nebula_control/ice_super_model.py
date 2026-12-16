"""Build the approved six-piece Super crystal offline. No INI generation."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import uuid

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ice_super_study import a, check_intersections, check_volume, DEST, INTACT, SUPER, load_levels
from generate_station_lods import Node, child
from train_sur import build as sur
from tradelane.docking_surface import parts as sur_parts

OUT = DEST / "release"
BLEND = DEST / "ice_ast_super_six_01.blend"
NAMES = [f"ast{i:02}_lod1" for i in range(1, 7)]
SUR = SUPER.with_suffix(".sur")
EXPECTED_SUR = "9b8e71f0429219b3c2da0a72ddc3d8f958e4388ee21852da0df3f44b18baf1f4"


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def normals(triangles):
    return unit(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]))


def inside(triangles, point):
    # Winding number on the closed surface, including its non-convex fracture.
    tri = triangles - point
    x, y, z = tri.transpose(1, 0, 2)
    u, v, w = np.linalg.norm(tri, axis=2).T
    denom = u*v*w + (x*y).sum(1)*w + (y*z).sum(1)*u + (z*x).sum(1)*v
    return abs(np.arctan2(np.linalg.det(tri), denom).sum() / (2*np.pi) - 1) < .00001


def check_mesh(vertices, faces, owners, outer, centers):
    for i, center in enumerate(centers):
        patch = faces[owners == i]
        edges = Counter((p, q) for x, y, z in patch for p, q in [(x, y), (y, z), (z, x)])
        assert all(n == 1 and edges[q, p] == 1 for (p, q), n in edges.items())
        assert len(np.unique(patch)) - len(edges)//2 + len(patch) == 2
        check_volume(vertices[patch])
        assert inside(vertices[patch], center)
    # Both sides of a crack must still have the same corners after each collapse.
    cuts = Counter(tuple(sorted(f)) for f in faces[~outer])
    assert set(cuts.values()) == {2}
    check_intersections(vertices, faces)


def candidates(points, faces, outer, owners):
    # Short, low-curvature edges first. Move a shared vertex only along its own seam.
    pos = points[faces]
    n = normals(pos)
    planes = np.column_stack([n, -(n*pos[:, 0]).sum(1)])
    weights = np.where(outer, 1., .08)
    q = np.zeros((len(points), 4, 4))
    ids = np.zeros(len(points), int)
    # Reserve one bit after all part bits for the exterior, including on Insane.
    skin_bit = 1 << (int(owners.max()) + 1)
    for j in range(3):
        np.add.at(q, faces[:, j], planes[:, None, :] * planes[:, :, None] * weights[:, None, None])
        np.bitwise_or.at(ids, faces[:, j], (1 << owners) | (outer.astype(int) * skin_bit))
    edges = np.stack([faces, np.roll(faces, -1, axis=1)], axis=2).reshape(-1, 2)
    edges = np.unique(edges, axis=0)
    p, r = edges.T
    valid = (ids[p] & ids[r]) == ids[p]
    p, r = edges[valid].T
    target = np.column_stack([points[r], np.ones(len(r))])
    cost = np.einsum("ni,nij,nj->n", target, q[p], target)
    cost += .025 * np.sum((points[p]-points[r])**2, axis=1)
    return edges[valid][np.argsort(cost)]


def contract(vertices, faces, owners, outer, charts, centers, minimum, pinned=()):
    before = normals(vertices[faces])
    for src, dst in candidates(vertices, faces, outer, owners):
        if src in pinned:
            continue
        moved = (faces == src).any(1)
        lost = moved & (faces == dst).any(1)
        left = moved & ~lost
        keep = ~lost
        if np.min(np.bincount(owners[keep], minlength=len(centers))) < minimum:
            continue
        if np.min(np.bincount(owners[keep & outer], minlength=len(centers))) < 3:
            continue
        new = np.where(faces == src, dst, faces)
        if np.min((before[left] * normals(vertices[new[left]])).sum(1)) < .16:
            continue
        # The link of this edge must be a disc in every affected piece.
        for i in np.unique(owners[moved]):
            patch = new[keep & (owners == i)]
            ring = patch[(patch == dst).any(1)]
            if np.any(np.unique(ring[ring != dst], return_counts=True)[1] != 2):
                break
            if not inside(vertices[patch], centers[i]):
                break
        else:
            # Follow UVs along the collapsed edge on each continuous island.
            uv = charts.copy()
            for row in np.flatnonzero(lost):
                old = charts[row, faces[row] == src][0]
                target = charts[row, faces[row] == dst][0]
                mask = (faces == src) & np.all(np.abs(charts - old) < .00001, axis=2)
                uv[mask] = target
            old_area = np.linalg.det(charts[left, 1:] - charts[left, :1])
            new_area = np.linalg.det(uv[left, 1:] - uv[left, :1])
            if np.any(new_area / old_area <= .01):
                continue
            return new[keep], owners[keep], outer[keep], uv[keep]
    raise ValueError(f"No valid contraction left at {len(faces)} triangles")


def levels():
    source = json.loads((DEST / "study.json").read_text())
    checks = json.loads((DEST / "checks.json").read_text())
    for name, value in checks["source_hashes"].items():
        assert a.digest(Path(name).read_bytes()) == value, name
    parts = source["parts"]
    vertices = np.asarray(source["vertices"])
    faces = np.concatenate([p["faces"] for p in parts])
    charts = np.concatenate([p["uv"] for p in parts])
    owners = np.repeat(np.arange(6), checks["triangles"])
    outer = np.concatenate([np.arange(len(p["faces"])) < p["skin"] for p in parts])
    centers = []
    for part in parts:
        points = vertices[part["faces"]].reshape(-1, 3)
        centers.append((points.max(0)+points.min(0))/2)
    centers = np.asarray(centers).astype("<f4")
    result = []
    for limit, minimum in [(430, 50), (312, 34), (214, 24), (148, 14), (100, 10), (72, 8), (52, 6)]:
        while len(faces) > limit:
            faces, owners, outer, charts = contract(vertices, faces, owners, outer, charts, centers, minimum)
        print("LOD", len(result), len(faces), np.bincount(owners), int(outer.sum()), flush=True)
        check_mesh(vertices, faces, owners, outer, centers)
        assert np.min(np.abs(np.linalg.det(charts[:, 1:] - charts[:, :1]))) > 1e-8
        result.append((faces, owners, outer, charts))
    return vertices, centers, result


def unwrap_distant(triangles, uv, outer, skin_density=.0194, cut_density=1/75.):
    # A distant collapse across the native tiling seam can leave a narrow sliver.
    # Rotate that chart back onto its facet at the original crystal texel density.
    edges = triangles[:, 1:] - triangles[:, :1]
    normal = normals(triangles)
    u = unit(edges[:, 0])
    plane = edges @ np.stack([u, np.cross(normal, u)], axis=2)
    transform = np.linalg.solve(plane, uv[:, 1:] - uv[:, :1])
    left, scales, right = np.linalg.svd(transform)
    density = np.where(outer, skin_density, cut_density)
    bad = (scales[:, 0] > 2*density) | (scales[:, 1] < .45*density)
    result = uv.copy()
    result[bad, 1:] = uv[bad, :1] + (plane[bad] @ left[bad] @ right[bad]) * density[bad,None,None]
    return result


def mesh_levels(vertices, centers, meshes):
    # Transfer the unbroken 3DB's authored normal splits to the original exterior.
    source = a.model(INTACT)[2][0]["groups"][0]["corners"]
    xyz = source[:, :, [0, 2, 1]] * [1, 1, -1]
    _, keys = np.unique(xyz.reshape(-1, 3), axis=0, return_inverse=True)
    by_face = {tuple(key): face[:, [3, 5, 4]] * [1, 1, -1]
               for key, face in zip(keys.reshape(-1, 3), source)}
    result = {name: [] for name in NAMES}
    for level, (faces, owners, outer, uv) in enumerate(meshes):
        triangles = vertices[faces]
        n = normals(triangles)
        shading = np.repeat(n[:, None], 3, axis=1)
        if level == 0:
            shading[outer] = [by_face[tuple(f)] for f in faces[outer]]
        else:
            # Average only the exposed skin across object boundaries. Keep cuts sharp.
            adjacent = [[] for _ in vertices]
            for f, normal in zip(faces[outer], n[outer]):
                for v in f:
                    adjacent[v].append(normal)
            for i in np.flatnonzero(outer):
                for j, v in enumerate(faces[i]):
                    around = np.asarray(adjacent[v])
                    shading[i, j] = unit(around[around @ n[i] > .55].sum(0))
            uv = unwrap_distant(triangles, uv, outer)
        for i, name in enumerate(NAMES):
            mask = owners == i
            local = triangles[mask] - centers[i]
            rows = np.concatenate([local, shading[mask], uv[mask]], axis=2)
            result[name].append(dict(material=a.crc("ast_icecrystal2"), corners=rows.astype("<f4")))
    return result


def make_cmp(centers, groups, salt, template=SUPER):
    header, roots, original = load_levels(template)
    root = roots[0]
    compound = child(root, "Cmpnd")
    fix = child(child(compound, "Cons"), "Fix")
    base = child(root, original[0]["owner"])
    if not any(n.name.lower() == "hardpoints" for n in base.children):
        # Both Insane archetypes already reference these two shield_link points.
        hardpoints = Node("Hardpoints")
        fixed = Node("Fixed")
        hardpoints.children.append(fixed)
        base.children.append(hardpoints)
        for name in ("HpRoot", "HpShield01"):
            point = Node(name)
            point.children = [Node("Orientation", np.eye(3, dtype="<f4").tobytes()), Node("Position", bytes(12))]
            fixed.children.append(point)
    else:
        fixed = child(child(base, "Hardpoints"), "Fixed")
    hp = [child(fixed, name) for name in ("HpRoot", "HpShield01")]
    orientation = child(hp[0], "Orientation").blob
    assert np.array_equal(np.frombuffer(orientation, "<f4").reshape(3, 3), np.eye(3))
    records = []
    assert len(groups) == len(centers)
    for i, (name, center) in enumerate(zip(groups, centers), 1):
        records.append(struct.pack("<64s64s12f", b"Root", name.encode(), *center, *np.eye(3).ravel()))
        point = Node(f"HpFX{i:02}")
        point.children = [Node("Orientation", orientation), Node("Position", center.tobytes())]
        hp.append(point)
    fixed.children = hp
    fix.blob = b"".join(records)
    switch = child(child(base, "MultiLevel"), "Switch2").blob
    lib = child(root, "VMeshLibrary")
    lib.children = []
    compound.children = [child(compound, "Cons")]
    root.children = [lib, compound, child(root, "Exporter Version")]
    mapping = {}
    for i, name in enumerate(["Root", *groups]):
        filename = f"ice_{salt}_{i}.3db"
        entry = Node(f"Part_{name}" if i else "Root")
        entry.children = [Node("Object name", name.encode()+b"\0"), Node("File name", filename.encode()+b"\0"),
                          Node("Index", struct.pack("<Q", i))]
        compound.children.append(entry)
        multilevel = Node("MultiLevel")
        multilevel.children.append(Node("Switch2", switch))
        model = Node(filename)
        if i == 0:
            model.children.append(child(base, "Hardpoints"))
        model.children.append(multilevel)
        root.children.append(model)
        mapping[name] = dict(file=filename, meshes=[])
        for lod in range(7):
            mesh = f"ice_{salt}_{i}_{lod}.vms"
            mapping[name]["meshes"].append(mesh)
            group = groups[name][lod] if i else original[0]["groups"][0]
            blob = a.encode([group], 0x112)
            resource = Node(mesh)
            resource.children.append(Node("VMeshData", blob))
            lib.children.append(resource)
            points = group["corners"][..., :3].reshape(-1, 3)
            lo, hi = points.min(0), points.max(0)
            center = (hi + lo) / 2
            radius = np.linalg.norm(points-center, axis=1).max()
            bounds = struct.pack("<10f", hi[0], lo[0], hi[1], lo[1], hi[2], lo[2], *center, radius)
            if i == 0:
                bounds = original[0]["ref"][20:]
            _, _, ng, ni, _, nv = struct.unpack_from("<II4H", blob)
            ref = struct.pack("<II6H", 60, a.crc(mesh), 0, nv, 0, ni, 0, ng) + bounds
            level = Node(f"Level{lod}")
            part = Node("VMeshPart")
            part.children.append(Node("VMeshRef", ref))
            level.children.append(part)
            multilevel.children.append(level)
    return a.write_tree(header, roots), mapping


def triangle_surface(name, triangles):
    # Same representation as the active ice and OM15 SURs. Each leaf holds
    # one two-sided triangle. Only the broad-phase tree root is a convex wrap.
    ident = a.crc(name)
    points, indices = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    faces = indices.reshape(-1, 3)
    data = bytearray(48)
    for x, y, z in faces:
        data.extend(struct.pack("<IIIHH", 0, ident, 0x604, 2, 0))
        data.extend(struct.pack("<I6H", 0x1000, x, 4, y, 5, z, 3))
        data.extend(struct.pack("<I6H", 1, y, 32764, x, 32765, z, 32763))
    wrap_start = len(data)
    wrap = sur.make_hull(points, 0, True)
    point_id = {tuple(p): j for j, p in enumerate(points)}
    # The wrap must reference the very same points as the collision leaves.
    remap = np.array([point_id[tuple(p)] for p in wrap.points])
    hull = sur.Hull(points, remap[wrap.faces], 0, True)
    data.extend(sur.encode_hull(hull, 0))
    point_start = len(data)
    for offset in range(48, wrap_start + 1, 48):
        struct.pack_into("<i", data, offset, point_start - offset)
    for p in points:
        data.extend(struct.pack("<3fI", *p, ident))
    nodes = len(data)
    struct.pack_into("<i", data, wrap_start+4, nodes-wrap_start)
    middle = triangles.mean(1)

    def branch(ids):
        at = len(data)
        corners = triangles[ids].reshape(-1, 3).astype(float)
        lo, hi = corners.min(0), corners.max(0)
        center = (hi+lo)/2
        radius = np.linalg.norm((hi-lo)/2) * 1.00001
        scale = np.ceil((hi-lo) * 125 / radius).astype(int)
        delta = wrap_start-at if at == nodes else 0
        if len(ids) == 1:
            delta = 48 + 48*int(ids[0]) - at
        data.extend(struct.pack("<ii3ff4B", 0, delta, *center, radius, *scale, 0))
        if len(ids) > 1:
            axis = np.argmax(hi-lo)
            ordered = ids[np.argsort(middle[ids, axis])]
            split = len(ids)//2
            branch(ordered[:split])
            struct.pack_into("<i", data, at, len(data)-at)
            branch(ordered[split:])

    branch(np.arange(len(faces)))
    lo, hi = points.min(0), points.max(0)
    size2 = (hi-lo)**2
    inertia = (size2.sum()-size2)/12
    # A part can be centred on its volume rather than its bounding box.
    radius = max(np.linalg.norm((hi-lo)/2), np.linalg.norm(points, axis=1).max()) * 1.00001
    struct.pack_into("<3f3ffII3f", data, 0, 0, 0, 0, *inertia, radius,
                     (len(data) << 8) | 250, nodes, 0, 0, 0)
    return struct.pack("<II", ident, 3) + b"!fxdexts" + struct.pack("<6f", *lo, *hi) + b"surf" + struct.pack("<I", len(data)) + data


def make_sur(groups):
    raw = SUR.read_bytes()
    assert a.digest(raw) == EXPECTED_SUR
    root, chunks = sur_parts(raw)[0]
    assert root == a.crc("Root") and list(dict(chunks)) == [b"!fxd", b"exts", b"surf"]
    # Keep the original invisible Root and its geometry. Its half height of .5
    # needs 84 units at radius 1.5 (the old 83 encloses only .498).
    root_surface = dict(chunks)[b"surf"]
    result = bytearray(raw[:8+8+4+28+8+len(root_surface)])
    bounds = struct.unpack_from("<I", root_surface, 32)[0]
    assert root_surface[bounds+24:bounds+27] == bytes([167, 83, 167])
    result[len(result)-len(root_surface)+bounds+25] = 84
    for name in NAMES:
        result += triangle_surface(name, groups[name][0]["corners"][..., :3])
    return bytes(result)


def verify(cmp_path, sur_path, study_dir=DEST, names=NAMES):
    header, roots, parts = load_levels(cmp_path)
    assert [p["name"] for p in parts] == ["Root", *names]
    assert all(len(p["levels"]) == 7 for p in parts)
    assert len(child(roots[0], "VMeshLibrary").children) == len(parts) * 7
    source = json.loads((study_dir / "study.json").read_text())
    vertices = np.asarray(source["vertices"])
    info = sur.read_cmp(cmp_path)
    fixed = info["Root"].hardpoints
    assert list(fixed) == ["HpRoot", "HpShield01", *(f"HpFX{i:02}" for i in range(1, len(parts)))]
    assert fixed["HpRoot"] == fixed["HpShield01"] == [0,0,0]
    collision = dict(sur_parts(sur_path.read_bytes()))
    assert set(collision) == {a.crc(p["name"]) for p in parts}
    counts = [0]*7
    report = {}
    for i, part in enumerate(parts[1:], 1):
        name = part["name"]
        p = info[name]
        point = fixed[f"HpFX{i:02}"]
        assert p.parent == "Root" and np.array_equal(p.translation, point) and not p.hardpoints
        assert np.array_equal(p.rotation, np.eye(3))
        study = source["parts"][i-1]
        assert np.allclose(p.triangles + point, vertices[study["faces"]], atol=.00002, rtol=0)
        assert np.allclose(part["levels"][0][0]["corners"][...,6:], study["uv"], atol=1e-6, rtol=0)
        for level, groups in enumerate(part["levels"]):
            assert len(groups) == 1 and groups[0]["material"] == a.crc("ast_icecrystal2")
            raw = groups[0]["corners"].astype(float)
            assert np.isfinite(raw).all()
            pos, n, uv = raw[..., :3], raw[..., 3:6], raw[..., 6:8]
            assert np.min(np.abs(np.linalg.det(uv[:,1:]-uv[:,:1]))) > 1e-8
            assert np.allclose(np.linalg.norm(n, axis=2), 1, atol=.00001)
            assert (normals(pos)[:,None]*n).sum(2).min() > .1
            assert inside(pos, np.zeros(3))
            counts[level] += len(raw)

        tags = dict(collision[a.crc(name)])
        assert list(tags) == [b"!fxd", b"exts", b"surf"]
        blob = tags[b"surf"]
        node = struct.unpack_from("<I", blob, 32)[0]
        hits = []
        def visit(at):
            right, delta = struct.unpack_from("<ii", blob, at)
            if right:
                visit(at+28)
                visit(at+right)
                return
            h = at + delta
            off, owner, flags, count = struct.unpack_from("<iIIH", blob, h)
            assert owner == a.crc(name) and flags == 0x604 and count == 2
            forward = struct.unpack_from("<3I", blob, h+20)
            back = struct.unpack_from("<3I", blob, h+36)
            assert [v & 65535 for v in back] == [forward[j] & 65535 for j in (1, 0, 2)]
            hits.append([struct.unpack_from("<3f", blob, h+off+16*(v & 65535)) for v in forward])
        visit(node)
        assert sorted(np.reshape(hits, (-1, 9)).tolist()) == sorted(p.triangles.reshape(-1, 9).tolist())
        report[name] = dict(hardpoint=f"HpFX{i:02}", position=point, triangles=len(hits), crc=a.crc(name))
    assert all(x>y for x,y in zip(counts, counts[1:]))
    return dict(triangles=counts, parts=report, fixed=fixed)


def main():
    OUT.mkdir(exist_ok=True)
    assert not (OUT/"installed.json").exists(), "Start a new revision after installation"
    assert a.digest((DEST/"study.json").read_bytes()) == "814877bd6ee217b7aceb75937a2d554bec0002a7d3476931ab94bdfeb03e2e88"
    assert a.digest(BLEND.read_bytes()) == "0d79f37e24a3f02aaa4bfa4f5ce975420e757f3317ee09378644a92a67c535df"
    vertices, centers, meshes = levels()
    groups = mesh_levels(vertices, centers, meshes)
    salt = uuid.uuid4().hex[:12]
    cmp, mapping = make_cmp(centers, groups, salt)
    collision = make_sur(groups)
    cmp_path = OUT / SUPER.name
    sur_path = OUT / SUR.name
    cmp_path.write_bytes(cmp)
    sur_path.write_bytes(collision)
    record = verify(cmp_path, sur_path)
    record["salt"] = salt
    record["resources"] = mapping
    record["source"] = {str(f):a.digest(f.read_bytes()) for f in [BLEND, DEST/"study.json", INTACT, SUPER, SUR]}
    record["export"] = {f.name:a.digest(f.read_bytes()) for f in [cmp_path, sur_path]}
    (OUT/"model.json").write_text(json.dumps(record, indent=2))
    print("Verified", record["triangles"], salt)


if __name__ == "__main__":
    main()
