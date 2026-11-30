"""Repair ELITE2's unanimated dock pose without changing its flight motion.

Offline CMP patch only. The current installed model, including the user's gun
limits, is authoritative. No DATA, Pythonlancer, SUR or material writes.
"""
import copy
import json
import secrets
import shutil
import struct
from pathlib import Path

import numpy as np
import bw_elite_final as d
from rh_pir_elite_build import salt_tree
from archive_authoring_controls import extract

f = d.f
NAME = 'bw_pir_vheavy_fighter'
RELEASE = d.ROOT / 'out/ship_design/bw_family/vheavy_fighter' / NAME
OUT = RELEASE / 'base_pose'
SOURCE = d.GAME / 'DATA/ships/border_world' / NAME / (NAME + '.cmp')
SOURCE_SHA = 'efaae874def7f31aaa7a3e1a4849e059cec9ad01771e438515f403ab6a7cb5bc'
BARS = {'bw_port_sidebar_lod1', 'bw_star_sidebar_lod1'}


def leaves(nodes):
    return {p: n.blob for p, n in f.mesh.walk(nodes) if not n.children}


def parsed(nodes):
    flat = {p.lower(): n.blob for p, n in f.mesh.walk(nodes)}
    joints = d.aa.constructs(flat)
    return joints, d.aa.channels(flat, joints)


def patch(nodes):
    joints, channels = parsed(nodes)
    angles = {c['child']: c['last'][0] for c in channels
              if c['script'] == 'sc_extend wing' and c['child'] in BARS}
    assert set(angles) == BARS
    assert all(abs(np.degrees(v) - 24) < 1e-4 for v in angles.values())
    cons = f.mesh.child(f.mesh.child(nodes[0], 'Cmpnd'), 'Cons')
    leaf = f.mesh.child(cons, 'Rev')
    data = bytearray(leaf.blob)
    changed = []
    for at in range(0, len(data), 208):
        child = f.mesh.string(data[at+64:at+128])
        if child not in BARS:
            continue
        values = np.frombuffer(data, '<f4', 20, at+128).copy()
        angle = angles[child]
        assert np.allclose(values[18:20], [0, angle], atol=1e-7), 'Already rebased or unexpected input'
        axis = values[15:18].astype(float)
        axis /= np.linalg.norm(axis)
        rotation = d.aa.quat_rotation([np.cos(angle/2), *(axis*np.sin(angle/2))])
        values[6:15] = (rotation @ values[6:15].reshape(3, 3)).ravel()
        values[18:20] -= angle
        data[at+128:at+208] = values.tobytes()
        changed.append(child)
    assert set(changed) == BARS
    leaf.blob = bytes(data)
    scripts = f.mesh.child(f.mesh.child(nodes[0], 'Animation'), 'Script')
    changed_channels = []
    for script in scripts.children:
        for joint in script.children:
            child = f.mesh.string(f.mesh.child(joint, 'Child name').blob)
            if child not in BARS:
                continue
            assert script.name.lower() in ('sc_extend wing', 'sc_launch extend')
            channel = f.mesh.child(joint, 'Channel')
            count, interval, kind = struct.unpack('<IfI', f.mesh.child(channel, 'Header').blob)
            assert interval < 0 and kind == 1
            frames = f.mesh.child(channel, 'Frames')
            values = np.frombuffer(frames.blob, '<f4').copy().reshape(count, 2)
            values[:, 1] -= angles[child]
            frames.blob = values.tobytes()
            changed_channels.append((script.name, child))
    assert len(changed_channels) == 4
    return angles


def undo_salt(nodes, mapping):
    result = copy.deepcopy(nodes)
    reverse = {v: k for k, v in mapping.items()}
    crcs = {f.mesh.crc(v): f.mesh.crc(k) for k, v in mapping.items() if k.endswith('.vms')}
    for path, node in f.mesh.walk(result):
        if path.lower().endswith(('/vmeshref', '/vwiredata')):
            raw = bytearray(node.blob)
            struct.pack_into('<I', raw, 4, crcs[struct.unpack_from('<I', raw, 4)[0]])
            node.blob = bytes(raw)
        if node.name.lower() == 'file name':
            old = f.mesh.string(node.blob)
            if old in reverse:
                node.blob = reverse[old].encode() + b'\0'
    def rename(items):
        for node in items:
            node.name = reverse.get(node.name, node.name)
            if node.children:
                rename(node.children)
    rename(result)
    return result


def pose_error(a, b, only=None):
    assert a.keys() == b.keys()
    return max(float(np.max(np.abs(a[n][i]-b[n][i])))
               for n in a if only is None or n in only for i in (0, 1))


