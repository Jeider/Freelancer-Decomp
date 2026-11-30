"""BF28/07: forebody underside, solid wings and faceted engine housings.

Use the /06 shoulder and lowered hump verbatim. No new decorative recesses,
no lid work, no texture pass and no game export. Native window is unchanged.
"""
import copy
import hashlib
import json
import shutil
from collections import Counter

import numpy as np

import bw_freighter_bf28_04 as base
from bw_freighter_bf28_05 import inset

ROOT = base.ROOT
OUT = base.TOPIC / 'prototypes/bf28_07'
SOURCE = base.TOPIC / 'prototypes/bf28_06/geometry.json'
B, P, mesh = base.B, base.P, base.mesh
OBJECTS = []


def add(name, builder, category):
    OBJECTS.append(dict(name=name, groups=builder.groups(), category=category))


def forebody():
    # Preserve every upper point and the shared cargo-body end section.
    rings = [base.section(row) for row in base.SECTIONS]
    # (belt lower edge, bottom, bottom half-width). The old forebody had only
    # 0.05-0.15 of visible lower bevel below an almost flat under-cockpit floor.
    lower = [(-.12, -.18, .152), (-.37, -.57, .44),
             (-.65, -1.02, 1.02), (-.70, -1.10, 1.22),
             (-.76, -1.18, 1.51), (-.74, -1.15, 1.93)]
    for ring, (belt, bottom, width) in zip(rings, lower):
        ring[[4, 7], 1] = belt
        ring[[5, 6], 1] = bottom
        ring[5, 0], ring[6, 0] = width, -width
    builder = B()
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        omit = (2, 8, 4, 6) if i >= 6 else ()
        if i in (6, 7, 8):
            omit += (0, 1, 9)
        mesh.loft(builder, [a, b], caps=False, omit=omit)
    builder.face(rings[0], P, normal=(0, 0, -1))
    builder.face(rings[-1], P, normal=(0, 0, 1))
    add('Continuous forebody | deeper cabin belly and lower chine', builder, 'Primary hull')

    # One tapered keel with a broad buried root, not a constant-width slab.
    # Profile follows SIDE; transverse bevels are visible in FRONT 3/4.
    profile = np.array([[-16.35, -.57], [-12.95, -.83],
                        [-14.46, -2.58], [-15.82, -2.66]])
    widths = np.array([.42, .48, .27, .23])
    outside = inset(profile, .12)
    builder = B()
    for sign in (-1, 1):
        edge = np.c_[sign * widths, profile[:, 1], profile[:, 0]]
        face = np.c_[sign * (widths + .10), outside[:, 1], outside[:, 0]]
        mesh.bridge(builder, edge, face, P, normal=(sign, 0, 0))
        builder.face(face, P, normal=(sign, 0, 0))
    left = np.c_[-widths, profile[:, 1], profile[:, 0]]
    right = np.c_[widths, profile[:, 1], profile[:, 0]]
    mesh.bridge(builder, left, right, P)
    add('Forebody keel | tapered root and bevelled sides', builder, 'Primary hull')
    return rings


WING_PLAN = np.array([[4.30, -.75], [10.25, 4.60],
                      [10.25, 6.80], [4.30, 6.80]])


def wing(sign):
    label = 'Port' if sign < 0 else 'Starboard'
    upper = inset(WING_PLAN, .60)
    bottom = inset(WING_PLAN, .16)

    def roof(q):
        return 2.20 - .125 * (q[:, 0] - 4.30)

    def floor(q):
        return .59 + .064 * (q[:, 0] - 4.30)

    def xyz(q, y):
        return np.c_[sign * q[:, 0], y, q[:, 1]]

    # Four nested profiles give a thick shoulder, broad sloping upper face,
    # clipped perimeter, narrow tip and a complete tapered underside.
    top = xyz(upper, roof(upper))
    edge_drop = .70 - .084 * (WING_PLAN[:, 0] - 4.30)
    top_edge = xyz(WING_PLAN, roof(WING_PLAN) - edge_drop)
    bottom_edge = xyz(WING_PLAN, floor(WING_PLAN) + .11)
    lower = xyz(bottom, floor(bottom))
    builder = B()
    builder.face(top, P, normal=(0, 1, 0))
    mesh.bridge(builder, top, top_edge, P, normal=(0, 1, 0))
    mesh.bridge(builder, top_edge, bottom_edge, P)
    mesh.bridge(builder, bottom_edge, lower, P, normal=(0, -1, 0))
    builder.face(lower, P, normal=(0, -1, 0))
    add(label + ' | Solid tapered wing with broad root bevels', builder, 'Wing')

    # Art's diagonal front wall and broad rear wall are a single solid saddle.
    # Its upper edge is buried inside the thick wing; its foot enters the pod.
    front = np.array([[3.95, .05, .25], [4.80, 1.90, .90],
                      [6.32, 1.54, 1.55], [6.16, -.43, 1.65],
                      [4.25, -.75, .25]])
    rear = front.copy()
    rear[:, 2] = [7.0, 6.65, 6.65, 7.0, 7.0]
    rear[1:3, 1] = [1.52, 1.45]
    front[:, 0] *= sign
    rear[:, 0] *= sign
    builder = B()
    mesh.loft(builder, [front, rear])
    add(label + ' | Wing root and sloping pod saddle', builder, 'Engine mount')


