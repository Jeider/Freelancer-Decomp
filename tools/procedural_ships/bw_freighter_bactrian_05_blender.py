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
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_bactrian_05'
ANALYSIS=ROOT/'out/ship_design/bw_family/freighter/analysis/bf28_volume_04'
data=json.loads((OUT/'geometry.json').read_text('utf8'))
preservation=json.loads((OUT/'preservation_check.json').read_text('utf8'))
assert preservation['geometry_sha256']==hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(), 'Revalidate changed geometry before rendering'
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.name='BF28 Bactrian 05 | frame UV and independent engine mounts'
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
    support=lookup[side+' | Independent hull to engine bracket']
    support_tree=entry_tree(support)
    contacts={name:len(support_tree.overlap(entry_tree(lookup[name]))) for name in (
        'Continuous forebody | deeper cabin belly and lower chine',
        side+' | Tapered lower hull with framed service field',
        side+' | Faceted lower engine and turned lips',
        side+' | Solid tapered wing with broad root bevels')}
    assert contacts[side+' | Faceted lower engine and turned lips']>0,contacts
    assert contacts['Continuous forebody | deeper cabin belly and lower chine']+contacts[side+' | Tapered lower hull with framed service field']>0,contacts
    assert contacts[side+' | Solid tapered wing with broad root bevels']==0,contacts
    attachment_checks.append(dict(side=side,independent_hull_mount_contacts=contacts))
(OUT/'attachments.json').write_text(json.dumps(attachment_checks,indent=2)+'\n',encoding='utf8')

studio=bpy.data.collections.new('Studio')
cuts=json.loads((OUT/'geometry_check.json').read_text('utf8'))['new_wells']
assembly=tree([[v[:3] for v in tri] for entry in data['objects'] for g in entry['groups'] for tri in g['corners']])
visible=[]
for cut in cuts:
    entry=lookup[cut['name']]
    beds=next(g['corners'] for g in entry['groups'] if g['material']==4066996893)
    misses=[]
    for tri in beds:
        pts=[C@Vector(v[:3]) for v in tri]
        center=sum(pts,Vector())/3
        normal=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        distance=cut['depth']+.025
        hit=assembly.ray_cast(center+normal*distance,-normal,distance+.04)
        if hit[0] is None or (hit[0]-center).length>.002:
            misses.append(None if hit[0] is None else (hit[0]-center).length)
    visible.append(dict(name=cut['name'],backing_samples=len(beds),obstructed=misses))
(OUT/'well_visibility.json').write_text(json.dumps(visible,indent=2)+'\n',encoding='utf8')
assert all(not x['obstructed'] for x in visible),visible

# The old rear hatch used to be hidden by the engine collar. Check its actual
# machinery bed and that the raised thick platform still meets the hull.
deck=lookup['Lower aft deck above engine collar']
deck_contacts={name:len(entry_tree(deck).overlap(entry_tree(lookup[name]))) for name in (
    'Lid | Aft lower return','Continuous forebody | deeper cabin belly and lower chine')}
assert any(deck_contacts.values()),deck_contacts
deck_visibility=[]
for tri in next(g['corners'] for g in deck['groups'] if g['material']==4066996893):
    p=[C@Vector(v[:3]) for v in tri]
    n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
    center=sum(p,Vector())/3
    hit=assembly.ray_cast(center+n*.18,-n,.22)
    error=None if hit[0] is None else (hit[0]-center).length
    deck_visibility.append(error)
assert all(e is not None and e<.002 for e in deck_visibility),deck_visibility
# Ray-sample the top silhouette in the complete assembly, rather than only
# evaluating the deformation function on three hypothetical points.
roof_samples=[]
for z,expected in [(-3.,5.8),(-2.55,5.8),(-1.80,5.),(-1.,5.),(-.32,5.),(1.05,5.8),(1.8,5.8)]:
    hit=assembly.ray_cast(C@Vector((0,8,z)),C@Vector((0,-1,0)),8)
    assert hit[0] is not None
    local=C.inverted()@hit[0]
    assert abs(local.y-expected)<.025,(z,local.y,expected)
    roof_samples.append(dict(z=z,y=local.y,expected=expected))
bottom_samples=[]
import numpy as np
profile=json.loads((OUT/'geometry_check.json').read_text('utf8'))
for z in (-3.05,-2.35,-1.5,-1.02,-.36,1.65,2.12,2.7,3.4,4.02,5.85):
    # Side-wall bottom edge avoids the existing axial machinery wells.
    expected=float(np.interp(z,profile['lower_profile']['z'],profile['lower_profile']['y']))
    factor=float(np.interp(z,profile['stern']['z'],profile['stern']['radial_scale']))
    expected=1.05+(expected-1.05)*factor
    hit=assembly.ray_cast(C@Vector((.12,-8,z)),C@Vector((0,1,0)),8)
    assert hit[0] is not None
    local=C.inverted()@hit[0]
    # Some samples land on a pre-existing spine recess rather than its rim.
    assert abs(local.y-expected)<.24,(z,local.y,expected)
    bottom_samples.append(dict(z=z,y=local.y,expected_rim=expected))
