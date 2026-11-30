"""BF28 UV/03: narrower roof and three-times thicker rear nozzle walls.

Edit the /02 geometry directly. Nose, belly, wings, mounts and engine exterior
remain exact; rear apertures shrink within the existing outer contours.
"""
import copy
import hashlib
import json
import shutil

import numpy as np

import bw_freighter_bf28_uv_02 as previous

ROOT = previous.ROOT
OUT = previous.OUT.parent/'bf28_uv_03'
SOURCE = previous.OUT/'geometry.json'
ROOF_START = 4.10
ROOF_REDUCTION = .25
ROOF_SLOPE = 1.7068*ROOF_REDUCTION/(5.8-ROOF_START)
uv = previous.previous
B, mesh = previous.B, previous.mesh


def upper_points(points):
    result = np.array(points, float).copy()
    amount = np.maximum(0, np.minimum(ROOF_REDUCTION*abs(result[:, 0]),
                                      ROOF_SLOPE*(result[:, 1]-ROOF_START)))
    result[:, 0] -= np.sign(result[:, 0])*amount
    return result


def upper_body(entry):
    result = copy.deepcopy(entry)
    for group in result['groups']:
        triangles = []
        for original in np.array(group['corners']):
            if original[:, 1].max() <= ROOF_START+1e-8:
                triangles.append(original)
                continue
            for half in previous.split_triangle(original, np.array([1, 0, 0, 0])):
                sign = -1 if half[:, 0].mean() < 0 else 1
                planes = [np.array([0, 1, 0, -ROOF_START]),
                          np.array([ROOF_REDUCTION*sign, -ROOF_SLOPE, 0, ROOF_SLOPE*ROOF_START])]
                pieces = [half]
                for plane in planes:
                    pieces = [cut for tri in pieces for cut in previous.split_triangle(tri, plane)]
                for tri in pieces:
                    tri = tri.copy()
                    tri[:, :3] = upper_points(tri[:, :3])
                    triangles.append(previous.normal(tri))
        group['corners'] = np.array(triangles)
    return result


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def convex_contour(points):
    points = sorted(set(map(tuple, np.round(points, 9))))
    def half(sequence):
        result = []
        for point in sequence:
            while len(result) >= 2 and cross(np.subtract(result[-1], result[-2]),
                                            np.subtract(point, result[-1])) <= 1e-9:
                result.pop()
            result.append(point)
        return result
    return np.array(half(points)[:-1]+half(points[::-1])[:-1])


def edge_planes(contour):
    edge = np.roll(contour, -1, axis=0)-contour
    normals = np.c_[edge[:, 1], -edge[:, 0]]
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    return normals, np.sum(normals*contour, axis=1)


def clip_inside(polygon, normal, limit):
    result = []
    distances = polygon@normal-limit
    for a, b, da, db in zip(polygon, np.roll(polygon, -1, axis=0),
                            distances, np.roll(distances, -1)):
        if da <= 1e-10:
            result.append(a)
        if (da < 0) != (db < 0):
            result.append(a+(b-a)*da/(da-db))
    assert len(result) >= 3, 'Wall thickening consumed the aperture'
    return np.array(result)


def polygon_area(contour):
    return abs(np.sum(contour[:, 0]*np.roll(contour[:, 1], -1)-
                      contour[:, 1]*np.roll(contour[:, 0], -1)))/2


def contour_on_rays(contour, center, angles):
    normals, limits = edge_planes(contour)
    result = []
    for angle in angles:
        direction = np.array([np.cos(angle), np.sin(angle)])
        dots = normals@direction
        positive = dots > 1e-10
        distance = np.min((limits[positive]-normals[positive]@center)/dots[positive])
        assert distance > 0
        result.append(center+direction*distance)
    return np.array(result)


