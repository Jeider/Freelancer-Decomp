"""Seat the real Higa on the Kaitlyn skeleton. Arms rotate onto the joints.

Pauldron plates are not pulled onto the arm axis.
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
from blender_workspace import configure
import higa_rig

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/skeleton/higa_real_skeleton.blend'
OUT = ROOT / 'out/character_rounding/higa/ku_higa_body'


def smooth(a, b, v):
    t = np.clip((v - a) / max(b - a, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)


def neighbors_of(mesh):
    neighbors = [[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    return neighbors


def flood(seeds, neighbors, block):
    seen = set()
    stack = [int(i) for i in seeds]
    while stack:
        i = stack.pop()
        if i in seen or block[i]:
            continue
        seen.add(i)
        stack.extend(neighbors[i])
    return seen


def rot_between(a, b):
    a = a / max(np.linalg.norm(a), 1e-8)
    b = b / max(np.linalg.norm(b), 1e-8)
    v = np.cross(a, b)
    c = float(np.clip(np.dot(a, b), -1, 1))
    s = float(np.linalg.norm(v))
    if s < 1e-8:
        return np.eye(3) if c > 0 else np.diag([1, -1, -1])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * ((1 - c) / (s * s))


def map_segment(points, src_a, src_b, dst_a, dst_b):
    src = src_b - src_a
    dst = dst_b - dst_a
    src_len = max(float(np.linalg.norm(src)), 1e-6)
    dst_len = max(float(np.linalg.norm(dst)), 1e-6)
    src_dir = src / src_len
    dst_dir = dst / dst_len
    t = ((points - src_a) @ src_dir) / src_len
    center = src_a + (t[:, None] * src_len) * src_dir
    offset = points - center
    rot = rot_between(src_dir, dst_dir)
    placed = dst_a + (np.clip(t, 0, 1)[:, None] * dst_len) * dst_dir + offset @ rot.T
    return placed, t


def retarget(pts, mask, src_chain, dst_chain):
    ids = np.flatnonzero(mask)
    if len(ids) < 20:
        return
    placed = np.zeros((len(ids), 3))
    weight = np.zeros(len(ids))
    for i in range(len(src_chain) - 1):
        seg, t = map_segment(pts[ids], src_chain[i], src_chain[i + 1], dst_chain[i], dst_chain[i + 1])
        w = np.clip(1 - np.abs(t - 0.5) * 1.2, 0.05, 1)
        # Prefer the segment the vertex actually lies on.
        w *= ((t > -0.15) & (t < 1.15)).astype(np.float32)
        placed += seg * w[:, None]
        weight += w
    good = weight > 1e-6
    pts[ids[good]] = placed[good] / weight[good, None]


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    OUT.mkdir(parents=True, exist_ok=True)
    body = bpy.data.objects['Higa']
    for mod in list(body.modifiers):
        if mod.type == 'ARMATURE':
            body.modifiers.remove(mod)
    mesh = body.data
    pts = np.array([v.co[:] for v in mesh.vertices])
    skeleton, joints = higa_rig.load_skeleton()
    j = {name: np.array(joints[name]) for name in joints}
    z = pts[:, 2]
    src_z = np.array([0.0, 0.56, 1.07, 1.30, 1.507, 1.532, float(z.max())])
    dst_z = np.array([0.0, float(j['RLowLeg'][2]), float(j['RThigh'][2]), float(j['UpperTorso'][2]),
                      float(j['RUpArm'][2]), float(j['Body_Neck'][2]), float(j['Body_Neck'][2]) + 0.06])
    for i in range(1, len(dst_z)):
        if dst_z[i] <= dst_z[i - 1] + 0.01:
            dst_z[i] = dst_z[i - 1] + 0.015
    pts[:, 2] = np.interp(z, src_z, dst_z)
    print('z', np.round(src_z, 3), '->', np.round(dst_z, 3))

    original = pts.copy()
    for sign, side in ((1.0, 'R'), (-1.0, 'L')):
        member = (np.sign(pts[:, 0]) == sign) & (
            ((np.abs(pts[:, 0]) > 0.20) & (pts[:, 2] > 1.22)) | (np.abs(pts[:, 0]) > 0.42))
        arm = pts[member & (pts[:, 2] > 1.25)]
        line = []
        for x0 in np.linspace(0.22, float(np.percentile(np.abs(arm[:, 0]), 98)), 12):
            sl = arm[np.abs(np.abs(arm[:, 0]) - x0) < 0.03]
            if len(sl) < 6:
                continue
            line.append([float(np.median(sl[:, 0])), float(np.median(sl[:, 1])), float(np.median(sl[:, 2]))])
        line = np.array(line)
        src_shoulder, src_elbow, src_hand = line[0], line[int(len(line) * 0.45)], line[-1]
        dst_shoulder, dst_elbow, dst_hand = j[side + 'UpArm'], j[side + 'LowArm'], j[side + 'Hand']
        upper = member & (np.abs(pts[:, 0]) <= abs(src_elbow[0]))
        lower = member & (np.abs(pts[:, 0]) > abs(src_elbow[0]))
        pts[upper] = dst_shoulder + (pts[upper] - src_shoulder) @ rot_between(src_elbow - src_shoulder, dst_elbow - dst_shoulder).T
        pts[lower] = dst_elbow + (pts[lower] - src_elbow) @ rot_between(src_hand - src_elbow, dst_hand - dst_elbow).T
        print(side, 'arm rigid', int(upper.sum()), int(lower.sum()))
    if not np.isfinite(pts).all():
        raise SystemExit('arm seating produced invalid vertices')

    for v, p in zip(mesh.vertices, pts):
        v.co = p
    mesh.update()
    body.name = 'Higa on Kaitlyn'

    # Replace the old armature with the real Kaitlyn joints.
    for ob in list(bpy.data.objects):
        if ob.type == 'ARMATURE':
            bpy.data.objects.remove(ob, do_unlink=True)
    arm = bpy.data.armatures.new('br_kaitlyn_body')
    rig = bpy.data.objects.new('RIG - br_kaitlyn_body', arm)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    children = {}
    for bone in skeleton['bones']:
        if bone['parent']:
            children.setdefault(bone['parent'], []).append(bone['name'])
    edits = {}
    for bone in skeleton['bones']:
        edit = arm.edit_bones.new(bone['name'])
        head = j[bone['name']]
        kids = children.get(bone['name'], [])
        tail = j[kids[0]] if kids else head + np.array([0, 0.04, 0])
        if np.linalg.norm(tail - head) < 0.02:
            tail = head + np.array([0, 0.04, 0])
        edit.head = Vector(head.tolist())
        edit.tail = Vector(tail.tolist())
        edits[bone['name']] = edit
    for bone in skeleton['bones']:
        if bone['parent']:
            edits[bone['name']].parent = edits[bone['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = True
    arm.display_type = 'STICK'
    names = [b['name'] for b in skeleton['bones']]
    for name in names:
        if body.vertex_groups.get(name) is None:
            body.vertex_groups.new(name=name)
    # Clear old groups by rewriting.
    for group in body.vertex_groups:
        group.remove(list(range(len(mesh.vertices))))
    from higa_fit_kaitlyn_arms import body_weights
    # Arms and legs were moved onto the joints. Weight by the real segments.
    weights = body_weights(pts, names, joints)
    arm_names = {'RUpArm', 'RLowArm', 'RHand', 'Right__hand_END', 'LUpArm', 'LLowArm', 'LHand', 'Left__hand_END'}
    for sign, bones in ((1.0, ('RUpArm', 'RLowArm', 'RHand', 'Right__hand_END')),
                        (-1.0, ('LUpArm', 'LLowArm', 'LHand', 'Left__hand_END'))):
        chain = [j[n] for n in bones]
        side = pts[:, 0] * sign > 0.18
        if not side.any():
            continue
        dist = []
        for a, b in zip(chain, chain[1:]):
            ab = b - a
            length2 = float(np.dot(ab, ab))
            t = np.clip(((pts[side] - a) @ ab) / length2, 0, 1)
            dist.append(np.linalg.norm(pts[side] - (a + t[:, None] * ab), axis=1))
        dist = np.stack(dist, axis=1)
        influence = 1.0 / np.maximum(dist, 0.01) ** 2
        influence /= influence.sum(1, keepdims=True)
        rows = np.flatnonzero(side)
        for col, name in enumerate(bones[:-1]):
            weights[rows, names.index(name)] = influence[:, col]
        weights[rows, names.index(bones[-1])] = 0
    for i, row in enumerate(weights):
        order = np.argsort(row)[-4:]
        chosen = row[order]
        total = chosen.sum()
        if not total:
            continue
        chosen = chosen / total
        for idx, value in zip(order, chosen):
            if value > 0.002:
                body.vertex_groups[names[int(idx)]].add([int(i)], float(value), 'REPLACE')
    body.modifiers.new('Kaitlyn skin', 'ARMATURE').object = rig
    body.parent = rig

    blend = OUT / 'higa_on_kaitlyn.blend'
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            scene.cycles.device = 'GPU'
    except Exception:
        pass
    scene.render.resolution_x = 800
    scene.render.resolution_y = 1000
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.16, 0.16, 1)
    scene.view_settings.view_transform = 'AgX'
    for loc, power in (((-2.2, -3.2, 1.6), 280), ((2.2, -1.2, 1.2), 150)):
        ld = bpy.data.lights.new('Key', 'AREA')
        ld.energy = power
        ld.size = 2
        lamp = bpy.data.objects.new(ld.name, ld)
        scene.collection.objects.link(lamp)
        lamp.location = loc
        lamp.rotation_euler = (Vector((0, 0, 0.9)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.0
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for label, loc in (('front', (0, -4.2, 0.85)), ('side', (4.2, -0.2, 0.85))):
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, 0.85)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / ('seat_' + label + '.png'))
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    print('BLEND', blend, 'z', round(float(pts[:, 2].min()), 3), round(float(pts[:, 2].max()), 3),
          'x', round(float(np.abs(pts[:, 0]).max()), 3))


if __name__ == '__main__':
    main()
