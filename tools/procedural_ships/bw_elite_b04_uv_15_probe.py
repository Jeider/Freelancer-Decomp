"""Read-only picking audit of the two marked cockpit channels."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from rh_concept_b_final_blender import C
OUT = Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_uv_15'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'bw_pir_elite_b04.blend'))
scene = bpy.context.scene; scene.frame_set(1)
cam = scene.camera; center = C@Vector((0, .8, -2.2))
cam.location = center+(C@Vector((0, 1, -.4))).normalized()*25
cam.rotation_euler = (center-cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.ortho_scale = 8
bpy.context.view_layer.update()
rotation = cam.rotation_euler.to_matrix(); direction = rotation@Vector((0, 0, -1))
records = []
for x, y in [(550, 330), (600, 320), (560, 380), (480, 260), (650, 190), (600, 265),
             (1070, 320), (500, 380), (500, 510), (550, 610), (540, 200), (505, 280)]:
    origin = cam.location + rotation@Vector(((x/1600-.5)*8, (.5-y/1200)*6, 0))
    hit, loc, normal, index, obj, matrix = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), origin, direction)
    assert hit
    poly = obj.data.polygons[index]
    uv = [list(obj.data.uv_layers.active.data[i].uv) for i in poly.loop_indices]
    records.append(dict(pixel=[x, y], object=obj.name, face=index, material=obj.data.materials[poly.material_index].name,
                        position=list(C.transposed()@loc), normal=list(C.transposed()@normal), uv=uv,
                        front_facing=normal.dot(direction)<0))
(OUT/'channel_surface_picks.json').write_text(json.dumps(records, indent=2), encoding='utf8')
for r in records: print(r, flush=True)
