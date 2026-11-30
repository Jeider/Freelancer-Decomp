"""BF28 UV/06 structural recesses and native material review, matched review cameras."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
from rh_concept_b_final_blender import mesh_object,C

ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_uv_06'
ANALYSIS=ROOT/'out/ship_design/bw_family/freighter/analysis/bf28_volume_04'
data=json.loads((OUT/'geometry.json').read_text('utf8'))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.name='BF28 UV 06 | structural recesses and native material review'
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.13,.15,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
scene.view_settings.view_transform='AgX'
report=configure_cycles_gpu(scene)
scene.cycles.samples=32
scene.cycles.use_denoising=True
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=True

materials=json.loads((OUT/'materials.json').read_text('utf8'))
used={g['material'] for o in data['objects'] for g in o['groups']}
for mid in used:
    source=materials[str(mid)]
    material=bpy.data.materials.new(str(mid))
    material.use_nodes=True
    material['Native identity']=source['name']
    material['Native texture']=source.get('texture') or ''
    material.diffuse_color=(*source['colour'],1)
    nodes=material.node_tree.nodes;links=material.node_tree.links
    shader=nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value=material.diffuse_color
    shader.inputs['Roughness'].default_value=.74
    shader.inputs['Metallic'].default_value=.12
    if source.get('image_path'):
        image=bpy.data.images.load(source['image_path'],check_existing=True)
        image.pack()
        tex=nodes.new('ShaderNodeTexImage');tex.image=image
        tex.interpolation='Linear';tex.extension='REPEAT'
        tint=nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY'
        tint.inputs[0].default_value=1
        tint.inputs[2].default_value=(*source['colour'],1)
        links.new(tex.outputs['Color'],tint.inputs[1])
        links.new(tint.outputs['Color'],shader.inputs['Base Color'])
    else:
        # Native diffuse colour is stored as display RGB, whereas Blender's
        # constant shader colour is linear. Keep the glazing dark like native.
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in source['colour']]
        shader.inputs['Base Color'].default_value=(*linear,1)
        shader.inputs['Roughness'].default_value=.42
        shader.inputs['Specular IOR Level'].default_value=.06
    # Native two-sided frame stays two-sided; all new hull faces are culled.
    if 'Two' not in source['kind']:
        material.use_backface_culling=True
        geom=nodes.new('ShaderNodeNewGeometry')
        transparent=nodes.new('ShaderNodeBsdfTransparent')
        mix=nodes.new('ShaderNodeMixShader')
        links.new(geom.outputs['Backfacing'],mix.inputs[0])
        links.new(shader.outputs[0],mix.inputs[1])
        links.new(transparent.outputs[0],mix.inputs[2])
        links.new(mix.outputs[0],nodes['Material Output'].inputs['Surface'])

objects=[]
for entry in data['objects']:
    obj,_=mesh_object(entry,entry['name'],position_decimals=7)
    obj['Source views']='SIDE + TOP + REAR + both three-quarter views'
    obj['Stage']='Native material review; no game rig'
    objects.append(obj)

# Test the complete unoccluded intake surface against the other assembled
# parts; closure of one engine alone would not detect the /07 penetration.
def tree(triangles):
    points=[C@Vector(v) for tri in triangles for v in tri]
    return BVHTree.FromPolygons(points,[tuple(range(i,i+3)) for i in range(0,len(points),3)],all_triangles=True)

intake_checks=[]
for entry in data['objects']:
    if 'Faceted lower engine' not in entry['name']:
        continue
    triangles=[[[*v[:3]] for v in tri] for g in entry['groups'] for tri in g['corners']
               if max(v[2] for v in tri)<=data['shape_review']['intake_back_z']+.001]
    intake=tree(triangles)
    hits=[]
    for other in data['objects']:
        if other['name']==entry['name']:
            continue
        candidate=tree([[v[:3] for v in tri] for g in other['groups'] for tri in g['corners']])
        pairs=intake.overlap(candidate)
        if pairs:
            hits.append(dict(part=other['name'],triangle_pairs=len(pairs)))
    intake_checks.append(dict(engine=entry['name'],checked_triangles=len(triangles),intersections=hits))
assert all(not c['intersections'] for c in intake_checks),intake_checks
(OUT/'intake_clearance.json').write_text(json.dumps(intake_checks,indent=2)+'\n',encoding='utf8')

# The smaller pods must remain attached to their refitted supports. Check the
# actual assembly surfaces, not just adjacent bounding boxes.
attachment_checks=[]
lookup={entry['name']:entry for entry in data['objects']}
def entry_tree(entry):
    return tree([[v[:3] for v in tri] for g in entry['groups'] for tri in g['corners']])
for side in ('Port','Starboard'):
    support=lookup[side+' | Wing root and sloping pod saddle']
    support_tree=entry_tree(support)
    contacts={}
    for suffix in ('Solid tapered wing with broad root bevels','Faceted lower engine and turned lips'):
        target_part=lookup[side+' | '+suffix]
        contacts[suffix]=len(support_tree.overlap(entry_tree(target_part)))
    assert all(contacts.values()),(side,contacts)
    attachment_checks.append(dict(side=side,intended_surface_contacts=contacts))
(OUT/'attachments.json').write_text(json.dumps(attachment_checks,indent=2)+'\n',encoding='utf8')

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
    if '--save-only' not in sys.argv and Path(scene.render.filepath).stem in {'front_quarter','rear_quarter','roof_uv','opposite_flank','side','wing_volume','main_engine','small_exhaust','engine_profile','underside','size_native','size_new','front_before','rear_before'}:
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
closeup('wing_volume',(-5.389,.8,1.07),(-1,.60,-.65),13)
closeup('small_engine',(-5.539,-1.5,5.0),(-1,.24,-1),14)
closeup('main_engine',(0,1.05,9.57),(-.9,.35,1.5),14)
closeup('small_exhaust',(-5.539,-1.65,6.57),(-1,.16,1),8)
closeup('central_exhaust',(0,1.05,14.25),(0,0,1),8,1000,900)
fitted('underside',(-1,-.85,-.7))
closeup('flank_uv',(-3.8,2.6,-1.0),(-1,.12,-.2),18)
closeup('roof_uv',(0,4.8,.8),(-.55,1,.3),20)
closeup('opposite_flank',(4.,1.7,1.0),(1,.28,.25),20)
closeup('front_profile',(0,2.9,-.5),(0,.06,-1),14,1100,800)
closeup('engine_profile',(-3.,.1,7.67),(-1,0,0),10,1200,900)
# One matched frontal before view proves the shelf removal independently of UV.
closeup('shoulders_front',(0,4.0,-1),(0,.28,-1),10,1100,800)
old_data=json.loads((OUT.parent/'bf28_uv_05/geometry.json').read_text('utf8'))
for obj in objects:
    obj.hide_render=True
old_objects=[]
for entry in old_data['objects']:
    old,_=mesh_object(entry,'BEFORE | '+entry['name'],position_decimals=7)
    old_objects.append(old)
closeup('shoulders_before',(0,4.0,-1),(0,.28,-1),10,1100,800)
for label,original in [('front_before','front_quarter'),('rear_before','rear_quarter')]:
    view=cameras[original]
    camera.matrix_world=Matrix(view['matrix']);camera_data.ortho_scale=view['scale']
    scene.render.resolution_x=view['width'];scene.render.resolution_y=view['height']
    scene.render.filepath=str(OUT/(label+'.png'));render_frame()

for old in old_objects:
    bpy.data.objects.remove(old,do_unlink=True)
for obj in objects:
    obj.hide_render=False
# Same camera and scale for native-versus-current shape comparison.
clay=bpy.data.materials.new('Comparison clay');clay.diffuse_color=(.54,.57,.59,1)
clay.use_nodes=True;clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.38,.42,.46,1)
scene.view_layers[0].material_override=clay
closeup('size_new',(0,0,-3.5),(-1,.32,-.12),37,1400,640)
for o in objects:o.hide_render=True
native_reference=json.loads((OUT/'native_comparison_geometry.json').read_text('utf8'))
native_objects=[]
for index,entry in enumerate(native_reference['objects']):
    for g in entry['groups']:g['material']=next(iter(used))
    o,_=mesh_object(entry,'Native size reference '+str(index),position_decimals=7);native_objects.append(o)
closeup('size_native',(0,0,-3.5),(-1,.32,-.12),37,1400,640)
for o in native_objects:bpy.data.objects.remove(o,do_unlink=True)
for o in objects:o.hide_render=False
scene.view_layers[0].material_override=None
camera.matrix_world=front_camera;camera_data.ortho_scale=front_scale

references=bpy.data.collections.new('BF28 all five source views | packed')
scene.collection.children.link(references)
for label,path in [('User rear contour',OUT/'user_rear_contour.png'),('User engine taper',OUT/'user_engine_taper.png'),('User lid shoulders',OUT/'user_lid_shoulders.png'),('Rejected UV04 roof',OUT/'rejected_flattened_roof.png'),('Full BF28 sheet',Path(data['art']))]+[(n,ANALYSIS/(n+'_source.png')) for n in ('side','top','rear','front','rear_quarter')]:
    image=bpy.data.images.load(str(path),check_existing=True);image.pack()
    obj=bpy.data.objects.new(label,None);obj.empty_display_type='IMAGE';obj.data=image
    obj.empty_display_size=30;obj.location=(35,0,0);references.objects.link(obj)
    obj.hide_render=True;obj.hide_set(True)

for path in [Path(__file__),HERE/'bw_freighter_bf28_uv_06.py',HERE/'bw_freighter_bf28_uv_06_check.py',HERE/'bw_freighter_bf28_uv_04.py',HERE/'bw_freighter_bf28_uv_03.py',HERE/'bw_freighter_bf28_uv_02.py',HERE/'bw_freighter_bf28_uv_01.py',HERE/'bw_freighter_bf28_07.py',HERE/'bw_freighter_bf28_06.py',HERE/'bw_freighter_bf28_05.py',HERE/'bw_freighter_bf28_04.py',OUT/'geometry.json',OUT/'materials.json',OUT/'uv_recipes.json',OUT/'native_material_audit.json',OUT/'geometry_check.json',OUT/'preservation_check.json',OUT/'size_comparison.json',OUT/'intake_clearance.json',OUT/'attachments.json',OUT/'uv_distortion.json',OUT/'authoring_controls.json',OUT/'README.md',ANALYSIS/'README.md']:
    name=path.name if path.name!='README.md' else ('BF28_UV_06_REVIEW.md' if path.parent==OUT else 'MULTIVIEW_ANALYSIS_04.md')
    text=bpy.data.texts.new(name)
    text.write(path.read_text('utf8'))
note=bpy.data.texts.new('READ ME | structural recesses and native material review')
note.write('BF28 UV/06: current source UV/05 with preserved stepped roof.\n'
           'Fore-cargo section compressed 20%; nose and native cabin exact.\n'
           'Twelve real closed wells: both wing surfaces, flank, waist and belly.\n'
           'Native 128 exterior, 256 mechanics; orthogonal engine rib charts.\n'
           'Historical controls only; not a fitted game rig. Offline visual prototype.\n')
for obj in studio.objects:
    obj.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='MATERIAL';space.shading.color_type='MATERIAL'
            space.overlay.show_extras=False;space.clip_end=500
            space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
            space.region_3d.view_distance=43;space.region_3d.view_location=target
path=OUT/'bw_pir_freighter_bf28.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path))
names=[o.name for o in objects]
bpy.ops.wm.open_mainfile(filepath=str(path))
assert all(n in bpy.data.objects for n in names)
assert any(n.type=='TEX_IMAGE' for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
source_files=json.loads((OUT/'native_material_audit.json').read_text('utf8'))['sources']
for source in source_files:
    assert hashlib.sha256(Path(source['path']).read_bytes()).hexdigest()==source['sha256']
report.update(blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),reopened=True,
              geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
              native_materials_only=True,triangles=data['triangles'],cameras=cameras,backfaces_transparent=True,
              native_cmp_and_mat_hashes_unchanged=True,intake_intersections=0,
              supports_touch_both_wings_and_pods=True,
              packed_images=sum(i.source=='FILE' and bool(i.packed_file) for i in bpy.data.images),
              stage='UV06 local shortening, structural recesses and native charts; offline visual review')
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('BF28 UV 06 STRUCTURAL RECESSES AND NATIVE UV REVIEW SAVED',flush=True)
