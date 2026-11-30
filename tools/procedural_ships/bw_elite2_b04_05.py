"""Narrow the B04/04 lower tier and bring the diagonal beam ends inward.

Offline geometry correction from the user's marked rear view. The upper wing
and beam head stay put. No remeshing, deleted ribs, material changes or install.
"""
import copy, math, shutil, sys
from pathlib import Path
import numpy as np
import bw_elite2_b04_04 as prev

d, f, b = prev.d, prev.f, prev.b
ROOT = prev.ROOT
OUT = prev.OUT.parent / 'b04_05'
REF = prev.REF.parent / 'elite2_b04_05'
ANIMATED, REVIEW, read = prev.ANIMATED, prev.REVIEW, prev.read
INWARD = .65
WING_ROOT, OLD_EDGE = 1.47, 5.43
SPAN_SCALE = (OLD_EDGE - INWARD - WING_ROOT) / (OLD_EDGE - WING_ROOT)
BAR_ANGLE = math.radians(24)


def wing_x(x):
    return np.sign(x) * (WING_ROOT + (np.abs(x) - WING_ROOT) * SPAN_SCALE)


def beam_shift(y):
    # Preserve the upright and its decorative elbow. Only the long diagonal
    # below the elbow changes slope; its entire lower foot translates rigidly.
    return INWARD * np.clip((-2.44 - y) / (4.76 - 2.44), 0., 1.)


def archive_inputs():
    assert shutil.disk_usage(ROOT).free > 2 * 1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    REF.mkdir(parents=True, exist_ok=True)
    refs = {}
    inputs = [('narrow_lower_tier.png', Path('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-dIyHDn.png')),
              ('review_open.cmp', prev.OUT / REVIEW), ('animated.cmp', prev.OUT / ANIMATED),
              ('geometry.json', prev.OUT / 'geometry.json'), ('manifest.json', prev.OUT / 'manifest.json')]
    for name, path in inputs:
        target = REF / name
        if target.exists():
            assert f.digest(target) == f.digest(path), ('Source changed; preserve edits', path)
        else:
            shutil.copyfile(path, target)
        refs[name] = dict(original=str(path), pinned=str(target), sha256=f.digest(target))
    d.dump(REF / 'sources.json', refs)
    return refs


def animate(nodes):
    old = prev.BAR_ANGLE
    try:
        prev.BAR_ANGLE = BAR_ANGLE
        return prev.animate(nodes)
    finally:
        prev.BAR_ANGLE = old


