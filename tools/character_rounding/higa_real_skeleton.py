"""Skin the real Meshy Higa. No head. No mesh warp.

Bones follow her limbs. Pauldrons stay on the torso.
"""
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

configure('character_rounding')
ART = Path('D:/work/MESHY/higa1')
OUT = ROOT / 'out/character_rounding/higa/skeleton'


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


def segment_distance(pts, head, tail):
    ab = tail - head
    length2 = float(np.dot(ab, ab))
    if length2 < 1e-10:
        return np.linalg.norm(pts - head, axis=1)
    t = np.clip(((pts - head) @ ab) / length2, 0, 1)
    closest = head + t[:, None] * ab
    return np.linalg.norm(pts - closest, axis=1)


def mid_y(sl):
    lo, hi = np.percentile(sl[:, 1], [15, 85])
    return float((lo + hi) * 0.5)


def along(line, frac):
    if len(line) < 2:
        return line[0]
    arc = [0.0]
    for a, b in zip(line, line[1:]):
        arc.append(arc[-1] + float(np.linalg.norm(b - a)))
    arc = np.array(arc)
    dist = arc[-1] * frac
    i = int(np.clip(np.searchsorted(arc, dist), 1, len(arc) - 1))
    span = max(arc[i] - arc[i - 1], 1e-6)
    t = (dist - arc[i - 1]) / span
    return line[i - 1] * (1 - t) + line[i] * t


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure('character_rounding')
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.import_scene.fbx(filepath=str(next(ART.glob('*.fbx'))))
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for mod in list(body.modifiers):
        if mod.type == 'ARMATURE':
            bpy.ops.object.modifier_apply(modifier=mod.name)
    oriented, _ = higa_rig.orient(body)
    for v, p in zip(body.data.vertices, oriented):
        v.co = p
    body.data.update()
    mesh = body.data
    pts = np.array([v.co[:] for v in mesh.vertices])
    arm_z = float(np.median(pts[np.abs(pts[:, 0]) > 0.55, 2]))
    neck_z = arm_z + 0.025
    print('height', round(float(pts[:, 2].max()), 3), 'arm', round(arm_z, 3), 'neck cut', round(neck_z, 3))

    neighbors = neighbors_of(mesh)
    protect = np.abs(pts[:, 0]) > 0.16
    for _ in range(10):
        extra = []
        for i in np.flatnonzero(protect):
            for j in neighbors[i]:
                if not protect[j] and abs(pts[j, 0]) > 0.075 and pts[j, 2] < neck_z + 0.09:
                    extra.append(j)
        if not extra:
            break
        protect[extra] = True
    block = protect.copy()
    block |= pts[:, 2] < neck_z
    seeds = np.flatnonzero((pts[:, 2] > neck_z + 0.06) & (np.abs(pts[:, 0]) < 0.11))
    drop = flood(seeds, neighbors, block)
    dropped = np.zeros(len(pts), dtype=bool)
    dropped[list(drop)] = True
    below = dropped & (pts[:, 2] < neck_z)
    print('drop', len(drop), 'below cut', int(below.sum()))
    if below.any():
        print('hair x90', round(float(np.percentile(np.abs(pts[below, 0]), 90)), 3),
              'y', round(float(np.median(pts[below, 1])), 3),
              'zmin', round(float(pts[below, 2].min()), 3))
        if float(np.percentile(np.abs(pts[below, 0]), 90)) > 0.14:
            raise SystemExit('head flood leaked')
    if not (4000 < len(drop) < 140000):
        raise SystemExit('head cut size looks wrong')

    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in drop], context='VERTS')
    neck_edges = [
        e for e in bm.edges
        if e.is_boundary and abs((e.verts[0].co.x + e.verts[1].co.x) * 0.5) < 0.08
        and (e.verts[0].co.z + e.verts[1].co.z) * 0.5 > neck_z - 0.04
    ]
    if neck_edges:
        bmesh.ops.holes_fill(bm, edges=neck_edges, sides=8)
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    pts = np.array([v.co[:] for v in mesh.vertices])
    neighbors = neighbors_of(mesh)
    print('after', np.round(pts.max(0), 3), 'n', len(pts))
    leftover = np.flatnonzero((np.abs(pts[:, 0]) < 0.08) & (pts[:, 2] > neck_z + 0.02) & (pts[:, 1] > -0.08))
    print('leftover head', len(leftover), 'arm x', round(float(np.abs(pts[:, 0]).max()), 3))
    if len(leftover) > 400:
        raise SystemExit('head remains')
    if len(leftover):
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in leftover], context='VERTS')
        bmesh.update_edit_mesh(mesh)
        bpy.ops.object.mode_set(mode='OBJECT')
        pts = np.array([v.co[:] for v in mesh.vertices])
        neighbors = neighbors_of(mesh)
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(mesh)
        cap = [e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.x) < 0.09 and e.verts[0].co.z > neck_z - 0.05]
        if len(cap) >= 3:
            bmesh.ops.holes_fill(bm, edges=cap, sides=0)
            bmesh.update_edit_mesh(mesh)
        bpy.ops.object.mode_set(mode='OBJECT')
        pts = np.array([v.co[:] for v in mesh.vertices])
        neighbors = neighbors_of(mesh)

    joints = {}

    def torso_point(z0):
        sl = pts[(np.abs(pts[:, 2] - z0) < 0.035) & (np.abs(pts[:, 0]) < 0.11)]
        if len(sl) < 12:
            return np.array([0.0, -0.02, z0])
        lo, hi = np.percentile(sl[:, 1], [25, 75])
        return np.array([0.0, float((lo + hi) * 0.5), z0])

    pelvis_z = 1.02
    joints['LowerTorso'] = torso_point(pelvis_z + 0.06)
    joints['UpperTorso'] = torso_point(1.30)
    joints['Spine3'] = torso_point(arm_z - 0.04)
    joints['Body_Neck'] = torso_point(neck_z - 0.015)
    joints['MAXRoot'] = torso_point(pelvis_z)
    joints['Root'] = joints['MAXRoot'].copy()

    for sign, side in ((1.0, 'R'), (-1.0, 'L')):
        leg = pts[(np.sign(pts[:, 0]) == sign) & (np.abs(pts[:, 0]) > 0.04) & (np.abs(pts[:, 0]) < 0.22) & (pts[:, 2] < 1.16)]
        line = []
        for z0 in np.linspace(0.04, 1.12, 24):
            sl = leg[np.abs(leg[:, 2] - z0) < 0.025]
            if len(sl) < 8:
                continue
            line.append(np.array([float(np.median(sl[:, 0])), mid_y(sl), float(z0)]))
        line = np.array(line)
        hip = line[np.argmin(np.abs(line[:, 2] - 1.08))]
        knee = line[np.argmin(np.abs(line[:, 2] - 0.58))]
        ankle = line[np.argmin(np.abs(line[:, 2] - 0.07))]
        foot = pts[(np.sign(pts[:, 0]) == sign) & (pts[:, 2] < 0.07) & (np.abs(pts[:, 0] - ankle[0]) < 0.06)]
        toe_y = float(np.percentile(foot[:, 1], 62)) if len(foot) else ankle[1] + 0.04
        toe = np.array([ankle[0], toe_y, 0.03])
        toe_end = np.array([ankle[0], min(toe_y + 0.018, float(np.percentile(foot[:, 1], 80))), 0.022])
        joints[side + 'Thigh'] = hip
        joints[side + 'LowLeg'] = knee
        joints[side + 'Foot'] = np.array([ankle[0], ankle[1], 0.055])
        joints[side + 'Toe'] = toe
        joints[side + 'Toe_End'] = toe_end

        arm = pts[(np.sign(pts[:, 0]) == sign) & (np.abs(pts[:, 0]) > 0.20) & (np.abs(pts[:, 2] - arm_z) < 0.09)]
        aline = []
        for x0 in np.linspace(0.20, float(np.percentile(np.abs(arm[:, 0]), 99)), 26):
            sl = arm[np.abs(np.abs(arm[:, 0]) - x0) < 0.02]
            if len(sl) < 6:
                continue
            aline.append(np.array([
                float(np.median(sl[:, 0])),
                float(np.median(sl[:, 1])),
                float(np.median(sl[:, 2])),
            ]))
        aline = np.array(aline)
        shoulder = along(aline, 0.02)
        elbow = along(aline, 0.42)
        wrist = along(aline, 0.78)
        tip = along(aline, 0.95)
        joints[side + 'UpArm'] = shoulder
        joints[side + 'LowArm'] = elbow
        joints[side + 'Hand'] = wrist
        joints[side + 'Hand_End'] = tip
        joints[side + 'CollarBone'] = joints['Spine3'] * 0.45 + shoulder * 0.55
        print(side, 'hip', np.round(hip, 3), 'knee', np.round(knee, 3), 'ankle', np.round(ankle, 3))
        print(side, 'arm', np.round(shoulder, 3), np.round(elbow, 3), np.round(wrist, 3), np.round(tip, 3))

    print('spine', {k: np.round(joints[k], 3).tolist() for k in ('MAXRoot', 'LowerTorso', 'UpperTorso', 'Spine3', 'Body_Neck')})

    chain = [
        ('Root', 'MAXRoot', None, (0, 1, 0)),
        ('MAXRoot', 'LowerTorso', 'Root', (0, 1, 0)),
        ('LowerTorso', 'UpperTorso', 'MAXRoot', (0, 1, 0)),
        ('UpperTorso', 'Spine3', 'LowerTorso', (0, 1, 0)),
        ('Spine3', 'Body_Neck', 'UpperTorso', (0, 1, 0)),
        ('Body_Neck', None, 'Spine3', (0, 1, 0)),
        ('RThigh', 'RLowLeg', 'MAXRoot', (0, 1, 0)),
        ('RLowLeg', 'RFoot', 'RThigh', (0, 1, 0)),
        ('RFoot', 'RToe', 'RLowLeg', (0, 1, 0)),
        ('RToe', 'RToe_End', 'RFoot', (0, 0, 1)),
        ('RToe_End', None, 'RToe', (0, 0, 1)),
        ('LThigh', 'LLowLeg', 'MAXRoot', (0, 1, 0)),
        ('LLowLeg', 'LFoot', 'LThigh', (0, 1, 0)),
        ('LFoot', 'LToe', 'LLowLeg', (0, 1, 0)),
        ('LToe', 'LToe_End', 'LFoot', (0, 0, 1)),
        ('LToe_End', None, 'LToe', (0, 0, 1)),
        ('RCollarBone', 'RUpArm', 'Spine3', (0, 0, 1)),
        ('RUpArm', 'RLowArm', 'RCollarBone', (0, 0, 1)),
        ('RLowArm', 'RHand', 'RUpArm', (0, 0, 1)),
        ('RHand', 'RHand_End', 'RLowArm', (0, 0, 1)),
        ('RHand_End', None, 'RHand', (0, 0, 1)),
        ('LCollarBone', 'LUpArm', 'Spine3', (0, 0, 1)),
        ('LUpArm', 'LLowArm', 'LCollarBone', (0, 0, 1)),
        ('LLowArm', 'LHand', 'LUpArm', (0, 0, 1)),
        ('LHand', 'LHand_End', 'LLowArm', (0, 0, 1)),
        ('LHand_End', None, 'LHand', (0, 0, 1)),
    ]
    arm_data = bpy.data.armatures.new('Higa skeleton')
    rig = bpy.data.objects.new('RIG - Higa', arm_data)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    edits = {}
    for name, child, parent, roll in chain:
        head = joints[name]
        if child:
            tail = joints[child]
        elif name == 'Body_Neck':
            tail = head + np.array([0, 0, 0.02])
        else:
            tail = head + np.array([np.sign(head[0]) * 0.03, 0.02, 0])
        edit = arm_data.edit_bones.new(name)
        edit.head = Vector(head.tolist())
        edit.tail = Vector(tail.tolist())
        if (edit.tail - edit.head).length < 0.015:
            edit.tail = edit.head + Vector((0, 0.03, 0))
        edit.align_roll(Vector(roll))
        edits[name] = edit
    for name, child, parent, roll in chain:
        if parent:
            edits[name].parent = edits[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = True
    arm_data.display_type = 'STICK'

    names = [b[0] for b in chain]
    heads = np.array([joints[n] for n in names])
    tails = []
    for name, child, parent, roll in chain:
        if child:
            tails.append(joints[child])
        elif name == 'Body_Neck':
            tails.append(joints[name] + np.array([0, 0, 0.02]))
        else:
            tails.append(joints[name] + np.array([np.sign(joints[name][0]) * 0.03, 0.02, 0]))
    tails = np.array(tails)

    arm_block = np.abs(pts[:, 0]) < 0.20
    arm_member = np.zeros(len(pts), dtype=bool)
    for sign in (1.0, -1.0):
        seeds = np.flatnonzero((np.sign(pts[:, 0]) == sign) & (np.abs(pts[:, 0]) > 0.6) & (np.abs(pts[:, 2] - arm_z) < 0.1))
        arm_member[list(flood(seeds, neighbors, arm_block))] = True
    leg_block = pts[:, 2] > 1.12
    leg_member = np.zeros(len(pts), dtype=bool)
    for sign in (1.0, -1.0):
        seeds = np.flatnonzero((np.sign(pts[:, 0]) == sign) & (pts[:, 2] < 0.15) & (np.abs(pts[:, 0]) > 0.04))
        leg_member[list(flood(seeds, neighbors, leg_block))] = True
    print('members', int(arm_member.sum()), int(leg_member.sum()))

    for name in names:
        body.vertex_groups.new(name=name)
    arm_names = {'RCollarBone', 'RUpArm', 'RLowArm', 'RHand', 'RHand_End', 'LCollarBone', 'LUpArm', 'LLowArm', 'LHand', 'LHand_End'}
    leg_names = {'RThigh', 'RLowLeg', 'RFoot', 'RToe', 'RToe_End', 'LThigh', 'LLowLeg', 'LFoot', 'LToe', 'LToe_End', 'MAXRoot', 'LowerTorso'}
    torso_names = {'Root', 'MAXRoot', 'LowerTorso', 'UpperTorso', 'Spine3', 'Body_Neck', 'RCollarBone', 'LCollarBone'}
    weights = np.zeros((len(pts), len(names)), np.float32)
    for group, mask in (
        (arm_names, arm_member),
        (leg_names, leg_member & ~arm_member),
        (torso_names, ~arm_member & ~leg_member),
    ):
        idx = [i for i, name in enumerate(names) if name in group]
        if not mask.any() or len(idx) < 4:
            continue
        dist = np.stack([segment_distance(pts[mask], heads[i], tails[i]) for i in idx], axis=1)
        k = min(4, dist.shape[1])
        chosen = np.argpartition(dist, k - 1, axis=1)[:, :k]
        rows = np.arange(dist.shape[0])[:, None]
        local = dist[rows, chosen]
        influence = 1.0 / np.maximum(local, 0.004) ** 2
        influence /= influence.sum(1, keepdims=True)
        flat = np.flatnonzero(mask)
        for col in range(k):
            bone_index = np.take(idx, chosen[:, col])
            weights[flat, bone_index] += influence[:, col].astype(np.float32)
    for i, row in enumerate(weights):
        order = np.argsort(row)[-4:]
        for j in order:
            if row[j] > 0.002:
                body.vertex_groups[names[j]].add([int(i)], float(row[j]), 'REPLACE')
    body.modifiers.new('Higa skin', 'ARMATURE').object = rig
    body.parent = rig
    body.name = 'Higa'

    sticks = []
    for head, tail in zip(heads, tails):
        direction = Vector((tail - head).tolist())
        if direction.length < 0.015:
            continue
        bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=float(direction.length), vertices=6, location=((head + tail) * 0.5).tolist())
        ob = bpy.context.active_object
        ob.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
        sticks.append(ob)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in sticks:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = sticks[0]
    bpy.ops.object.join()
    stick = bpy.context.active_object
    stick.name = 'skeleton preview'
    mat = bpy.data.materials.new('bone')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.95, 0.85, 0.15, 1)
    mat.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (0.95, 0.75, 0.1, 1)
    mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 3.0
    stick.data.materials.append(mat)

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
    mid = neck_z * 0.55
    for loc, power in (((-2.4, -3.4, mid + 0.5), 320), ((2.6, -1.0, mid + 0.2), 170)):
        ld = bpy.data.lights.new('Key', 'AREA')
        ld.energy = power
        ld.size = 2
        lamp = bpy.data.objects.new(ld.name, ld)
        scene.collection.objects.link(lamp)
        lamp.location = loc
        lamp.rotation_euler = (Vector((0, 0, mid)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.15
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for label, loc in (('front', (0, -4.6, mid)), ('side', (4.6, -0.15, mid)), ('back', (0, 4.6, mid))):
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, mid)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / ('skel_' + label + '.png'))
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(stick, do_unlink=True)
    blend = OUT / 'higa_real_skeleton.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    print('BLEND', blend)


if __name__ == '__main__':
    main()
