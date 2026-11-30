"""BF28: local engine fit correction and first native-material pass, offline.

The /07 hull, wings, lowered shoulder and native cabin remain the source.
UV-only splits do not create relief. No MAT, CMP, game data or rig is written.
"""
import copy
import hashlib
import json
import math
import shutil
from collections import defaultdict

import numpy as np

import bw_freighter_bf28_07 as previous

base, mesh, B = previous.base, previous.mesh, previous.B
ROOT = base.ROOT
OUT = base.TOPIC / 'prototypes/bf28_uv_01'
SOURCE = previous.OUT / 'geometry.json'
P, PD, D, PANEL, ENGINE = [mesh.f.mesh.crc(n) for n in (
    'pir_bw_panel_128', 'pir_bw_panel_128D', 'pir_bw_panel_256D',
    'pir_bw_panel_256', 'pir_bw_engine')]

# Crops are native DirectX UVs: V grows down the source image. These are
# deliberate complete panel/vent/rivet regions, not generated replacement art.
PALE = [(P, (.004, .235, .272, .482)),
        (P, (.320, .245, .540, .466)),
        (P, (.550, .490, .810, .705)),
        (P, (.535, .737, .960, .954))]
SERVICE = [(PANEL, (.032, .125, .410, .365)),
           (PANEL, (.815, .120, .987, .362)),
           (PANEL, (.032, .410, .405, .675))]
STRIP = (PANEL, (.008, .698, .985, .832))
RIVETS = (PANEL, (.008, .839, .985, .990))
CALM_DARK = (D, (.400, .510, .825, .686))
CHARTS = []


def area(points):
    return np.linalg.norm(np.cross(points[:, 1] - points[:, 0],
                                   points[:, 2] - points[:, 0]), axis=1) / 2


def clip(poly, axis, value, greater):
    """Clip a convex UV-domain polygon, interpolating its original 3D corners."""
    result = []
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        da, db = a[axis] - value, b[axis] - value
        ina = da >= -1e-9 if greater else da <= 1e-9
        inb = db >= -1e-9 if greater else db <= 1e-9
        if ina:
            result.append(a)
        if ina != inb:
            result.append(a + (b-a) * (da/(da-db)))
    return np.array(result)


def mapped_triangles(triangles, coords, cell, recipe, label):
    """A physical chart, split only at atlas patch boundaries. No mesh offsets."""
    low, high = coords.reshape(-1, 2).min(0), coords.reshape(-1, 2).max(0)
    span = high - low
    count = np.maximum(1, np.ceil(span / cell).astype(int))
    step = span / count
    result = defaultdict(list)
    for ix in range(count[0]):
        for iy in range(count[1]):
            lo = low + step * [ix, iy]
            hi = lo + step
            material, box = recipe(ix, iy)
            box = np.array(box, float)
            # Preserve texture aspect. Crop excess calm paint instead of
            # stretching it. Authored machinery uses fitted cells of its aspect.
            physical_ratio = step[0] / max(step[1], 1e-8)
            tex_span = box[2:] - box[:2]
            ratio = tex_span[0] / tex_span[1]
            if ratio > physical_ratio:
                width = tex_span[1] * physical_ratio
                center = (box[0] + box[2]) / 2
                box[0], box[2] = center-width/2, center+width/2
            else:
                height = tex_span[0] / physical_ratio
                center = (box[1] + box[3]) / 2
                box[1], box[3] = center-height/2, center+height/2
            emitted = 0
            for tri, q in zip(triangles, coords):
                if np.any(q.max(0) < lo-1e-8) or np.any(q.min(0) > hi+1e-8):
                    continue
                poly = np.c_[q, tri]
                for axis in (0, 1):
                    if len(poly): poly = clip(poly, axis, lo[axis], True)
                    if len(poly): poly = clip(poly, axis, hi[axis], False)
                if len(poly) < 3:
                    continue
                for i in range(1, len(poly)-1):
                    cut = poly[[0, i, i+1]]
                    corners = cut[:, 2:].copy()
                    if area(corners[None, :, :3])[0] < 1e-9:
                        continue
                    corners[:, 6:] = box[:2] + (cut[:, :2]-lo)/step * (box[2:]-box[:2])
                    result[material].append(corners)
                    emitted += 1
            if emitted:
                CHARTS.append(dict(object=label, material=int(material), crop=box.tolist(),
                                   size=step.tolist(), triangles=emitted))
    return [dict(material=int(m), corners=np.array(ts)) for m, ts in result.items()]


