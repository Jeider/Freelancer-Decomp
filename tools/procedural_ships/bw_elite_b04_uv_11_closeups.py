"""Lower-wing camera inside the inter-deck space; no upper-wing occlusion."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from rh_concept_b_final_blender import C
OUT=Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_uv_11'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'bw_pir_elite_b04_animated.blend'))
scene=bpy.context.scene;scene.frame_set(1);cam=scene.camera
preferences=bpy.context.preferences.addons['cycles'].preferences
preferences.compute_device_type='OPTIX';preferences.get_devices()
for device in preferences.devices:device.use=device.type=='OPTIX'
scene.cycles.device='GPU'
center=C@Vector((3.3,-5,-.3));cam.location=center+(C@Vector((.1,1,.05))).normalized()*3
cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=5.2
scene.render.filepath=str(OUT/'lower_wing_top.png');bpy.ops.render.render(write_still=True)
