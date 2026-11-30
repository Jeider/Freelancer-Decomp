"""Two untextured decision views and an editable BF28/03; no game build."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
from rh_concept_b_final_blender import mesh_object,C

OUT=HERE.parents[1]/'out/ship_design/bw_family/freighter/prototypes/bf28_03'
data=json.loads((OUT/'geometry.json').read_text('utf8'))
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.name='BF28 03 | untextured contour decision'
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.095,.105,.12,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
scene.view_settings.view_transform='AgX'
report=configure_cycles_gpu(scene);scene.cycles.samples=20
scene.cycles.use_denoising=True
scene.render.resolution_x=1234;scene.render.resolution_y=770
scene.render.resolution_percentage=100
clay=bpy.data.materials.new('Neutral clay | no textures');clay.use_nodes=True
clay.diffuse_color=(.52,.55,.58,1)
p=clay.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=clay.diffuse_color
p.inputs['Roughness'].default_value=.8
glass=bpy.data.materials.new('Native window | plain dark');glass.use_nodes=True
glass.diffuse_color=(.11,.15,.18,1)
glass.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=glass.diffuse_color
objects=[]
for entry in data['objects']:
    obj,_=mesh_object(entry,entry['name'],position_decimals=7)
    obj.data.materials.clear();obj.data.materials.append(glass if entry.get('glass') else clay)
    for poly in obj.data.polygons:poly.material_index=0
    obj['Stage']='Primary shape only; no additional detail or UV work'
    obj['Native window unchanged']=entry.get('native',False)
    objects.append(obj)

studio=bpy.data.collections.new('Studio | hidden in viewport');scene.collection.children.link(studio)
target=C@Vector((0,1,-2))
for name,loc,power,size in [('Key',(-15,27,-15),12000,14),('Fill',(18,13,-3),6500,16),('Rear',(2,18,22),9000,12)]:
    light=bpy.data.lights.new(name,'AREA');light.energy=power;light.shape='DISK';light.size=size
    obj=bpy.data.objects.new(name,light);studio.objects.link(obj);obj.location=C@Vector(loc)
    obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
camera_data=bpy.data.cameras.new('Matched art camera');cam=bpy.data.objects.new('Matched art camera',camera_data)
studio.objects.link(cam);scene.camera=cam;camera_data.type='ORTHO';camera_data.clip_end=500
proj=data['projection'];scale=proj['scale'];right=C@Vector(proj['u'])/scale;up=-(C@Vector(proj['v']))/scale
back=right.cross(up).normalized()
rotation=Matrix((right,up,back)).transposed()
ox,oy=proj['origin']
center=right*((617/2-ox)/scale)+up*((oy-385/2)/scale)
cam.matrix_world=rotation.to_4x4();cam.location=center+back*80
camera_data.ortho_scale=617/scale
scene.render.filepath=str(OUT/'form_matched.png');bpy.ops.render.render(write_still=True)
matched_matrix=cam.matrix_world.copy();matched_scale=camera_data.ortho_scale

def fitted_view(name,direction):
    direction=(C@Vector(direction)).normalized()
    cam.location=target+direction*80
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    inv=cam.rotation_euler.to_matrix().transposed()
    points=[inv@(o.matrix_world@v.co-target) for o in objects for v in o.data.vertices]
    lo=Vector([min(p[i] for p in points) for i in range(3)])
    hi=Vector([max(p[i] for p in points) for i in range(3)])
    cam.location+=cam.rotation_euler.to_matrix()@Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,0))
    camera_data.ortho_scale=max(hi.x-lo.x,(hi.y-lo.y)*1234/770)*1.08
    scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)

fitted_view('form_side',(-1,0,0))
fitted_view('form_front_high',(-1,.65,-1.15))
cam.matrix_world=matched_matrix;camera_data.ortho_scale=matched_scale
for path in [Path(__file__),HERE/'bw_freighter_bf28_03.py',OUT/'geometry.json',OUT/'authoring_controls.json']:
    txt=bpy.data.texts.new(path.name);txt.write(path.read_text('utf8'))
txt=bpy.data.texts.new('READ ME | scope')
txt.write('BF28 03: limited untextured geometry study after /02 rejection.\n'
          'Only native window glass and frame are immutable; the old long rear cabin shell is removed.\n'
          'No UV pass, game CMP, new animations, LOD, SUR or damage work.\n'
          'authoring_controls.json is a preserved reference, not a rig fitted to this new shape.\n'
          'Image contours were manually traced; the matched projection is not independent validation.\n')
references=bpy.data.collections.new('Art references | packed');scene.collection.children.link(references)
for label,key in [('BF28 selected art','art'),('User marked contours','marked_art')]:
    im=bpy.data.images.load(data[key],check_existing=True);im.pack()
    obj=bpy.data.objects.new(label,None);obj.empty_display_type='IMAGE';obj.data=im
    obj.empty_display_size=25;obj.location=(30,0,0);references.objects.link(obj)
    obj.hide_render=True;obj.hide_set(True)
for obj in studio.objects:obj.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
            space.overlay.show_extras=False;space.clip_end=500
            space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            space.region_3d.view_distance=40;space.region_3d.view_location=target
path=OUT/'bw_pir_freighter_bf28.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path))
object_names=[o.name for o in objects]
bpy.ops.wm.open_mainfile(filepath=str(path))
assert all(name in bpy.data.objects for name in object_names)
assert not any(n.type=='TEX_IMAGE' for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
report.update(blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),reopened=True,
              geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
              no_texture_nodes=True,triangles=data['triangles'],native_frame_triangles=54,
              stage='Untextured shape decision only; not an animation or export validation')
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('BF28 03 SHAPE STUDY SAVED',flush=True)
