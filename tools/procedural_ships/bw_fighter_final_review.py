"""Offline GPU checks of fighter motion, shared elite damage, LODs and cargo."""
import hashlib
import json
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
import bpy
import numpy as np
from mathutils import Matrix
import bw_elite_final_review as reused
from rh_concept_b_final_blender import mesh_object

OUT=HERE.parents[1]/'out/ship_design/bw_family/fighter/bw_pir_fighter'
DATA=json.loads((OUT/'review.json').read_text(encoding='utf8'))
reused.OUT=OUT;reused.DATA=DATA;reused.helper.OUT=OUT;reused.helper.DATA=DATA


def view(scene,name,direction,scale=22,center=(0,.4,-2.7)):
    reused.render(scene,name,direction,scale,center)


def main():
    reused.helper.clear();reused.helper.materials();(OUT/'review').mkdir(exist_ok=True)
    for mat in bpy.data.materials:
        if not mat.use_nodes:continue
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        output=next((n for n in nodes if n.type=='OUTPUT_MATERIAL'),None)
        if output is None or not output.inputs['Surface'].links:continue
        source=output.inputs['Surface'].links[0].from_socket
        geo=nodes.new('ShaderNodeNewGeometry');transparent=nodes.new('ShaderNodeBsdfTransparent');mix=nodes.new('ShaderNodeMixShader')
        links.new(geo.outputs['Backfacing'],mix.inputs[0]);links.new(source,mix.inputs[1]);links.new(transparent.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],output.inputs['Surface'])
    scene=bpy.context.scene;scene.name='BW fighter | flight frame 61';objects={}
    for entry in DATA['objects']:objects[entry['name']]=mesh_object(entry,entry['name'])[0]
    for entry in DATA['objects']:
        obj=objects[entry['name']];obj['Native semantic owner']=entry['name']
        if entry['parent']:obj.parent=objects[entry['parent']]
    for frame,poses in DATA['frames'].items():
        for entry in DATA['objects']:
            obj=objects[entry['name']];world=reused.matrix(poses[entry['name'].lower()])
            parent=reused.matrix(poses[entry['parent'].lower()]) if entry['parent'] else Matrix.Identity(4)
            obj.rotation_mode='QUATERNION';obj.matrix_basis=parent.inverted()@world
            obj.keyframe_insert(data_path='location',frame=int(frame));obj.keyframe_insert(data_path='rotation_quaternion',frame=int(frame))
    for hp in DATA['hardpoints'].values():
        obj=bpy.data.objects.new(hp['name'],None);scene.collection.objects.link(obj);obj.empty_display_type='ARROWS';obj.empty_display_size=.15;obj.hide_render=True
        obj.parent=objects[hp['owner']];parent=reused.matrix(DATA['frames']['61'][hp['owner'].lower()])
        obj.matrix_basis=parent.inverted()@reused.matrix([hp['orientation'],hp['position']]);obj['Hardpoint name']=hp['name']
    scene.frame_start=1;scene.frame_end=221;scene.render.fps=40;scene.frame_set(61);reused.setup(scene)
    for frame,name in [(1,'Folded'),(61,'Flight'),(121,'Folded'),(181,'Flight'),(201,'Cargo open'),(221,'Cargo closed')]:scene.timeline_markers.new(name,frame=frame)
    view(scene,'flight_front.png',(10,7,-12));view(scene,'flight_rear.png',(10,5,12));view(scene,'flight_bottom.png',(9,-8,-10))
    scene.frame_set(1);view(scene,'folded_front.png',(10,7,-12));scene.frame_set(201)
    view(scene,'cargo_open.png',(1,3,-2),5,(0,1.3,1.3));scene.frame_set(61)
    for level,parts in enumerate(DATA['levels'],1):
        s=reused.assembly('LOD '+str(level),parts)
        view(s,'lod'+str(level)+'_front.png',(10,7,-12));view(s,'lod'+str(level)+'_bottom.png',(9,-8,-10))
    for level,parts in enumerate([DATA['world'],*DATA['levels']]):
        s=reused.assembly('Damage LOD '+str(level),parts,True,level)
        view(s,'damage_lod'+str(level)+'_rear.png',(10,5,12))
        if level==0:view(s,'damage_bottom.png',(9,-8,-10));view(s,'damage_close.png',(6,3,8),12,(0,-.1,2))
    bpy.context.window.scene=scene;scene.frame_set(61)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.overlay.show_extras=False;area.spaces.active.shading.type='MATERIAL';area.spaces.active.shading.show_backface_culling=True
    for im in bpy.data.images:
        if im.source=='FILE':im.pack()
    path=OUT/'bw_pir_fighter.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path))
    scene=bpy.data.scenes['BW fighter | flight frame 61'];bpy.context.window.scene=scene;error=0
    for frame in (1,31,61,91,121,181,191,201,221):
        scene.frame_set(frame)
        for entry in DATA['objects']:
            actual=scene.objects[entry['name']].matrix_world;expected=reused.matrix(DATA['frames'][str(frame)][entry['name'].lower()])
            error=max(error,float(np.max(abs(np.array(actual)-np.array(expected)))))
    assert error<2e-5,error
    scene.frame_set(61);hp_error=0
    for hp in DATA['hardpoints'].values():hp_error=max(hp_error,float(np.max(abs(np.array(scene.objects[hp['name']].matrix_world)-np.array(reused.matrix([hp['orientation'],hp['position']]))))))
    assert hp_error<2e-5,hp_error
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    reused.helper.dump('blend_check.json',dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),cmp_sha256=DATA['cmp_sha256'],saved_reopened=True,
        frame=61,max_matrix_error=error,max_hp_error=hp_error,hardpoints=len(DATA['hardpoints']),device=configure_cycles_gpu(scene),
        cycles_backface_culling='Geometry.Backfacing -> transparent shader',scenes=[s.name for s in bpy.data.scenes]))
    print('FIGHTER BLEND VERIFIED',error,hp_error,flush=True)


if __name__=='__main__':main()
