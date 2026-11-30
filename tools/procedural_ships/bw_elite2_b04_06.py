"""Earlier beam follow-through; retain the accepted B04/05 shape and HPs."""
import copy, math, shutil, struct, sys
from pathlib import Path
import numpy as np
import bw_elite2_b04_05 as prev

d, f, b = prev.d, prev.f, prev.b
ROOT = prev.ROOT
OUT = prev.OUT.parent / 'b04_06'
REF = prev.REF.parent / 'elite2_b04_06'
ANIMATED, REVIEW, read = prev.ANIMATED, prev.REVIEW, prev.read
BAR_ANGLE = prev.BAR_ANGLE


def progress(u):
    # Keep the short initial release of the full-chord joint, then catch the
    # lower wing promptly. Both parts still start moving at t=0.
    early = .04*u + .96*u**1.8
    follow = .35*u + .65*u**.75
    s = max(0., min(1., (u-.14)/.08))
    s = s*s*(3-2*s)
    return early*(1-s) + follow*s


def animate(nodes):
    scripts = f.mesh.child(f.mesh.child(nodes[0], 'Animation'), 'Script')
    keys = [[2*u, BAR_ANGLE*progress(u)] for u in np.linspace(0, 1, 81)]
    changed = []
    for script in scripts.children:
        if script.name.lower() not in ('sc_extend wing', 'sc_launch extend'):
            continue
        for joint in script.children:
            name = f.mesh.string(f.mesh.child(joint, 'Child name').blob)
            if 'sidebar' not in name:
                continue
            values = ([[0, keys[-1][1]]] + [[7-t, v] for t, v in reversed(keys)]) if script.name.lower() == 'sc_launch extend' else keys
            channel = f.mesh.child(joint, 'Channel')
            f.mesh.child(channel, 'Header').blob = struct.pack('<IfI', len(values), -1, 1)
            f.mesh.child(channel, 'Frames').blob = np.array(values, '<f4').tobytes()
            changed.append(script.name + '/' + name)
    assert len(changed) == 4
    return keys, changed


