"""BF28/07 belly, volumetric wings and faceted engines using matched review cameras."""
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

ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_07'
ANALYSIS=ROOT/'out/ship_design/bw_family/freighter/analysis/bf28_volume_04'
data=json.loads((OUT/'geometry.json').read_text('utf8'))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.name='BF28 07 | belly wings and engine housings'
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.13,.15,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
scene.view_settings.view_transform='AgX'
report=configure_cycles_gpu(scene)
scene.cycles.samples=24
scene.cycles.use_denoising=True
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=True

clay=bpy.data.materials.new('Clay | one untextured surface')
clay.use_nodes=True
clay.diffuse_color=(.52,.55,.58,1)
clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=clay.diffuse_color
clay.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.85
glass=bpy.data.materials.new('Native glazing | dark clay')
glass.use_nodes=True
glass.diffuse_color=(.10,.15,.18,1)
glass.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=glass.diffuse_color

# Back-facing surfaces are invisible in review and in the saved viewport.
for material in (clay,glass):
    material.use_backface_culling=True
    nodes=material.node_tree.nodes;links=material.node_tree.links
    shader=nodes['Principled BSDF']
    geom=nodes.new('ShaderNodeNewGeometry')
    transparent=nodes.new('ShaderNodeBsdfTransparent')
    mix=nodes.new('ShaderNodeMixShader')
    links.new(geom.outputs['Backfacing'],mix.inputs[0])
    links.new(shader.outputs[0],mix.inputs[1]);links.new(transparent.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes['Material Output'].inputs['Surface'])

objects=[]
for entry in data['objects']:
    obj,_=mesh_object(entry,entry['name'],position_decimals=7)
    obj.data.materials.clear()
    obj.data.materials.append(glass if entry.get('glass') else clay)
    for poly in obj.data.polygons:
        poly.material_index=0
    obj['Source views']='SIDE + TOP + REAR + both three-quarter views'
    obj['Stage']='Volume study; no UV or game rig'
    objects.append(obj)

studio=bpy.data.collections.new('Studio')
scene.collection.children.link(studio)
target=C@Vector((0,1,-2))
for name,loc,power,size in [('Key',(-16,25,-20),14000,16),('Fill',(22,14,-4),7000,17),('Rear',(0,18,24),10000,13)]:
    light=bpy.data.lights.new(name,'AREA')
    light.energy=power;light.shape='DISK';light.size=size
    obj=bpy.data.objects.new(name,light);studio.objects.link(obj)
    obj.location=C@Vector(loc)
    obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()

camera_data=bpy.data.cameras.new('Review camera')
camera=bpy.data.objects.new('Review camera',camera_data)
studio.objects.link(camera);scene.camera=camera
camera_data.type='ORTHO';camera_data.clip_end=500
cameras={}


def render_frame():
    if '--save-only' not in sys.argv:
        bpy.ops.render.render(write_still=True)


def orthographic(name,right,up,width,height,scale,origin):
    right=C@Vector(right);up=C@Vector(up)
    back=right.cross(up).normalized()
    rotation=Matrix((right,up,back)).transposed()
    center=right*((width/2-origin[0])/scale)+up*((origin[1]-height/2)/scale)
    camera.matrix_world=rotation.to_4x4()
    camera.location=center+back*80
    camera_data.ortho_scale=width/scale
    scene.render.resolution_x=width*2;scene.render.resolution_y=height*2
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.context.view_layer.update()
    cameras[name]=dict(matrix=[list(r) for r in camera.matrix_world],scale=camera_data.ortho_scale,
                       width=width*2,height=height*2)
    render_frame()


def fitted(name,direction,width=1280,height=800):
    direction=(C@Vector(direction)).normalized()
    camera.location=target+direction*80
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    inverse=camera.rotation_euler.to_matrix().transposed()
    points=[inverse@(o.matrix_world@v.co-target) for o in objects for v in o.data.vertices]
    low=Vector([min(p[i] for p in points) for i in range(3)])
    high=Vector([max(p[i] for p in points) for i in range(3)])
    camera.location+=camera.rotation_euler.to_matrix()@Vector(((low.x+high.x)/2,(low.y+high.y)/2,0))
    camera_data.ortho_scale=max(high.x-low.x,(high.y-low.y)*width/height)*1.10
    scene.render.resolution_x=width;scene.render.resolution_y=height
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.context.view_layer.update()
    cameras[name]=dict(matrix=[list(r) for r in camera.matrix_world],scale=camera_data.ortho_scale,width=width,height=height)
    render_frame()


