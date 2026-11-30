"""Start with UV11; edit geometry only. No UV12 or UV10 texture transfer.

Unchanged objects are copied verbatim. Existing arch, prow and engine vertices
move with their ORIGINAL UV11 corner attributes. Recut lower wings inherit the
UV11 charts (including its tip motif), with no new atlas composition.
"""
import copy
import json
import shutil
import numpy as np
import bw_elite_b04_uv_11 as base
import bw_elite_b04_uv_12 as geo

b, f = base.b, base.f
P, D, W, A, WP = base.P, base.D, base.W, base.A, base.WP
OUT = base.OUT.parent / 'b04_uv_12' / 'uv11_geometry_only'
intersections = base.intersections


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def stronger_arch(obj):
    # Invert the UV11 crown deformation, then apply UV12's stronger bevel.
    # Do not import an older mesh or any of its attributes.
    for g in obj['groups']:
        a = np.array(g['corners'])
        x, t = a[:, :, 0].copy(), np.clip((a[:, :, 1] - .27) / 1.09, 0, 1)
        a[:, :, 0] = np.sign(x) * (1.67 + (abs(x) - 1.67) / (1 - .30*t) * (1 - .66*t))
        for tri in a:
            base.recalc(tri)
        g['corners'] = a


def exhaust(obj, target):
    """Move the original five native octagonal rings; preserve every UV corner."""
    points = np.unique(np.concatenate([np.array(g['corners']).reshape(-1, 8)[:, :3]
                                       for g in obj['groups']]), axis=0)
    clusters = []
    for p in sorted(points, key=lambda p: p[2]):
        if not clusters or p[2] - clusters[-1][-1][2] > .01:
            clusters.append([])
        clusters[-1].append(p)
    assert [len(c) for c in clusters] == [8]*5
    start = target['station']
    depth = 1.15 if target['part'] == 'Upper' else .95
    ring, mouth, inner = [np.array(target[k]) for k in ('base', 'mouth', 'inside')]
    center = (ring.min(0) + ring.max(0))*.5
    throat = center + (inner-center)*.94
    # The second original outer ring becomes the outer mouth, and the original
    # inner ring remains the inner lip. The narrow connector lies on the casing.
    targets = [(ring, start), (ring + (mouth-ring)*(.10/depth), start+.10),
               (throat, start+depth*.43), (mouth, start+depth), (inner, start+depth)]
    mapping = {}
    for old, (new, z) in zip(clusters, targets):
        old = np.array(old)
        idx = np.argsort(np.arctan2(old[:, 1]-center[1], old[:, 0]-center[0]))
        old = old[idx]
        idx = np.argsort(np.arctan2(new[:, 1]-center[1], new[:, 0]-center[0]))
        new = new[idx]
        # Homologous contour corners. Original rings and target are both CCW.
        for p, q in zip(old, new):
            mapping[tuple(p)] = [*q, z]
    for g in obj['groups']:
        a = np.array(g['corners'])
        for tri in a:
            for corner in tri:
                corner[:3] = mapping[tuple(corner[:3])]
            base.recalc(tri)
        g['corners'] = a


def lower_chart(tri):
    """UV11's existing chart, evaluated at inserted geometry corners."""
    x, y, z = tri[:, :3].T
    if abs(tri[0, 4]) > .75:
        return np.c_[.04+(z+2.38)*.145, .06+(5.17-abs(x))*.145]
    along = z if abs(tri[0, 3]) > abs(tri[0, 5]) else abs(x)
    return np.c_[.42+along*.13, .90+(y+5.25)*.15]


def validate_source_charts(obj):
    errors = []
    for g in obj['groups']:
        for t in np.array(g['corners']):
            expected = lower_chart(t)
            if abs(t[0, 4]) > .75 and g['material'] not in (D, b.D) and abs(t[:, 0]).min() >= 4.61-1e-7:
                expected = np.c_[.038+(abs(t[:, 0])-4.61)/.56*.178, .142+(t[:, 2]+1.04)/1.12*.219]
            errors.append(float(np.max(abs(t[:, 6:8]-expected))))
    assert max(errors) < 2e-6, max(errors)
    return max(errors)


def same_uv(a, c):
    assert [g['material'] for g in a['groups']] == [g['material'] for g in c['groups']], a['name']
    for x, y in zip(a['groups'], c['groups']):
        assert np.array_equal(np.array(x['corners'])[:, :, 6:8], np.array(y['corners'])[:, :, 6:8]), a['name']