def build():
    refs = archive_inputs()
    if (OUT / 'manifest.json').exists():
        old = read(OUT / 'manifest.json')
        for key in ('export', 'animated_export'):
            assert f.digest(Path(old[key]['path'])) == old[key]['sha256'], 'Preserve user edits before rebuilding'
    source_manifest = read(REF / 'manifest.json')
    assert f.digest(REF / 'animated.cmp') == source_manifest['animated_export']['sha256']
    header, nodes = d.tree(REF / 'animated.cmp')
    _, edited = d.tree(REF / 'review_open.cmp')
    hp = d.hardpoints(edited)
    original_hp = copy.deepcopy(hp)
    data = read(REF / 'geometry.json')
    before = copy.deepcopy(data['objects'])
    new, changed, pylon_deltas = [], [], {}
    for ob in before:
        ob = copy.deepcopy(ob)
        is_wing = 'Lower_wide_ribbed_wing' in ob['name']
        is_bar = 'sidebar' in ob['owner']
        is_pylon = 'wingX02' in ob['owner'] and not is_wing
        if is_pylon:
            points = np.concatenate([np.asarray(g['corners'])[:, :, :3].reshape(-1, 3) for g in ob['groups']])
            center = (points[:, 0].min() + points[:, 0].max()) / 2
            delta = float(wing_x(center) - center)
            pylon_deltas[ob['owner']] = delta
        for group in ob['groups']:
            a = np.asarray(group['corners'], float)
            if is_wing:
                a[:, :, 0] = wing_x(a[:, :, 0])
            elif is_bar:
                a[:, :, 0] -= np.sign(a[:, :, 0]) * beam_shift(a[:, :, 1])
            elif is_pylon:
                a[:, :, 0] += delta
            group['corners'] = a
        if is_wing or is_bar:
            prev.recalc(ob['groups'])
        if is_wing or is_bar or is_pylon:
            changed.append(ob['name'])
        new.append(ob)
    # Preserve the user's exact HP offsets/orientations, carrying the two weapon
    # mounts rigidly with their unchanged square pylons. Lights/trails follow span.
    moved_hp = {}
    for name, point in hp.items():
        if 'wingX02' not in point['owner']:
            continue
        old_position = point['position'].copy()
        if name.lower() in ('hpweapon05', 'hpweapon06'):
            point['position'][0] += pylon_deltas[point['owner']]
        else:
            point['position'][0] = wing_x(point['position'][0])
        moved_hp[name] = dict(before=old_position, after=point['position'], owner=point['owner'])
    d.set_hardpoints(nodes, hp)
    phase = animate(nodes)
    world = {}
    for ob in new:
        world.setdefault(ob['owner'], []).extend(ob['groups'])
    animated = b.export(header, nodes, world, ('Sc_extend wing', 0), OUT / ANIMATED, animated=True)
    static = b.export(header, nodes, world, ('Sc_extend wing', 0), OUT / REVIEW)
    _, ns = d.tree(OUT / ANIMATED)
    flight = d.runtime(ns, 0)
    exported_hp = d.hardpoints(ns, ('Sc_extend wing', 0))
    assert len(exported_hp) == len(hp) == 57
    hp_error = 0.
    for name, point in hp.items():
        assert exported_hp[name]['owner'] == point['owner']
        for key in ('position', 'orientation'):
            hp_error = max(hp_error, float(np.max(abs(exported_hp[name][key] - point[key]))))
        assert np.array_equal(original_hp[name]['orientation'], point['orientation'])
    assert hp_error < 2e-6
    flat = {path.lower(): n.blob for path, n in f.mesh.walk(ns)}
    joints = d.aa.constructs(flat)
    channels = d.aa.channels(flat, joints)
    assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    names, local = f.component_map(ns), f.local_geometry(ns)
    parents = {j['name']: j['parent'] for j in joints}
    data['objects'] = new
    data['rig_objects'] = [dict(name=name, parent=parents.get(name), groups=local[file]) for file, name in names.items()]
    data['hardpoints'] = {k: {a: v for a, v in point.items() if a != 'leaves'} for k, point in exported_hp.items()}
    data['flight_transforms'] = flight
    data['frames'] = {str(frame): d.runtime(ns, abs(frame - 61) / 30) for frame in range(1, 122)}
    data['source_cmp_sha256'] = animated['sha256']
    data['sources'] = {str(Path(e['pinned'])): e['sha256'] for e in refs.values()}
    profile = prev.PROFILE.copy()
    profile[:, 1] -= beam_shift(profile[:, 0])
    outline = prev.OUTLINE.copy()
    outline[:, 0] = wing_x(outline[:, 0])
    pockets = [q.copy() for q in prev.POCKETS]
    for q in pockets:
        q[:, 0] = wing_x(q[:, 0])
    data.update(side_profile=profile, lower_outline=outline, lower_pockets=pockets,
                bar_angle_degrees=math.degrees(BAR_ANGLE), changed_objects=changed,
                lower_span_scale=SPAN_SCALE, lower_tip_inward=INWARD)
    mats = f.audit.material_table([d.MAT, d.ENV])
    for ob in new:
        if ob['name'] in changed:
            for g in ob['groups']:
                assert 'metal' not in (mats[g['material']]['name'] + mats[g['material']]['texture']).lower()
    d.dump(OUT / 'geometry.json', data)
    manifest = dict(revision='B04/05', stage='offline LOD0 visual prototype', sources=refs,
        export=static, animated_export=animated, triangles=sum(len(g['corners']) for ob in new for g in ob['groups']),
        original_objects_preserved=len(before)-len(changed), changed_objects=changed,
        hardpoints_total=57, hardpoints_unchanged=57-len(moved_hp), moved_hardpoints=moved_hp,
        hardpoint_max_error=hp_error, simultaneous_start=True, wing_keys=phase,
        fold_duration_seconds=2, upper_inward_travel=.85, bar_inward_degrees=math.degrees(BAR_ANGLE), lower_up_degrees=90,
        lower_span_scale=SPAN_SCALE, lower_tip_inward=INWARD,
        lower_pair_span_before=2*OLD_EDGE, lower_pair_span_after=2*(OLD_EDGE-INWARD),
        beam_uprights_preserved_above_y=-2.44, lower_contact_edge_length=1.17,
        pockets_per_wing_side=6, all_original_uv_coordinates_preserved=True,
        external_materials=[str(d.MAT), str(d.ENV)], shared_mat_sha256=f.digest(d.MAT),
        new_mat=False, installed=False, game_launched=False)
    d.dump(OUT / 'manifest.json', manifest)
    print('B04/05:', manifest['triangles'], 'triangles; lower pair span', manifest['lower_pair_span_before'], '->', manifest['lower_pair_span_after'], flush=True)