def planar_charts(entry):
    """Shared planar faces stay one chart, including their original diagonals."""
    planes = defaultdict(list)
    for group in entry['groups']:
        for tri in np.array(group['corners']):
            n = np.cross(tri[1, :3]-tri[0, :3], tri[2, :3]-tri[0, :3])
            n /= np.linalg.norm(n)
            key = tuple(np.round(np.r_[n, n@tri[0, :3]], 5))
            planes[key].append(tri)
    groups = []
    name = entry['name']
    for key, rows in planes.items():
        triangles = np.array(rows)
        n = np.array(key[:3]); n /= np.linalg.norm(n)
        # Longitudinal direction on side planes, transverse on top and bottom.
        axis = np.array([1., 0, 0]) if abs(n[1]) > .66 else np.array([0., 0, 1])
        u = axis - n*(axis@n)
        if np.linalg.norm(u) < .05:
            axis = np.array([1., 0, 0]); u = axis - n*(axis@n)
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        if (abs(n[1]) > .66 and v[2] < 0) or (abs(n[1]) <= .66 and v[1] < 0):
            v = -v
        coords = np.stack((triangles[:, :, :3]@u, triangles[:, :, :3]@v), -1)
        extent = np.ptp(coords.reshape(-1, 2), axis=0)
        if extent[1] > extent[0] * 3:
            coords = coords[:, :, ::-1]
            extent = extent[::-1]
        center = triangles[:, :, :3].mean((0, 1))
        cell = (3.4, 2.8)
        recipe = lambda x, y: PALE[(x + 2*y) % len(PALE)]
        # Existing recess depths, never a triangle-height guess for the whole
        # surface. Upper/lower beds are recognized by their flank-normal planes.
        side_bed = abs(n[0]) > .85
        if 'Upper bevel frame' in name and side_bed:
            cell = (4.2, 2.6)
            recipe = lambda x, y: CALM_DARK
        elif 'Lower inset wall' in name and side_bed:
            cell = (3.8, 2.5)
            recipe = lambda x, y: (D, SERVICE[(x+y) % 3][1])
        elif 'Deep aft ventilation chamber' in name:
            cell = (5.0, 2.5)
            recipe = lambda x, y: (ENGINE, (.055, .37, .115, .90))
        elif 'Louvers on' in name:
            cell = (5.5, .8)
            recipe = lambda x, y: (PANEL, (.02, .865, .98, .985))
        elif 'triangular field' in name:
            # Read the actual recess depth relative to the unchanged belly
            # equation. Mechanisms belong to its triangular bed, not every
            # sloping cargo-hull face.
            xyz=triangles[:,:,:3].reshape(-1,3)
            surface_x=base.at(xyz[:,2],3)+base.BELLY_SLOPE*(xyz[:,1]-base.at(xyz[:,2],6))
            depth=surface_x-abs(xyz[:,0])
            cell=(4.0,3.0)
            if depth.min()>.10:
                recipe=lambda x,y:(D,SERVICE[2][1])
            else:
                recipe=lambda x,y:(PD,PALE[(x+2*y)%4][1])
        elif entry['category'] == 'Wing' and abs(n[1]) > .95:
            cell = (4.2, 3.2)
            recipe = lambda x, y: SERVICE[0] if y == 0 else PALE[3]
        elif 'Engine mount' == entry['category']:
            cell = (4.0, 2.0)
            recipe = lambda x, y: (D, (.420, .520, .820, .680))
        elif 'Forebody keel' in name:
            cell = (3.5, 2.8)
            recipe = lambda x, y: SERVICE[2]
        elif 'Clipped roof leaves' in name and abs(n[1]) > .95:
            cell = (4.2, 4.1)
            recipe = lambda x, y: (P, (.015, .012, .520, .490)) if y % 2 == 0 else PALE[3]
        elif 'Main front slope' in name or 'Main rear slope' in name:
            cell = (3.3, 2.8)
            recipe = lambda x, y: (PANEL, (.235, .385, .670, .695))
        elif 'Lower aft deck' in name:
            cell = (3.2, 3.0)
            recipe = lambda x, y: SERVICE[1] if y % 2 else PALE[2]
        elif center[1] < -.7 and n[1] < -.25:
            cell = (3.8, 3.0)
            recipe = lambda x, y: (D,SERVICE[2][1]) if x==0 and y%4==2 else (PD,PALE[(x+y)%4][1])
        if min(extent) < .75 and 'chamber' not in name:
            cell = (5.8, 1.0)
            recipe = lambda x, y: STRIP if extent[1] > .30 else RIVETS
        groups.extend(mapped_triangles(triangles, coords, cell, recipe, name))
    result = copy.deepcopy(entry)
    result['groups'] = groups
    return result


