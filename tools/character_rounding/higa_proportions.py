"""Refit Higa body proportions to the Kaitlyn skeleton and the unmoved arms.

Feet stay down. The shoulder mass moves onto the arm. Pauldron plates move
together; they are not crushed onto a bone axis.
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
SRC = ROOT / 'out/character_rounding/higa/scaled/higa_scaled.blend'
OUT = ROOT / 'out/character_rounding/higa/kaitlyn_arms'
ARMS = OUT / 'arms.npz'


def smooth(edge0, edge1, v):
    t = np.clip((v - edge0) / max(edge1 - edge0, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)


def add_armature(skeleton, joints):
    arm = bpy.data.armatures.new('br_kaitlyn_body native skeleton')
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
    for bone in skeleton['bones']:
        edit = arm.edit_bones.new(bone['name'])
        head = Vector(joints[bone['name']])
        kids = children.get(bone['name'], [])
        if kids:
            tail = Vector(np.mean([joints[k] for k in kids], axis=0))
            if (tail - head).length < 0.02:
                tail = head + Vector((0, 0.04, 0.04))
        else:
            tail = head + Vector((0, 0.04, 0))
        edit.head = head
        edit.tail = tail
    for bone in skeleton['bones']:
        if bone['parent']:
            arm.edit_bones[bone['name']].parent = arm.edit_bones[bone['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = True
    return rig


def main():
    data = np.load(ARMS)
    arm_pts = data['points']
    arm_w = data['weights']
    arm_faces = data['faces'].tolist()
    arm_names = list(data['bone_names'])
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    OUT.mkdir(parents=True, exist_ok=True)
    body = bpy.data.objects['Higa scaled to Kaitlyn']
    mesh = body.data
    pts = np.array([v.co[:] for v in mesh.vertices])
    skeleton, joints = higa_rig.load_skeleton()
    names = [b['name'] for b in skeleton['bones']]
    shoulder_z = float(joints['RUpArm'].z)
    neck_z = float(joints['Body_Neck'].z)
    head_z = float(joints['Body_Head'].z)
    hip_z = float(joints['LowerTorso'].z)
    # Arm top, native. The plate has to come down onto this, not the other way around.
    arm_top = arm_pts[arm_pts[:, 2] > np.percentile(arm_pts[:, 2], 80)]
    arm_z = float(np.median(arm_top[:, 2]))
    arm_x = float(np.median(np.abs(arm_top[:, 0])))
    print('joints hip/shoulder/neck/head', round(hip_z, 3), round(shoulder_z, 3), round(neck_z, 3), round(head_z, 3))
    print('arm top', round(arm_x, 3), round(arm_z, 3), 'mesh', round(float(pts[:, 2].min()), 3), round(float(pts[:, 2].max()), 3))

    z = pts[:, 2]
    crown = float(z.max())
    # Compress the body onto the skeleton heights. Feet and shoulder stay put.
    z_src = np.array([0.0, hip_z, shoulder_z, neck_z, crown])
    z_dst = np.array([0.0, hip_z, shoulder_z, neck_z, head_z + 0.16])
    # Source hip/neck may not equal the joint. Use mesh bands.
    z_src = np.array([0.0, float(np.percentile(z, 42)), shoulder_z, float(np.percentile(z, 86)), crown])
    z_dst = np.array([0.0, hip_z, arm_z + 0.04, neck_z, head_z + 0.16])
    order = np.argsort(z_src)
    z_src, z_dst = z_src[order], z_dst[order]
    for i in range(1, len(z_dst)):
        if z_dst[i] <= z_dst[i - 1]:
            z_dst[i] = z_dst[i - 1] + 0.02
    new_z = np.interp(z, z_src, z_dst)
    print('z map', np.round(z_src, 3), '->', np.round(z_dst, 3))

    # Narrow the shoulder wings onto the arm. Hips stay.
    wing = smooth(hip_z, shoulder_z, new_z) * (1 - smooth(shoulder_z, neck_z, new_z))
    x_scale = 1 - 0.28 * wing
    y_scale = 1 - 0.12 * wing
    pts[:, 0] *= x_scale
    pts[:, 1] *= y_scale
    # Slide each pauldron onto the arm top. The whole plate moves, layers stay together.
    for sign in (1.0, -1.0):
        plate = (np.sign(pts[:, 0]) == sign) & (new_z > shoulder_z - 0.08) & (new_z < neck_z) & (np.abs(pts[:, 0]) > 0.08)
        if plate.sum() < 50:
            continue
        center = np.array([pts[plate, 0].mean(), pts[plate, 1].mean(), new_z[plate].mean()])
        target = np.array([sign * arm_x, float(np.median(arm_top[:, 1])), arm_z + 0.06])
        delta = target - center
        falloff = smooth(shoulder_z - 0.12, shoulder_z, new_z) * (1 - smooth(neck_z - 0.04, neck_z + 0.04, new_z))
        falloff *= smooth(0.06, 0.14, np.abs(pts[:, 0]))
        pts[:, 0] += delta[0] * falloff
        pts[:, 1] += delta[1] * falloff
        new_z += delta[2] * falloff
        print('plate', int(sign), 'delta', np.round(delta, 3), 'n', int(plate.sum()))
    pts[:, 2] = new_z
    for v, p in zip(mesh.vertices, pts):
        v.co = p
    mesh.update()

    # Cut the outstretched Meshy arms outside the moved plate.
    neighbors = [[] for _ in pts]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    wing_x = max(arm_x + 0.06, 0.22)
    drop = set()
    stack = [int(i) for i in np.flatnonzero((np.abs(pts[:, 0]) > wing_x + 0.12) & (pts[:, 2] > 1.05) & (pts[:, 2] < 1.55))]
    while stack:
        i = stack.pop()
        if i in drop or abs(pts[i, 0]) < wing_x:
            continue
        if pts[i, 2] < 1.00 or pts[i, 2] > 1.58:
            continue
        drop.add(i)
        stack.extend(neighbors[i])
    print('cut arms', len(drop), 'stop x', round(wing_x, 3))
    import bmesh
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in drop], context='VERTS')
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    pts = np.array([v.co[:] for v in mesh.vertices])

    rig = add_armature(skeleton, joints)
    for name in names:
        if body.vertex_groups.get(name) is None:
            body.vertex_groups.new(name=name)
    # Reuse the simple torso weights from the previous fitter.
    from higa_fit_kaitlyn_arms import body_weights
    weights = body_weights(pts, names, joints)
    for i, row in enumerate(weights):
        for j in np.flatnonzero(row):
            body.vertex_groups[names[j]].add([int(i)], float(row[j]), 'REPLACE')
    mod = body.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    mod.object = rig
    body.parent = rig

    arm_mesh = bpy.data.meshes.new('Kaitlyn arms')
    arm_mesh.from_pydata(arm_pts.tolist(), [], arm_faces)
    arm_mesh.update()
    arms = bpy.data.objects.new('Kaitlyn arms', arm_mesh)
    bpy.context.collection.objects.link(arms)
    mat = bpy.data.materials.new('kaitlyn_skin')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.72, 0.58, 0.48, 1)
    arm_mesh.materials.append(mat)
    for name in arm_names:
        arms.vertex_groups.new(name=name)
    for i, row in enumerate(arm_w):
        order = np.argsort(row)[-4:]
        chosen = row[order]
        total = chosen.sum()
        if total:
            chosen = chosen / total
        for j, value in zip(order, chosen):
            if value > 0.002:
                arms.vertex_groups[arm_names[int(j)]].add([int(i)], float(value), 'REPLACE')
    arms.modifiers.new('Native Kaitlyn skin', 'ARMATURE').object = rig
    arms.parent = rig

    blend = OUT / 'higa_proportions.blend'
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
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.16, 0.16, 1)
    scene.view_settings.view_transform = 'AgX'
    for loc, power in (((-2.0, -3.0, 2.2), 280), ((2.2, -1.2, 1.6), 160)):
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
    cam.data.ortho_scale = 1.8
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for label, loc in (('front', (0, -4.2, 0.85)), ('side', (4.2, -0.2, 0.85))):
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, 0.85)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / ('prop_' + label + '.png'))
        bpy.ops.render.render(write_still=True)
    print('BLEND', blend, 'feet', round(float(pts[:, 2].min()), 3), 'crown', round(float(pts[:, 2].max()), 3))


if __name__ == '__main__':
    main()
