"""BF28: continuous cabin-side troughs, replacing the rejected front steps.

The trough is part of the hull cross section, with real inner wall, bed and
outer wall. It does not sit on top of the previous convex cheek surface.
"""
import copy
import hashlib
import json
import shutil
from collections import defaultdict

import numpy as np

import bw_freighter_bf28_forebody_01 as old

ROOT = old.ROOT
SOURCE = old.SOURCE
PREVIOUS = old.OUT
OUT = SOURCE.parent / 'bf28_forebody_02'
mesh, B, P = old.mesh, old.B, old.P
PD = 363114746  # existing pir_bw_panel_128D; no new library
JOIN = -8.2


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expanded_section(row):
    """Subdivide the original convex shoulder without changing its shape."""
    r = old.ring(*row)
    right = [r[1] + f * (r[2] - r[1]) for f in (0, .12, .30, .52, .74, .90, 1)]
    right.extend(r[3:6])
    left = [p * [-1, 1, 1] for p in right]
    return np.array(left[:1] + right + left[:0:-1])


def trough_section(z, inner, floor_in, floor_out, rim_in, rim_out,
                   shoulder, belt, lower, bottom):
    """Clockwise section; concavity must retain its own outward normals."""
    inner = np.array(inner, float)
    lip = inner + .10 * (np.array(floor_in) - inner)
    right = [inner, lip, floor_in, floor_out, rim_in, rim_out, shoulder, belt, lower, bottom]
    right = [np.array([*p, z], float) for p in right]
    left = [p * [-1, 1, 1] for p in right]
    return np.array(left[:1] + right + left[:0:-1])


# A calm, monotonic prow: neither the small vertical step near its tip nor
# the transverse notch in front of the window from rejected forebody/01.
NOSE = [
    (-20.8125, .08, .22, .177, .12, .20, .02, -.12, .152, -.18),
    (-18.00, .38, .62, .5602, .36, .62, .10, -.37, .44, -.57),
    (-15.00, .85, 1.24, 1.2211, .88, 1.32, .45, -.65, 1.02, -1.02),
    (-14.58, 1.30, 1.38, 1.46, 1.10, 1.64, .45, -.70, 1.22, -1.10),
]

# z followed by XY: inner rim, floor inner/outer, outer rim inner/outer,
# outer shoulder, upper belt, lower belt, lower chamfer. The lower bed lies
# beside the glazing and extends aft; it is not a notch on the center nose.
CHANNEL = [
    (-14.10, (1.33,1.38), (1.42,.91), (1.52,.91), (1.67,1.25), (1.76,1.25),
     (1.81,1.09), (1.86,.45), (1.86,-.72), (1.35,-1.12)),
    (-12.43, (1.38,1.38), (1.52,.78), (1.87,.78), (2.04,1.28), (2.16,1.28),
     (2.22,1.08), (2.27,.60), (2.27,-.76), (1.62,-1.18)),
    (-10.40, (1.56,1.48), (1.73,1.00), (2.17,1.00), (2.36,1.67), (2.48,1.67),
     (2.54,1.44), (2.62,.60), (2.62,-.74), (2.13,-1.15)),
    (-9.25, (1.66,1.98), (1.87,1.68), (2.48,1.68), (2.69,2.05), (2.81,2.05),
     (2.88,1.89), (3.02,.60), (3.02,-.66), (2.71,-.98)),
]
JOIN_SECTION = (-8.20,1.75,2.55,3.0395,1.95,3.35,.60,-.60,3.15,-.85)


def loft_skin(rings, offset=0, dark=False):
    builder = B()
    length = np.r_[offset, offset + np.cumsum(np.linalg.norm(np.diff(np.array(rings)[:,1],axis=0),axis=1))]
    for index, (front, back) in enumerate(zip(rings, rings[1:])):
        for i in range(len(front)):
            j = (i + 1) % len(front)
            # Fixed loop order handles concave gutter walls. A centroid-radial
            # normal, used by the old convex loft helper, flips these walls.
            q = np.array([front[j], front[i], back[i], back[j]])
            u0, u1 = length[index] * .09, length[index+1] * .09
            # Continue the section coordinate across adjacent facets, rather
            # than restarting the same narrow atlas stripe on every face.
            # Each flank is unfolded from its inner top edge to the belly.
            # Signed center charts avoid collapsing mirrored center triangles.
            if i in (0,10):
                uv = np.column_stack((-q[:,2]*.09, .5+q[:,0]*.09))
            else:
                def transverse(ring, vertex):
                    if i in (7,8,9):
                        ids = list(range(7,11))
                    elif i in (11,12,13):
                        ids = list(range(14,10,-1))
                    else:
                        ids = list(range(1,8)) if i<10 else [0]+list(range(19,13,-1))
                    k = ids.index(vertex)
                    return sum(np.linalg.norm(ring[b]-ring[a]) for a,b in zip(ids[:k],ids[1:k+1]))
                uv = np.array([[u0,.12+transverse(front,j)*.09],
                               [u0,.12+transverse(front,i)*.09],
                               [u1,.12+transverse(back,i)*.09],
                               [u1,.12+transverse(back,j)*.09]])
            material = PD if dark and i in (2,3,4,16,17,18) else P
            # At the closing ramp, the quad changes from convex to concave.
            # Its two triangles need their own true normals, not an averaged
            # radial normal that can reverse just one of them.
            for ids in ([0,1,2],[0,2,3]):
                triangle = q[ids]
                normal = np.cross(triangle[1]-triangle[0],triangle[2]-triangle[0])
                builder.face(triangle, material, normal=normal, uv=uv[ids])
    return builder


