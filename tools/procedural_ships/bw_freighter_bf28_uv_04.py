"""BF28 UV/04: continuous lid shoulders and steeper external nozzle tapers.

Start from the reviewed UV/03 mesh. Keep exhaust channels and all other parts.
"""
import copy
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

import bw_freighter_bf28_uv_03 as source

ROOT = source.ROOT
OUT = source.OUT.parent/'bf28_uv_04'
SOURCE = source.OUT/'geometry.json'
B, mesh, uv = source.B, source.mesh, source.uv


def inverse_x(points):
    """Undo the two previous width deformations to recover shoulder coordinates."""
    points = np.array(points, float)
    low = np.zeros(len(points))
    high = np.full(len(points), 12.)
    trial = points.copy()
    for _ in range(44):
        middle = (low+high)/2
        trial[:, 0] = middle
        mapped = source.upper_points(source.previous.narrow(trial))[:, 0]
        below = mapped < abs(points[:, 0])
        low = np.where(below, middle, low)
        high = np.where(below, high, middle)
    return (low+high)/2


def shoulder(entry, profiles):
    """Replace the horizontal shoulder shelf with one common diagonal surface.

    The roof edge and the flank attachment stay exact. Existing UV seams are
    carried with their faces, without introducing new panels or cuts.
    """
    index = ('Inner bevel', 'Flat intermediate land', 'Outer bevel into flank').index(entry['name'].split(' | ')[-1])
    result = copy.deepcopy(entry)
    maximum = 0.
    for group in result['groups']:
        triangles = np.array(group['corners'])
        points = triangles[:, :, :3].reshape(-1, 3)
        original_x = inverse_x(points)
        updated = points.copy()
        for n, point in enumerate(points):
            z = point[2]
            profile = np.array([[np.interp(z, profiles[:, 0, 2], profiles[:, i, axis])
                                 for axis in range(3)] for i in range(4)])
            current = source.upper_points(source.previous.narrow(profile))
            t = np.clip((original_x[n]-profile[index, 0]) /
                        (profile[index+1, 0]-profile[index, 0]), 0, 1)
            target = current.copy()
            # A single diagonal across the whole shoulder removes the shelf.
            target[1:3, 1] = np.interp(target[1:3, 0], current[[0, 3], 0], current[[0, 3], 1])
            new_point = target[index]*(1-t)+target[index+1]*t
            new_point[0] *= np.sign(point[0])
            new_point[2] = z
            # End boundaries must remain on the source's actual split edge.
            if (index == 0 and t < 1e-7) or (index == 2 and t > 1-1e-7):
                new_point = point.copy()
            maximum = max(maximum, float(np.linalg.norm(new_point-point)))
            updated[n] = new_point
        triangles[:, :, :3] = updated.reshape(-1, 3, 3)
        group['corners'] = np.array([source.previous.normal(t) for t in triangles])
    return result, dict(object=entry['name'], maximum_displacement=maximum,
                        roof_and_flank_edges_retained=True)


def section(triangles, z):
    points = []
    for tri in triangles:
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            if abs(a[2]-z) < 1e-7:
                points.append(a[:2])
            if (a[2]-z)*(b[2]-z) < -1e-12:
                points.append((a+(b-a)*(z-a[2])/(b[2]-a[2]))[:2])
    assert len(points) >= 3
    return source.convex_contour(points)


