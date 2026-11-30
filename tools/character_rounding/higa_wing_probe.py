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
pts = np.array([v.co[:] for v in body.data.vertices])
for z0 in (1.38, 1.42, 1.46, 1.50):
    m = (pts[:, 0] < -0.11) & (pts[:, 0] > -0.27) & (pts[:, 2] > z0) & (np.abs(pts[:, 1]) < 0.12)
    print('z', z0, int(m.sum()))
# color a candidate and render
mask = (pts[:, 0] < -0.11) & (pts[:, 0] > -0.27) & (pts[:, 2] > 1.42) & (np.abs(pts[:, 1]) < 0.11)
mesh = body.data
mesh.materials.clear()
base = bpy.data.materials.new('Base')
mark = bpy.data.materials.new('Mark')
for mat, color in ((base, (0.75, 0.75, 0.75, 1)), (mark, (0.8, 0.25, 0.2, 1))):
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = color
    mesh.materials.append(mat)
for poly in mesh.polygons:
    poly.material_index = 1 if all(mask[i] for i in poly.vertices) else 0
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
scene.render.resolution_x = 700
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
cam.data.lens = 50
target = Vector((-0.16, -0.02, 1.42))
cam.location = target + Vector((-0.35, -0.4, 0.12))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
ld = bpy.data.lights.new('Key', 'AREA')
ld.energy = 150
ld.size = 0.7
lamp = bpy.data.objects.new('Key', ld)
scene.collection.objects.link(lamp)
lamp.location = cam.location
lamp.rotation_euler = cam.rotation_euler
OUT.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(OUT / 'wing_mark.png')
bpy.ops.render.render(write_still=True)
