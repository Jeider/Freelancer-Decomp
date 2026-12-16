"""Rejoin the five Insane shells and cut the whole crystal along its own edges."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ice_super_study import a, check_volume, edges, HERE, ICE, load_levels, patches, seal
from ice_super_model import inside, normals, unit

OUT = HERE / "insane_01"
MODEL = ICE / "ice_ast_insane_cmp.cmp"
STATION = ICE.parents[1] / "DOCKABLE/military_icebase1.cmp"
MAT = ICE.parents[1] / "ast_ice.mat"

# Old paired cut surfaces, ranges in the five consecutive LOD0 buffers.
# The boundaries are specific to this revision. Do not select by normal alone.
OLD_CUTS = [(157, 160), (265, 324), (413, 416), (487, 538), (722, 726),
            (836, 896), (1131, 1135), (1312, 1360), (1533, 1537), (1670, 1738)]

# Indices on the welded skin, sorted by original XYZ. Keep the three clusters of
# short spikes intact. The upper and lower vertical fractures are staggered.
RINGS = [
    [470, 351, 287, 259, 241, 174, 150, 167, 154, 172, 223, 238, 251, 370, 440, 507, 512, 513, 539],
    [581, 671, 633, 386, 267, 224, 214, 163, 149, 151, 29, 144, 171, 181, 212, 270, 291, 369, 437, 518, 537, 561, 555, 548],
    [442, 483, 477, 342, 304, 237, 195, 185, 165, 158, 155, 161, 179, 200, 208, 249, 265, 397],
]
UPPER = [[470, 543, 589, 671], [150, 163], [172, 127, 152, 157, 181], [251, 309, 302, 270], [440, 564, 550, 571, 561]]
LOWER = [[442, 455, 548], [304, 271, 254, 267], [165, 153, 151], [161, 171], [249, 247, 246, 253, 291]]
INTERIOR = [
    [-118, 136, 49], [47, -16, 22], [45, -210, 7],
    [53, 81, 126], [-110, 92, 72], [-154, 48, 34], [-26, 92, -77], [77, 96, -18],
    [75, -118, 1], [59, -85, 108], [-38, -97, 78], [-73, -48, -62], [75, -114, -110],
]
# Crown, five shoulders, five lower sides and the forked foot.
ANCHORS = [201, 376, 0, 202, 419, 569, 712, 226, 156, 211, 354, 177]


def sources():
    hashes = {str(p): a.digest(p.read_bytes()) for p in (MODEL, MODEL.with_suffix(".sur"), MAT, STATION)}
    assert hashes[str(MODEL)] == "a7a64c0e86fd2697ac6d4e39b90b8f59ba65e40f9fc7eebd8a8eedfb1a349dc2"
    assert hashes[str(MODEL.with_suffix(".sur"))] == "dd88bb1e5cad94021aa6afed38a23bd17480d3b69f2be949b467f795cc147773"
    _, roots, parts = load_levels(MODEL)
    assert not any("/hardpoints/" in path.lower() and node.blob for path, node in a.walk(roots))
    fix = next(n.blob for p, n in a.walk(roots) if p.lower().endswith("/cons/fix"))
    offsets = {}
    for parent, child, *values in struct.iter_unpack("<64s64s12f", fix):
        assert a.string(parent).lower() == "root"
        assert np.allclose(np.array(values[3:]).reshape(3, 3), np.eye(3))
        offsets[a.string(child)] = values[:3]
    old = []
    for i, part in enumerate(parts[1:], 1):
        assert part["name"] == f"ast{i:02}_lod1" and len(part["levels"]) == 7
        group, = part["groups"]
        assert group["material"] == a.crc("ast_icecrystal2")
        faces = group["corners"].astype(float)
        faces[:, :, :3] += offsets[part["name"]]
        old.append(faces)
    assert list(map(len, old)) == [324, 214, 358, 464, 378]
    return old, hashes


def check_shell(points, faces):
    directed = Counter(pair for face in faces.tolist() for pair in edges(face))
    assert all(n == 1 and directed[q, p] == 1 for (p, q), n in directed.items())
    assert len(np.unique(faces)) - len(directed) // 2 + len(faces) == 2
    assert len(list(patches(faces.tolist(), []))) == 1
    return check_volume(points[faces])


def restore(old, report):
    source = np.concatenate(old)
    keep = np.ones(len(source), bool)
    for begin, end in OLD_CUTS:
        keep[begin:end] = False
    skin = source[keep]
    xyz, indices = np.unique(skin[:, :, :3].reshape(-1, 3), axis=0, return_inverse=True)
    rep = np.arange(len(xyz))
    for p, q in sorted(cKDTree(xyz).query_pairs(.02)):
        rep[q] = rep[p]
    keys, inverse = np.unique(rep[indices.ravel()], return_inverse=True)
    points = np.array([xyz[rep == k].mean(0) for k in keys])
    faces = inverse.reshape(-1, 3)
    # A single unmatched split on the lower ridge. Both copies lie between 220 and 263.
    assert len(points) == 720 and np.linalg.norm(points[256] - points[255]) < .142
    assert set(faces[(faces == 256).any(1)].ravel()) == {220, 256, 263, 264}
    faces[faces == 256] = 255
    error = np.linalg.norm(points[faces] - skin[:, :, :3], axis=2)
    report["max_weld_shift"] = float(error.max())
    report["old_cut_triangles"] = int((~keep).sum())
    station = next(g["corners"] for part in a.model(STATION)[2] for g in part["groups"] if len(g["corners"]) == 391)
    original = np.unique(station[:, :, :3].reshape(-1, 3), axis=0)
    report["station_matches"] = int((cKDTree(points).query(original)[0] < .001).sum())

    # Concave quads triangulated across the outside of a corner have opposite
    # normals. Switch that diagonal, retaining the existing four corner UVs.
    uv = skin[:, :, 6:8].copy()
    owners = {edge: i for i, face in enumerate(faces.tolist()) for edge in edges(face)}
    n = normals(points[faces])
    repairs = []
    for (p, q), i in owners.items():
        j = owners[q, p]
        if i >= j or n[i] @ n[j] > -.99999:
            continue
        r, = set(faces[i]) - {p, q}
        s, = set(faces[j]) - {p, q}
        assert (r, s) not in owners
        chart = {}
        for row in (i, j):
            for k, value in zip(faces[row], uv[row]):
                assert k not in chart or np.array_equal(chart[k], value)
                chart[k] = value.copy()
        faces[i] = [r, p, s]
        faces[j] = [s, q, r]
        for row in (i, j):
            uv[row] = [chart[k] for k in faces[row]]
        repairs.append([int(p), int(q)])
    report["replaced_diagonals"] = repairs
    assert len(repairs) == 16
    return points, faces, uv


def fractures():
    cuts = []
    for i, ring in enumerate(RINGS):
        for p, q in edges(ring):
            cuts.append(([p, q, 720 + i], i))
    for band, paths in enumerate((UPPER, LOWER)):
        end = 720 if band == 0 else 722
        for i, path in enumerate(paths):
            ridge = 723 + 5 * band + i
            for p, q in zip(path, path[1:]):
                cuts.append(([p, q, ridge], ridge))
            cuts.append(([path[0], end, ridge], ridge))
            cuts.append(([path[-1], 721, ridge], ridge))
            cuts.append(([end, ridge, 721], ridge))
    return cuts


def check_crossings(points, faces):
    # Test each nonincident segment against nearby triangles, counting each paired
    # cut once. Nearly coplanar lines can cross the plane beyond the segment.
    unique = np.unique(np.sort(faces, axis=1), axis=0)
    pairs = np.unique(np.vstack([unique[:, [0, 1]], unique[:, [1, 2]], unique[:, [0, 2]]]), axis=0)
    triangles = points[unique]
    low, high = triangles.min(1) - 1e-7, triangles.max(1) + 1e-7
    n = normals(triangles)
    for p, q in pairs:
        start, end = points[[p, q]]
        bounds = (low <= np.maximum(start, end)).all(1) & (high >= np.minimum(start, end)).all(1)
        nearby = np.flatnonzero(bounds & ~np.any((unique == p) | (unique == q), axis=1))
        d0 = np.sum(n[nearby] * (start - triangles[nearby, 0]), axis=1)
        d1 = np.sum(n[nearby] * (end - triangles[nearby, 0]), axis=1)
        for k in np.flatnonzero(d0 * d1 <= 0):
            if abs(d0[k] - d1[k]) < 1e-10:
                continue
            j = nearby[k]
            pos = start + (end - start) * d0[k] / (d0[k] - d1[k])
            tri = triangles[j]
            side = np.cross(np.roll(tri, -1, axis=0) - tri, pos - tri) @ n[j]
            assert min(side) < -1e-7, (p, q, unique[j])


def fracture_uv(triangles):
    # One projection per contact, shared by both sides. Fit the projection
    # direction to the most oblique facet to avoid folding the ice pattern.
    n = normals(triangles)
    fit = minimize(lambda v: v @ v, n.mean(0), constraints={"type": "ineq", "fun": lambda v: n @ v - 1})
    assert fit.success
    axis = unit(fit.x)
    assert min(n @ axis) > .3
    u = unit(np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))]))
    return np.column_stack([u, np.cross(axis, u)]) / 106.


def recut(points, skin, outer_uv, report):
    cuts = fractures()
    groups = list(patches(skin.tolist(), cuts))
    assert len(groups) == 12
    pieces = []
    contacts = defaultdict(list)
    used = Counter()
    for owner, anchor in enumerate(ANCHORS):
        patch, = [ids for ids in groups if anchor in skin[ids]]
        used.update(patch)
        outside = skin[patch].tolist()
        inside_faces = seal(outside, cuts)
        faces = np.array(outside + [face for face, kind in inside_faces])
        volume = check_shell(points, faces)
        triangles = points[faces]
        center = np.average(triangles.sum(1) / 4, axis=0, weights=np.linalg.det(triangles))
        assert inside(triangles, center)
        charts = np.zeros((len(faces), 3, 2))
        charts[:len(patch)] = outer_uv[patch]
        for j in range(len(patch), len(faces)):
            contacts[tuple(sorted(faces[j]))].append((owner, j))
        pieces.append(dict(faces=faces, skin=len(patch), uv=charts, center=center, volume=volume,
                           share=round(100 * volume / report["volume"], 2)))

    assert len(contacts) == len(cuts) and used == Counter(range(len(skin)))
    by_pair = defaultdict(list)
    for (i, face_i), (j, face_j) in contacts.values():
        a0, b0 = pieces[i]["faces"][face_i], pieces[j]["faces"][face_j]
        assert set(edges(a0.tolist())) == set(edges(b0[::-1].tolist()))
        by_pair[i, j].append((face_i, face_j))
    separation = []
    for (i, j), pairs in by_pair.items():
        first, second = pieces[i], pieces[j]
        left, right = np.array(pairs).T
        triangles = points[first["faces"][left]]
        chart = fracture_uv(triangles)
        first["uv"][left] = triangles @ chart
        second["uv"][right] = points[second["faces"][right]] @ chart
        direction = unit(second["center"] - first["center"])
        separation.extend(normals(triangles) @ direction)
    assert min(separation) > 0
    report["contact_pairs"] = len(by_pair)
    report["paired_triangles"] = len(contacts)
    report["min_separation_cosine"] = min(separation)
    report["volume_error"] = abs(sum(p["volume"] for p in pieces) / report["volume"] - 1)
    assert report["volume_error"] < 1e-10
    check_crossings(points, np.concatenate([p["faces"] for p in pieces]))
    return pieces


def main():
    old, hashes = sources()
    report = dict(source_hashes=hashes, old_volume=sum(check_volume(f[:, :, :3]) for f in old))
    vertices, skin, uv = restore(old, report)
    report["volume"] = check_shell(vertices, skin)
    points = np.vstack([vertices, INTERIOR])
    pieces = recut(points, skin, uv, report)
    whole = dict(faces=skin, uv=uv, volume=report["volume"], skin=len(skin), center=np.zeros(3), share=100)
    # Drop the duplicate of vertex 255 only after traversing the numbered paths.
    for part in pieces + [whole]:
        part["faces"] = (part["faces"] - (part["faces"] > 256)).tolist()
        part["center"] = part["center"].tolist()
        charts = part["uv"]
        assert np.min(np.abs(np.linalg.det(charts[:, 1:] - charts[:, :1]))) > 1e-8
        part["uv"] = charts.tolist()
    points = np.delete(points, 256, 0)
    report["dimensions"] = np.ptp(points, axis=0).tolist()
    report["triangles"] = [len(p["faces"]) for p in pieces]
    report["skin"] = [p["skin"] for p in pieces]
    report["shares"] = [p["share"] for p in pieces]
    print(json.dumps(report, indent=2))
    OUT.mkdir(exist_ok=True)
    data = dict(vertices=points.tolist(), parts=pieces, whole=whole)
    (OUT / "study.json").write_text(json.dumps(data), encoding="utf8")
    (OUT / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