def nozzle(entry):
    small = 'Faceted lower engine' in entry['name']
    center = np.array([(-5.539 if entry['name'].startswith('Port') else 5.539), -1.65]) if small else np.array([0., 1.05])
    depth = .78 if small else 1.45
    start = 5.55+(8.-5.55)*.78 if small else 11.55
    triangles = np.concatenate([np.array(g['corners']) for g in entry['groups']])
    xyz = triangles[:, :, :3]
    rear = float(xyz[:, :, 2].max())
    radial = np.sum((xyz.mean(1)[:, :2]-center)*triangles[:, :, 3:5].mean(1), axis=1)
    rim = np.all(abs(xyz[:, :, 2]-rear)<1e-6, axis=1)
    inside = (radial < -1e-6) & (xyz[:, :, 2].min(1) >= rear-depth-1e-6)
    exterior = (radial > 1e-6) & ~rim
    outer = source.convex_contour(xyz[rim, :, :2].reshape(-1, 2))
    ip = xyz[inside].reshape(-1, 3)
    inner = source.convex_contour(ip[abs(ip[:, 2]-rear)<1e-6, :2])
    normals, limits = source.edge_planes(outer)
    inner_limits = np.max(inner@normals.T, axis=0)
    old_widths = limits-inner_limits
    # Keep at least 55% of UV/03's thick rim while contracting its exterior.
    factor = float(np.max((inner_limits+.55*old_widths-normals@center)/(limits-normals@center)))
    assert .70 < factor < .96
    end = center+(outer-center)*factor
    root = section(xyz[exterior], start)
    def move(points):
        result = points.copy()
        for i, p in enumerate(points):
            if p[2] <= start+1e-8:
                continue
            angle = np.arctan2(p[1]-center[1], p[0]-center[0])
            r0 = source.contour_on_rays(root, center, [angle])[0]
            r1 = source.contour_on_rays(end, center, [angle])[0]
            t = np.clip((p[2]-start)/(rear-start), 0, 1)
            result[i, :2] = r0*(1-t)+r1*t
        return result

    groups = []
    offset = 0
    kept_count = 0
    changed_count = 0
    for group in entry['groups']:
        result = []
        for local, tri in enumerate(np.array(group['corners'])):
            index = offset+local
            if rim[index]:
                continue
            if exterior[index] and tri[:, 2].max() > start+1e-7:
                for piece in source.previous.split_triangle(tri, np.array([0, 0, 1, -start])):
                    q = piece.copy()
                    q[:, :3] = move(q[:, :3])
                    result.append(source.previous.normal(q))
                    changed_count += 1
            else:
                result.append(tri)
                kept_count += 1
        if result:
            groups.append(dict(group, corners=np.array(result)))
        offset += len(group['corners'])

    # Retain every current inner corner. Add exterior subdivision points so
    # the rebuilt rim and the tapered shell share the same outline.
    end_points = np.concatenate([g['corners'][:, :, :3].reshape(-1, 3) for g in groups])
    end_points = end_points[abs(end_points[:, 2]-rear)<1e-6, :2]
    samples = np.concatenate([end, inner, end_points])-center
    angles = np.unique(np.round(np.arctan2(samples[:, 1], samples[:, 0]), 9))
    outside = np.c_[source.contour_on_rays(end, center, angles), np.full(len(angles), rear)]
    mouth = np.c_[source.contour_on_rays(inner, center, angles), np.full(len(angles), rear)]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(outside, -1, axis=0)-outside, axis=1))]
    builder = B()
    for i in range(len(angles)):
        k = (i+1) % len(angles)
        face = np.array([outside[i], outside[k], mouth[k], mouth[i]])
        tangent = outside[k, :2]-outside[i, :2]
        tangent /= np.linalg.norm(tangent)
        inward = np.array([-tangent[1], tangent[0]])
        delta = face[:, :2]-outside[i, :2]
        coords = np.c_[(arc[i]+delta@tangent)*.12, .836+(delta@inward)*.12]
        builder.face(face, uv.PANEL, normal=(0, 0, 1), uv=coords)
    groups.extend(builder.groups())
    result = copy.deepcopy(entry)
    result['groups'] = groups
    new_limits = np.max(end@normals.T, axis=0)
    assert np.min(new_limits-inner_limits) > .02
    # Interior triangles, including their UVs, are included verbatim above.
    assert np.min((new_limits-inner_limits)/old_widths) >= .55-1e-6
    return result, dict(engine=entry['name'], start_z=start, rear_z=rear,
        terminal_scale=factor, old_outer_contour=outer.tolist(), outer_contour=end.tolist(),
        old_wall_widths=old_widths.tolist(), wall_widths=(new_limits-inner_limits).tolist(),
        aperture_unchanged=True, aperture_contour=inner.tolist(),
        retained_triangles=kept_count, tapered_triangles=changed_count,
        root_contour=root.tolist())


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    data = json.loads(SOURCE.read_text('utf8'))
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == 'f8fb6b02acfefbe7fdeb2161b2c3200e8a992501b75bfde7782fc3131235e54a'
    profiles = np.array(data['historical_construction_metadata']['shoulder_profiles'])
    objects, engines, shoulders, unchanged = [], [], [], []
    for entry in data['objects']:
        if entry['category'] == 'Engine | no internal grille':
            result, check = nozzle(entry)
            engines.append(check)
        elif entry['category'] == 'Upper shoulder':
            result, check = shoulder(entry, profiles)
            shoulders.append(check)
        else:
            result = copy.deepcopy(entry)
            unchanged.append(entry['name'])
            assert result == entry
        objects.append(result)
    points = np.concatenate([np.array(g['corners'])[:, :, :3] for o in objects for g in o['groups']])
    assert np.isfinite(points).all() and uv.area(points).min() > 1e-10
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ('materials.json', 'native_material_audit.json', 'authoring_controls.json', 'user_rear_contour.png'):
        shutil.copyfile(source.OUT/name, OUT/name)
    for filename, target in [('codex-clipboard-31IAV1.png', 'user_engine_taper.png'), ('codex-clipboard-dxH8Ql.png', 'user_lid_shoulders.png')]:
        shutil.copyfile(Path('C:/Users/Freel/AppData/Local/Temp')/filename, OUT/target)
    data.update(objects=objects, triangles=len(points), unchanged_objects=unchanged,
        source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        scope='Steeper external engine tapers, UV/03 exhaust channels retained; remove lid shoulder shelves.',
        analysis=str(OUT/'README.md'))
    data['shape_review'].update(exterior_nozzle_taper='UV/04; linear outer taper to smaller terminal rim',
                               shoulder='One diagonal between retained roof and flank edges')
    mesh.dump(OUT/'geometry.json', data)
    mesh.dump(OUT/'geometry_check.json', dict(source=str(SOURCE), source_sha256=data['source_geometry_sha256'],
        triangles=len(points), unchanged_objects=unchanged, nose_and_cabin_exact=True,
        engines=engines, shoulders=shoulders, minimum_area=float(uv.area(points).min())))
    mesh.dump(OUT/'uv_recipes.json', dict(source=str(source.OUT/'uv_recipes.json'),
        policy='Existing native materials and UVs retained on deformed faces; orthogonal panel-256 rim charts.'))
    uv.OUT = OUT
    mesh.dump(OUT/'uv_distortion.json', uv.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT), triangles=len(points), unchanged_objects=len(unchanged),
                         terminal_scales=[e['terminal_scale'] for e in engines])))


if __name__ == '__main__':
    main()
