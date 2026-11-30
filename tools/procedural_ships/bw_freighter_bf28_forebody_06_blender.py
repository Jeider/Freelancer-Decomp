"""BF28 local nose/cabin correction, matched clay and textured review cameras."""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
from rh_concept_b_final_blender import mesh_object,C

ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_forebody_06'
ANALYSIS=ROOT/'out/ship_design/bw_family/freighter/analysis/bf28_volume_04'
data=json.loads((OUT/'geometry.json').read_text('utf8'))
preservation=json.loads((OUT/'preservation_check.json').read_text('utf8'))
assert preservation['geometry_sha256']==hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(), 'Revalidate changed geometry before rendering'
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.name='BF28 forebody 06 | art volume review'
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
    only = next((a.split('=',1)[1] for a in sys.argv if a.startswith('--only-render=')),None)
    if '--save-only' not in sys.argv and (only is None or Path(scene.render.filepath).stem==only):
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


def closeup(name,position,direction,scale,width=1280,height=800,roll=0):
    center=C@Vector(position)
    camera.location=center+(C@Vector(direction)).normalized()*80
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    if roll:
        camera.rotation_euler=(camera.rotation_euler.to_quaternion()@Quaternion((0,0,1),roll)).to_euler()
    camera_data.ortho_scale=scale
    scene.render.resolution_x=width;scene.render.resolution_y=height
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.context.view_layer.update()
    cameras[name]=dict(matrix=[list(r) for r in camera.matrix_world],scale=scale,width=width,height=height)
    render_frame()


clay=bpy.data.materials.new('Shape review clay with backface culling')
clay.use_nodes=True;clay.diffuse_color=(.24,.28,.32,1)
nodes=clay.node_tree.nodes;links=clay.node_tree.links
shader=nodes['Principled BSDF'];shader.inputs['Base Color'].default_value=clay.diffuse_color
shader.inputs['Roughness'].default_value=.7
geo=nodes.new('ShaderNodeNewGeometry');transparent=nodes.new('ShaderNodeBsdfTransparent')
mix=nodes.new('ShaderNodeMixShader');links.new(geo.outputs['Backfacing'],mix.inputs[0])
links.new(shader.outputs[0],mix.inputs[1]);links.new(transparent.outputs[0],mix.inputs[2])
links.new(mix.outputs[0],nodes['Material Output'].inputs['Surface']);clay.use_backface_culling=True
clay_two=clay.copy();clay_two.name='Native double-sided frame clay'
clay_two.use_backface_culling=False
clay_two.node_tree.links.new(clay_two.node_tree.nodes['Principled BSDF'].outputs[0],clay_two.node_tree.nodes['Material Output'].inputs['Surface'])


def clay_slots(items):
    saved=[]
    for o in items:
        for i,m in enumerate(o.data.materials):
            if m.name=='4276108270':continue
            saved.append((o,i,m))
            o.data.materials[i]=clay_two if m.name=='194699124' else clay
    return saved


def shapes(prefix):
    closeup(prefix+'quarter',(0,.60,-14.0),(-1,.58,-.83),17.8,1280,900)
    closeup(prefix+'side',(0,.4,-14.0),(-1,0,0),15.6,1400,600)
    closeup(prefix+'top',(0,1,-14.0),(0,1,0),15.6,1400,900,roll=math.pi/2)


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



# Unchanged cameras expose the shape difference without atlas contrast.
for obj in objects:obj.hide_render=True
art_data=json.loads((OUT/'art_form.json').read_text('utf8'))
art_objects=[]
for entry in art_data['objects']:
    obj,_=mesh_object(entry,'ART FIRST | '+entry['name'],position_decimals=7)
    art_objects.append(obj)
saved=clay_slots(art_objects)
shapes('art_form_')
for obj,i,m in saved:obj.data.materials[i]=m
for obj in art_objects:bpy.data.objects.remove(obj,do_unlink=True)
for obj in objects:obj.hide_render=False
saved=clay_slots(objects)
shapes('clay_')
closeup('clay_bottom',(0,-.1,-14.0),(-1,-.70,-.65),17.8,1280,900)
closeup('clay_other_side',(0,.60,-14.0),(1,.42,-.70),17.8,1280,900)
closeup('clay_gutter',(-.25,1.4,-11.6),(-1,1.8,-.45),10.8,1280,900)
for o,i,m in saved:o.data.materials[i]=m
shapes('texture_')
fitted('front_quarter',(-1,.62,-1.1),1440,960)
front_camera=camera.matrix_world.copy();front_scale=camera_data.ortho_scale

for obj in objects:obj.hide_render=True
old_data=json.loads((OUT.parent/'bf28_forebody_05/geometry.json').read_text('utf8'))
old_objects=[]
for entry in old_data['objects']:
    old,_=mesh_object(entry,'BEFORE | '+entry['name'],position_decimals=7)
    old_objects.append(old)