SMALL = [(1.30, 1.30, 1.43), (1.43, 1.36, 1.48),
         (1.83, 1.55, 1.61), (2.24, 1.63, 1.67),
         (3.05, 1.63, 1.67), (3.12, 1.69, 1.72),
         (3.48, 1.69, 1.72), (3.55, 1.63, 1.67),
         (6.84, 1.63, 1.67), (6.91, 1.69, 1.72),
         (7.27, 1.69, 1.72), (7.34, 1.63, 1.67),
         (8.35, 1.63, 1.67), (9.13, 1.50, 1.55),
         (9.43, 1.34, 1.45), (9.68, 1.34, 1.45),
         (9.80, 1.28, 1.39)]

LARGE = [(8.55, 4.15, 2.95), (9.30, 4.15, 2.95),
         (10.55, 3.80, 2.85), (10.92, 3.61, 2.71),
         (11.04, 3.73, 2.82), (11.57, 3.73, 2.82),
         (11.78, 3.46, 2.58), (11.94, 3.09, 2.34),
         (12.25, 3.08, 2.33), (13.87, 2.72, 2.08),
         (14.12, 2.80, 2.16), (14.25, 2.77, 2.13)]


def engine(cx, cy, stations, label, small):
    builder = B()
    rings = [base.engine_ring(z, cx, cy, w, h, .32 if small else .42)
             for z, w, h in stations]
    mesh.loft(builder, rings, caps=False)
    ends = [(0, -1, .95), (-1, 1, 1.0)] if small else [(-1, 1, 1.45)]
    if not small:
        # The large engine's forward cap is buried in the aft hull.
        builder.face(rings[0], P, normal=(0, 0, -1))
    for index, direction, depth in ends:
        outer = rings[index]
        mouth = outer.copy()
        mouth[:, :2] = inset(outer[:, :2], .17 if small else .23)
        throat = mouth.copy()
        throat[:, :2] = [cx, cy] + (mouth[:, :2] - [cx, cy]) * .93
        throat[:, 2] -= direction * depth
        mesh.bridge(builder, outer, mouth, P, normal=(0, 0, direction))
        mesh.bridge(builder, mouth, throat, P, inward=True)
        builder.face(throat, P, normal=(0, 0, direction))
    add(label, builder, 'Engine | no internal grille')


def topology(entry):
    points = np.concatenate([np.array(g['corners'])[:, :, :3] for g in entry['groups']])
    keys = np.round(points, 6)
    edges = Counter()
    directed = Counter()
    for tri in keys:
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            a, b = tuple(a), tuple(b)
            edges[tuple(sorted((a, b)))] += 1
            directed[a, b] += 1
    return dict(boundary_edges=sum(n == 1 for n in edges.values()),
                nonmanifold_edges=sum(n > 2 for n in edges.values()),
                winding_errors=sum(directed[a, b] != directed[b, a]
                                   for a, b in edges if edges[a, b] == 2))


def main():
    free = shutil.disk_usage(ROOT).free
    assert free > 2 * 1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads(SOURCE.read_text('utf8'))
    removed = {'Single forebody keel', 'Continuous forebody waist and keel | revised cap boundary'}
    unchanged = []
    for obj in data['objects']:
        if obj['category'] in ('Wing', 'Engine mount', 'Engine') or obj['name'] in removed:
            continue
        OBJECTS.append(copy.deepcopy(obj))
        unchanged.append(obj['name'])
    rings = forebody()
    for sign, label in ((-1, 'Port'), (1, 'Starboard')):
        wing(sign)
        engine(sign * 5.40, -1.65, SMALL, label + ' | Faceted lower engine and turned lips', True)
    engine(0, 1.05, LARGE, 'Central engine | shoulder collar and tapered nozzle', False)

    old = {o['name']: o for o in data['objects']}
    assert all(old[o['name']] == o for o in OBJECTS if o['name'] in unchanged)
    assert all(o['name'] in unchanged for o in data['objects'] if o.get('native'))
    new = [o for o in OBJECTS if o['name'] not in unchanged]
    checks = {o['name']: topology(o) for o in new}
    for name, check in checks.items():
        if not name.startswith('Continuous forebody'):
            assert not any(check.values()), (name, check)
    points = np.concatenate([np.array(g['corners'])[:, :, :3] for o in OBJECTS for g in o['groups']])
    areas = np.linalg.norm(np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]), axis=1) / 2
    assert np.isfinite(points).all() and areas.min() > 1e-9
    data.update(objects=OBJECTS, triangles=len(points), unchanged_objects=unchanged,
                source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                scope='Under-cockpit belly, volumetric wings, faceted engines without nozzle grilles.',
                forebody_rings=rings, engine_profiles=dict(small=SMALL, main=LARGE),
                analysis=(OUT / 'README.md').as_posix())
    mesh.dump(OUT / 'geometry.json', data)
    shutil.copyfile(SOURCE.parent / 'authoring_controls.json', OUT / 'authoring_controls.json')
    mesh.dump(OUT / 'geometry_check.json', dict(
        source=str(SOURCE), source_sha256=data['source_geometry_sha256'],
        unchanged_objects=unchanged, changed_objects=[o['name'] for o in new],
        minimum_triangle_area=float(areas.min()), triangles=len(points),
        closed_new_parts=checks, free_bytes_before=free,
        wing_thickness=dict(thick_inner_field=1.4966, outer_tip=.17525),
        native_window_exact=True, lid_and_upper_shoulder_exact=True,
        nozzle_grille_triangles=0))
    print(json.dumps(dict(output=str(OUT), triangles=len(points), unchanged_objects=len(unchanged))))


if __name__ == '__main__':
    main()