pylon_contacts=[]
for pad in json.loads((OUT/'geometry_check.json').read_text('utf8'))['pylons']:
    contacts=sum(len(entry_tree(lookup[pad['name']]).overlap(entry_tree(lookup[n]))) for n in pad['hosts'])
    assert contacts,pad['name']
    pylon_contacts.append(dict(name=pad['name'],host_contacts=contacts))
flank_edges=[]
old_lookup={o['name']:o for o in json.loads((OUT.parent/'bf28_bactrian_03/geometry.json').read_text('utf8'))['objects']}
for repair in profile['flank_repairs']:
    side=repair['name'].split(' | ')[0]
    outer_tree=entry_tree(old_lookup[repair['name']])
    inner_tree=tree([
        [v[:3] for v in tri]
        for suffix in ('Upper bevel frame and recessed quadrilateral','Lower inset wall beneath the upper return')
        for group in lookup[side+' | '+suffix]['groups'] for tri in group['corners']])
    errors=[]
    for key,host in [('outer_edge',outer_tree),('inner_edge',inner_tree)]:
        edge=repair[key]
        for a,b in zip(edge,edge[1:]):
            for f in (0,.25,.5,.75,1):
                point=C@Vector(np.asarray(a)*(1-f)+np.asarray(b)*f)
                hit=host.find_nearest(point)
                assert hit[0] is not None
                errors.append(float((hit[0]-point).length))
    assert max(errors)<2e-5,(side,max(errors))
    flank_edges.append(dict(side=side,samples=len(errors),maximum_distance=max(errors)))
engine_beds=[]
for entry in data['objects']:
    if 'Faceted lower engine' not in entry['name'] and not entry['name'].startswith('Central engine'):continue
    samples=[]
    for tri in next(g['corners'] for g in entry['groups'] if g['material']==254424827):
        p=[C@Vector(v[:3]) for v in tri]
        n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
        center=sum(p,Vector())/3
        distance=1.48 if entry['name'].startswith('Central engine') else 1.03
        hit=assembly.ray_cast(center+n*distance,-n,distance+.05)
        error=None if hit[0] is None else (hit[0]-center).length
        assert error is not None and error<.002,(entry['name'],error)
        samples.append(error)
    engine_beds.append(dict(name=entry['name'],visible_grille_samples=len(samples),max_error=max(samples)))
(OUT/'assembly_check.json').write_text(json.dumps(dict(
    geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
    roof_silhouette_samples=roof_samples,stern_deck_contacts=deck_contacts,
    stern_bed_visibility_errors=deck_visibility,bottom_profile_samples=bottom_samples,
    pylon_contacts=pylon_contacts,flank_shared_edges=flank_edges,engine_grilles=engine_beds),indent=2)+'\n',encoding='utf8')
scene.collection.children.link(studio)
target=C@Vector((0,1,-2))
for name,loc,power,size in [('Key',(-16,25,-20),14000,16),('Fill',(22,14,-4),7000,17),('Rear',(0,18,24),10000,13),('Belly',(0,-16,4),9500,15)]:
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
    # The extra underside fill is for underside inspection only. In oblique
    # upper views it washes out grazing lower-hull faces and obscures their UV.
    stem=Path(scene.render.filepath).stem
    bpy.data.objects['Belly'].hide_render=not any(word in stem for word in ('bottom','belly','underside','mount'))
    review={'flank_repair','flank_repair_other','clay_flank_repair','aft_flank_pad','shelf_pads','wing_pad','belt_side','belt_other_side','front_quarter','profile','before_profile','clay_profile','clay_valley','valley',
            'hump_other_side','belly_detail','textured_bottom','stern_detail',
            'rear_quarter','clay_underside','belly_other_side','clay_belly_detail','roof_top',
            'texture_quarter','texture_side','cabin_close','shoulder_close','engine_rear','small_engine','pylon_close'}
    if '--review-only' in sys.argv and stem not in review:
        return
    only = next((a.split('=',1)[1] for a in sys.argv if a.startswith('--only-render=')),None)
    if '--save-only' not in sys.argv and (only is None or Path(scene.render.filepath).stem in only.split(',')):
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



