"""BF28: the user's V-shaped Bactrian roof, belly relief and native panel256."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
import bw_freighter_bf28_uv_07 as previous

u = previous.u
ROOT = u.ROOT
SOURCE = previous.OUT
OUT = SOURCE.parent / 'bf28_bactrian_01'
mesh = u.mesh
LEFT, VALLEY, RIGHT = -1.65, -.55, 1.05
DEPTH, FLOOR, COMPRESSION = 1.40, 3.80, .85


def roof_depth(z):
    return np.maximum(0, np.minimum(DEPTH*(z-LEFT)/(VALLEY-LEFT),
                                    DEPTH*(RIGHT-z)/(RIGHT-VALLEY)))


def deformation(points):
    p = np.asarray(points, float)
    result = p.copy()
    result[:, 1] -= np.minimum(roof_depth(p[:, 2]), COMPRESSION*np.maximum(0, p[:, 1]-FLOOR))
    # Trim the small projecting foot of the front rise, fading to zero at the
    # cabin deck and both longitudinal ends. All joined skin uses the same map.
    trim = np.maximum(0, np.minimum.reduce([
        .45*(p[:, 2]+8.8), .28*(-7.32-p[:, 2]), 1.5*(p[:, 1]-2.38)]))
    result[:, 2] += trim
    return result


def deformation_planes():
    a = DEPTH/(VALLEY-LEFT)
    b = -DEPTH/(RIGHT-VALLEY)
    planes = [[0, 0, 1, -z] for z in (LEFT, VALLEY, RIGHT)]
    planes += [[0, 1, 0, -FLOOR],
               [0, COMPRESSION, -a, a*LEFT-COMPRESSION*FLOOR],
               [0, COMPRESSION, -b, b*RIGHT-COMPRESSION*FLOOR]]
    trim = np.array([[0, 0, .45, .45*8.8], [0, 0, -.28, -.28*7.32],
                     [0, 1.5, 0, -1.5*2.38]])
    planes.extend(trim)
    planes.extend(trim[i]-trim[j] for i in range(3) for j in range(i))
    return np.asarray(planes)


def sculpt_roof(objects):
    changed = []
    for obj in objects:
        points = u.triangles(obj)[:, :, :3].reshape(-1, 3)
        if points[:, 1].max() < 2.38 or points[:, 2].max() < -8.8 or points[:, 2].min() > RIGHT:
            continue
        output = defaultdict(list)
        moved = 0
        for g in obj['groups']:
            for original in np.asarray(g['corners']):
                # The triangle may cross the valley even with fixed endpoints.
                is_roof = original[:, 1].max() > FLOOR and original[:, 2].max() > LEFT and original[:, 2].min() < RIGHT
                is_foot = original[:, 1].max() > 2.38 and original[:, 2].max() > -8.8 and original[:, 2].min() < -7.32
                if not (is_roof or is_foot):
                    output[g['material']].append(original)
                    continue
                pieces = [original]
                for plane in deformation_planes():
                    pieces = [t for piece in pieces for t in u.split.split_triangle(piece, plane)]
                for t in pieces:
                    xyz = deformation(t[:, :3])
                    if np.max(abs(xyz-t[:, :3])) > 1e-8:
                        moved += 1
                        # Refit changed charts by actual physical triangle frame.
                        # Matching planes are remapped together below.
                        t[:, :3] = xyz
                        t[:, 3:6] = u.normal(t)
                    output[g['material']].append(t)
        if moved:
            obj['groups'] = u.groups(output)
            changed.append(obj['name'])
    return changed


def remap_field(obj, predicate, crop, material=u.PANEL, rotate=False):
    n, d = u.find_plane(obj, predicate)
    a, b = u.frame(n)
    items = []
    output = defaultdict(list)
    for g in obj['groups']:
        for t in np.asarray(g['corners']):
            if u.normal(t)@n > .99999 and max(abs(t[:, :3]@n-d)) < 2e-4:
                items.append(t.copy())
            else:
                output[g['material']].append(t)
    ts = np.asarray(items)
    q = np.stack([ts[:, :, :3]@a, ts[:, :, :3]@b], -1)
    ts[:, :, 6:] = u.physical_uv(q, crop, rotate=rotate)
    output[material].extend(ts)
    obj['groups'] = u.groups(output)


def valley_uv(objects, changed):
    for obj in objects:
        if obj['name'] not in changed:
            continue
        output = defaultdict(list)
        fields = defaultdict(list)
        for g in obj['groups']:
            for t in np.asarray(g['corners']):
                p = t[:, :3]
                n = u.normal(t)
                if p[:, 2].min() >= LEFT-1e-7 and p[:, 2].max() <= RIGHT+1e-7 and p[:, 1].max() > FLOOR:
                    key = (g['material'], *np.round(np.r_[n, n@p[0]], 5))
                    fields[key].append(t.copy())
                else:
                    output[g['material']].append(t)
        for key, items in fields.items():
            ts = np.asarray(items)
            n = u.normal(ts[0]); a, b = u.frame(n)
            q = np.stack([ts[:, :, :3]@a, ts[:, :, :3]@b], -1)
            mat = key[0]
            # Keep the machinery beds dark, but give the two descending roof
            # faces panel framing rather than smearing old UVs across the V.
            if mat == u.D:
                crop = u.PIPES
            elif obj['name'] == 'Lid | Clipped roof leaves':
                crop = (.23, .385, .805, .665)
                mat = u.PANEL
            else:
                crop = (.405, .51, .805, .665)
                mat = u.PANEL if mat != u.PD else u.PD
            ts[:, :, 6:] = u.physical_uv(q, crop)
            output[mat].extend(ts)
        obj['groups'] = u.groups(output)


def lower_relief(objects):
    lookup = {o['name']: o for o in objects}
    extra = []
    for side, sign in [('Port', -1), ('Starboard', 1)]:
        obj = lookup[side+' | Tapered lower hull with triangular field']
        # A long chamfered field in the broad aft half of the belly flank.
        extra.append(previous.explicit(obj,
            lambda n,d,t: n[0]*sign > .78 and n[1] < -.60 and abs(n[2]) < 1e-5 and d > 3.45,
            [[-.45,-1.15],[2.75,-1.15],[3.25,-1.6],[3.25,-3.3],[2.82,-3.55],[.05,-3.55],[-.45,-3.1]],
            [2,1],side+' | Bactrian belly machinery bay',depth=.24,bevel=.13,art=(.035,.13,.43,.66),rotate=False))
        extra.append(previous.explicit(obj,
            lambda n,d,t: n[0]*sign > .78 and n[1] < -.60 and .13 < n[2] < .14,
            [[4.25,-1.15],[5.98,-1.15],[6.22,-1.42],[6.22,-2.83],[5.84,-3.18],[4.25,-3.18]],
            [2,1],side+' | Bactrian aft lower vent',depth=.18,bevel=.09,art=u.VENT,rotate=True))
        # Retain the old triangular well, selecting its actual recessed plane.
        remap_field(obj, lambda n,d,t: n[0]*sign > .78 and n[1] < -.60 and 3.38 < d < 3.42,
                    (.035,.13,.43,.37), u.D)
    hull = lookup['Continuous forebody | deeper cabin belly and lower chine']
    for side, sign in [('Port', -1), ('Starboard', 1)]:
        q = np.array([[.25,-7.55],[1.48,-7.55],[1.85,-6.95],[1.02,-5.35],[.25,-5.35]])
        q[:,0] *= sign
        extra.append(previous.explicit(hull,
            lambda n,d,t: n[1]<-.70 and n[2]<-.70,
            q,[0,2],side+' | Bactrian forward belly service well',depth=.17,bevel=.08,art=u.PIPES,rotate=False))
    extra.append(previous.explicit(hull,
        lambda n,d,t: n[1]<-.999 and abs(d-4.15)<.001,
        [[-.74,3.0],[.74,3.0],[.74,5.6],[.48,6.0],[-.48,6.0],[-.74,5.6]],
        [0,2],'Bactrian | lower spine exhaust service well',depth=.22,bevel=.09,art=u.VENT,rotate=False))
    extra.append(previous.explicit(hull,
        lambda n,d,t: n[1]<-.76 and n[2]>.64,
        [[-.66,6.86],[.66,6.86],[.92,7.66],[-.92,7.66]],
        [0,2],'Bactrian | stern underside access well',depth=.16,bevel=.085,art=u.HONEY,rotate=True))
    # Existing rear recesses are already real geometry. Remap their beds only;
    # surround them with the retained light skin and native engine rib UVs.
    remap_field(lookup['Lid | Main rear slope'],
        lambda n,d,t: .70<n[1]<.71 and 6.91<d<6.94,
        (.535,.12,.986,.37),u.D)
    remap_field(lookup['Lower aft deck above engine collar'],
        lambda n,d,t:n[1]>.99 and 4.29<d<4.32,
        u.VENT,u.D,True)
    # Its old pocket was hidden by the engine's intact collar and the core.
    # Raise this existing thick service deck, keeping its underside embedded
    # in the rear return/core; leave all engine geometry/UVs unchanged.
    for group in lookup['Lower aft deck above engine collar']['groups']:
        triangles = np.asarray(group['corners']).copy()
        triangles[:, :, 1] += .20
        group['corners'] = triangles
    remap_field(lookup['Lid | Aft lower return'],
        lambda n,d,t:.97<n[1]<.98 and 5.33<d<5.35,
        u.LONG_PANELS,u.PANEL)
    objects.extend(extra)


def main():
    assert shutil.disk_usage(ROOT).free > 3*1024**3
    v = json.loads((SOURCE/'validation.json').read_text('utf8'))
    assert u.digest(SOURCE/'geometry.json') == v['geometry_sha256']
    assert u.digest(SOURCE/'bw_pir_freighter_bf28.blend') == v['blend_sha256']
    registry = json.loads((ROOT/'assets/design/retained_models.json').read_text('utf8'))
    record = next(m for m in registry['models'] if m['model']=='bw_pir_freighter')['editable_scene']
    assert u.digest(ROOT/record['path']) == record['sha256'], 'Inspect manual source edits first'
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads((SOURCE/'geometry.json').read_text('utf8'))
    objects = data['objects']
    changed = sculpt_roof(objects)
    valley_uv(objects, changed)
    lower_relief(objects)
    data['triangles'] = sum(len(g['corners']) for o in objects for g in o['groups'])
    data['scope'] = 'Bactrian V roof from user markup; trimmed front foot; belly/stern relief and native panel256.'
    mesh.dump(OUT/'geometry.json', data)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json','cockpit_fit.json','user_flank_reference.png'):
        shutil.copyfile(SOURCE/name, OUT/name)
    shutil.copyfile(SOURCE.parent.parent/'references/user_bactrian_profile.png', OUT/'user_bactrian_profile.png')
    mesh.dump(OUT/'geometry_check.json', dict(triangles=data['triangles'],new_wells=u.CUTS,
        source_geometry_sha256=v['geometry_sha256'],source_blend_sha256=v['blend_sha256'],
        changed_roof_objects=changed,roof_profile=dict(z=[LEFT,VALLEY,RIGHT],top_y=5.8,valley_y=5.8-DEPTH),
        deformation='continuous piecewise affine; split all break planes before moving vertices'))
    mesh.dump(OUT/'uv_recipes.json',dict(policy='Preserve UV07 except deformed roof and selected belly/stern fields; native panel256 mechanics.',cuts=u.CUTS))
    u.native.OUT = OUT
    mesh.dump(OUT/'uv_distortion.json',u.native.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=data['triangles'],new_wells=len(u.CUTS),changed_roof=changed)))


if __name__ == '__main__':
    main()