def build():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True); REF.mkdir(parents=True, exist_ok=True)
    refs = {}
    for name, source in [('review_open.cmp', prev.OUT/REVIEW), ('animated.cmp', prev.OUT/ANIMATED),
                         ('geometry.json', prev.OUT/'geometry.json'), ('manifest.json', prev.OUT/'manifest.json')]:
        dest = REF/name
        if dest.exists():
            assert f.digest(source) == f.digest(dest), ('Source changed', source)
        else:
            shutil.copyfile(source, dest)
        refs[name] = dict(original=str(source), pinned=str(dest), sha256=f.digest(dest))
    d.dump(REF/'sources.json', refs)
    if (OUT/'manifest.json').exists():
        old = read(OUT/'manifest.json')
        for key in ('export', 'animated_export'):
            assert f.digest(Path(old[key]['path'])) == old[key]['sha256'], 'Preserve manual edits first'
    header, nodes = d.tree(REF/'animated.cmp')
    _, review = d.tree(REF/'review_open.cmp')
    hp = d.hardpoints(review); d.set_hardpoints(nodes, hp)
    keys, changed = animate(nodes)
    data = read(REF/'geometry.json'); world = {}
    for ob in data['objects']:
        for g in ob['groups']:
            g['corners'] = np.asarray(g['corners'], float)
        world.setdefault(ob['owner'], []).extend(ob['groups'])
    animated = b.export(header, nodes, world, ('Sc_extend wing', 0), OUT/ANIMATED, animated=True)
    static = b.export(header, nodes, world, ('Sc_extend wing', 0), OUT/REVIEW)
    _, ns = d.tree(OUT/ANIMATED)
    flat = {path.lower(): node.blob for path, node in f.mesh.walk(ns)}
    joints = d.aa.constructs(flat); channels = d.aa.channels(flat, joints)
    assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    names, local = f.component_map(ns), f.local_geometry(ns)
    parents = {j['name']: j['parent'] for j in joints}
    data['rig_objects'] = [dict(name=n, parent=parents.get(n), groups=local[file]) for file,n in names.items()]
    h = d.hardpoints(ns, ('Sc_extend wing', 0)); error = 0.
    assert set(h) == set(hp) and len(h) == 57
    for name, point in hp.items():
        assert point['owner'] == h[name]['owner']
        for key in ('position', 'orientation'):
            error = max(error, float(np.max(abs(point[key]-h[name][key]))))
    assert error < 2e-6
    data['hardpoints'] = {k:{a:v for a,v in point.items() if a!='leaves'} for k,point in h.items()}
    data['flight_transforms'] = d.runtime(ns, 0)
    data['frames'] = {str(frame):d.runtime(ns, abs(frame-61)/30) for frame in range(1,122)}
    data['source_cmp_sha256'] = animated['sha256']
    data['sources'] = {e['pinned']:e['sha256'] for e in refs.values()}
    data['changed_objects'] = []
    d.dump(OUT/'geometry.json', data)
    d.dump(OUT/'manifest.json', dict(revision='B04/06', stage='offline animation timing correction',
        accepted_shape='B04/05', sources=refs, export=static, animated_export=animated,
        triangles=sum(len(g['corners']) for ob in data['objects'] for g in ob['groups']),
        objects_geometry_uv_material_preserved=len(data['objects']), hardpoints_preserved=57,
        hardpoint_max_error=error, changed_animation_channels=changed,
        bar_keys=keys, bar_inward_degrees=math.degrees(BAR_ANGLE), lower_up_degrees=90,
        duration_seconds=2, progress_formula='mix(old, lower, smoothstep(.14,.22,u))',
        previous_progress_formula='.04*u + .96*u**1.8',
        shared_mat_sha256=f.digest(d.MAT), new_mat=False, installed=False, game_launched=False))
    print('B04/06: only four beam animation channels changed; 40 objects and 57 HP retained', flush=True)


def check():
    data, old, m = read(OUT/'geometry.json'), read(REF/'geometry.json'), read(OUT/'manifest.json')
    assert data['objects'] == old['objects']
    _, ns = d.tree(OUT/ANIMATED); _, before = d.tree(REF/'animated.cmp')
    def unaffected(nodes):
        result = {}
        scripts = f.mesh.child(f.mesh.child(nodes[0], 'Animation'), 'Script')
        for script in scripts.children:
            for joint in script.children:
                child = f.mesh.string(f.mesh.child(joint, 'Child name').blob)
                if 'sidebar' in child:
                    continue
                result[script.name+'/'+child] = {path:n.blob for path,n in f.mesh.walk([joint])}
        return result
    assert unaffected(ns) == unaffected(before)
    for time in (0,2):
        old_pose, new_pose = d.runtime(before,time), d.runtime(ns,time)
        assert max(float(np.max(abs(new_pose[n][i]-old_pose[n][i]))) for n in old_pose for i in (0,1)) < 1e-6
    for time in (0,.1,.5,1,1.5,2):
        a, c = d.runtime(ns,time), d.runtime(ns,7-time,'Sc_launch extend')
        assert max(float(np.max(abs(a[n][i]-c[n][i]))) for n in a for i in (0,1)) < 2e-6
    assert f.digest(d.MAT) == m['shared_mat_sha256']
    for key in ('export','animated_export'):
        assert f.digest(Path(m[key]['path'])) == m[key]['sha256']
    report = dict(cmp_sha256=m['animated_export']['sha256'], all_40_authoring_objects_exact=True,
        other_animation_channels_byte_identical=True, start_and_end_poses_preserved=True,
        launch_reverse_verified=True, hardpoints_preserved=57, shared_mat_unchanged=True)
    d.dump(OUT/'export_validation.json', report)
    print('EXPORT CHECK:', report, flush=True)


if __name__ == '__main__':
    check() if '--check' in sys.argv else build()