saved=clay_slots(objects)
closeup('clay_engine_mount_rear',(-3.9,-.35,4.0),(0,0,1),10.0,1440,1000)
closeup('clay_flank_repair',(-2.8,2.8,-5.7),(-1,.32,-.12),7.8,1440,1000)
closeup('clay_profile',(0,1.3,-.4),(-1,0,0),24,1600,800)
closeup('clay_valley',(0,4.7,-.5),(-1,.8,-.4),12,1440,960)
closeup('clay_belly_detail',(-2.,-2.6,-2.5),(-1,-.8,.15),9,1280,900)
fitted('clay_underside',(-1,-1,.3),1440,960)
closeup('clay_hump',(-1.8,4.6,-.7),(-1,.6,-.2),14,1440,900)
shapes('clay_')
closeup('clay_bottom',(0,-.1,-14.0),(-1,-.70,-.65),17.8,1280,900)
closeup('clay_other_side',(0,.60,-14.0),(1,.42,-.70),17.8,1280,900)
closeup('clay_gutter',(-.25,1.4,-11.6),(-1,1.8,-.45),10.8,1280,900)
for o,i,m in saved:o.data.materials[i]=m
closeup('frame_rise',(-2.,3.7,-5.7),(-1,.50,-.45),8.0,1440,1000)
closeup('frame_rise_other',(2.,3.7,-5.7),(1,.50,-.45),8.0,1440,1000)
closeup('engine_mount',(-4.3,-.25,3.8),(-1,.1,1),8.0,1440,1000)
closeup('engine_mount_other',(4.3,-.25,3.8),(1,.1,1),8.0,1440,1000)
closeup('engine_mount_side',(-4.3,-.25,3.8),(-1,0,0),8.0,1440,1000)
closeup('engine_mount_rear',(-3.9,-.35,4.0),(0,0,1),10.0,1440,1000)
closeup('flank_repair',(-2.8,2.8,-5.7),(-1,.32,-.12),7.8,1440,1000)
closeup('flank_repair_other',(2.8,2.8,-5.7),(1,.32,-.12),7.8,1440,1000)
closeup('aft_flank_pad',(-2.6,.9,7.3),(-1,.35,.3),5.5,1280,900)
closeup('shelf_pads',(0,3.8,7.1),(-.25,1,.6),5.2,1280,900)
closeup('wing_pad',(-7.9,1.5,4.0),(-.6,1,.2),5.2,1280,900)
fitted('belt_side',(-1,0,0),1600,650)
fitted('belt_other_side',(1,.15,.1),1600,700)
shapes('texture_')
closeup('profile',(0,1.3,-.4),(-1,0,0),24,1600,800)
closeup('valley',(0,4.7,-.5),(-1,.8,-.4),12,1440,960)
closeup('belly_detail',(0,-2.8,1.8),(-1,-1,.45),17,1440,960)
closeup('belly_other_side',(2.,-2.6,-2.5),(1,-.8,-.15),9,1280,900)
closeup('roof_top',(0,5.,-.5),(0,1,0),11,1280,900,roll=math.pi/2)
closeup('stern_detail',(0,1.7,6.8),(-.7,.85,1),12,1440,960)
closeup('hump_side',(-1.8,4.6,-.7),(-1,.6,-.2),14,1440,900)
closeup('hump_other_side',(1.8,4.6,-.7),(1,.6,.2),14,1440,900)
closeup('cabin_close',(-2.,.6,-11.4),(-1,.7,-.25),8.0,1440,960)
closeup('shoulder_close',(-2.,4.7,-2.0),(-1,.9,.4),7.8,1440,960)
closeup('engine_rear',(0,1.05,9.3),(-.10,.14,1),8.4,1280,960)
closeup('small_engine',(-5.539,-1.65,5.7),(-.15,.12,1),4.3,1280,900)
closeup('pylon_close',(-6.15,1.6,.88),(-.6,1,-.4),5.2,1280,900)
fitted('textured_bottom',(-1,-.85,.3),1440,960)
fitted('rear_quarter',(-1,.5,1),1440,960)
fitted('front_quarter',(-1,.62,-1.1),1440,960)
front_camera=camera.matrix_world.copy();front_scale=camera_data.ortho_scale

for obj in objects:obj.hide_render=True
old_data=json.loads((OUT.parent/'bf28_bactrian_04/geometry.json').read_text('utf8'))
old_objects=[]
for entry in old_data['objects']:
    old,_=mesh_object(entry,'BEFORE | '+entry['name'],position_decimals=7)
    old_objects.append(old)
saved=clay_slots(old_objects);shapes('before_')
closeup('before_profile',(0,1.3,-.4),(-1,0,0),24,1600,800)
for o,i,m in saved:o.data.materials[i]=m
closeup('before_frame_rise',(-2.,3.7,-5.7),(-1,.50,-.45),8.0,1440,1000)
for old in old_objects:bpy.data.objects.remove(old,do_unlink=True)
for obj in objects:obj.hide_render=False
camera.matrix_world=front_camera;camera_data.ortho_scale=front_scale