SMALL_X = 6.65
SMALL = [(1.30, 1.30, 1.43), (1.48, 1.34, 1.46),
         (2.18, 1.53, 1.59), (2.80, 1.63, 1.67),
         (3.05, 1.63, 1.67), (3.16, 1.68, 1.71),
         (3.46, 1.68, 1.71), (3.57, 1.63, 1.67),
         (6.80, 1.63, 1.67), (6.91, 1.68, 1.71),
         (7.21, 1.68, 1.71), (7.32, 1.63, 1.67),
         (8.00, 1.63, 1.67), (8.70, 1.52, 1.56),
         (9.42, 1.35, 1.45), (9.80, 1.28, 1.39)]
LARGE = [(8.55, 4.15, 2.95), (9.15, 4.02, 2.91),
         (10.10, 3.75, 2.79), (10.85, 3.48, 2.63),
         (11.03, 3.50, 2.65), (11.37, 3.40, 2.58),
         (11.55, 3.22, 2.43), (12.15, 3.01, 2.29),
         (13.20, 2.65, 2.07), (13.87, 2.42, 1.92),
         (14.08, 2.44, 1.94), (14.25, 2.41, 1.91)]


def saddle(sign):
    # Mouth ends at Z=2.25. The support begins aft of it, and reaches out to
    # the moved pod. Its entire upper perimeter stays inside the solid wing.
    front = np.array([[3.95, .05, 3.00], [4.80, 1.83, 3.10],
                      [7.08, 1.57, 3.30], [7.08, -.43, 3.30],
                      [4.25, -.75, 3.00]])
    rear = front.copy(); rear[:, 2] = [7., 6.55, 6.55, 7., 7.]
    rear[1:3, 1] = [1.52, 1.30]
    front[:, 0] *= sign; rear[:, 0] *= sign
    builder = B(); mesh.loft(builder, [front, rear])
    return dict(name=('Port' if sign < 0 else 'Starboard') + ' | Wing root and sloping pod saddle',
                category='Engine mount', groups=builder.groups())