saved=clay_slots(old_objects);shapes('before_')
for o,i,m in saved:o.data.materials[i]=m
for old in old_objects:bpy.data.objects.remove(old,do_unlink=True)
for obj in objects:obj.hide_render=False
camera.matrix_world=front_camera;camera_data.ortho_scale=front_scale

references=bpy.data.collections.new('BF28 all five source views | packed')
scene.collection.children.link(references)
for label,path in [('Full BF28 sheet',Path(data['art'])),('User visible flank reference',OUT/'user_flank_reference.png')]+[(n,ANALYSIS/(n+'_source.png')) for n in ('side','top','rear','front','rear_quarter')]:
    im=bpy.data.images.load(str(path),check_existing=True);im.pack()
    o=bpy.data.objects.new(label,None);o.empty_display_type='IMAGE';o.data=im
    o.empty_display_size=30;o.location=(35,0,0);references.objects.link(o)
    o.hide_render=True;o.hide_set(True)
references.hide_viewport=True;references.hide_render=True

# Retain the independently authored canopy envelope as an editable construction
# aid, without putting a second shell into the visible ship or its export set.
construction=bpy.data.collections.new('Construction | art canopy before native fitting')
scene.collection.children.link(construction)
guide_entry=next(e for e in art_data['objects'] if e['name'].startswith('DESIGN | Canopy envelope'))
guide,_=mesh_object(guide_entry,guide_entry['name'],position_decimals=7)
for collection in list(guide.users_collection):collection.objects.unlink(guide)
construction.objects.link(guide)
guide.hide_render=True;guide.hide_set(True)
guide['Export']=False
construction.hide_viewport=True;construction.hide_render=True
guide_name=guide.name;construction_name=construction.name

source_files=[Path(__file__),HERE/'bw_freighter_bf28_forebody_06.py',HERE/'bw_freighter_bf28_forebody_06_check.py',
    HERE/'bw_freighter_bf28_forebody_06_record.py',
    HERE/'bw_freighter_bf28_forebody_05.py',HERE/'bw_freighter_bf28_forebody_03.py',HERE/'bw_freighter_bf28_forebody_03_check.py',HERE/'bw_freighter_bf28_uv_06.py',
    HERE/'bw_freighter_bf28_uv_01.py',HERE/'bw_freighter_bf28_07.py',HERE/'bw_freighter_bf28_06.py',
    HERE/'bw_freighter_bf28_05.py',HERE/'bw_freighter_bf28_04.py']
source_files+=[OUT/n for n in ('geometry.json','materials.json','uv_recipes.json','native_material_audit.json',
    'geometry_check.json','preservation_check.json','intake_clearance.json','attachments.json','uv_distortion.json','authoring_controls.json','cockpit_fit.json','art_form.json','shoulder_check.json','README.md')]
for p in source_files:
    t=bpy.data.texts.new(p.name);t.write(p.read_text('utf8'))
note=bpy.data.texts.new('READ ME | local art shape review')
note.write('BF28 forebody/06: wide descending shoulders from the visible reference flank.\n'
    'Only native glass/frame fitted to art envelope. 46 UV06 objects and aft hull exact.\n'
    'Changed forebody UV is provisional. Cargo flank tiling is deferred by the user.\n'
    'Historical controls only; not a fitted game rig. Offline shape review.\n')
for o in studio.objects:o.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
            space.overlay.show_extras=False;space.clip_end=500
            space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
            space.region_3d.view_distance=24;space.region_3d.view_location=C@Vector((0,1,-12.2))
path=OUT/'bw_pir_freighter_bf28.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path))
names=[o.name for o in objects]
bpy.ops.wm.open_mainfile(filepath=str(path))
assert all(n in bpy.data.objects for n in names)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
assert bpy.data.objects[guide_name].hide_render and bpy.data.objects[guide_name].hide_get()
assert bpy.data.collections[construction_name].hide_viewport and bpy.data.collections[construction_name].hide_render
for source in json.loads((OUT/'native_material_audit.json').read_text('utf8'))['sources']:
    assert hashlib.sha256(Path(source['path']).read_bytes()).hexdigest()==source['sha256']
report.update(blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),reopened=True,
    geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
    native_materials_only=True,triangles=data['triangles'],cameras=cameras,backfaces_transparent=True,
    native_cmp_and_mat_hashes_unchanged=True,intake_intersections=0,supports_touch_both_wings_and_pods=True,
    art_guide_saved_hidden=True,default_view='SOLID',
    packed_images=sum(i.source=='FILE' and bool(i.packed_file) for i in bpy.data.images),
    stage='Art forebody built first; descending shoulders; native panes and ribs fitted afterward; offline review')
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('BF28 FOREBODY 06 ART VOLUME REVIEW SAVED',flush=True)

