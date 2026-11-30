import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from blender_workspace import configure

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/rigged/higa_kaitlyn_rigged.blend'
OUT = ROOT / 'out/character_rounding/higa/pauldron_fix/preview'
bpy.ops.wm.open_mainfile(filepath=str(SRC))
configure('character_rounding')
body = bpy.data.objects['Higa - skinned Meshy mesh']
for mod in body.modifiers:
    mod.show_render = False
mesh = body.data
pts = np.array([v.co[:] for v in mesh.vertices])
arm_names = {'LUpArm', 'LLowArm', 'LHand', 'RUpArm', 'RLowArm', 'RHand'}
arm_idx = {g.index for g in body.vertex_groups if g.name in arm_names}
weights = np.zeros(len(pts))
for v in mesh.vertices:
    weights[v.index] = sum(g.weight for g in v.groups if g.group in arm_idx)
shoulder = (np.abs(pts[:, 0]) > 0.08) & (np.abs(pts[:, 0]) < 0.30) & (pts[:, 2] > 1.22) & (pts[:, 2] < 1.66)
print('shoulder', int(shoulder.sum()))
print('left low-arm-weight', int((shoulder & (pts[:, 0] < 0) & (weights < 0.25)).sum()))
print('right high-arm-weight', int((shoulder & (pts[:, 0] > 0) & (weights > 0.5)).sum()))
print('left high-arm-weight', int((shoulder & (pts[:, 0] < 0) & (weights > 0.5)).sum()))
mesh.materials.clear()
colors = {
    'base': (0.75, 0.75, 0.75, 1),
    'good': (0.2, 0.65, 0.35, 1),
    'bad': (0.8, 0.2, 0.15, 1),
}
for name, color in colors.items():
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = color
    mesh.materials.append(mat)
good = shoulder & (pts[:, 0] < 0) & (weights < 0.25)
bad = shoulder & (pts[:, 0] > 0) & (weights > 0.5)
for poly in mesh.polygons:
    ids = list(poly.vertices)
    if all(good[i] for i in ids):
        poly.material_index = 1
    elif all(bad[i] for i in ids):
        poly.material_index = 2
    else:
        poly.material_index = 0
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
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
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.4, 0.4, 0.4, 1)
scene.view_settings.view_transform = 'AgX'
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = 'PERSP'
cam.data.lens = 40
target = Vector((0, 0.0, 1.35))
cam.location = target + Vector((0.15, -1.5, 0.25))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
ld = bpy.data.lights.new('Key', 'AREA')
ld.energy = 160
ld.size = 1
lamp = bpy.data.objects.new('Key', ld)
scene.collection.objects.link(lamp)
lamp.location = cam.location
lamp.rotation_euler = cam.rotation_euler
scene.render.filepath = str(OUT / 'weight_mark.png')
bpy.ops.render.render(write_still=True)
