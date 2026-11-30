"""Scale the raw Meshy mesh to Kaitlyn before any skeleton fit.

Feet stay on the ground. One uniform factor, from Higa's shoulder line to
Kaitlyn's shoulder joint. No limb warp.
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
ART = Path('D:/work/MESHY/higa1')
OUT = ROOT / 'out/character_rounding/higa/scaled'
GROUND = 0.96956336
# Kaitlyn RUpArm, game Y + ground.
KAITLYN_SHOULDER_Z = 0.426 + GROUND
KAITLYN_NECK_Z = 0.529 + GROUND
KAITLYN_HEAD_Z = 0.566 + GROUND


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
    oriented, axes = higa_rig.orient(body)
    for v, p in zip(body.data.vertices, oriented):
        v.co = p
    body.data.update()
    pts = np.array([v.co[:] for v in body.data.vertices])
    height = float(pts[:, 2].max())
    # Shoulder line: widest band in the upper torso, not the outstretched hands.
    z = pts[:, 2]
    best = None
    for sample in np.linspace(height * 0.68, height * 0.84, 18):
        sl = pts[np.abs(z - sample) < height * 0.015]
        if len(sl) < 80:
            continue
        width = float(np.percentile(np.abs(sl[:, 0]), 90))
        if best is None or width > best[0]:
            best = (width, float(sample), len(sl))
    shoulder_z, shoulder_w = best[1], best[0]
    scale = KAITLYN_SHOULDER_Z / shoulder_z
    print('raw height', round(height, 3), 'shoulder z', round(shoulder_z, 3), 'width', round(shoulder_w, 3))
    print('scale', round(scale, 4), 'new height', round(height * scale, 3), 'new shoulder', round(shoulder_z * scale, 3))
    print('kaitlyn shoulder/neck/head', round(KAITLYN_SHOULDER_Z, 3), round(KAITLYN_NECK_Z, 3), round(KAITLYN_HEAD_Z, 3))
    print('axes', axes)
    pts *= scale
    for v, p in zip(body.data.vertices, pts):
        v.co = p
    body.data.update()
    body.name = 'Higa scaled to Kaitlyn'
    # Markers for the skeleton points the next fit has to hit. Not a rig yet.
    for name, loc in (
        ('Kaitlyn shoulder', (0.161, -0.016, KAITLYN_SHOULDER_Z)),
        ('Kaitlyn neck', (0.002, -0.003, KAITLYN_NECK_Z)),
        ('Kaitlyn head', (0.001, -0.003, KAITLYN_HEAD_Z)),
    ):
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = 'PLAIN_AXES'
        empty.empty_display_size = 0.08
        empty.location = loc
        bpy.context.collection.objects.link(empty)
    blend = OUT / 'higa_scaled.blend'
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
    scene.render.resolution_y = 1100
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.16, 0.16, 1)
    scene.view_settings.view_transform = 'AgX'
    for loc, power in (((-2.0, 3.0, 2.2), 300), ((2.2, 1.2, 1.6), 160)):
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
    for label, loc in (('front', (0, 4.0, 0.75)), ('side', (4.0, 0.2, 0.75))):
        cam.location = loc
        cam.rotation_euler = (Vector((0, 0, 0.75)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / (label + '.png'))
        bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