references=bpy.data.collections.new('BF28 all five source views | packed')
scene.collection.children.link(references)
for label,path in [('Review wing pad',OUT/'user_wing_pad.png'),('Review aft pads',OUT/'user_aft_pads.png'),('Review shelf pads',OUT/'user_shelf_pads.png'),('Review belt',OUT/'user_side_belt.png'),('Review flank',OUT/'user_flank_intersection.png'),('Review UV direction',OUT/'user_frame_uv.png'),('Review support',OUT/'user_mount.png'),('Full BF28 sheet',Path(data['art'])),('User visible flank reference',OUT/'user_flank_reference.png'),('User lower profile',OUT/'user_bactrian_lower_profile.png'),('User UV repetition',OUT/'user_bactrian_uv_repetition.png'),('User UV shoulder',OUT/'user_bactrian_uv_shoulder.png'),('User UV cabin',OUT/'user_bactrian_uv_cabin.png')]+[(n,ANALYSIS/(n+'_source.png')) for n in ('side','top','rear','front','rear_quarter')]:
    im=bpy.data.images.load(str(path),check_existing=True);im.pack()
    o=bpy.data.objects.new(label,None);o.empty_display_type='IMAGE';o.data=im
    o.empty_display_size=30;o.location=(35,0,0);references.objects.link(o)
    o.hide_render=True;o.hide_set(True)
references.hide_viewport=True;references.hide_render=True

source_files=[HERE/'bw_freighter_bactrian_04.py',HERE/'bw_freighter_bactrian_04_check.py',HERE/'bw_freighter_bactrian_04_record.py',
    HERE/'bw_freighter_bactrian_03.py',HERE/'bw_freighter_bactrian_03_uv.py',
    HERE/'bw_freighter_bf28_uv_07.py',Path(__file__),HERE/'bw_freighter_bactrian_01.py',HERE/'bw_freighter_bactrian_02.py',HERE/'bw_freighter_bactrian_02_check.py',
    HERE/'bw_freighter_bactrian_02_record.py',
    HERE/'bw_freighter_bf28_forebody_05.py',HERE/'bw_freighter_bf28_forebody_03.py',HERE/'bw_freighter_bf28_forebody_03_check.py',HERE/'bw_freighter_bf28_uv_06.py',
    HERE/'bw_freighter_bf28_uv_01.py',HERE/'bw_freighter_bf28_07.py',HERE/'bw_freighter_bf28_06.py',
    HERE/'bw_freighter_bf28_05.py',HERE/'bw_freighter_bf28_04.py']
source_files+=[OUT/n for n in ('geometry.json','materials.json','uv_recipes.json','native_material_audit.json',
    'geometry_check.json','preservation_check.json','intake_clearance.json','well_visibility.json','assembly_check.json','attachments.json','uv_distortion.json','authoring_controls.json','cockpit_fit.json','README.md')]
for p in source_files:
    t=bpy.data.texts.new(p.name);t.write(p.read_text('utf8'))
note=bpy.data.texts.new('READ ME | local art shape review')
note.write('BF28 Bactrian05: Frame-following UV; strictly lateral aft pads; independent engine brackets; engines 0.40 inward per side. Historical controls; offline review only.\n')
for o in studio.objects:o.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='MATERIAL';space.shading.color_type='MATERIAL'
            space.overlay.show_extras=False;space.clip_end=500
            space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
            space.region_3d.view_distance=46;space.region_3d.view_location=C@Vector((0,1,-2))
path=OUT/'bw_pir_freighter_bf28.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path))
names=[o.name for o in objects]
bpy.ops.wm.open_mainfile(filepath=str(path))
assert all(n in bpy.data.objects for n in names)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
for source in json.loads((OUT/'native_material_audit.json').read_text('utf8'))['sources']:
    assert hashlib.sha256(Path(source['path']).read_bytes()).hexdigest()==source['sha256']
report.update(blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),reopened=True,
    geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
    native_materials_only=True,triangles=data['triangles'],cameras=cameras,backfaces_transparent=True,
    native_cmp_and_mat_hashes_unchanged=True,intake_intersections=0,independent_supports_touch_hull_and_pods=True,
    default_view='MATERIAL',new_well_backing_samples_visible=True,
    packed_images=sum(i.source=='FILE' and bool(i.packed_file) for i in bpy.data.images),
    stage='Bactrian05 frame-following UV, lateral pads, independent inward-shifted engines; offline review')
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print('BF28 Bactrian 05 ART VOLUME REVIEW SAVED',flush=True)

