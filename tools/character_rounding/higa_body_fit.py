"""Refit Higa body proportions onto the Kaitlyn skeleton. Arms stay put."""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/character_rounding'))
from blender_workspace import configure
import higa_rig
from higa_fit_kaitlyn_arms import body_weights

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/scaled/higa_scaled.blend'
OUT = ROOT / 'out/character_rounding/higa/kaitlyn_arms'
ARMS = OUT / 'arms.npz'


def smooth(edge0, edge1, v):
    t = np.clip((v - edge0) / max(edge1 - edge0, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)


def band_x90(pts, z0, band=0.035, limit=0.30):
    sl = pts[np.abs(pts[:, 2] - z0) < band]
    sl = sl[np.abs(sl[:, 0]) < limit]
    if len(sl) < 20:
        return None
    return float(np.percentile(np.abs(sl[:, 0]), 90))


def band_depth(pts, z0, band=0.035, limit=0.30):
    sl = pts[np.abs(pts[:, 2] - z0) < band]
    sl = sl[np.abs(sl[:, 0]) < limit]
    if len(sl) < 20:
        return None, None
    lo, hi = np.percentile(sl[:, 1], [10, 90])
    return float(hi - lo), float(np.median(sl[:, 1]))


def primary_child(name, kids, joints, parent_of):
    if len(kids) == 1:
        return kids[0]
    head = joints[name]
    parent = parent_of.get(name)
    direction = head - joints[parent] if parent else Vector((0, 0, 1))
    if direction.length < 1e-4:
        direction = Vector((0, 0, 1))
    direction.normalize()
    best, score = kids[0], -2.0
    for kid in kids:
        delta = joints[kid] - head
        if delta.length < 1e-4:
            continue
        align = delta.normalized().dot(direction)
        if align > score:
            best, score = kid, align
    return best


def add_armature(skeleton, joints):
    arm = bpy.data.armatures.new('br_kaitlyn_body native skeleton')
    rig = bpy.data.objects.new('RIG - br_kaitlyn_body', arm)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    children = {}
    parent_of = {}
    for bone in skeleton['bones']:
        parent_of[bone['name']] = bone['parent']
        if bone['parent']:
            children.setdefault(bone['parent'], []).append(bone['name'])
    edits = {}
    for bone in skeleton['bones']:
        edit = arm.edit_bones.new(bone['name'])
        edits[bone['name']] = edit
        edit.head = joints[bone['name']]
    for bone in skeleton['bones']:
        name = bone['name']
        head = joints[name]
        kids = children.get(name, [])
        if kids:
            tail = joints[primary_child(name, kids, joints, parent_of)]
            if (tail - head).length < 0.02:
                tail = head + Vector((0, 0.04, 0))
        else:
            tail = head + Vector((0, 0.045, 0))
        edits[name].tail = tail
    for bone in skeleton['bones']:
        if bone['parent']:
            edits[bone['name']].parent = edits[bone['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = True
    rig.data.display_type = 'STICK'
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
    hip_z = float(joints['RThigh'].z)
    waist_z = float(joints['LowerTorso'].z)
    chest_z = float(joints['UpperTorso'].z)
    knee_z = float(joints['RLowLeg'].z)
    arm_root = np.array([0.187, -0.030, 1.370])
    print('joints knee/hip/waist/chest/shoulder/neck', 
          round(knee_z, 3), round(hip_z, 3), round(waist_z, 3), round(chest_z, 3), round(shoulder_z, 3), round(neck_z, 3))

    neighbors = [[] for _ in pts]
    for edge in mesh.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    drop = set()
    stack = [int(i) for i in np.flatnonzero((np.abs(pts[:, 0]) > 0.50) & (pts[:, 2] > 1.10) & (pts[:, 2] < 1.55))]
    while stack:
        i = stack.pop()
        if i in drop or abs(pts[i, 0]) < 0.26:
            continue
        if pts[i, 2] < 1.05 or pts[i, 2] > 1.58:
            continue
        drop.add(i)
        stack.extend(neighbors[i])
    print('cut t-pose arms', len(drop))
    if not (8000 < len(drop) < 80000):
        raise SystemExit('arm cut looks wrong')
    keep = np.ones(len(pts), dtype=bool)
    keep[list(drop)] = False
    body_pts = pts[keep]

    z_src = np.array([0.0, 0.48, 0.90, 1.18, 1.32, 1.40, 1.52, float(pts[:, 2].max())])
    z_dst = np.array([0.0, knee_z, hip_z, waist_z, chest_z, arm_root[2], neck_z, head_z + 0.16])
    for i in range(1, len(z_dst)):
        if z_dst[i] <= z_dst[i - 1] + 0.015:
            z_dst[i] = z_dst[i - 1] + 0.02
    print('z', np.round(z_src, 3), '->', np.round(z_dst, 3))

    sample_z = np.array([0.20, 0.45, 0.70, 0.95, 1.15, 1.28, 1.40, 1.52, 1.68])
    current_x = []
    target_x = [None, None, 0.20, 0.22, 0.16, 0.21, 0.25, 0.10, 0.08]
    current_d = []
    target_d = [None, None, None, 0.17, 0.16, 0.20, 0.18, None, None]
    y_med = []
    for z0 in sample_z:
        current_x.append(band_x90(body_pts, z0))
        depth, med = band_depth(body_pts, z0)
        current_d.append(depth)
        y_med.append(med)
    print('x90', np.round(sample_z, 2), [None if v is None else round(v, 3) for v in current_x])
    print('depth', [None if v is None else round(v, 3) for v in current_d])

    x_scale_z, x_scale = [], []
    d_scale_z, d_scale, d_med = [], [], []
    for z0, cur, tgt, depth, dtgt, med in zip(sample_z, current_x, target_x, current_d, target_d, y_med):
        if cur and tgt:
            x_scale_z.append(z0)
            x_scale.append(float(np.clip(tgt / cur, 0.85, 1.65)))
        if depth and dtgt and med is not None:
            d_scale_z.append(z0)
            d_scale.append(float(np.clip(dtgt / depth, 0.70, 1.20)))
            d_med.append(med)
    x_scale_z = np.array(x_scale_z)
    x_scale = np.array(x_scale)
    print('x scale', np.round(x_scale_z, 2), np.round(x_scale, 3))
    print('y scale', np.round(d_scale_z, 2), np.round(d_scale, 3))

    new_z = np.interp(pts[:, 2], z_src, z_dst)
    xs = np.interp(pts[:, 2], x_scale_z, x_scale)
    # Shoulder wing stays a plate. Do not stretch it with the chest scale.
    wing = smooth(0.12, 0.22, np.abs(pts[:, 0])) * smooth(1.28, 1.38, pts[:, 2]) * (1 - smooth(1.48, 1.56, pts[:, 2]))
    xs = xs * (1 - wing) + wing
    pts[:, 0] *= xs
    if len(d_scale_z) >= 2:
        ys = np.interp(pts[:, 2], d_scale_z, d_scale)
        ym = np.interp(pts[:, 2], d_scale_z, d_med)
        pts[:, 1] = ym + (pts[:, 1] - ym) * ys
    pts[:, 2] = new_z

    # Do not drop the plate onto the arm. The arm cap is already inside that
    # height, and a drop punches it through the pauldron.

    for v, p, gone in zip(mesh.vertices, pts, ~keep):
        v.co = p
    mesh.update()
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
    print('after', 'feet', round(float(pts[:, 2].min()), 3), 'crown', round(float(pts[:, 2].max()), 3),
          'x', round(float(np.abs(pts[:, 0]).max()), 3))
    for sign in (1.0, -1.0):
        root = arm_root * np.array([sign, 1.0, 1.0])
        dist = np.linalg.norm(pts - root, axis=1)
        print('gap', int(sign), round(float(dist.min()), 3))

    rig = add_armature(skeleton, joints)
    for name in names:
        if body.vertex_groups.get(name) is None:
            body.vertex_groups.new(name=name)
    weights = body_weights(pts, names, joints)
    for i, row in enumerate(weights):
        for j in np.flatnonzero(row):
            body.vertex_groups[names[j]].add([int(i)], float(row[j]), 'REPLACE')
    body.modifiers.new('Native Kaitlyn skin', 'ARMATURE').object = rig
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

    blend = OUT / 'higa_body_fit.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 16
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
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    shots = (
        ('fit_front', (0, -4.2, 0.85), 1.9, (900, 1100)),
        ('fit_side', (4.2, -0.15, 0.85), 1.9, (900, 1100)),
        ('fit_shoulder', (0.55, -1.3, 1.32), 0.55, (800, 800)),
        ('fit_shoulder_side', (1.4, 0.15, 1.32), 0.50, (800, 800)),
    )
    for label, loc, scale, res in shots:
        cam.location = loc
        target = Vector((0.18, -0.02, 1.34)) if label.startswith('fit_shoulder') else Vector((0, 0, 0.85))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.ortho_scale = scale
        scene.render.resolution_x, scene.render.resolution_y = res
        scene.render.filepath = str(preview / (label + '.png'))
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    print('BLEND', blend)


if __name__ == '__main__':
    main()
