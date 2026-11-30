"""Small isolated Cycles render to verify the shared GPU configuration."""
import json
import bpy
from blender_workspace import configure, configure_cycles_gpu

cache = configure('ship_design')
bpy.ops.wm.read_factory_settings(use_empty=False)
configure('ship_design')
scene = bpy.context.scene
device = configure_cycles_gpu(scene)
scene.render.resolution_x = scene.render.resolution_y = 32
scene.render.resolution_percentage = 100
scene.cycles.samples = 2
bpy.ops.render.render()
report = dict(device, render_completed=True, blender_version=bpy.app.version_string)
(cache / 'gpu_validation.json').write_text(json.dumps(report, indent=2), encoding='utf8')
print(json.dumps(report), flush=True)