def textured_engine(cx, cy, stations, label, small):
    rings = [base.engine_ring(z, cx, cy, w, h, .32 if small else .42)
             for z, w, h in stations]
    builder = B()
    # A true circumferential chart, carried through every taper segment.
    # Mean-profile edge lengths set the panel density, not triangle bounds.
    representative = rings[len(rings)//2]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(representative, -1, axis=0)-representative, axis=1))]
    for j, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            k = (i+1) % 8
            q = np.array([a[i], a[k], b[k], b[i]])
            radial = q.mean(0)-[cx, cy, q[:, 2].mean()]
            span = np.mean(np.linalg.norm(b[[i, k]]-a[[i, k]], axis=1))
            u0, u1 = arc[i]/arc[-1], arc[i+1]/arc[-1]
            if not small and stations[j][0] >= 11.55:
                mat = ENGINE
                y0 = .325 + .605*(stations[j][0]-11.55)/(14.25-11.55)
                y1 = .325 + .605*(stations[j+1][0]-11.55)/(14.25-11.55)
                uv = [[u0*4, y0], [u1*4, y0], [u1*4, y1], [u0*4, y1]]
            elif span < .55:
                mat = PANEL
                # A thin physical band takes a thin rivet crop. The whole
                # panel-row height on a 0.18-wide bevel would stretch 16-fold.
                s0, s1 = arc[i]*.12, arc[i+1]*.12
                v0, v1 = .836, .836+span*.12
                uv = [[s0, v0], [s1, v0], [s1, v1], [s0, v1]]
            else:
                # Native panel atlas as axial body bands. Engine quarters use
                # complete panel fields; the side faces receive one vent panel.
                mat, box = SERVICE[1] if small and j == 7 and i in (2, 6) else PALE[(i+j//4) % 4]
                x0, y0, x1, y1 = box
                width = (np.linalg.norm(a[k]-a[i])+np.linalg.norm(b[k]-b[i]))/2
                ratio = width/span
                if (x1-x0)/(y1-y0) > ratio:
                    cxuv=(x0+x1)/2; half=(y1-y0)*ratio/2
                    x0,x1=cxuv-half,cxuv+half
                else:
                    cyuv=(y0+y1)/2; half=(x1-x0)/ratio/2
                    y0,y1=cyuv-half,cyuv+half
                uv = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            builder.face(q, mat, (0, 0, 1, 1), normal=radial, uv=uv)
    if not small:
        builder.face(rings[0], P, normal=(0, 0, -1))
    ends = [(0, -1, .95), (-1, 1, 1.)] if small else [(-1, 1, 1.45)]
    for index, direction, depth in ends:
        outer = rings[index]; mouth = outer.copy()
        mouth[:, :2] = previous.inset(outer[:, :2], .17 if small else .23)
        throat = mouth.copy()
        throat[:, :2] = [cx, cy] + (mouth[:, :2]-[cx, cy])*.93
        throat[:, 2] -= direction*depth
        rim_arc=np.r_[0,np.cumsum(np.linalg.norm(np.roll(outer,-1,axis=0)-outer,axis=1))]
        for i in range(8):
            k=(i+1)%8
            radial_width=(np.linalg.norm(outer[i]-mouth[i])+np.linalg.norm(outer[k]-mouth[k]))/2
            u0,u1=rim_arc[i]*.12,rim_arc[i+1]*.12
            builder.face([outer[i],outer[k],mouth[k],mouth[i]],PANEL,(0,0,1,1),
                         normal=(0,0,direction),uv=[[u0,.836],[u1,.836],
                             [u1,.836+radial_width*.12],[u0,.836+radial_width*.12]])
        # Keep the requested unobstructed mouths: dark inner walls and a plain
        # mechanical bed, without reintroducing bars or a grille sheet.
        for i in range(8):
            k=(i+1)%8
            q=np.array([mouth[i],mouth[k],throat[k],throat[i]])
            normal=[cx,cy,q[:,2].mean()]-q.mean(0)
            width=np.linalg.norm(mouth[k]-mouth[i])
            uv=np.array([[0,0],[width,0],[width,depth],[0,depth]])*.004+[.045,.50]
            builder.face(q,ENGINE,(0,0,1,1),normal=normal,uv=uv)
        uv=(throat[:,:2]-[cx,cy])*.004+[.05,.50]
        builder.face(throat,ENGINE,(0,0,1,1),normal=(0,0,direction),uv=uv)
    return dict(name=label, category='Engine | no internal grille', groups=builder.groups())


def native_references():
    refdir = OUT / 'native_texture_references'; refdir.mkdir(exist_ok=True)
    audit = []
    for ship, library in [('bw_freighter', 'bw_ships'), ('bw_pir_freighter', 'bw_pir_ships')]:
        source = dict(model=f'ships/border_world/{ship}/{ship}.cmp',
                      materials=[f'ships/border_world/{library}.mat', 'fx/envmapbasic.mat'])
        scene, materials, stats = mesh.reference.a.source.load(source, pose=('Sc_extend wing', 0))
        parts = []
        for group in scene:
            triangles = np.array(group['corners'])
            points, uv = triangles[:, :, :3], triangles[:, :, 6:]
            edges = uv[:, 1:]-uv[:, :1]
            ua = abs(edges[:, 0, 0]*edges[:, 1, 1]-edges[:, 0, 1]*edges[:, 1, 0])/2
            physical = area(points)
            valid = (physical > 1e-6) & (ua > 1e-10)
            parts.append(dict(part=group['part'], material=materials[group['material']]['name'],
                              triangles=len(triangles), density_median=float(np.median(np.sqrt(ua[valid]/physical[valid]))) if valid.any() else 0))
        audit.append(dict(ship=ship, source=source, groups=parts))
        if ship == 'bw_pir_freighter':
            palette = {}
            for mid, material in materials.items():
                item = {k: v for k, v in material.items() if k != 'image'}
                if material['image'] is not None:
                    path = refdir / (material['texture'].rsplit('.', 1)[0]+'.png')
                    material['image'].save(path)
                    item['image_path'] = str(path)
                    item['image_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
                palette[mid] = item
    pinned = []
    for rel in ['BW_FREIGHTER/bw_freighter.cmp', 'BW_PIR_FREIGHTER/bw_pir_freighter.cmp', 'bw_ships.mat', 'bw_pir_ships.mat']:
        path = mesh.SOURCE.parent.parent / rel
        pinned.append(dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    mesh.dump(OUT / 'native_material_audit.json', dict(models=audit, sources=pinned,
        observation='Both native freighters share mesh UV placement, with distinct palette names and Dc tints.'))
    mesh.dump(OUT / 'materials.json', palette)
    return palette


def uv_distortion(objects):
    rows=[]
    for obj in objects:
        if obj.get('native'):
            continue
        for group in obj['groups']:
            for tri in np.array(group['corners']):
                a,b=tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]
                length=np.linalg.norm(a)
                x=a@b/length
                y=np.linalg.norm(np.cross(a,b))/length
                tex=np.stack((tri[1,6:]-tri[0,6:],tri[2,6:]-tri[0,6:]),axis=1)
                jacobian=tex@np.linalg.inv([[length,x],[0,y]])
                scales=np.linalg.svd(jacobian,compute_uv=False)
                rows.append(dict(ratio=float(scales[0]/max(scales[1],1e-15)),
                                 area=float(length*y/2),object=obj['name'],
                                 center=tri[:,:3].mean(0).tolist()))
    return dict(geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
                worst_large_faces=sorted([r for r in rows if r['area']>.03],key=lambda r:r['ratio'],reverse=True)[:12],
                total_area=sum(r['area'] for r in rows),
                area_over_4_ratio=sum(r['area'] for r in rows if r['ratio']>4),
                all_nonzero_uv=all(r['ratio']<1e6 for r in rows))


def main():
    free = shutil.disk_usage(ROOT).free
    assert free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    source = json.loads(SOURCE.read_text('utf8'))
    objects = []
    preserved = []
    area_check = []
    for entry in source['objects']:
        if entry['category'] == 'Engine mount' or entry['category'].startswith('Engine |'):
            continue
        new = copy.deepcopy(entry) if entry.get('native') else planar_charts(entry)
        old_tri = np.concatenate([np.array(g['corners'])[:, :, :3] for g in entry['groups']])
        new_tri = np.concatenate([np.array(g['corners'])[:, :, :3] for g in new['groups']])
        error = abs(area(old_tri).sum()-area(new_tri).sum())
        assert error < 1e-7, (entry['name'], error)
        assert np.allclose(old_tri.reshape(-1, 3).min(0), new_tri.reshape(-1, 3).min(0))
        assert np.allclose(old_tri.reshape(-1, 3).max(0), new_tri.reshape(-1, 3).max(0))
        area_check.append(dict(object=entry['name'], surface_area_error=float(error)))
        objects.append(new); preserved.append(entry['name'])
    for sign, label in [(-1, 'Port'), (1, 'Starboard')]:
        objects.append(planar_charts(saddle(sign)))
        objects.append(textured_engine(sign*SMALL_X, -1.65, SMALL,
                                      label+' | Faceted lower engine and turned lips', True))
    objects.append(textured_engine(0, 1.05, LARGE,
                                  'Central engine | shoulder collar and tapered nozzle', False))
    # Mirror both the design and its authored UV, not the unrelated native
    # cockpit. Source pairs have the same surfaces with different diagonals.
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
    checks = {o['name']: previous.topology(o) for o in objects if o['category'].startswith('Engine |')}
    assert all(not any(c.values()) for c in checks.values()), checks
    palette = native_references()
    used = set(g['material'] for o in objects for g in o['groups'])
    assert used <= set(palette)
    assert not any('metal' in (palette[m]['name']+' '+str(palette[m].get('texture'))).lower() for m in used)
    native_before = [o for o in source['objects'] if o.get('native')]
    assert native_before == [o for o in objects if o.get('native')]
    points = np.concatenate([np.array(g['corners']) for o in objects for g in o['groups']])
    assert np.isfinite(points).all() and area(points[:, :, :3]).min() > 1e-9
    source.update(objects=objects, triangles=len(points), unchanged_geometry_objects=preserved,
                  source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                  scope='First native UV pass; lower engine clearance, gentler taper, narrower main nozzle.',
                  engine_profiles=dict(small=SMALL, main=LARGE, lower_axis_x=SMALL_X),
                  analysis=str(OUT / 'README.md'))
    mesh.dump(OUT / 'geometry.json', source)
    mesh.dump(OUT / 'uv_distortion.json', uv_distortion(objects))
    shutil.copyfile(SOURCE.parent / 'authoring_controls.json', OUT / 'authoring_controls.json')
    mesh.dump(OUT / 'uv_recipes.json', dict(charts=CHARTS, palette=dict(pale=PALE, service=SERVICE, strips=[STRIP, RIVETS]),
        policy='Physical plane charts and circumferential engine strips; UV-only subdivision; native cockpit untouched.'))
    mesh.dump(OUT / 'geometry_check.json', dict(source=str(SOURCE), source_sha256=source['source_geometry_sha256'],
        triangles=len(points), free_bytes_before=free, area_checks=area_check, closed_engines=checks,
        geometry_preserved=preserved, native_window_and_uv_exact=True, new_recesses=0,
        engine_nozzle_width=dict(previous=5.54, current=4.82, reduction_percent=100*(1-4.82/5.54)),
        small_engine_axis=dict(previous=5.4, current=SMALL_X),
        minimum_intake_x=SMALL_X-1.30, support_front_z=3.0, intake_back_z=2.25,
        materials=[palette[m]['name'] for m in sorted(used)]))
    print(json.dumps(dict(output=str(OUT), triangles=len(points), materials=len(used), charts=len(CHARTS))))


if __name__ == '__main__':
    main()
