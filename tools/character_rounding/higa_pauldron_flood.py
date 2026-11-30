"""Mirror the left pauldron shell onto the right and take the plate off the arm bone.

Flood from the wing tip so the neck and the arm tube are not deleted.
"""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from blender_workspace import configure

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/rigged/higa_kaitlyn_rigged.blend'
OUT = ROOT / 'out/character_rounding/higa/pauldron_fix'
ARM = {'LUpArm', 'LLowArm', 'LHand', 'RUpArm', 'RLowArm', 'RHand'}


def flood(bm, seed, accept):
    seen = set()
    stack = [seed]
    while stack:
        v = stack.pop()
        if v.index in seen or not accept(v):
            continue
        seen.add(v.index)
        for e in v.link_edges:
            o = e.other_vert(v)
            if o.index not in seen:
                stack.append(o)
    return seen


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa - skinned Meshy mesh']
    rig = body.parent
    for mod in list(body.modifiers):
        if mod.type == 'ARMATURE':
            body.modifiers.remove(mod)
    mesh = body.data
    pts = np.array([v.co[:] for v in mesh.vertices])
    # Wing tips: outermost high plate, not the neck and not the hanging arm.
    left_seed = int(np.flatnonzero((pts[:, 0] < -0.18) & (pts[:, 2] > 1.48)).flat[np.argmax(pts[(pts[:, 0] < -0.18) & (pts[:, 2] > 1.48), 2])])
    right_seed = int(np.flatnonzero((pts[:, 0] > 0.18) & (pts[:, 2] > 1.48)).flat[np.argmax(pts[(pts[:, 0] > 0.18) & (pts[:, 2] > 1.48), 2])])
    print('seeds', left_seed, np.round(pts[left_seed], 3), right_seed, np.round(pts[right_seed], 3))
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()

    def plate(v, sign):
        # Stay on the wing. Do not cross the neck or drop into the arm.
        return sign * v.co.x > 0.07 and v.co.z > 1.36 and abs(v.co.y) < 0.16 and abs(v.co.x) < 0.30

    left_ids = flood(bm, bm.verts[left_seed], lambda v: plate(v, -1))
    right_ids = flood(bm, bm.verts[right_seed], lambda v: plate(v, 1))
    print('flood left', len(left_ids), 'right', len(right_ids))
    if not (200 < len(left_ids) < 8000 and 200 < len(right_ids) < 8000):
        raise SystemExit('flood size looks wrong')
    groups = {g.index: g.name for g in body.vertex_groups}
    src_weights = []
    ordered = sorted(left_ids)
    coords = []
    for vid in ordered:
        co = bm.verts[vid].co.copy()
        coords.append(co)
        src_weights.append([(groups[g.group], g.weight) for g in mesh.vertices[vid].groups if g.weight > 0.001])
    uv = bm.loops.layers.uv.active
    made = {}
    for vid, co in zip(ordered, coords):
        made[vid] = bm.verts.new((-co.x, co.y, co.z))
    bm.verts.ensure_lookup_table()
    copied = 0
    for face in list(bm.faces):
        ids = [v.index for v in face.verts]
        if any(i not in made for i in ids):
            continue
        try:
            new_face = bm.faces.new([made[i] for i in reversed(ids)])
        except ValueError:
            continue
        new_face.material_index = face.material_index
        if uv:
            for loop, src_loop in zip(new_face.loops, reversed(list(face.loops))):
                loop[uv].uv = src_loop[uv].uv
        copied += 1
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in right_ids], context='VERTS')
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    named = {g.name: g for g in body.vertex_groups}
    target = {tuple(np.round((-co.x, co.y, co.z), 5)): w for co, w in zip(coords, src_weights)}
    assigned = 0
    for vert in mesh.vertices:
        key = tuple(np.round(vert.co[:], 5))
        weights = target.get(key)
        if not weights or vert.co.x < 0:
            continue
        for name, weight in weights:
            side = ('R' + name[1:]) if name[:1] == 'L' else (('L' + name[1:]) if name[:1] == 'R' else name)
            if side not in named:
                side = name
            named[side].add([vert.index], float(weight), 'REPLACE')
        assigned += 1
    print('copied', copied, 'weighted', assigned, 'verts', len(mesh.vertices))
    mod = body.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    mod.object = rig
    mod.show_viewport = True
    mod.show_render = True
    OUT.mkdir(parents=True, exist_ok=True)
    blend = OUT / 'higa_pauldron_fix.blend'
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
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 700
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.42, 0.42, 1)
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
    cam.data.lens = 40
    ld = bpy.data.lights.new('Key', 'AREA')
    ld.energy = 180
    ld.size = 1
    lamp = bpy.data.objects.new('Key', ld)
    scene.collection.objects.link(lamp)
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)

    def shoot(name, loc, target):
        cam.location = loc
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        lamp.location = cam.location
        lamp.rotation_euler = cam.rotation_euler
        scene.render.filepath = str(preview / (name + '.png'))
        bpy.ops.render.render(write_still=True)

    shoot('back', Vector((0.05, -1.7, 1.45)), Vector((0, 0, 1.28)))
    # Pose both arms straight out, the way the user is looking at it.
    rig.data.pose_position = 'POSE'
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for side, sign in (('R', 1.0), ('L', -1.0)):
        for bone_name in (side + 'UpArm', side + 'LowArm', side + 'Hand'):
            pb = rig.pose.bones.get(bone_name)
            if pb is None:
                continue
            rest = (pb.bone.tail_local - pb.bone.head_local)
            if rest.length < 1e-6:
                continue
            pb.rotation_mode = 'QUATERNION'
            world_rest = (rig.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3() @ rest).normalized()
            want = Vector((sign, 0, 0))
            pb.rotation_quaternion = world_rest.rotation_difference(want)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    shoot('back_arms_out', Vector((0.05, -1.7, 1.45)), Vector((0, 0, 1.28)))
    print('BLEND', blend)


if __name__ == '__main__':
    main()
