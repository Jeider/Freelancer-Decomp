"""Offline back-face inspection of the two revised BF28/05 areas."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix,Vector

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_05'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'bw_pir_freighter_bf28.blend'))
scene=bpy.context.scene
configure_cycles_gpu(scene)
report=json.loads((OUT/'validation.json').read_text('utf8'))
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
# Update deferred camera transforms before recording them. Original PNG renders
# already evaluated the graph; their earlier report cached the previous matrix.
for name,position,direction,fit in [
        ('front_quarter',(0,1,-2),(-1.28,.57,-1),True),
        ('rear_quarter',(0,1,-2),(-1.05,.72,1.45),True),
        ('flank_depths',(-3.6,3.25,.15),(-1,.25,-.28),False),
        ('lid_facets',(0,4.25,.25),(-.65,1.1,1),False)]:
    center=C@Vector(position);camera=scene.camera
    camera.location=center+(C@Vector(direction)).normalized()*80
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    if fit:
        rotation=camera.rotation_euler.to_matrix()
        points=[rotation.transposed()@(o.matrix_world@v.co-center)
                for o in scene.objects if o.type=='MESH' for v in o.data.vertices]
        midpoint=Vector([(min(p[i] for p in points)+max(p[i] for p in points))/2 for i in (0,1)]+[0])
        camera.location+=rotation@midpoint
    bpy.context.view_layer.update()
    report['cameras'][name]['matrix']=[list(r) for r in camera.matrix_world]
for material in bpy.data.materials:
    if not material.use_nodes or not material.name.startswith(('Clay','Native glazing')):
        continue
    nodes=material.node_tree.nodes;links=material.node_tree.links
    output=nodes.get('Material Output')
    shader=output.inputs['Surface'].links[0].from_socket
    geometry=nodes.new('ShaderNodeNewGeometry')
    transparent=nodes.new('ShaderNodeBsdfTransparent')
    mix=nodes.new('ShaderNodeMixShader')
    links.new(geometry.outputs['Backfacing'],mix.inputs[0])
    links.new(shader,mix.inputs[1]);links.new(transparent.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],output.inputs['Surface'])
for name in ('flank_depths','lid_facets'):
    view=report['cameras'][name]
    scene.camera.matrix_world=Matrix(view['matrix'])
    scene.camera.data.ortho_scale=view['scale']
    scene.render.resolution_x=view['width'];scene.render.resolution_y=view['height']
    scene.render.filepath=str(OUT/(name+'_backfaces.png'))
    bpy.ops.render.render(write_still=True)
# Inspection does not save over the authored scene or alter its archive hash.
report['backface_inspection']=['flank_depths_backfaces.png','lid_facets_backfaces.png']
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
