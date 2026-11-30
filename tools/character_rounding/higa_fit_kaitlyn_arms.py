"""Fit the scaled Higa body to the Kaitlyn skeleton.

Kaitlyn arms stay exactly as authored and run up into the Higa pauldrons.
Higa's own arms are removed. No vertex of the Higa body is moved.
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
from blender_workspace import configure
import higa_rig

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/scaled/higa_scaled.blend'
OUT = ROOT / 'out/character_rounding/higa/kaitlyn_arms'
# Current mesh is still bulkier than the Kaitlyn body the arms belong to.
GROUND = 0.96956336
EXTRA_SCALE = 0.80
SHOULDER_Z = 0.426 + GROUND
ARM = {'LUpArm', 'LLowArm', 'LHand', 'RUpArm', 'RLowArm', 'RHand'}
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def game_to_bl(p):
    return (p[0], -p[2], p[1] + GROUND)


def kaitlyn_arms():
    data = np.load(OUT / 'arms.npz')
    print('kaitlyn arm verts', len(data['points']), 'faces', len(data['faces']))
    return data['points'], data['weights'], data['faces'].tolist(), list(data['bone_names'])


def add_armature(skeleton, joints):
    arm = bpy.data.armatures.new('br_kaitlyn_body native skeleton')
    rig = bpy.data.objects.new('RIG - br_kaitlyn_body', arm)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in skeleton['bones']:
        edit = arm.edit_bones.new(bone['name'])
        packed = np.array(bone['native_bind'], float)
        game = np.eye(4)
        game[:3, :3] = packed[:9].reshape(3, 3)
        game[:3, 3] = packed[9:]
        bind = np.linalg.inv(game)
        m = C.to_4x4() @ Matrix(bind.tolist())
        m.translation = joints[bone['name']]
        edit.matrix = m
        edit.length = 0.065
    for bone in skeleton['bones']:
        if bone['parent']:
            arm.edit_bones[bone['name']].parent = arm.edit_bones[bone['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = True
    return rig


def body_weights(pts, names, joints):
    index = {n: i for i, n in enumerate(names)}
    weights = np.zeros((len(pts), len(names)), np.float32)
    for i, (x, y, z) in enumerate(pts):
        side = 'R' if x >= 0 else 'L'
        w = {}
        if z < joints['RThigh'].z:
            t = np.clip((z - joints['RFoot'].z) / max(joints['RThigh'].z - joints['RFoot'].z, 1e-4), 0, 1)
            if t < 0.35:
                w = {side + 'Foot': 1 - t / 0.35, side + 'LowLeg': t / 0.35}
            elif t < 0.7:
                u = (t - 0.35) / 0.35
                w = {side + 'LowLeg': 1 - u, side + 'Thigh': u}
            else:
                u = (t - 0.7) / 0.3
                w = {side + 'Thigh': 1 - u, 'LowerTorso': u}
        elif z < joints['RUpArm'].z - 0.02:
            t = np.clip((z - joints['RThigh'].z) / max(joints['UpperTorso'].z - joints['RThigh'].z, 1e-4), 0, 1)
            w = {'LowerTorso': 1 - t, 'UpperTorso': t}
        elif z < joints['Body_Neck'].z:
            # Pauldrons stay on the torso. They must not follow the arm.
            if abs(x) > 0.08:
                w = {'Spine3': 0.45, side + 'CollarBone': 0.40, 'UpperTorso': 0.15}
            else:
                t = np.clip((z - joints['UpperTorso'].z) / max(joints['Body_Neck'].z - joints['UpperTorso'].z, 1e-4), 0, 1)
                w = {'UpperTorso': 1 - t, 'Spine3': t}
        else:
            t = np.clip((z - joints['Body_Neck'].z) / 0.12, 0, 1)
            w = {'Body_Neck': 1 - t, 'Body_Head': t}
        for name, value in w.items():
            weights[i, index[name]] = value
    totals = weights.sum(1)
    weights[totals > 0] /= totals[totals > 0, None]
    return weights


def main():
    points, skin, faces, arm_names = kaitlyn_arms()
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    OUT.mkdir(parents=True, exist_ok=True)
    body = bpy.data.objects['Higa scaled to Kaitlyn']
    mesh = body.data
    raw = np.array([v.co[:] for v in mesh.vertices])
    pivot = np.array([0.0, 0.0, SHOULDER_Z])
    raw = pivot + (raw - pivot) * EXTRA_SCALE
    for v, p in zip(mesh.vertices, raw):
        v.co = p
    mesh.update()
    print('extra scale', EXTRA_SCALE, 'feet', round(float(raw[:, 2].min()), 3), 'crown', round(float(raw[:, 2].max()), 3))
    pts = raw
    # Outstretched Meshy arms. Stop outside the pauldron wing.
    wing = (pts[:, 2] > 1.40) & (np.abs(pts[:, 0]) > 0.10) & (np.abs(pts[:, 0]) < 0.34)
    wing_x = float(np.percentile(np.abs(pts[wing, 0]), 92)) if wing.any() else 0.28
    print('pauldron wing x', round(wing_x, 3))
    neighbors = [[] for _ in pts]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    seeds = np.flatnonzero((np.abs(pts[:, 0]) > 0.55) & (pts[:, 2] > 1.15) & (pts[:, 2] < 1.55))
    drop = set()
    stack = [int(i) for i in seeds]
    while stack:
        i = stack.pop()
        if i in drop or abs(pts[i, 0]) < wing_x - 0.035:
            continue
        if pts[i, 2] < 1.05 or pts[i, 2] > 1.58:
            continue
        drop.add(i)
        stack.extend(neighbors[i])
    print('higa arm verts removed', len(drop), 'of', len(pts))
    if not (1000 < len(drop) < 80000):
        raise SystemExit('arm cut looks wrong')
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    import bmesh
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in drop], context='VERTS')
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    kept = np.array([v.index not in drop for v in []])  # positions were deleted; reread
    pts = np.array([v.co[:] for v in mesh.vertices])
    skeleton, joints = higa_rig.load_skeleton()
    names = [b['name'] for b in skeleton['bones']]
    rig = add_armature(skeleton, joints)
    for name in names:
        if body.vertex_groups.get(name) is None:
            body.vertex_groups.new(name=name)
    weights = body_weights(pts, names, joints)
    for group in body.vertex_groups:
        group.remove(list(range(len(mesh.vertices))))
    for i, row in enumerate(weights):
        for j in np.flatnonzero(row):
            body.vertex_groups[names[j]].add([i], float(row[j]), 'REPLACE')
    mod = body.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    mod.object = rig
    body.parent = rig

    arm_mesh = bpy.data.meshes.new('Kaitlyn arms')
    arm_mesh.from_pydata(np.array(points).tolist(), [], faces)
    print('arms unmoved, native Kaitlyn coordinates')
    arm_mesh.update()
    arms = bpy.data.objects.new('Kaitlyn arms', arm_mesh)
    bpy.context.collection.objects.link(arms)
    mat = bpy.data.materials.new('kaitlyn_skin')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.72, 0.58, 0.48, 1)
    arm_mesh.materials.append(mat)
    for name in arm_names:
        arms.vertex_groups.new(name=name)
    for i, row in enumerate(skin):
        order = np.argsort(row)[-4:]
        chosen = row[order]
        chosen = chosen / chosen.sum() if chosen.sum() else chosen
        for j, value in zip(order, chosen):
            if value > 0.002 and arm_names[int(j)] in arms.vertex_groups:
                arms.vertex_groups[arm_names[int(j)]].add([i], float(value), 'REPLACE')
    arm_mod = arms.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    arm_mod.object = rig
    arms.parent = rig
    blend = OUT / 'higa_fit_v2.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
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
    scene.render.resolution_x = 900
    scene.render.resolution_y = 1100
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.14, 0.14, 0.14, 1)
    scene.view_settings.view_transform = 'AgX'
    for loc, power in (((-2.2, 3.2, 2.2), 320), ((2.2, 1.2, 1.6), 170)):
        ld = bpy.data.lights.new('Softbox', 'AREA')
        ld.energy = power
        ld.size = 2
        lamp = bpy.data.objects.new(ld.name, ld)
        scene.collection.objects.link(lamp)
        lamp.location = loc
        lamp.rotation_euler = (Vector((0, 0, 0.8)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 1.7
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for label, loc in (('front', (0, 4.2, 0.8)), ('side', (4.2, 0.15, 0.8))):
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, 0.8)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / (label + '.png'))
        bpy.ops.render.render(write_still=True)
    cam.data.ortho_scale = 0.7
    cam.location = (1.1, 1.6, 1.25)
    cam.rotation_euler = (Vector((0.16, 0, 1.25)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(preview / 'shoulder.png')
    bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
