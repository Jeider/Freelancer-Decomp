"""Measure how far the right pauldron moved, then put that shell back.

Does not write a blend unless the restored shell stays on the shoulder.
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
import higa_pauldron_fix as fit

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/rigged/higa_kaitlyn_rigged.blend'
OUT = ROOT / 'out/character_rounding/higa/pauldron_fix'


def main():
    clean, warped, arm, original, _uv, joints = fit.clean_and_warped()
    shoulder = float(np.max(original[:, 2]) * 0.78)
    # height*scale is max z of original after scale. shoulder_line used that.
    shoulder = float(original[:, 2].max() * 0.78)
    print('shoulder_line', round(shoulder, 3), 'joints RUpArm', np.round(joints['RUpArm'], 3))
    moved = np.linalg.norm(warped - clean, axis=1)
    right = (arm > 0.5) & (original[:, 0] > 0)
    print('right arm', int(right.sum()), 'moved>2cm', int((right & (moved > 0.02)).sum()))
    xs = original[right, 0]
    for lo, hi in ((0.15, 0.25), (0.25, 0.35), (0.35, 0.50), (0.50, 0.90)):
        sl = right & (original[:, 0] >= lo) & (original[:, 0] < hi)
        if not sl.any():
            continue
        print('x', lo, hi, 'n', int(sl.sum()), 'move mm p50', round(float(np.median(moved[sl])) * 1000, 1),
              'clean z', round(float(np.median(clean[sl, 2])), 3), 'warped z', round(float(np.median(warped[sl, 2])), 3))
    # Pauldron shell: on the shoulder, not the arm reaching out.
    plate = right & (original[:, 0] < 0.36) & (original[:, 2] > shoulder - 0.04) & (moved > 0.015)
    print('plate', int(plate.sum()), 'clean xyz', np.round(clean[plate].mean(0), 3), 'warped xyz', np.round(warped[plate].mean(0), 3))
    print('plate clean x', np.round(np.percentile(clean[plate, 0], [5, 50, 95]), 3), 'z', np.round(np.percentile(clean[plate, 2], [5, 50, 95]), 3))
    print('plate warped x', np.round(np.percentile(warped[plate, 0], [5, 50, 95]), 3), 'z', np.round(np.percentile(warped[plate, 2], [5, 50, 95]), 3))
    left = (arm < 0.5) & (original[:, 0] < -0.10) & (original[:, 0] > -0.36) & (original[:, 2] > shoulder - 0.02)
    print('left ref', int(left.sum()), 'xyz', np.round(warped[left].mean(0), 3) if left.any() else None)

    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa - skinned Meshy mesh']
    rig = body.parent
    for mod in list(body.modifiers):
        if mod.type == 'ARMATURE':
            body.modifiers.remove(mod)
    mesh = body.data
    current = np.array([v.co[:] for v in mesh.vertices])
    err = np.linalg.norm(current - warped, axis=1)
    print('match mm max', round(float(err.max()) * 1000, 2))
    if err.max() > 0.001:
        raise SystemExit('blend does not match reproduced fit')
    # Put the folded plate back to the pre-arm position, same treatment as the left.
    current[plate] = clean[plate]
    span = current[plate].max(0) - current[plate].min(0)
    print('restored span', np.round(span, 3), 'center', np.round(current[plate].mean(0), 3))
    if span[0] > 0.45:
        raise SystemExit('restored plate still reaches out like an arm, not writing')
    for v, p in zip(mesh.vertices, current):
        v.co = p
    groups = {g.name: g for g in body.vertex_groups}
    # Keep the plate on the torso, not on the arm, or it leaves again when the arm poses.
    torso = ('Spine3', 'RCollarBone', 'UpperTorso')
    for name in ('RUpArm', 'RLowArm', 'RHand', 'RCollarBone', 'Spine3', 'UpperTorso'):
        if name in groups:
            groups[name].remove([int(i) for i in np.flatnonzero(plate)])
    for name, weight in (('Spine3', 0.55), ('RCollarBone', 0.35), ('UpperTorso', 0.10)):
        groups[name].add([int(i) for i in np.flatnonzero(plate)], weight, 'REPLACE')
    mesh.update()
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
    scene.render.resolution_x = 900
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
    cam.data.lens = 42
    ld = bpy.data.lights.new('Key', 'AREA')
    ld.energy = 170
    ld.size = 0.9
    lamp = bpy.data.objects.new('Key', ld)
    scene.collection.objects.link(lamp)
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for name, loc, target in (
        ('back', (0.05, -1.65, 1.45), (0, 0, 1.30)),
        ('R', (0.55, -0.45, 1.42), (0.16, -0.02, 1.36)),
    ):
        cam.location = loc
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        lamp.location = cam.location
        lamp.rotation_euler = cam.rotation_euler
        scene.render.filepath = str(preview / (name + '.png'))
        bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
