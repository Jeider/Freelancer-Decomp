"""Replace the right pauldron wing with a mirror of the left. Neck and arm stay."""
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
    return (
        np.sign(pts[:, 0]) == sign
        and False
    )


def mask(pts, sign):
    return (np.sign(pts[:, 0]) == sign) & (np.abs(pts[:, 0]) > 0.12) & (np.abs(pts[:, 0]) < 0.27) & (pts[:, 2] > 1.42) & (pts[:, 2] < 1.62) & (np.abs(pts[:, 1]) < 0.11)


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
    left = mask(pts, -1)
    right = mask(pts, 1)
    print('left', int(left.sum()), 'right', int(right.sum()))
    if not (300 < int(left.sum()) < 6000):
        raise SystemExit('wing count %s' % int(left.sum()))
    groups = {g.index: g.name for g in body.vertex_groups}
    left_ids = [int(i) for i in np.flatnonzero(left)]
    weights = [[(groups[g.group], g.weight) for g in mesh.vertices[i].groups if g.weight > 0.001] for i in left_ids]
    coords = [mesh.vertices[i].co.copy() for i in left_ids]
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    made = {vid: bm.verts.new((-co.x, co.y, co.z)) for vid, co in zip(left_ids, coords)}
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
            for loop, src in zip(new_face.loops, reversed(list(face.loops))):
                loop[uv].uv = src[uv].uv
        copied += 1
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[int(i)] for i in np.flatnonzero(right)], context='VERTS')
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    named = {g.name: g for g in body.vertex_groups}
    target = {tuple(np.round((-co.x, co.y, co.z), 5)): w for co, w in zip(coords, weights)}
    for vert in mesh.vertices:
        found = target.get(tuple(np.round(vert.co[:], 5)))
        if not found or vert.co.x < 0:
            continue
        for name, weight in found:
            side = ('R' + name[1:]) if name[:1] == 'L' else (('L' + name[1:]) if name[:1] == 'R' else name)
            if side not in named:
                side = name
            named[side].add([vert.index], float(weight), 'REPLACE')
    print('copied', copied, 'verts', len(mesh.vertices))
    body.modifiers.new('Native Kaitlyn skin', 'ARMATURE').object = rig
    OUT.mkdir(parents=True, exist_ok=True)
    blend = OUT / 'higa_pauldron_fix.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 10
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
    cam.data.lens = 40
    ld = bpy.data.lights.new('Key', 'AREA')
    ld.energy = 160
    ld.size = 1
    lamp = bpy.data.objects.new('Key', ld)
    scene.collection.objects.link(lamp)
    cam.location = (0.05, -1.7, 1.48)
    cam.rotation_euler = (Vector((0, 0, 1.30)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    lamp.location = cam.location
    lamp.rotation_euler = cam.rotation_euler
    scene.render.filepath = str(OUT / 'preview' / 'back.png')
    bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