def validate(before, after, mapping):
    expected = copy.deepcopy(before)
    patch(expected)
    normalized = undo_salt(after, mapping)
    assert leaves(normalized) == leaves(expected), 'Unexpected UTF change'
    old, new = leaves(before), leaves(normalized)
    changed = [p for p in old if old[p] != new[p]]
    assert len(changed) == 5
    assert sum('/Cmpnd/Cons/Rev' in p for p in changed) == 1
    assert sum(p.endswith('/Frames') for p in changed) == 4
    joints, channels = parsed(after)
    joint_map = {j['name']: j for j in joints}
    assert all(c['finite'] and c['bound_joint'] and c['native_size_valid']
               and c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    for c in channels:
        if c['child'] in BARS:
            lo, hi = joint_map[c['child']]['limits']
            assert min(c['minimum']) >= lo and max(c['maximum']) <= hi
            assert c['parent'] == c['child'].replace('_sidebar_', '_wingX01_')
    maximum = 0.
    samples = 0
    for script, end in [('Sc_extend wing', 2.), ('Sc_launch extend', 7.)]:
        times = set(np.linspace(0, end, 241))
        times.update(t for c in channels if c['script'] == script.lower() for t in c['times'])
        for t in sorted(times):
            maximum = max(maximum, pose_error(d.runtime(before, t, script), d.runtime(after, t, script)))
            samples += 1
    assert maximum < 1e-6, maximum
    rest = d.runtime(after, 0, '__no_playback__')
    folded = d.runtime(after, 2)
    rest_error = pose_error(rest, folded)
    assert rest_error < 1e-7, rest_error
    assert pose_error(rest, d.runtime(after, 0, 'Sc_launch extend')) < 1e-7
    unaffected = set(rest) - BARS
    assert pose_error(rest, d.runtime(before, 0, '__no_playback__'), unaffected) == 0
    for script in {c['script'] for c in channels} - {'sc_extend wing', 'sc_launch extend'}:
        end = max(c['duration'] for c in channels if c['script'] == script)
        for t in np.linspace(0, end, 21):
            assert pose_error(d.runtime(before, t, script), d.runtime(after, t, script), unaffected) == 0
    hp_a = d.hardpoints(before, ('Sc_extend wing', 0))
    hp_b = d.hardpoints(after, ('Sc_extend wing', 0))
    assert len(hp_a) == len(hp_b) == 57
    for name, hp in hp_a.items():
        assert hp['leaves'] == hp_b[name]['leaves']
        assert hp['owner'] == hp_b[name]['owner']
        assert np.array_equal(hp['position'], hp_b[name]['position'])
        assert np.array_equal(hp['orientation'], hp_b[name]['orientation'])
    lods = []
    for level in range(3):
        geom = f.local_geometry(after, level)
        lods.append(sum(len(g['corners']) for groups in geom.values() for g in groups))
    assert lods == [12632, 4298, 526], lods
    return dict(changed_utf_leaves=changed, only_two_rev_bases_limits_and_four_frame_streams=True,
                geometry_normals_uv_all_lods_wire_hp_byte_exact=True,
                hardpoints=57, wing_gun_limits_preserved='15 inward / 60 outward',
                lod_triangles=lods, sampled_motion_poses=samples,
                flight_fold_launch_max_matrix_error=maximum, native_rest_vs_folded_max_error=rest_error,
                native_rest_equals_launch_start=True, other_scripts_and_bindings_preserved=True)


def main():
    assert shutil.disk_usage(d.ROOT).free > 2*1024**3
    assert f.digest(SOURCE) == SOURCE_SHA, 'Live model changed; reconcile edits first'
    protected_paths = [p for p in SOURCE.parent.iterdir() if p.is_file()]
    protected_paths += [d.MAT, d.ENV, d.GAME/'DATA/SHIPS/shiparch.ini']
    py_source = d.GAME/'Assets/Pythonlancer/assets/ships/border_world'/NAME
    protected_paths += [p for p in py_source.iterdir() if p.is_file()]
    protected = {str(p): f.digest(p) for p in protected_paths}
    OUT.mkdir(parents=True, exist_ok=True)
    header, before = d.tree(SOURCE)
    after = copy.deepcopy(before)
    angles = patch(after)
    salt = secrets.token_hex(6)
    mapping = salt_tree(after, salt)
    target = OUT/(NAME+'.cmp')
    target.write_bytes(f.mesh.write_tree(header, after))
    _, after = d.tree(target)
    checks = validate(before, after, mapping)
    d.dump(OUT/'authoring_controls.json', extract(target))
    # Compact transforms, no duplicate geometry dump. Blender uses the retained
    # editable scene; the exported bytes are the native pose authority.
    frames = {}
    for frame in range(1, 222):
        t = 2*(61-frame)/60 if frame <= 61 else 2*(frame-61)/60 if frame <= 121 else 2*(181-frame)/60 if frame <= 181 else 0
        pose = d.runtime(after, t)
        if frame > 181:
            u = (frame-181)/20 if frame <= 201 else (221-frame)/20
            bay = d.runtime(after, u*3.33333349, 'Sc_open baydoor')
            for name in pose:
                if name.startswith('baydoor'):
                    pose[name] = bay[name]
        frames[str(frame)] = pose
    d.dump(OUT/'poses.json', dict(before_rest=d.runtime(before, 0, '__no_playback__'),
        rest=d.runtime(after, 0, '__no_playback__'), frames=frames))
    assert {p: f.digest(Path(p)) for p in protected} == protected
    report = dict(model=NAME, source=dict(path=str(SOURCE), sha256=SOURCE_SHA),
        output=dict(path=str(target), sha256=f.digest(target), bytes=target.stat().st_size),
        export_salt=salt, private_resource_mapping=mapping,
        rest_rebase_degrees={k: float(np.degrees(v)) for k, v in angles.items()},
        old_channel_range_degrees=[0, 24], new_channel_range_degrees=[-24, 0],
        checks=checks, protected=protected, protected_files_unchanged=True,
        installed=False, game_launched=False, DATA_written=False, pythonlancer_written=False,
        sur_required=False, new_materials=0)
    d.dump(OUT/'manifest.json', report)
    print(json.dumps(dict(output=str(target), sha256=report['output']['sha256'], checks=checks), indent=2))


if __name__ == '__main__':
    main()