def main():
    assert shutil.disk_usage(b.ROOT).free > 2*1024**3
    OUT.mkdir(exist_ok=True)
    source = read(base.OUT/'geometry.json')
    data = copy.deepcopy(source)
    originals = {o['name']: o for o in source['objects']}
    targets = read(geo.OUT/'exhaust_sections.json')
    if isinstance(targets, dict):
        targets = targets.get('sections', targets.get('exhausts', targets))
    changed = []
    for o in data['objects']:
        if 'Short_B04_arch' in o['name']:
            stronger_arch(o)
        elif 'Compact_lower_gondola' in o['name']:
            geo.gondola_wedge(o)
        elif 'Native_BW_exhaust_transition' in o['name']:
            exhaust(o, next(t for t in targets if o['name'].startswith(t['part'])))
        else:
            continue
        same_uv(originals[o['name']], o)
        changed.append(o['name'])

    # Only topology that really changed is re-cut. Its texture functions are
    # checked against UV11, not fitted from UV10 or the rejected UV12 mapping.
    chart_proof = {o['name']: validate_source_charts(o) for o in source['objects']
                   if 'Lower_compact_stepped_blade' in o['name']}
    data['objects'] = [o for o in data['objects'] if 'Lower_compact_stepped_blade' not in o['name']]
    b.OBJECTS.clear()
    geo.new_lower_wings()  # Geometry constructor only; never geo.wing_uv().
    for o in b.OBJECTS:
        for g in o['groups']:
            for tri in g['corners']:
                tri[:, 6:8] = lower_chart(tri)
        base.patch_tip(o)
    data['objects'] += copy.deepcopy(b.OBJECTS)

    # Retain the original square pads and their UV; only refit their heights.
    data['objects'] = [o for o in data['objects'] if o['name'] not in ('Square_pylon_HpWeapon05', 'Square_pylon_HpWeapon06')]
    b.OBJECTS.clear(); base.prev.prev.PROOF.clear()
    for side, label, num in [(-1, 'port', '05'), (1, 'star', '06')]:
        base.prev.prev.pad(data, 'HpWeapon'+num, 'bw_'+label+'_wingX02_lod1', 1, 1, [side*3.45, -.50], .25)
    for fitted in b.OBJECTS:
        original = copy.deepcopy(originals[fitted['name']])
        assert [len(g['corners']) for g in original['groups']] == [len(g['corners']) for g in fitted['groups']]
        for og, fg in zip(original['groups'], fitted['groups']):
            assert og['material'] == fg['material']
            a = np.array(og['corners']); a[:, :, :6] = np.array(fg['corners'])[:, :, :6]; og['corners'] = a
        same_uv(originals[original['name']], original)
        data['objects'].append(original); changed.append(original['name'])

    exact = [o['name'] for o in data['objects'] if o['name'] not in changed and o['name'] in originals
             and o == originals[o['name']]]
    world = {}
    for o in data['objects']:
        for g in o['groups']:
            world.setdefault(o['owner'], []).append(dict(g, corners=np.array(g['corners'])))
    world = {k: f.merge(v) for k, v in world.items()}
    header, nodes = f.mesh.read_tree(base.prev.oldrig.old.shape.PINNED.read_bytes())
    data['sources'][str(base.OUT/'geometry.json')] = f.digest(base.OUT/'geometry.json')
    data['sources'][str(geo.OUT/'exhaust_sections.json')] = f.digest(geo.OUT/'exhaust_sections.json')
    old_out = base.prev.OUT
    base.prev.OUT = OUT
    animated = base.prev.rig(header, nodes, world)
    base.prev.OUT = old_out
    manifest = read(base.OUT/'manifest.json')
    manifest.update(revision='UV11 base with UV12 geometry only', sources=data['sources'],
                    total_triangles=sum(len(g['corners']) for groups in world.values() for g in groups),
                    export=b.export(header, nodes, world, ('Sc_extend wing', 0), OUT/'bw_pir_elite_b04_review_open.cmp'),
                    animated_export=animated,
                    authored_changes=['UV11 is the sole material/UV source', 'Edit arch/prow/nozzle vertices with original corner UVs',
                                      'Recut lower wings with the UV11 charts; preserve their tip motif', 'No new UV composition'])
    shutil.copyfile(base.OUT/'b04_review_palette.mat', OUT/'b04_review_palette.mat')
    manifest['external_prototype_palette']['path'] = str(OUT/'b04_review_palette.mat')
    fit = [r for r in read(base.OUT/'pylon_fit.json') if r['name'] not in ('HpWeapon05', 'HpWeapon06')] + base.prev.prev.PROOF
    manifest['square_mounts'] = fit
    b.dump(OUT/'geometry.json', data); b.dump(OUT/'manifest.json', manifest); b.dump(OUT/'pylon_fit.json', fit)
    b.dump(OUT/'uv11_preservation.json', dict(source=str(base.OUT/'geometry.json'), source_sha256=f.digest(base.OUT/'geometry.json'),
        exact_objects=exact, position_edits_with_identical_materials_and_corner_uv=changed,
        recut_lower_wings=dict(source_chart_max_errors=chart_proof, method='UV11 original affine charts and tip patch evaluated at inserted corners'),
        forbidden_uv_sources=['UV10 charts', 'UV12 charts', 'uv_rollback charts'],
        material_palette_identical=f.digest(base.OUT/'b04_review_palette.mat')==f.digest(OUT/'b04_review_palette.mat')))
    print('UV11 base:', manifest['total_triangles'], 'triangles;', len(exact), 'exact objects;', len(changed), 'geometry edits with exact UVs')


if __name__ == '__main__':
    main()
