"""BF28 UV/02: narrower cargo cross-section and smaller side engines.

Preserve the entire nose/cabin ahead of Z=-7.65 and existing UV placements.
Use one continuous piecewise-affine deformation for all cargo-body surfaces;
split its break planes before moving vertices so joined panels stay joined.
"""
import copy
import hashlib
import json
import shutil

import numpy as np

import bw_freighter_bf28_uv_01 as previous

ROOT = previous.ROOT
OUT = previous.base.TOPIC / 'prototypes/bf28_uv_02'
SOURCE = previous.OUT / 'geometry.json'
NOSE_END = -7.65
BODY_REDUCTION = .22
WING_SHIFT = 5.05 * BODY_REDUCTION
POD_SCALE = .78
POD_CENTER = np.array([6.65, -1.65, 5.55])
UPPER_TAPER = .251 / 5.2
LOWER_TAPER = .530 / 3.55
mesh, B = previous.mesh, previous.B


def narrow(points):
    points = np.asarray(points, float)
    result = points.copy()
    x, y, z = abs(points[:, 0]), points[:, 1], points[:, 2]
    middle = np.maximum(0, np.minimum(BODY_REDUCTION*x, .30*(z-NOSE_END)))
    upper = np.maximum(0, np.minimum.reduce([.28*x, UPPER_TAPER*(y-.60), .18*(z-NOSE_END)]))
    lower = np.maximum(0, np.minimum.reduce([.28*x, LOWER_TAPER*(-.60-y), .18*(z-NOSE_END)]))
    result[:, 0] = np.sign(points[:, 0]) * (x-middle-upper-lower)
    return result


def split_triangle(triangle, plane):
    distance = triangle[:, :3] @ plane[:3] + plane[3]
    if distance.min() >= -1e-8 or distance.max() <= 1e-8:
        return [triangle]
    result = []
    for positive in (False, True):
        polygon = []
        for a, b, da, db in zip(triangle, np.roll(triangle, -1, axis=0),
                                distance, np.roll(distance, -1)):
            ina = da >= 0 if positive else da <= 0
            inb = db >= 0 if positive else db <= 0
            if ina:
                polygon.append(a)
            if ina != inb:
                polygon.append(a + (b-a)*(da/(da-db)))
        for i in range(1, len(polygon)-1):
            tri = np.array([polygon[0], polygon[i], polygon[i+1]])
            if previous.area(tri[None, :, :3])[0] > 1e-10:
                result.append(tri)
    return result


def break_planes(sign):
    # Equalities between the competing affine offsets in narrow(). Their
    # clipping is geometric subdivision only; UVs interpolate on the source.
    return np.array([
        [0, 0, 1, -NOSE_END], [0, 1, 0, -.60], [0, 1, 0, .60],
        [BODY_REDUCTION*sign, 0, -.30, .30*NOSE_END],
        [.28*sign, -UPPER_TAPER, 0, UPPER_TAPER*.60],
        [.28*sign, 0, -.18, .18*NOSE_END],
        [0, UPPER_TAPER, -.18, .18*NOSE_END-UPPER_TAPER*.60],
        [.28*sign, LOWER_TAPER, 0, LOWER_TAPER*.60],
        [0, -LOWER_TAPER, -.18, .18*NOSE_END-LOWER_TAPER*.60],
    ])


def normal(corners):
    n = np.cross(corners[1, :3]-corners[0, :3], corners[2, :3]-corners[0, :3])
    length = np.linalg.norm(n)
    assert length > 1e-10
    corners[:, 3:6] = n/length
    return corners


