"""Prepare the six-piece Sigma-13 study. No game export or deployment."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.spatial import cKDTree

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from check_native_asteroid_lods import a, load_levels

HERE = a.TOP.parent / "ice_mining"
DEST = HERE / "super_01"
ICE = a.GAME / "DATA/SOLAR/ASTEROIDS_MOD/ICE"
INTACT = ICE / "ice_crystal_xlargeA.3db"
SUPER = ICE / "ice_ast_super.cmp"
REFERENCE = Path("D:/Games/FL_ND/FL_ND/DATA/SOLAR/ASTEROIDS/MODELS/ast_icecrystal_largea.3db")

# Vertex numbers are sorted by model-space XYZ on this exact unbroken mesh.
# Three irregular loops plus two longitudinal splits. No extra vertices on the skin.
RINGS = [
    [8, 7, 25, 45, 60, 102, 139, 127, 107, 115, 89, 72, 49, 29, 17, 23, 14],
    [15, 28, 24, 47, 68, 105, 132, 141, 129, 121, 116, 96, 90, 73, 61, 41, 22, 18, 9, 0],
    [5, 19, 36, 64, 69, 78, 88, 128, 126, 145, 135, 130, 123, 99, 80, 62, 43, 34, 11, 4],
]
PATHS = [
    [[115, 138, 131, 129], [14, 0]],
    [[22, 26, 39, 34], [105, 88]],
]
CENTRES = [[0, -10, -77], [0, -10, 21], [0, -10, 115]]


def sources():
    assert a.digest(INTACT.read_bytes()) == "b7f5ef35ff9661348b089b0ea3e99dcb6d647534c0d8f716ad6bbc88d412f58e"
    group = a.model(INTACT)[2][0]["groups"][0]
    raw = group["corners"]
    reference = a.model(REFERENCE)[2][0]["groups"][0]["corners"]
    assert np.array_equal(raw[:, :, :3], reference[:, :, :3])
    assert np.array_equal(raw[:, :, 6:8], reference[:, :, 6:8])

    _, roots, parts = load_levels(SUPER)
    fix = next(n.blob for p, n in a.walk(roots) if p.lower().endswith("/cons/fix"))
    offset = {}
    for parent, child, *values in struct.iter_unpack("<64s64s12f", fix):
        assert a.string(parent).lower() == "root"
        assert np.allclose(np.array(values[3:]).reshape(3, 3), np.eye(3))
        offset[a.string(child)] = values[:3]
    old = []
    for part in parts[1:]:
        assert part["groups"][0]["material"] == group["material"] == a.crc("ast_icecrystal2")
        faces = part["groups"][0]["corners"].astype(float)
        faces[:, :, :3] += offset[part["name"]]
        old.append(faces)
    current = np.concatenate(old)
    exterior = raw[:, :, [0, 2, 1]] * [1, 1, -1]
    vertices = np.unique(exterior.reshape(-1, 3), axis=0)
    target = np.unique(current[:, :, :3].reshape(-1, 3), axis=0)
    tree = cKDTree(target)
    guess = vertices + target.min(0) - vertices.min(0)
    matching = target[tree.query(guess)[1]]
    shift = (matching - vertices).mean(0)
    delta = np.linalg.norm(matching - vertices - shift, axis=1)
    assert len(vertices) == 148 and delta.max() < .00011
    return exterior + shift, current, old, shift, delta.max()


def refit_uv(exterior, current):
    # Recover the user's Super mapping even when a former crack split a triangle in three.
    origin = exterior[:, 0]
    u = exterior[:, 1] - origin
    v = exterior[:, 2] - origin
    normal = np.cross(u, v)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    inverse = np.linalg.inv(np.stack([u, v, normal], axis=1))
    offsets = current[None, :, :, :3] - origin[:, None, None, :]
    local = offsets @ inverse[:, None]
    bary = np.concatenate([1 - local[:, :, :, :2].sum(-1, keepdims=True), local[:, :, :, :2]], axis=-1)
    same_face = (np.abs(local[:, :, :, 2]).max(-1) < .001) & (bary.min((2, 3)) > -.0002)
    assert np.all(same_face.sum(0) <= 1) and same_face.sum() == 464
    recovered = []
    residual = 0.
    for coords, mask in zip(bary, same_face):
        assert abs(np.linalg.det(coords[mask]).sum() - 1) < .0002
        w = coords[mask].reshape(-1, 3)
        samples = current[mask, :, 6:8].reshape(-1, 2)
        uv = np.linalg.lstsq(w, samples, rcond=None)[0]
        residual = max(residual, np.abs(w @ uv - samples).max())
        recovered.append(uv)
    assert residual < .000001
    return np.array(recovered), residual


def edges(face):
    return zip(face, face[1:] + face[:1])


def fracture_faces():
    faces = []
    for i, ring in enumerate(RINGS):
        for p, q in edges(ring):
            faces.append(([p, q, 148 + i], i))
    for i, paths in enumerate(PATHS):
        for path in paths:
            mid = len(path) // 2
            for j, (p, q) in enumerate(zip(path, path[1:])):
                axis = 148 + i if j < mid else 149 + i
                faces.append(([p, q, axis], 3 + i))
            faces.append(([148 + i, path[mid], 149 + i], 3 + i))
    return faces


def patches(exterior, cuts):
    owner = {edge: n for n, face in enumerate(exterior) for edge in edges(face)}
    closed = {tuple(sorted(pair)) for face, kind in cuts for pair in edges(face)}
    neighbours = [set() for face in exterior]
    for (p, q), n in owner.items():
        if tuple(sorted((p, q))) not in closed:
            neighbours[n].add(owner[q, p])
    unseen = set(range(len(exterior)))
    while unseen:
        todo = {min(unseen)}
        patch = []
        while todo:
            n = todo.pop()
            if n in unseen:
                unseen.remove(n)
                patch.append(n)
                todo.update(neighbours[n])
        yield sorted(patch)


def seal(patch, cuts):
    # The outer edge identifies which face of an internal seam belongs to this part.
    boundary = set()
    def add(face):
        for p, q in edges(face):
            if (q, p) in boundary:
                boundary.remove((q, p))
            else:
                boundary.add((p, q))

    for face in patch:
        add(face)
    inside = []
    for face, kind in cuts:
        p, q, r = face
        if (p, q) in boundary:
            face = [q, p, r]
        elif (q, p) not in boundary:
            continue
        add(face)
        inside.append((face, kind))
    assert not boundary
    return inside


def fracture_uv(coords, kind):
    # One continuous projection per fracture, including its opposite side.
    normals = [[.25, .25, 1], [-.35, .2, 1], [.18, -.3, 1], [-.1, 1, 0], [.78, .63, 0]]
    n = np.array(normals[kind], float)
    n /= np.linalg.norm(n)
    u = np.cross(n, [1, 0, 0])
    u /= np.linalg.norm(u)
    return coords @ np.column_stack([u, np.cross(n, u)]) / 75.


def check_volume(mesh):
    a0, b0, c0 = mesh.transpose(1, 0, 2)
    assert np.min(np.linalg.norm(np.cross(b0 - a0, c0 - a0), axis=1)) > .0001
    volume = np.einsum("ij,ij->i", np.cross(a0, b0), c0).sum() / 6
    assert volume > 0
    return volume


def check_intersections(points, surface):
    # Shared fracture faces occur twice. Check all nonincident edges against unique faces.
    faces = np.unique(np.sort(surface, axis=1), axis=0)
    pairs = np.unique(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [0, 2]]]), axis=0)
    p0, p1, p2 = points[faces].transpose(1, 0, 2)
    normals = np.cross(p1 - p0, p2 - p0)
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    for p, q in pairs:
        start, end = points[[p, q]]
        d0 = np.sum(normals * (start - p0), axis=1)
        d1 = np.sum(normals * (end - p0), axis=1)
        other = ~np.any((faces == p) | (faces == q), axis=1)
        for t in np.flatnonzero(other & (np.abs(d0 - d1) > 1.e-7) & (d0 * d1 <= 1.e-7)):
            pos = start + (end - start) * d0[t] / (d0[t] - d1[t])
            tri = points[faces[t]]
            side = np.cross(np.roll(tri, -1, axis=0) - tri, pos - tri) @ normals[t]
            assert min(side) < -1.e-6, (p, q, faces[t])
        for t in np.flatnonzero(other & (np.abs(d0) < 1.e-7) & (np.abs(d1) < 1.e-7)):
            tri = points[faces[t]]
            assert np.any(np.maximum(start, end) < tri.min(0)) or np.any(np.minimum(start, end) > tri.max(0))


def main():
    exterior, current, old, shift, distance = sources()
    uv, residual = refit_uv(exterior, current)
    points, indices = np.unique(exterior.reshape(-1, 3), axis=0, return_inverse=True)
    points = np.vstack([points, CENTRES])
    triangles = indices.reshape(-1, 3).tolist()
    cuts = fracture_faces()
    pieces = []
    use = Counter()
    for patch in patches(triangles, cuts):
        skin = [triangles[i] for i in patch]
        inside = seal(skin, cuts)
        faces = skin + [face for face, kind in inside]
        use.update(tuple(sorted(face)) for face, kind in inside)
        directed = Counter(e for face in faces for e in edges(face))
        assert all(n == 1 and directed[q, p] == 1 for (p, q), n in directed.items())
        inner_uv = [fracture_uv(points[face], kind) for face, kind in inside]
        charts = np.concatenate([uv[patch], inner_uv])
        area = np.linalg.det(charts[:, 1:] - charts[:, :1])
        assert np.min(np.abs(area)) > 1.e-8
        pieces.append(dict(faces=faces, skin=len(skin), uv=charts.tolist(), volume=check_volume(points[faces])))
    assert len(pieces) == 6 and len(use) == len(cuts) and set(use.values()) == {2}
    check_intersections(points, np.concatenate([part["faces"] for part in pieces]))
    total = check_volume(exterior)
    assert abs(sum(part["volume"] for part in pieces) / total - 1) < 1.e-9
    # Short end, two sides of the first break, two sides of the second, long end.
    pieces = [pieces[i] for i in (3, 5, 4, 0, 2, 1)]
    for piece in pieces:
        piece["share"] = round(piece["volume"] * 100 / total, 2)
    stats = dict(source_hashes={str(p): a.digest(p.read_bytes()) for p in (INTACT, SUPER, REFERENCE)},
                 shift=shift.tolist(), max_vertex_error=distance, max_uv_error=residual,
                 triangles=[len(part["faces"]) for part in pieces], skin=[part["skin"] for part in pieces],
                 shares=[part["share"] for part in pieces], volume=total)
    print(stats)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "checks.json").write_text(json.dumps(stats, indent=2), encoding="utf8")
    (DEST / "study.json").write_text(json.dumps(dict(vertices=points.tolist(), parts=pieces)), encoding="utf8")
    template = DEST / "viewer.html"
    if template.is_file():
        centre = (points.min(0) + points.max(0)) / 2
        def diagram(mesh):
            value = (mesh - centre) * 10
            return np.rint(value[:, :, [2, 1, 0]] * [1, 1, -1]).astype(int).reshape(-1).tolist()
        proposal = [diagram(points[part["faces"]]) for part in pieces]
        shares = [round(100 * check_volume(part[:, :, :3]) / total, 1) for part in old]
        page = dict(old=[diagram(part[:, :, :3]) for part in old], six=proposal,
                    shares=stats["shares"], original=shares)
        text = template.read_text("utf8").replace("/*STUDY*/null", json.dumps(page, separators=(",", ":")))
        (DEST / "index.html").write_text(text, encoding="utf8")


if __name__ == "__main__":
    main()