def nozzle(entry):
    small = 'Faceted lower engine' in entry['name']
    center = np.array([(-5.539 if entry['name'].startswith('Port') else 5.539), -1.65]) if small else np.array([0., 1.05])
    depth = .78 if small else 1.45
    triangles = np.concatenate([np.array(g['corners']) for g in entry['groups']])
    points = triangles[:, :, :3]
    rear = points[:, :, 2].max()
    radial_dot = np.sum((points.mean(1)[:, :2]-center)*triangles[:, :, 3:5].mean(1), axis=1)
    rim = np.all(abs(points[:, :, 2]-rear)<1e-6, axis=1)
    inside = (radial_dot < -1e-6) & (points[:, :, 2].min(1) >= rear-depth-1e-6)
    bed = ((np.ptp(points[:, :, 2], axis=1)<1e-6) &
           (abs(points[:, :, 2].mean(1)-(rear-depth))<1e-6) & (triangles[:, :, 5].mean(1)>.9))
    assert rim.any() and inside.any() and bed.any()
    outer = convex_contour(points[rim, :, :2].reshape(-1, 2))
    inside_points = points[inside].reshape(-1, 3)
    old_inner = convex_contour(inside_points[abs(inside_points[:, 2]-rear)<1e-6, :2])
    normals, limits = edge_planes(outer)
    old_widths = limits-np.max(old_inner@normals.T, axis=0)
    assert old_widths.min() > 0
    # Each outer facet gets three times its actual perpendicular wall width,
    # measured AFTER /02's narrowing. Do not scale a foreign circular insert.
    new_inner = outer.copy()
    for normal, limit, width in zip(normals, limits, old_widths):
        new_inner = clip_inside(new_inner, normal, limit-3*width)
    new_inner = convex_contour(new_inner)
    new_widths = limits-np.max(new_inner@normals.T, axis=0)
    ratios = new_widths/old_widths
    assert ratios.min() >= 3-1e-6

    # Shared angular samples retain all outer and inner corners. The resulting
    # rim follows the old exterior exactly, including its small profile bends.
    vertices = np.concatenate([outer, new_inner])-center
    angles = np.unique(np.round(np.arctan2(vertices[:, 1], vertices[:, 0]), 10))
    outside = np.c_[contour_on_rays(outer, center, angles), np.full(len(angles), rear)]
    mouth = np.c_[contour_on_rays(new_inner, center, angles), np.full(len(angles), rear)]
    throat = mouth.copy()
    throat[:, :2] = center+(mouth[:, :2]-center)*.93
    throat[:, 2] -= depth
    builder = B()
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(outside, -1, axis=0)-outside, axis=1))]
    for i in range(len(angles)):
        k = (i+1) % len(angles)
        # Physical width extends the same panel-256 crop inward instead of
        # stretching the old narrow trim across a three-times wider face.
        rim_face = np.array([outside[i], outside[k], mouth[k], mouth[i]])
        tangent = outside[k,:2]-outside[i,:2]
        tangent /= np.linalg.norm(tangent)
        inward = np.array([-tangent[1],tangent[0]])
        delta = rim_face[:,:2]-outside[i,:2]
        rim_uv = np.c_[(arc[i]+delta@tangent)*.12, .836+(delta@inward)*.12]
        builder.face([outside[i], outside[k], mouth[k], mouth[i]], uv.PANEL,
                     normal=(0, 0, 1), uv=rim_uv)
        q = np.array([mouth[i],mouth[k],throat[k],throat[i]])
        normal = np.r_[center, q[:,2].mean()]-q.mean(0)
        width = np.linalg.norm(mouth[k]-mouth[i])
        coords = np.array([[0,0],[width,0],[width,depth],[0,depth]])*.004+[.045,.50]
        builder.face(q, uv.ENGINE, normal=normal, uv=coords)
    coords = (throat[:,:2]-center)*.004+[.05,.50]
    builder.face(throat,uv.ENGINE,normal=(0,0,1),uv=coords)

    removed = rim | inside | bed
    result = copy.deepcopy(entry)
    groups = []
    offset = 0
    for group in entry['groups']:
        count = len(group['corners'])
        kept = np.array(group['corners'])[~removed[offset:offset+count]]
        if len(kept):
            groups.append(dict(group, corners=kept))
        offset += count
    groups.extend(builder.groups())
    result['groups'] = groups
    # Retained triangles are copied verbatim, including their UVs and normals.
    assert np.array_equal(np.concatenate([g['corners'] for g in groups[:-len(builder.groups())]]),triangles[~removed])
    return result, dict(engine=entry['name'], rear_z=float(rear), depth=depth,
        original_wall_widths=old_widths.tolist(), new_wall_widths=new_widths.tolist(),
        thickness_ratios=ratios.tolist(), original_aperture_area=polygon_area(old_inner),
        aperture_area=polygon_area(new_inner), outer_contour_unchanged=True,
        exterior_and_front_triangles_exact=int((~removed).sum()),
        old_outer_contour=outer.tolist(), old_inner_contour=old_inner.tolist(),
        inner_contour=new_inner.tolist())


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    source = json.loads(SOURCE.read_text('utf8'))
    data = copy.deepcopy(source)
    objects, engines, unchanged = [], [], []
    for entry in source['objects']:
        if entry['category']=='Engine | no internal grille':
            result, check = nozzle(entry)
            engines.append(check)
        elif max(v[1] for g in entry['groups'] for tri in g['corners'] for v in tri)>ROOF_START+1e-8:
            result = upper_body(entry)
        else:
            result = copy.deepcopy(entry)
            unchanged.append(entry['name'])
            assert result == entry
        objects.append(result)
    points = np.concatenate([np.array(g['corners'])[:,:,:3] for o in objects for g in o['groups']])
    assert np.isfinite(points).all() and uv.area(points).min()>1e-10
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json','user_rear_contour.png'):
        shutil.copyfile(previous.OUT/name,OUT/name)
    data.update(objects=objects,triangles=len(points),unchanged_objects=unchanged,
        source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        scope='Roof another 25% narrower; all three rear nozzle walls 3x inward; engine exteriors and nose fixed.',
        analysis=str(OUT/'README.md'))
    data['shape_review'].update(roof_start_y=ROOF_START,roof_width=[3.4136,3.4136*.75],rear_nozzle_wall_multiplier=3)
    mesh.dump(OUT/'geometry.json',data)
    mesh.dump(OUT/'geometry_check.json',dict(source=str(SOURCE),source_sha256=data['source_geometry_sha256'],
        triangles=len(points),unchanged_objects=unchanged,nose_and_cabin_exact=True,
        roof_width=[3.4136,3.4136*.75],minimum_area=float(uv.area(points).min()),engines=engines))
    mesh.dump(OUT/'uv_recipes.json',dict(source=str(previous.OUT/'uv_recipes.json'),
        policy='Source UVs unchanged or interpolated; thick rear rims use the same panel-256 strip at physical scale.'))
    uv.OUT = OUT
    mesh.dump(OUT/'uv_distortion.json',uv.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=len(points),roof_width=data['shape_review']['roof_width'],
        engines=[dict(name=e['engine'],ratio=[min(e['thickness_ratios']),max(e['thickness_ratios'])],
                      area_ratio=e['aperture_area']/e['original_aperture_area']) for e in engines])))


if __name__=='__main__':
    main()