# Matched /06 cameras keep before/after views directly comparable.
previous_views=json.loads((OUT.parent/'bf28_06/validation.json').read_text('utf8'))['cameras']
orthographic('side',(0,0,1),(0,1,0),584,224,16,(343,139))
top_scale=(1096-619)/(14.25+20.8125)
orthographic('top',(0,0,1),(1,0,0),499,306,top_scale,(619+20.8125*top_scale-608,154))
orthographic('rear',(1,0,0),(0,1,0),375,226,354/20.5,(190,138.5))
for name in ('front_quarter','rear_quarter'):
    view=previous_views[name]
    camera.matrix_world=Matrix(view['matrix']);camera_data.ortho_scale=view['scale']
    scene.render.resolution_x=view['width'];scene.render.resolution_y=view['height']
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.context.view_layer.update();cameras[name]=view
    render_frame()
    if name=='front_quarter':
        front_camera=camera.matrix_world.copy();front_scale=camera_data.ortho_scale

def closeup(name,position,direction,scale,width=1280,height=800):
    center=C@Vector(position)
    camera.location=center+(C@Vector(direction)).normalized()*80
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    camera_data.ortho_scale=scale
    scene.render.resolution_x=width;scene.render.resolution_y=height
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.context.view_layer.update()
    cameras[name]=dict(matrix=[list(r) for r in camera.matrix_world],scale=scale,width=width,height=height)
    render_frame()

closeup('cabin_belly',(0,-.6,-13.0),(-1,-.55,-.60),16)
closeup('wing_volume',(-6.5,.8,3.0),(-1,.60,-.65),13)
closeup('small_engine',(-5.4,-1.5,5.0),(-1,.24,-1),14)
closeup('main_engine',(0,1.05,11.5),(-.9,.35,1.5),14)
fitted('underside',(-1,-.85,-.7))
camera.matrix_world=front_camera;camera_data.ortho_scale=front_scale

references=bpy.data.collections.new('BF28 all five source views | packed')
scene.collection.children.link(references)
for label,path in [('Full BF28 sheet',Path(data['art']))]+[(n,ANALYSIS/(n+'_source.png')) for n in ('side','top','rear','front','rear_quarter')]:
    image=bpy.data.images.load(str(path),check_existing=True);image.pack()
    obj=bpy.data.objects.new(label,None);obj.empty_display_type='IMAGE';obj.data=image
    obj.empty_display_size=30;obj.location=(35,0,0);references.objects.link(obj)
    obj.hide_render=True;obj.hide_set(True)

for path in [Path(__file__),HERE/'bw_freighter_bf28_07.py',HERE/'bw_freighter_bf28_06.py',HERE/'bw_freighter_bf28_05.py',HERE/'bw_freighter_bf28_04.py',OUT/'geometry.json',OUT/'authoring_controls.json',OUT/'README.md',ANALYSIS/'README.md']:
    name=path.name if path.name!='README.md' else ('BF28_07_REVIEW.md' if path.parent==OUT else 'MULTIVIEW_ANALYSIS_04.md')
    text=bpy.data.texts.new(name)
    text.write(path.read_text('utf8'))
note=bpy.data.texts.new('READ ME | form only')
note.write('BF28/07: deeper cabin belly, solid tapered wings, faceted engine shoulders.\n'
           'No internal nozzle grilles. Upper shoulder/hump and deferred lid retained.\n'
           f"{len(data['unchanged_objects'])} /06 objects are unchanged, including native glazing/frame.\n"
           'Controls are historical references only, not a rig fitted to this new shape.\n'
           'Untextured prototype, no artistic approval, no game export or deployment.\n')
for obj in studio.objects:
    obj.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
            space.overlay.show_extras=False;space.clip_end=500
            space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
            space.region_3d.view_distance=43;space.region_3d.view_location=target
path=OUT/'bw_pir_freighter_bf28.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path))
names=[o.name for o in objects]
bpy.ops.wm.open_mainfile(filepath=str(path))
assert all(n in bpy.data.objects for n in names)
assert not any(n.type=='TEX_IMAGE' for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
report.update(blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),reopened=True,
              geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
              no_texture_nodes=True,triangles=data['triangles'],cameras=cameras,backfaces_transparent=True,
              stage='One static volume in five views; no rig or game-export validation')
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('BF28 07 BELLY WINGS ENGINES SAVED',flush=True)
