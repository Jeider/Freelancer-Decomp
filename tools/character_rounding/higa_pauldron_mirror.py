"""Replace only the right pauldron wing with a mirror of the left wing."""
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


def wing(pts, sign):
    # The intact plate only. Below this the hanging arm begins.
    return (np.sign(pts[:, 0]) == sign) & (np.abs(pts[:, 0]) > 0.09) & (np.abs(pts[:, 0]) < 0.28) & (pts[:, 2] > 1.40) & (pts[:, 2] < 1.64) & (np.abs(pts[:, 1]) < 0.13)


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
    left = wing(pts, -1)
    right = wing(pts, 1)
    print('left', int(left.sum()), 'right', int(right.sum()))
    if not (400 < int(left.sum()) < 8000):
        raise SystemExit('left wing selection looks wrong')
    groups = {g.index: g.name for g in body.vertex_groups}
    src_weights = []
    for vid in np.flatnonzero(left):
        pairs = []
        for g in mesh.vertices[int(vid)].groups:
            if g.weight > 0.001:
                pairs.append((groups[g.group], g.weight))
        src_weights.append(pairs)
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    left_ids = np.flatnonzero(left)
    made = {}
    for vid, weights in zip(left_ids, src_weights):
        co = bm.verts[int(vid)].co
        vert = bm.verts.new((-co.x, co.y, co.z))
        made[int(vid)] = (vert, weights)
    copied = 0
    for face in list(bm.faces):
        ids = [v.index for v in face.verts]
        if any(i not in made for i in ids):
            continue
        new_verts = [made[i][0] for i in reversed(ids)]
        try:
            new_face = bm.faces.new(new_verts)
        except ValueError:
            continue
        new_face.material_index = face.material_index
        if uv:
            for loop, src_loop in zip(new_face.loops, reversed(list(face.loops))):
                loop[uv].uv = src_loop[uv].uv
        copied += 1
    drop = [bm.verts[int(i)] for i in np.flatnonzero(right)]
    bmesh.ops.delete(bm, geom=drop, context='VERTS')
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    # New verts are the ones past the pre-delete count, but delete shifted indices.
    # Assign by matching mirrored coordinates.
    target = {tuple(np.round((-pts[i, 0], pts[i, 1], pts[i, 2]), 5)): w for i, w in zip(left_ids, src_weights)}
    named = {g.name: g for g in body.vertex_groups}
    assigned = 0
    for vert in mesh.vertices:
        key = tuple(np.round(vert.co[:], 5))
        if key not in target:
            continue
        for name, weight in target[key]:
            side = ('R' + name[1:]) if name[:1] == 'L' else (('L' + name[1:]) if name[:1] == 'R' else name)
            if side not in named:
                side = name
            named[side].add([vert.index], weight, 'REPLACE')
        assigned += 1
    print('copied faces', copied, 'weighted', assigned, 'verts', len(mesh.vertices))
    mod = body.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    mod.object = rig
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
    ld.energy = 180
    ld.size = 0.8
    lamp = bpy.data.objects.new('Key', ld)
    scene.collection.objects.link(lamp)
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    shots = {
        'R': (Vector((0.16, -0.02, 1.38)), Vector((0.42, -0.36, 0.16))),
        'L': (Vector((-0.16, -0.02, 1.38)), Vector((-0.42, -0.36, 0.16))),
        'back': (Vector((0, 0.02, 1.25)), Vector((0, -1.7, 0.15))),
    }
    for name, (target, offset) in shots.items():
        cam.location = target + offset
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        lamp.location = cam.location
        lamp.rotation_euler = cam.rotation_euler
        scene.render.filepath = str(preview / (name + '.png'))
        bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