def forebody():
    nose_rings = [expanded_section(row) for row in NOSE]
    nose = loft_skin(nose_rings)
    nose.face(nose_rings[0], P, normal=(0,0,-1))
    channel_rings = [nose_rings[-1]] + [trough_section(*row) for row in CHANNEL] + [expanded_section(JOIN_SECTION)]
    cheeks = loft_skin(channel_rings, offset=6.2325, dark=True)
    # Keep only the repaired window cover from /01: the native frame has an
    # oblique rear border, so a vertical cap would reopen its triangular holes.
    previous = json.loads((PREVIOUS/'geometry.json').read_text('utf8'))
    neck = copy.deepcopy(next(o for o in previous['objects'] if o['name']=='BF28 | Narrow raised deck behind native window'))
    neck['name'] = 'BF28 | Cabin rear cover matched to native frame'
    entries = [
        dict(name='BF28 | Calm nose without rejected steps',category='Forebody art correction',groups=nose.groups()),
        dict(name='BF28 | Integrated cabin-side troughs',category='Forebody art correction',groups=cheeks.groups()),
        neck,
    ]
    return entries, channel_rings


def main():
    assert shutil.disk_usage(ROOT).free > 3 * 1024**3
    sources = []
    for folder in (SOURCE,PREVIOUS):
        validation = json.loads((folder/'validation.json').read_text('utf8'))
        assert digest(folder/'geometry.json') == validation['geometry_sha256']
        assert digest(folder/'bw_pir_freighter_bf28.blend') == validation['blend_sha256']
        sources.append(dict(path=str(folder),geometry_sha256=validation['geometry_sha256'],blend_sha256=validation['blend_sha256']))
    OUT.mkdir(parents=True,exist_ok=True)
    data = json.loads((SOURCE/'geometry.json').read_text('utf8'))
    objects, unchanged = [], []
    for entry in data['objects']:
        if entry['name'] == old.REAR_CABIN:
            continue
        if entry['name'] != old.HULL:
            objects.append(entry)
            unchanged.append(entry['name'])
            continue
        groups = defaultdict(list)
        for group in entry['groups']:
            for triangle in np.asarray(group['corners']):
                if triangle[:,2].min() >= JOIN - 1e-7:
                    groups[group['material']].append(triangle)
        objects.append(dict(entry,groups=old.prior.groups(groups)))
    new, rings = forebody()
    objects.extend(new)
    count = sum(len(g['corners']) for o in objects for g in o['groups'])
    data.update(objects=objects,triangles=count,scope='Cabin-side trough shape correction; rejected fore-nose steps removed.',unchanged_objects=unchanged)
    mesh.dump(OUT/'geometry.json',data)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json'):
        shutil.copyfile(SOURCE/name,OUT/name)
    mesh.dump(OUT/'geometry_check.json',dict(sources=sources,triangles=count,unchanged_objects=unchanged,
        aft_join_z=JOIN,native_window_exact=True,rejected_front_steps_removed=True,
        cabin_trough_sections=[r.tolist() for r in rings],channel_depths=[round(min(row[1][1],row[4][1])-row[2][1],4) for row in CHANNEL],
        side_trough_is_integrated_skin=True,uv_provisional=True))
    mesh.dump(OUT/'uv_recipes.json',dict(policy='Original UV06 unchanged elsewhere. Longitudinal native charts for new trough, dark floor/walls and pale rim.'))
    old.prior.native.OUT = OUT
    mesh.dump(OUT/'uv_distortion.json',old.prior.native.uv_distortion(objects))
    if not (OUT/'README.md').exists():
        (OUT/'README.md').write_text('# BF28 forebody/02\n\nCabin-side trough shape review.\n',encoding='utf8')
    print(json.dumps(dict(output=str(OUT),triangles=count,exact_objects=len(unchanged))))


if __name__ == '__main__':
    main()
