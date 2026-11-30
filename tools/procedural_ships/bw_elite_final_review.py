"""GPU review of exported BW B04 assets and a verified animated authoring blend."""
import sys,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design');sys.path.insert(0,str(HERE))
import bpy,numpy as np
from mathutils import Matrix,Vector
import bw_elite_final_blender as helper
from rh_concept_b_final_blender import mesh_object,C
OUT=helper.OUT;DATA=json.loads((OUT/'review.json').read_text(encoding='utf8'));helper.DATA=DATA


def matrix(rt):
    r,t=rt;result=(C@Matrix(r)@C.transposed()).to_4x4();result.translation=C@Vector(t);return result


def setup(scene):
    configure_cycles_gpu(scene);scene.cycles.samples=16;scene.cycles.use_denoising=True
    scene.render.resolution_x=1250;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False;scene.view_settings.view_transform='Standard';scene.view_settings.look='None'
    scene.world=bpy.data.worlds.new(scene.name+' world');scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.19,.22,.25,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
    for i,(loc,power,size) in enumerate([((2,12,-7),1800,10),((-10,3,1),1300,8),((0,7,10),1500,9),((4,-11,-1),950,8)]):
        light=bpy.data.lights.new(scene.name+' light '+str(i),'AREA');light.energy=power;light.shape='DISK';light.size=size
        ob=bpy.data.objects.new(light.name,light);scene.collection.objects.link(ob);ob.location=C@Vector(loc);ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.objects.new(scene.name+' camera',bpy.data.cameras.new(scene.name+' lens'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.clip_end=250


def render(scene,name,direction,scale=23,center=(0,-1.7,-2.6)):
    bpy.context.window.scene=scene;target=C@Vector(center);cam=scene.camera;cam.location=target+(C@Vector(direction)).normalized()*50
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
    scene.render.filepath=str(OUT/'review'/name)
    if '--skip-renders' not in sys.argv:bpy.ops.render.render(write_still=True)


def assembly(name,parts,damaged=False,level=0):
    scene=bpy.data.scenes.new(name);bpy.context.window.scene=scene
    detached={x[k] for x in DATA['damage'] for k in ('part','visual')}
    detached.update(DATA.get('damage_extra_owners',[]))
    for n,gs in parts.items():
        if damaged and n in detached:continue
        mesh_object(dict(groups=gs),n+' '+name)
    if damaged:
        for e in DATA['damage']:mesh_object(dict(groups=e['levels'][level]),'Torn '+e['name']+' '+name)
    setup(scene);return scene


def main(model_name='bw_pir_elite',wing_duration=1.5):
    helper.clear();helper.materials();(OUT/'review').mkdir(exist_ok=True)
    # Cycles does not obey the viewport's culling toggle. Explicitly discard
    # backfaces in the preview shader, without altering the exported materials.
    for mat in bpy.data.materials:
        if not mat.use_nodes:continue
        nodes=mat.node_tree.nodes;links=mat.node_tree.links;out=next((n for n in nodes if n.type=='OUTPUT_MATERIAL'),None)
        if out is None or not out.inputs['Surface'].links:continue
        original=out.inputs['Surface'].links[0].from_socket
        geometry=nodes.new('ShaderNodeNewGeometry');transparent=nodes.new('ShaderNodeBsdfTransparent');mix=nodes.new('ShaderNodeMixShader')
        links.new(geometry.outputs['Backfacing'],mix.inputs[0]);links.new(original,mix.inputs[1]);links.new(transparent.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],out.inputs['Surface'])
    scene=bpy.context.scene;scene.name='01 Animated ship - flight 61';objects={}
    for e in DATA['objects']:objects[e['name']]=mesh_object(e,e['name'])[0]
    for e in DATA['objects']:
        ob=objects[e['name']];ob['Native semantic owner']=e['name']
        if e['parent']:ob.parent=objects[e['parent']]
    for frame,poses in DATA['frames'].items():
        for e in DATA['objects']:
            ob=objects[e['name']];world=matrix(poses[e['name'].lower()]);parent=matrix(poses[e['parent'].lower()]) if e['parent'] else Matrix.Identity(4)
            ob.rotation_mode='QUATERNION';ob.matrix_basis=parent.inverted()@world
            ob.keyframe_insert(data_path='location',frame=int(frame));ob.keyframe_insert(data_path='rotation_quaternion',frame=int(frame))
    for h in DATA['hardpoints'].values():
        ob=bpy.data.objects.new(h['name'],None);scene.collection.objects.link(ob);ob.empty_display_type='ARROWS';ob.empty_display_size=.15;ob.hide_render=True
        ob.parent=objects[h['owner']];parent=matrix(DATA['frames']['61'][h['owner'].lower()]);ob.matrix_basis=parent.inverted()@matrix([h['orientation'],h['position']]);ob['Hardpoint name']=h['name'];ob['hardpoint_kind']=h['kind']
    scene.frame_start=1;scene.frame_end=221;scene.render.fps=round(60/wing_duration);scene.frame_set(61);setup(scene)
    for frame,name in [(1,'Folded'),(61,'Flight'),(121,'Folded'),(181,'Flight'),(201,'Cargo open'),(221,'Cargo closed')]:scene.timeline_markers.new(name,frame=frame)
    render(scene,'flight_front.png',(10,7,-12));render(scene,'flight_rear.png',(10,5,12));render(scene,'flight_bottom.png',(9,-8,-10));render(scene,'flight_side.png',(15,0,0))
    scene.frame_set(1);render(scene,'folded_front.png',(10,7,-12));render(scene,'folded_rear.png',(10,5,12))
    scene.frame_set(201);render(scene,'cargo_open.png',(1,3,-2),5,(0,1.3,1.3));scene.frame_set(61)
    for level,parts in enumerate(DATA['levels'],1):
        s=assembly('LOD '+str(level),parts);render(s,'lod'+str(level)+'_front.png',(10,7,-12));render(s,'lod'+str(level)+'_rear.png',(10,5,12))
    for level,parts in enumerate([DATA['world'],*DATA['levels']]):
        s=assembly('Damage LOD '+str(level),parts,True,level)
        render(s,'damage_lod'+str(level)+'_rear.png',(10,5,12));render(s,'damage_lod'+str(level)+'_bottom.png',(9,-8,-10))
        if level==0:
            render(s,'damage_upper.png',(6,3,8),12,(0,-.1,2));render(s,'damage_lower.png',(7,4,9),9,(0,-4.9,-.4))
    # Save every cap separately in a scene for culling/edge inspection.
    s=bpy.data.scenes.new('Damage cap inspection');bpy.context.window.scene=s
    for e in DATA['damage']:
        ob,_=mesh_object(e,e['name']);ob['Receiving damage part']=e['part']
    setup(s);render(s,'caps_only.png',(9,6,12),18,(0,-2.4,1))
    bpy.context.window.scene=scene;scene.frame_set(61)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.overlay.show_extras=False;area.spaces.active.shading.type='MATERIAL';area.spaces.active.shading.show_backface_culling=True
    for im in bpy.data.images:
        if im.source=='FILE':im.pack()
    path=OUT/(model_name+'.blend');bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path))
    scene=bpy.data.scenes['01 Animated ship - flight 61'];bpy.context.window.scene=scene;error=0
    for frame in (1,31,61,91,121,181,191,201,221):
        scene.frame_set(frame)
        for e in DATA['objects']:
            actual=scene.objects[e['name']].matrix_world;expected=matrix(DATA['frames'][str(frame)][e['name'].lower()]);error=max(error,float(np.max(abs(np.array(actual)-np.array(expected)))))
    assert error<2e-5,error
    scene.frame_set(61);hp_error=0
    for h in DATA['hardpoints'].values():hp_error=max(hp_error,float(np.max(abs(np.array(scene.objects[h['name']].matrix_world)-np.array(matrix([h['orientation'],h['position']]))))))
    assert hp_error<2e-5,hp_error
    bpy.ops.wm.save_as_mainfile(filepath=str(path));helper.dump('blend_check.json',dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),cmp_sha256=DATA['cmp_sha256'],saved_reopened=True,frame=61,max_matrix_error=error,max_hp_error=hp_error,hardpoints=57,device=configure_cycles_gpu(scene),scenes=[s.name for s in bpy.data.scenes]))
    report=json.loads((OUT/'blend_check.json').read_text());report['cycles_backface_culling']='Geometry.Backfacing -> transparent shader';helper.dump('blend_check.json',report)
    print('REVIEW BLEND VERIFIED',error,hp_error,flush=True)


if __name__=='__main__':main()