def check_export():
    m, data, old = read(OUT / 'manifest.json'), read(OUT / 'geometry.json'), read(REF / 'geometry.json')
    new = {o['name']: o for o in data['objects']}
    unchanged = [o for o in old['objects'] if o['name'] not in data['changed_objects']]
    assert len(unchanged) == 34 and all(new[o['name']] == o for o in unchanged)
    for ob in old['objects']:
        for source, target in zip(ob['groups'], new[ob['name']]['groups']):
            assert source['material'] == target['material']
            a, c = np.asarray(source['corners']), np.asarray(target['corners'])
            assert a.shape == c.shape and np.array_equal(a[:, :, 6:], c[:, :, 6:])
            if 'sidebar' in ob['owner']:
                mask = a[:, :, 1] >= -2.44
                assert np.array_equal(a[:, :, :3][mask], c[:, :, :3][mask])
    for key in ('export', 'animated_export'):
        assert f.digest(Path(m[key]['path'])) == m[key]['sha256']
    _, ns = d.tree(OUT / ANIMATED)
    actual, expected = d.world(ns, ('Sc_extend wing', 0)), {}
    for ob in data['objects']:
        for g in ob['groups']:
            g['corners'] = np.array(g['corners'])
        expected.setdefault(ob['owner'], []).extend(ob['groups'])
    error = 0.
    for name, groups in actual.items():
        want = {g['material']: g['corners'] for g in f.merge(expected[name])}
        for g in f.merge(groups):
            assert g['corners'].shape == want[g['material']].shape
            error = max(error, float(np.max(abs(g['corners'] - want[g['material']]))))
    assert error < 2e-6
    _, static_nodes = d.tree(OUT / REVIEW)
    static_hp = d.hardpoints(static_nodes)
    animated_hp = d.hardpoints(ns, ('Sc_extend wing', 0))
    assert set(static_hp) == set(animated_hp)
    static_hp_error = 0.
    for name, point in animated_hp.items():
        assert static_hp[name]['owner'] == point['owner']
        for key in ('position', 'orientation'):
            static_hp_error = max(static_hp_error, float(np.max(abs(static_hp[name][key] - point[key]))))
    assert static_hp_error < 2e-6
    flight, first, launch = d.runtime(ns, 0), d.runtime(ns, 1/30), d.runtime(ns, 7, 'Sc_launch extend')
    all_move = all(any(np.max(abs(first[n.lower()][i]-flight[n.lower()][i])) > 1e-6 for i in (0, 1)) for n in m['wing_keys'])
    assert all_move
    launch_error = max(float(np.max(abs(launch[n][i]-flight[n][i]))) for n in flight for i in (0, 1))
    assert launch_error < 1e-6
    _, original = d.tree(REF / 'animated.cmp')
    def cargo(nodes):
        return {p.lower(): n.blob for p, n in f.mesh.walk(nodes) if '/animation/' in p.lower() and 'baydoor' in p.lower()}
    assert cargo(original) == cargo(ns)
    assert f.digest(d.MAT) == m['shared_mat_sha256']
    report = dict(cmp_sha256=m['animated_export']['sha256'], unchanged_objects_exactly_preserved=len(unchanged),
        whole_export_max_geometry_normal_uv_error=error, all_original_uv_coordinates_preserved=True,
        all_six_joints_move_at_first_sample=all_move, reverse_launch_end_matches_flight_error=launch_error,
        cargo_channels_preserved=True, shared_mat_unchanged=True,
        static_review_matches_animated_hp_error=static_hp_error,
        hardpoints_unchanged=m['hardpoints_unchanged'], lower_wing_hardpoints_moved_with_geometry=m['moved_hardpoints'])
    d.dump(OUT / 'export_validation.json', report)
    print('EXPORT CHECK: exact UVs and 34 objects; max error', error, flush=True)


if __name__ == '__main__':
    check_export() if '--check' in sys.argv else build()