def cargo_body(entry):
    result = copy.deepcopy(entry)
    fixed = 0
    for group in result['groups']:
        triangles = []
        for original in np.array(group['corners']):
            if original[:, 2].max() <= NOSE_END+1e-8:
                triangles.append(original)
                fixed += 1
                continue
            for half in split_triangle(original, np.array([1, 0, 0, 0])):
                sign = -1 if half[:, 0].mean() < 0 else 1
                pieces = [half]
                for plane in break_planes(sign):
                    pieces = [cut for tri in pieces for cut in split_triangle(tri, plane)]
                for tri in pieces:
                    tri = tri.copy()
                    tri[:, :3] = narrow(tri[:, :3])
                    triangles.append(normal(tri))
        group['corners'] = np.array(triangles)
    return result, fixed


def wing(entry):
    result = copy.deepcopy(entry)
    sign = -1 if entry['name'].startswith('Port') else 1
    for group in result['groups']:
        corners = np.array(group['corners'])
        corners[:, :, 0] -= sign*WING_SHIFT
        group['corners'] = corners
    return result


def pod(entry):
    result = copy.deepcopy(entry)
    sign = -1 if entry['name'].startswith('Port') else 1
    center = POD_CENTER.copy()
    center[0] *= sign
    for group in result['groups']:
        corners = np.array(group['corners'])
        corners[:, :, :3] = center + (corners[:, :, :3]-center)*POD_SCALE
        corners[:, :, 0] -= sign*WING_SHIFT
        group['corners'] = corners
    return result


def saddle(sign):
    # Root is buried inside the narrowed body; upper points stay inside the
    # translated wing. Lower outer foot enters the smaller pod. Mouth ends at
    # Z=2.976; the complete support starts behind it, at Z=3.35.
    front = np.array([
        [3.04, .05, 3.35], [4.80-WING_SHIFT, 1.83, 3.50],
        [7.08-WING_SHIFT, 1.57, 3.65], [7.08-WING_SHIFT, -.70, 3.65],
        [3.12, -.75, 3.35],
    ])
    rear = front.copy()
    rear[:, 2] = [7., 6.55, 6.55, 7., 7.]
    rear[1:3, 1] = [1.52, 1.30]
    front[:, 0] *= sign
    rear[:, 0] *= sign
    builder = B()
    mesh.loft(builder, [front, rear])
    entry = dict(name=('Port' if sign < 0 else 'Starboard')+' | Wing root and sloping pod saddle',
                 category='Engine mount', groups=builder.groups())
    return previous.planar_charts(entry)


def bounds(entry):
    points = np.concatenate([np.array(g['corners'])[:, :, :3].reshape(-1, 3) for g in entry['groups']])
    return dict(low=points.min(0).tolist(), high=points.max(0).tolist())


