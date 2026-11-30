"""Put the right pauldron back. The arm fit had folded it onto the arm bone.

Meshy is left untouched. The fitted blend is not overwritten.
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
import higa_rig as rig

configure('character_rounding')
ART = Path('D:/work/MESHY/higa1')
SRC = ROOT / 'out/character_rounding/higa/rigged/higa_kaitlyn_rigged.blend'
OUT = ROOT / 'out/character_rounding/higa/pauldron_fix'


def clean_and_warped():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure('character_rounding')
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
    oriented, _axes = rig.orient(body)
    skeleton, joints = rig.load_skeleton()
    names = [b['name'] for b in skeleton['bones']]
    indices = {n: i for i, n in enumerate(names)}
    original = oriented.copy()
    height = float(original[:, 2].max())
    target_top = float(joints['Body_Head'].z) + 0.20
    scale = target_top / height
    original *= scale
    hip = original[:, 2] < joints['LowerTorso'].z
    original[:, 0] -= original[hip, 0].mean()
    z = original[:, 2]
    zsource = [0, height * scale * .08, height * scale * .32, height * scale * .52,
               height * scale * .62, height * scale * .72, height * scale * .78,
               height * scale * .84, height * scale * .90, height * scale]
    ztarget = [0, joints['RFoot'].z, joints['RLowLeg'].z, joints['RThigh'].z,
               joints['LowerTorso'].z, joints['UpperTorso'].z, joints['RUpArm'].z,
               joints['Body_Neck'].z, joints['Body_Head'].z, target_top]
    neighbors = [set() for _ in original]
    for edge in body.data.edges:
        a, b = edge.vertices
        neighbors[a].add(b)
        neighbors[b].add(a)
    def radius_at(z0, band=0.04):
        sl = original[np.abs(original[:, 2] - z0) < band]
        if len(sl) < 20:
            return 0.1
        return float(np.percentile(np.abs(sl[:, 0]), 90))

    shoulder_z = height * scale * .78
    eligible = z < shoulder_z
    seen_arm, arm_w = set(), np.zeros(len(original))
    seeds = np.flatnonzero(eligible & (np.abs(original[:, 0]) > radius_at(shoulder_z) + 0.06))
    for start in seeds:
        if start in seen_arm:
            continue
        todo, comp = [int(start)], []
        seen_arm.add(start)
        while todo:
            i = todo.pop()
            comp.append(i)
            for j in neighbors[i]:
                if eligible[j] and j not in seen_arm:
                    seen_arm.add(j)
                    todo.append(j)
        pts = original[comp]
        if len(comp) > 80 and abs(pts[:, 0].mean()) > 0.18 and pts[:, 2].min() > height * scale * .35:
            arm_w[comp] = 1
    edges = np.array([tuple(e.vertices) for e in body.data.edges])
    uu = np.concatenate((edges[:, 0], edges[:, 1]))
    vv = np.concatenate((edges[:, 1], edges[:, 0]))
    conductance = 1 / np.maximum(np.linalg.norm(original[uu] - original[vv], axis=1), 0.001)
    den = np.bincount(uu, weights=conductance, minlength=len(original))
    fixed = arm_w > 0
    for _ in range(80):
        average = np.bincount(uu, weights=conductance * arm_w[vv], minlength=len(original)) / np.maximum(den, 1e-9)
        arm_w[~fixed] = average[~fixed]
        arm_w[z > shoulder_z + 0.05] = 0
    fitted = original.copy()
    for i, p in enumerate(original):
        x, y, zz = p
        side = 'R' if x >= 0 else 'L'
        ax = abs(x)
        leg = 1 - rig.smooth(joints['RThigh'].z - 0.04, joints['LowerTorso'].z, zz)
        if zz > joints['RFoot'].z:
            leg *= rig.smooth(0.03, 0.09, ax)
        aw = float(arm_w[i])
        q = p.copy()
        q[2] = float(np.interp(zz, zsource, ztarget))
        src_leg = np.array([
            np.sign(x) * np.interp(zz, [zsource[1], zsource[2], zsource[3]], [0.10, 0.11, 0.12]),
            np.interp(zz, [zsource[1], zsource[2], zsource[3]], [0.02, 0.0, 0.0]), q[2]])
        dst_leg = np.array([
            np.interp(zz, [zsource[1], zsource[2], zsource[3]], [joints[side + 'Foot'].x, joints[side + 'LowLeg'].x, joints[side + 'Thigh'].x]),
            np.interp(zz, [zsource[1], zsource[2], zsource[3]], [joints[side + 'Foot'].y, joints[side + 'LowLeg'].y, joints[side + 'Thigh'].y]), q[2]])
        q[:2] += (dst_leg - src_leg)[:2] * leg * (1 - aw)
        src_arm = np.array([
            np.sign(x) * np.interp(zz, [zsource[4], zsource[5], zsource[6]], [0.28, 0.24, 0.20]),
            0, 0])
        dst_arm = np.array([
            np.interp(zz, [zsource[4], zsource[5], zsource[6]], [joints[side + 'Hand'].x, joints[side + 'LowArm'].x, joints[side + 'UpArm'].x]),
            np.interp(zz, [zsource[4], zsource[5], zsource[6]], [joints[side + 'Hand'].y, joints[side + 'LowArm'].y, joints[side + 'UpArm'].y]), 0])
        q[:2] += (dst_arm - src_arm)[:2] * aw
        fitted[i] = q
    shoulder_line = height * scale * 0.78
    arm = np.zeros(len(original))
    arm_seed = (np.abs(original[:, 2] - shoulder_line) < 0.14) & (np.abs(original[:, 0]) > 0.36)
    seen = set()
    for start in np.flatnonzero(arm_seed):
        if int(start) in seen:
            continue
        todo, comp = [int(start)], []
        seen.add(int(start))
        while todo:
            i = todo.pop()
            comp.append(i)
            for j in neighbors[i]:
                if j in seen:
                    continue
                if abs(original[j, 0]) > 0.17 and shoulder_line - 0.10 < original[j, 2] < shoulder_line + 0.08:
                    seen.add(j)
                    todo.append(j)
        if len(comp) > 80 and abs(original[comp, 0].mean()) > 0.3:
            arm[comp] = 1
    clean = fitted.copy()
    warped = fitted.copy()

    def bone_frame(a, b):
        along = b - a
        length = float(np.linalg.norm(along))
        along = along / max(length, 1e-8)
        side = np.cross(along, (0, 0, 1))
        if np.linalg.norm(side) < 1e-4:
            side = np.cross(along, (0, 1, 0))
        side = side / np.linalg.norm(side)
        up = np.cross(side, along)
        return along, side, up

    for sign, side_name in ((1, 'R'), (-1, 'L')):
        member = np.flatnonzero((arm > 0.5) & (np.sign(original[:, 0]) == sign))
        if len(member) < 50:
            print('no arm', side_name)
            continue
        hand_x = float(np.percentile(np.abs(original[member, 0]), 98))
        root_x = 0.22
        length = max(hand_x - root_x, 0.05)
        center_y = float(np.median(original[member, 1]))
        center_z = float(np.median(original[member, 2]))
        chain = [np.array(joints[side_name + n]) for n in ('UpArm', 'LowArm', 'Hand')]
        print(side_name, 'arm members', len(member), 'hand_x', round(hand_x, 3))
        for i in member:
            t = float(np.clip((abs(original[i, 0]) - root_x) / length, 0, 1))
            if t < 0.48:
                u = t / 0.48
                a, b = chain[0], chain[1]
            else:
                u = (t - 0.48) / 0.52
                a, b = chain[1], chain[2]
            _along, side_axis, up_axis = bone_frame(a, b)
            center = a * (1 - u) + b * u
            warped[i] = center + side_axis * (original[i, 1] - center_y) + up_axis * (original[i, 2] - center_z)
    uv = np.array([body.data.uv_layers.active.data[loop].uv[:] for loop in range(len(body.data.loops))])
    # per-vertex uv from first loop
    vert_uv = np.zeros((len(original), 2))
    seen_v = np.zeros(len(original), dtype=bool)
    for poly in body.data.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            if not seen_v[vi]:
                vert_uv[vi] = uv[li]
                seen_v[vi] = True
    return clean, warped, arm, original, vert_uv, joints


def main():
    clean, warped, arm, original, src_uv, joints = clean_and_warped()
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa - skinned Meshy mesh']
    rig_ob = body.parent
    for mod in list(body.modifiers):
        if mod.type == 'ARMATURE':
            body.modifiers.remove(mod)
    current = np.array([v.co[:] for v in body.data.vertices])
    print('counts', len(current), len(warped))
    if len(current) != len(warped):
        raise SystemExit('vertex count mismatch')
    err = np.linalg.norm(current - warped, axis=1)
    arm_err = err[arm > 0.5]
    print('reproduced warp mm p50/p95/max', round(float(np.median(err)) * 1000, 2), round(float(np.percentile(err, 95)) * 1000, 2), round(float(err.max()) * 1000, 2))
    print('arm-member mm p95/max', round(float(np.percentile(arm_err, 95)) * 1000, 2), round(float(arm_err.max()) * 1000, 2))
    if np.percentile(arm_err, 95) > 0.002:
        raise SystemExit('arm fit does not match the blend, not writing')
    # The second pass folded every connected right shoulder vert onto the arm bone.
    # The plate is the part far from the arm axis. The arm tube stays on the bone.
    members = original[(arm > 0.5) & (original[:, 0] > 0)]
    center_y = float(np.median(members[:, 1]))
    center_z = float(np.median(members[:, 2]))
    radial = np.hypot(original[:, 1] - center_y, original[:, 2] - center_z)
    restore = (arm > 0.5) & (original[:, 0] > 0.12) & (original[:, 0] < 0.42) & (radial > 0.045)
    left = (original[:, 0] < -0.08) & (arm < 0.5) & (original[:, 2] > joints['UpperTorso'].z)
    left_pts = original[left]
    left_ids = np.flatnonzero(left)
    print('restore', int(restore.sum()), 'radial p50/p90', round(float(np.median(radial[arm > 0.5])), 3), round(float(np.percentile(radial[arm > 0.5], 90)), 3))
    if not (500 < int(restore.sum()) < 20000):
        raise SystemExit('restore set looks wrong')
    current[restore] = clean[restore]
    for v, p in zip(body.data.vertices, current):
        v.co = p
    # Weights: copy the matching left pauldron, swap side. Arm bones must not own the plate.
    groups = {g.name: g.index for g in body.vertex_groups}
    left_w = {}
    for vid in left_ids:
        pairs = []
        for g in body.data.vertices[vid].groups:
            name = body.vertex_groups[g.group].name
            if g.weight > 0.001:
                pairs.append((name, g.weight))
        left_w[vid] = pairs
    swapped = 0
    for vid in np.flatnonzero(restore):
        mirrored = original[vid].copy()
        mirrored[0] *= -1
        dist = np.linalg.norm(left_pts - mirrored, axis=1)
        src = left_ids[int(dist.argmin())]
        vid = int(vid)
        for name in groups:
            body.vertex_groups[name].remove([vid])
        for name, weight in left_w[src]:
            side = 'R' + name[1:] if name[:1] == 'L' else ('L' + name[1:] if name[:1] == 'R' else name)
            if side not in groups:
                side = name
            body.vertex_groups[side].add([int(vid)], weight, 'REPLACE')
        swapped += 1
    print('reweighted', swapped)
    body.data.update()
    mod = body.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    mod.object = rig_ob
    OUT.mkdir(parents=True, exist_ok=True)
    blend = OUT / 'higa_pauldron_fix.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    print('BLEND', blend)
    # Clay shots, rest pose, both pauldrons and a back view with arms out.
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
    scene.render.resolution_y = 800
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.45, 0.45, 0.45, 1)
    scene.view_settings.view_transform = 'AgX'
    body.data.materials.clear()
    mat = bpy.data.materials.new('Clay')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.78, 0.78, 0.78, 1)
    body.data.materials.append(mat)
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'PERSP'
    cam.data.lens = 48
    ld = bpy.data.lights.new('Key', 'AREA')
    ld.energy = 200
    ld.size = 1.0
    lamp = bpy.data.objects.new('Key', ld)
    scene.collection.objects.link(lamp)
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for sign, name in ((1, 'R'), (-1, 'L')):
        target = Vector((sign * 0.16, -0.02, 1.32))
        cam.location = target + Vector((sign * 0.38, -0.42, 0.18))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        lamp.location = cam.location
        lamp.rotation_euler = cam.rotation_euler
        scene.render.filepath = str(preview / (name + '.png'))
        bpy.ops.render.render(write_still=True)
    rig_ob.data.pose_position = 'POSE'
    for side, sign in (('R', 1), ('L', -1)):
        for bone_name in (side + 'UpArm', side + 'LowArm', side + 'Hand'):
            pb = rig_ob.pose.bones.get(bone_name)
            if pb is None:
                continue
            rest = (pb.bone.tail_local - pb.bone.head_local)
            if rest.length < 1e-6:
                continue
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = rest.normalized().rotation_difference(Vector((sign, 0, 0)))
    bpy.context.view_layer.update()
    scene.frame_set(1)
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 700
    cam.data.lens = 42
    cam.location = (0, -2.4, 1.25)
    cam.rotation_euler = (Vector((0, 0, 1.15)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    lamp.location = cam.location + Vector((0, 0, 0.4))
    lamp.rotation_euler = cam.rotation_euler
    scene.render.filepath = str(preview / 'back_tpose.png')
    bpy.ops.render.render(write_still=True)
    print('done')


if __name__ == '__main__':
    main()
