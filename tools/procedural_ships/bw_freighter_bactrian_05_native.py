"""Offline construction reference: retail wing and engine ownership."""
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
from rh_concept_b_final_blender import C,mesh_object
ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_bactrian_05'
bpy.ops.wm.open_mainfile(filepath=str(OUT.parent/'bf28_bactrian_04/bw_pir_freighter_bf28.blend'))
scene=bpy.context.scene
configure_cycles_gpu(scene)
scene.cycles.samples=16
for o in list(bpy.data.objects):
    if o.type=='MESH':bpy.data.objects.remove(o,do_unlink=True)
data=json.loads((OUT/'native_reference.json').read_text('utf8'))
for entry in data['objects']:
    name=entry['name']
    colour=(.3,.34,.38)
    if '_eng_' in name:colour=(.08,.32,.6)
    elif 'wing2' in name:colour=(.72,.24,.05)
    elif 'boards' in name:colour=(.48,.41,.32)
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*colour,1)
    for group in entry['groups']:group['material']=name
    mesh_object(entry,name)
camera=scene.camera
for name,direction in [('native_mount',(-1,.22,1)),('native_rear',(0,0,1)),('native_side',(-1,0,0))]:
    target=C@Vector((-2.5,-.4,2.4))
    camera.location=target+(C@Vector(direction)).normalized()*70
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=13
    scene.render.resolution_x=1200;scene.render.resolution_y=900
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)
