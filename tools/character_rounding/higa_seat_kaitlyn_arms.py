"""Remove the leftover Higa arm stubs and seat the Kaitlyn arms into the pauldrons.

The arm mesh is translated as a rigid piece. Its shape is not changed.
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
SRC = ROOT / 'out/character_rounding/higa/kaitlyn_arms/higa_on_kaitlyn.blend'
OUT = ROOT / 'out/character_rounding/higa/kaitlyn_arms'


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa scaled to Kaitlyn']
    arms = bpy.data.objects['Kaitlyn arms']
    for ob in (body, arms):
        for mod in ob.modifiers:
            if mod.type == 'ARMATURE':
                mod.show_viewport = False
                mod.show_render = False
    pts = np.array([v.co[:] for v in body.data.vertices])
    # Stubs are the thin torn tubes still sticking out of the plate.
    stub = (np.abs(pts[:, 0]) > 0.20) & (np.abs(pts[:, 0]) < 0.40) & (pts[:, 2] > 1.22) & (pts[:, 2] < 1.52) & (np.abs(pts[:, 1]) < 0.08)
    print('stub verts', int(stub.sum()))
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(body.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[int(i)] for i in np.flatnonzero(stub)], context='VERTS')
    bmesh.update_edit_mesh(body.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    arm_pts = np.array([v.co[:] for v in arms.data.vertices])
    for sign in (1.0, -1.0):
        side = np.sign(arm_pts[:, 0]) == sign
        top = arm_pts[side]
        top = top[top[:, 2] > np.percentile(top[:, 2], 90)]
        center = top.mean(0)
        # Seat the cuff under the plate, just outboard of the shoulder joint.
        target = np.array([sign * 0.22, -0.02, 1.46])
        delta = target - center
        arm_pts[side] += delta
        print('arm', int(sign), 'delta', np.round(delta, 3))
    for v, p in zip(arms.data.vertices, arm_pts):
        v.co = p
    arms.data.update()
    for ob in (body, arms):
        for mod in ob.modifiers:
            if mod.type == 'ARMATURE':
                mod.show_viewport = True
                mod.show_render = True
    blend = OUT / 'higa_on_kaitlyn.blend'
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
    scene.camera = bpy.data.objects['Camera']
    preview = OUT / 'preview'
    shots = {
        'front': ((0, 4.2, 0.8), 1.7),
        'side': ((4.2, 0.15, 0.8), 1.7),
        'shoulder': ((1.15, 1.5, 1.28), 0.65),
    }
    for label, (loc, ortho) in shots.items():
        scene.camera.location = loc
        scene.camera.data.ortho_scale = ortho
        target_z = 1.25 if label == 'shoulder' else 0.8
        scene.camera.rotation_euler = (Vector((0.16 if label == 'shoulder' else 0, 0, target_z)) - scene.camera.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / (label + '.png'))
        bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