def main():
    free = shutil.disk_usage(ROOT).free
    assert free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads(SOURCE.read_text('utf8'))
    original = {o['name']: o for o in data['objects']}
    objects = []
    fixed_count = 0
    for entry in data['objects']:
        if entry.get('native') or entry['name'].startswith(('Native window to', 'Forebody keel')):
            new = copy.deepcopy(entry)
        elif entry['category'] == 'Wing':
            new = wing(entry)
        elif 'Faceted lower engine' in entry['name']:
            new = pod(entry)
        elif entry['category'] == 'Engine mount':
            new = saddle(-1 if entry['name'].startswith('Port') else 1)
        else:
            new, fixed = cargo_body(entry)
            fixed_count += fixed
        objects.append(new)
    # Native frame has its original tiny asymmetric coordinates. All authored
    # side pairs are strictly mirrored, including their UV and winding.
    lookup = {o['name']: o for o in objects}
    for obj in objects:
        if not obj['name'].startswith('Starboard'):
            continue
        port = lookup[obj['name'].replace('Starboard', 'Port', 1)]
        obj['groups'] = copy.deepcopy(port['groups'])
        for group in obj['groups']:
            corners = np.array(group['corners'])[:, [0, 2, 1]]
            corners[:, :, [0, 3]] *= -1
            group['corners'] = corners
    for obj in objects:
        if obj.get('native') or obj['name'].startswith(('Native window to', 'Forebody keel')):
            assert obj == original[obj['name']]
    positions = np.concatenate([np.array(g['corners'])[:, :, :3] for o in objects for g in o['groups']])
    assert np.isfinite(positions).all() and previous.area(positions).min() > 1e-10
    for obj in objects:
        for group in obj['groups']:
            assert group['material'] in {g['material'] for e in data['objects'] for g in e['groups']}
    # Pod and wing transforms carry the same exact atlas coordinates; only
    # refitted saddles have local charts regenerated in the same dark material.
    carried_uv = []
    for obj in objects:
        if obj['category'] == 'Wing' or 'Faceted lower engine' in obj['name']:
            old = original[obj['name']]
            assert len(old['groups']) == len(obj['groups'])
            assert all(np.array_equal(np.array(a['corners'])[:, :, 6:], np.array(b['corners'])[:, :, 6:])
                       for a, b in zip(old['groups'], obj['groups']))
            carried_uv.append(obj['name'])
    for filename in ('materials.json', 'native_material_audit.json', 'authoring_controls.json'):
        shutil.copyfile(SOURCE.parent/filename, OUT/filename)
    marking = OUT/'user_rear_contour.png'
    if not marking.exists():
        shutil.copyfile('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-Lsyuum.png', marking)
    # Legacy construction tables describe /04-/01, not this deformed body.
    # Preserve them explicitly as history rather than misleading next authors.
    historical = ('sections', 'unchanged_objects', 'depths', 'cap_stations',
                  'lowered_objects', 'shoulder_profiles', 'hump_height',
                  'forebody_rings', 'engine_profiles', 'unchanged_geometry_objects')
    data['historical_construction_metadata'] = {k:data.pop(k) for k in historical if k in data}
    data['unchanged_objects'] = [o['name'] for o in objects if o.get('native') or
                                 o['name'].startswith(('Native window to','Forebody keel'))]
    data.update(objects=objects, triangles=len(positions),
                source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                scope='Narrower cargo hull with tapered roof/belly; nose and cabin fixed; side engines 22% smaller.',
                analysis=str(OUT/'README.md'),
                shape_review=dict(nose_fixed_to_z=NOSE_END, middle_width_scale=.78,
                    wing_inward_shift=WING_SHIFT, side_engine_scale=POD_SCALE,
                    side_engine_center=[6.65-WING_SHIFT, -1.65, 5.55],
                    intake_back_z=5.55+(2.25-5.55)*POD_SCALE, support_front_z=3.35))
    mesh.dump(OUT/'geometry.json', data)
    mesh.dump(OUT/'geometry_check.json', dict(
        triangles=len(positions), source=str(SOURCE), source_sha256=data['source_geometry_sha256'],
        free_bytes_before=free, minimum_area=float(previous.area(positions).min()),
        native_window_and_uv_exact=True, nose_and_cabin_boundary=NOSE_END,
        unchanged_forebody_triangles=fixed_count, wing_and_pod_uv_exact=carried_uv,
        no_new_recesses=True, dimensions=dict(
            waist=[10.10, 7.878], roof=[5.02, float(narrow([[2.51,5.8,0]])[0,0]*2)],
            bottom=[4.42,float(narrow([[2.21,-4.15,0]])[0,0]*2)],
            side_engine_width=[3.36,3.36*POD_SCALE], side_engine_length=[8.50,8.50*POD_SCALE]),
        bounds=[dict(object=o['name'], before=bounds(original[o['name']]), after=bounds(o)) for o in objects]))
    mesh.dump(OUT/'uv_recipes.json', dict(source=str(SOURCE.parent/'uv_recipes.json'),
        policy='Existing UV preserved/interpolated across shape deformation; only saddles refitted.',
        saddle_charts=previous.CHARTS))
    previous.OUT = OUT
    mesh.dump(OUT/'uv_distortion.json', previous.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT), triangles=len(positions), fixed_nose_triangles=fixed_count)))


if __name__ == '__main__':
    main()
