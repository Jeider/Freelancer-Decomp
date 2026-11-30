"""Editable ELITE2 prototype, sampled articulation checks and GPU review."""
import sys,json,math,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0,str(HERE))
import bpy,bmesh,numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from rh_concept_b_final_blender import mesh_object,C

OUT=HERE.parents[1]/'out/ship_design/bw_family/vheavy_fighter/prototypes/b04_05'
DATA=json.loads((OUT/'geometry.json').read_text(encoding='utf8'))


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(name,data):(OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def matrix(rt):
    r,t=rt;m=(C@Matrix(r)@C.transposed()).to_4x4();m.translation=C@Vector(t);return m


def materials():
    for key,e in DATA['materials'].items():
        mat=bpy.data.materials.new(key);mat.use_nodes=True;mat.use_backface_culling=True
        colour=(*e['colour'],1)
        if 'glass' in e['name'].lower():colour=(.12,.26,.32,1)
        mat.diffuse_color=colour;mat['Native material']=e['name']
        nt=mat.node_tree;sh=nt.nodes.get('Principled BSDF');sh.inputs['Base Color'].default_value=colour;sh.inputs['Roughness'].default_value=.8
        if e.get('image_path'):
            tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(e['image_path'],check_existing=True);tex.image.pack()
            mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1;mix.inputs[2].default_value=colour
            nt.links.new(tex.outputs['Color'],mix.inputs[1]);nt.links.new(mix.outputs[0],sh.inputs['Base Color'])
        if 'two' not in e['kind'].lower():
            geo=nt.nodes.new('ShaderNodeNewGeometry');transparent=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(geo.outputs['Backfacing'],mix.inputs[0]);nt.links.new(sh.outputs[0],mix.inputs[1]);nt.links.new(transparent.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])


def geometry_tree(objects):
    vertices=[];faces=[]
    for obj in objects:
        start=len(vertices);vertices.extend(obj.matrix_world@v.co for v in obj.data.vertices)
        faces.extend(tuple(start+i for i in p.vertices) for p in obj.data.polygons)
    return BVHTree.FromPolygons(vertices,faces,all_triangles=True)


def check_motion(scene,objects):
    bars=[o for o in objects if o['Native semantic owner'].endswith('sidebar_lod1')]
    fixed=[o for o in objects if 'wing' not in o['Native semantic owner'] and 'sidebar' not in o['Native semantic owner'] and not o.hide_render]
    lower=[o for o in objects if 'wingX02' in o['Native semantic owner']]
    lower_skin=[o for o in lower if 'Lower_wide_ribbed_wing' in o.name]
    pod=[o for o in fixed if 'Compact_lower_gondola' in o.name or 'Lower_local_wing_land' in o.name or o['Native semantic owner']=='bw_eng02_lod1']
    pod_tree=geometry_tree(pod);lower_forbidden=geometry_tree([o for o in fixed if o not in pod])
    fixed_tree=geometry_tree(fixed);failures=[];smallest=999.;closest=None;contacts=[]
    for step in range(121):
        frame=61+step/2
        scene.frame_set(int(frame),subframe=frame%1);bpy.context.view_layer.update()
        lower_tree=geometry_tree(lower)
        for wing in lower_skin:
            tree=geometry_tree([wing]);hits=tree.overlap(lower_forbidden)
            if hits:failures.append(dict(frame=frame,wing=wing.name,against='hull outside lower root assembly',pairs=len(hits)))
            if not tree.overlap(pod_tree):failures.append(dict(frame=frame,wing=wing.name,against='missing lower root attachment',pairs=0))
        for bar in bars:
            tree=geometry_tree([bar]);hits=tree.overlap(fixed_tree)
            if hits:failures.append(dict(frame=frame,bar=bar.name,against='fixed hull',pairs=len(hits)))
            hits=tree.overlap(lower_tree)
            if hits:failures.append(dict(frame=frame,bar=bar.name,against='lower wings',pairs=len(hits)))
            for v in bar.data.vertices:
                p=bar.matrix_world@v.co;nearest=lower_tree.find_nearest(p)
                if nearest[0] is not None and nearest[3]<smallest:smallest=nearest[3];closest=dict(frame=frame,bar=bar.name)
            label='port' if 'Port_' in bar.name else 'star'
            upper=[o for o in objects if o['Native semantic owner']=='bw_'+label+'_wingX01_lod1']
            contact=tree.overlap(geometry_tree(upper))
            if not contact:failures.append(dict(frame=frame,bar=bar.name,against='missing upper root attachment',pairs=0))
            contacts.append(len(contact))
    topology=[]
    for ob in bars+[o for o in objects if 'Lower_wide_ribbed_wing' in o.name or 'Lower_local_wing_land' in o.name]:
        bm=bmesh.new();bm.from_mesh(ob.data)
        q=dict(name=ob.name,boundary_edges=sum(e.is_boundary for e in bm.edges),nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),inconsistent_winding=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),volume=bm.calc_volume(signed=True))
        assert q['boundary_edges']==q['nonmanifold_edges']==q['inconsistent_winding']==0 and q['volume']>0,q
        topology.append(q);bm.free()
    report=dict(sampled_poses=121,cmp_sha256=DATA['source_cmp_sha256'],collisions=failures,
        minimum_bar_vertex_to_lower_wing_distance=smallest,closest_sample=closest,
        upper_root_intersects_own_upper_wing_all_poses=all(contacts),bar_topology=topology)
    dump('motion_check.json',report)
    if '--inspect-motion' not in sys.argv:assert not failures,failures[:8]
    scene.frame_set(61)
    print('MOTION CHECK:',len(failures),'failures in 121 poses; min sampled lower gap',smallest,flush=True)


def check_attachments(objects):
    contacts=[];lower_seams=[]
    for side,label in [(-1,'port'),(1,'star')]:
        upper=geometry_tree([o for o in objects if o['Native semantic owner']=='bw_'+label+'_wingX01_lod1'])
        bar=geometry_tree([o for o in objects if o['Native semantic owner']=='bw_'+label+'_sidebar_lod1'])
        for z in np.linspace(-1.40,.65,25):
            top=bar.ray_cast(C@Vector((side*6.96,.5,z)),C@Vector((0,-1,0)),2)[0]
            bottom=upper.ray_cast(C@Vector((side*6.96,-.8,z)),C@Vector((0,1,0)),2)[0]
            assert top is not None and bottom is not None,(label,z)
            penetration=(C.transposed()@top).y-(C.transposed()@bottom).y
            assert penetration>0,(label,z,penetration)
            contacts.append(float(penetration))
        wing=geometry_tree([o for o in objects if o['Native semantic owner']=='bw_'+label+'_wingX02_lod1'])
        for z in np.linspace(-2.38,-1.25,25):
            facing=bar.ray_cast(C@Vector((side*4.70,-5.25,z)),C@Vector((side,0,0)),.5)[0]
            edge=wing.ray_cast(C@Vector((side*5.05,-5.25,z)),C@Vector((-side,0,0)),.5)[0]
            assert facing is not None and edge is not None,(label,z)
            gap=side*((C.transposed()@facing).x-(C.transposed()@edge).x)
            assert .025<gap<.06,(label,z,gap)
            lower_seams.append(float(gap))
    lower=[o for o in objects if 'Lower_wide_ribbed_wing' in o.name]
    pod=geometry_tree([o for o in objects if 'Compact_lower_gondola' in o.name or 'Lower_local_wing_land' in o.name])
    root_contacts={o.name:len(geometry_tree([o]).overlap(pod)) for o in lower}
    assert all(root_contacts.values()),root_contacts
    pylon_contacts={}
    for wing in lower:
        pylons=[o for o in objects if o['Native semantic owner']==wing['Native semantic owner'] and o!=wing]
        pylon_contacts[wing.name]=len(geometry_tree([wing]).overlap(geometry_tree(pylons)))
    assert all(pylon_contacts.values()),pylon_contacts
    dump('attachment_check.json',dict(cmp_sha256=DATA['source_cmp_sha256'],
        upper_chord_samples_per_side=25,upper_chord_z_span=[-1.40,.65],minimum_upper_root_overlap=min(contacts),
        lower_chord_samples_per_side=25,lower_chord_z_span=[-2.38,-1.25],lower_seam_gap_range=[min(lower_seams),max(lower_seams)],
        lower_root_intersections=root_contacts,lower_pylon_intersections=pylon_contacts))


def main():
    for path,sha in DATA['sources'].items():assert digest(Path(path))==sha
    for obj in list(bpy.data.objects):bpy.data.objects.remove(obj,do_unlink=True)
    scene=bpy.context.scene;scene.name='BW ELITE2 B04-05 - 61 FLIGHT - 91 HALF - 121 FOLDED'
    materials();rig={};meshes=[]
    collection=bpy.data.collections.new('ELITE2 mechanism');scene.collection.children.link(collection)
    for entry in DATA['rig_objects']:
        ob=bpy.data.objects.new('Rig::'+entry['name'],None);collection.objects.link(ob);ob.empty_display_size=.08;ob.hide_render=True;rig[entry['name']]=ob
    for entry in DATA['rig_objects']:
        if entry['parent']:rig[entry['name']].parent=rig[entry['parent']]
    for frame,poses in DATA['frames'].items():
        for entry in DATA['rig_objects']:
            ob=rig[entry['name']];world=matrix(poses[entry['name'].lower()]);parent=matrix(poses[entry['parent'].lower()]) if entry['parent'] else Matrix.Identity(4)
            ob.rotation_mode='QUATERNION';ob.matrix_basis=parent.inverted()@world
            ob.keyframe_insert(data_path='location',frame=int(frame));ob.keyframe_insert(data_path='rotation_quaternion',frame=int(frame))
    for entry in DATA['objects']:
        r,t=DATA['flight_transforms'][entry['owner'].lower()];r=np.array(r);t=np.array(t);gs=[]
        for group in entry['groups']:
            a=np.array(group['corners']);a[...,:3]=(a[...,:3]-t)@r;a[...,3:6]=a[...,3:6]@r;gs.append(dict(group,corners=a))
        ob,_=mesh_object(dict(groups=gs),entry['name'],position_decimals=6);ob.parent=rig[entry['owner']]
        ob['Native semantic owner']=entry['owner'];ob['Source object']=entry['name'];meshes.append(ob)
        if entry.get('smooth_angle_degrees'):
            for p in ob.data.polygons:p.use_smooth=True
            ob.data.set_sharp_from_angle(angle=math.radians(entry['smooth_angle_degrees']))
        if entry['category']=='Native rig helpers':ob.hide_render=True;ob.hide_set(True)
    hpcol=bpy.data.collections.new('Preserved elite hardpoints');scene.collection.children.link(hpcol);hpcol.hide_render=True;hpcol.hide_viewport=True
    for hp in DATA['hardpoints'].values():
        ob=bpy.data.objects.new(hp['name'],None);hpcol.objects.link(ob);ob.empty_display_type='ARROWS';ob.empty_display_size=.15;ob.parent=rig[hp['owner']]
        ob.matrix_basis=matrix(DATA['flight_transforms'][hp['owner'].lower()]).inverted()@matrix([hp['orientation'],hp['position']])
        ob['Hardpoint name']=hp['name'];ob['Native semantic owner']=hp['owner']
    scene.frame_start=1;scene.frame_end=121;scene.render.fps=30
    for frame,label in [(1,'FOLDED'),(31,'Simultaneous unfolding'),(61,'FLIGHT'),(91,'Simultaneous folding / 50%'),(121,'FOLDED')]:scene.timeline_markers.new(label,frame=frame)
    scene.frame_set(61);bpy.context.view_layer.update();check_attachments(meshes);check_motion(scene,meshes)
    studio=bpy.data.collections.new('Offline GPU review studio');scene.collection.children.link(studio)
    center=C@Vector((0,-1.7,-2.4))
    for i,(pos,power,size) in enumerate([((8,14,-11),3300,9),((-12,7,-6),2500,10),((3,11,12),3000,7),((-5,-12,-1),2600,10),((13,-2,-5),1600,8)]):
        light=bpy.data.lights.new('Review light '+str(i),'AREA');light.energy=power;light.size=size
        ob=bpy.data.objects.new(light.name,light);studio.objects.link(ob);ob.location=C@Vector(pos);ob.rotation_euler=(center-ob.location).to_track_quat('-Z','Y').to_euler()
    scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.065,.075,.09,1);bg.inputs['Strength'].default_value=.65
    cam=bpy.data.objects.new('Review camera',bpy.data.cameras.new('Review lens'));studio.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.clip_end=300
    device=blender_workspace.configure_cycles_gpu(scene);scene.cycles.samples=24;scene.cycles.use_denoising=True;scene.view_settings.view_transform='AgX'
    scene.render.resolution_x=1500;scene.render.resolution_y=1050;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';(OUT/'review').mkdir(exist_ok=True)
    def render(name,direction,frame=61,scale=22,origin=(0,-1.7,-2.4),small=False):
        scene.frame_set(frame);target=C@Vector(origin);cam.location=target+(C@Vector(direction)).normalized()*45
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
        scene.render.resolution_percentage=50 if small else 100;scene.cycles.samples=12 if small else 24
        scene.render.filepath=str(OUT/'review'/name)
        only=sys.argv[sys.argv.index('--only-render')+1] if '--only-render' in sys.argv else None
        if '--skip-renders' not in sys.argv and (only is None or only==name):bpy.ops.render.render(write_still=True)
    # Matched rear views: same camera, lights, materials and rig. Only restore
    # B04/04 source vertex positions temporarily; topology and UVs are identical.
    prior=json.loads((OUT.parents[1]/'references/elite2_b04_05/geometry.json').read_text(encoding='utf8'))
    old_by_name={o['name']:o for o in prior['objects']}
    saved_coords={}
    scene.frame_set(61);bpy.context.view_layer.update()
    for ob in meshes:
        if ob.name not in DATA['changed_objects']:continue
        saved_coords[ob.name]=[v.co.copy() for v in ob.data.vertices]
        r,t=DATA['flight_transforms'][ob['Native semantic owner'].lower()];r=np.array(r);t=np.array(t);index=0
        for group in old_by_name[ob.name]['groups']:
            for tri in group['corners']:
                face=ob.data.polygons[index];index+=1
                for li,corner in zip(face.loop_indices,tri):
                    ob.data.vertices[ob.data.loops[li].vertex_index].co=C@Vector((np.array(corner[:3])-t)@r)
        ob.data.update()
    render('before_rear_straight.png',(0,.22,1),61,17,(0,-2,0))
    for ob in meshes:
        if ob.name not in saved_coords:continue
        for v,co in zip(ob.data.vertices,saved_coords[ob.name]):v.co=co
        ob.data.update()
    render('flight_rear_straight.png',(0,.22,1),61,17,(0,-2,0))
    render('flight_front.png',(-1,.60,-1.8))
    render('flight_front_straight.png',(0,.03,-1),scale=17,origin=(0,-1.7,0))
    render('flight_rear.png',(1,.45,1.5))
    render('flight_side.png',(1,0,0))
    render('flight_top.png',(0,1,0),61,22,(0,-1.7,-2.4))
    render('flight_bottom.png',(0,-1,.1),61,22,(0,-1.7,-2.4))
    render('half_folded.png',(0,.03,-1),91,17,(0,-1.7,0))
    render('folded_front.png',(0,.03,-1),121,17,(0,-1.7,0))
    render('folded_three_quarter.png',(-1,.6,-1.8),121)
    render('side_assembly_front.png',(1,.12,-1),61,6.8,(6.4,-2.5,-.25))
    render('side_assembly_outside.png',(1,0,.10),61,6.5,(6.4,-2.5,-.30))
    render('side_assembly_inside.png',(-1,.08,-.45),61,6.6,(-6.4,-2.5,-.30))
    render('folded_rear.png',(1,.45,1.5),121)
    render('lower_delta_detail.png',(1,.7,-1.4),61,10.5,(3.4,-5,-.4))
    # Match the source study with unobstructed close-ups; these are explicitly
    # isolated views. Whole-ship views above remain the attachment reference.
    hidden={o.name:o.hide_render for o in meshes}
    for ob in meshes:ob.hide_render=ob['Native semantic owner'] not in ('bw_star_sidebar_lod1','bw_star_wingX01_lod1')
    render('side_detail_outside.png',(1,.18,-.60),61,8.2,(6.4,-2.6,-.38))
    render('side_detail_inside.png',(-1,.20,-.60),61,8.2,(6.4,-2.6,-.38))
    for ob in meshes:ob.hide_render=hidden[ob.name]
    # Top/bottom lower assembly is isolated so the upper tier cannot hide the
    # expanded forward ribbing or the full-chord butt joint at the outer edge.
    for ob in meshes:
        ob.hide_render=not ('Lower_wide_ribbed_wing' in ob.name or 'Lower_local_wing_land' in ob.name or 'Compact_lower_gondola' in ob.name or 'sidebar' in ob['Native semantic owner'] or 'wingX02' in ob['Native semantic owner'] or ob['Native semantic owner']=='bw_eng02_lod1')
    render('lower_plan_isolated.png',(0,1,0),61,13.8,(0,-5,-1.2))
    render('lower_bottom_isolated.png',(0,-1,.05),61,13.8,(0,-5,-1.2))
    render('lower_join_close.png',(-1,1,-.5),61,4.5,(4.70,-5.15,-1.8))
    for ob in meshes:ob.hide_render=hidden[ob.name]
    for i,frame in enumerate(range(61,122,5)):render('motion_'+str(i).zfill(2)+'.png',(0,.03,-1),frame,17,(0,-1.7,0),True)
    scene.frame_set(61);scene.render.resolution_percentage=100
    target=center;cam.location=target+(C@Vector((-1,.6,-1.8))).normalized()*45;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=22
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.overlay.show_extras=False;area.spaces.active.overlay.show_overlays=False
                area.spaces.active.shading.type='MATERIAL';area.spaces.active.shading.show_backface_culling=True
                region=area.spaces.active.region_3d;region.view_distance=24;region.view_location=center;region.view_rotation=cam.rotation_euler.to_quaternion()
    path=OUT/'bw_pir_elite2_b04.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path))
    scene=bpy.context.scene;error=0
    for frame in (1,16,31,46,61,76,91,106,121):
        scene.frame_set(frame);bpy.context.view_layer.update()
        for e in DATA['rig_objects']:
            got=bpy.data.objects['Rig::'+e['name']].matrix_world;expected=matrix(DATA['frames'][str(frame)][e['name'].lower()]);error=max(error,float(np.max(abs(np.array(got)-np.array(expected)))))
    assert error<3e-6,error
    scene.frame_set(61);bpy.context.view_layer.update();geometry_error=0.
    for entry in DATA['objects']:
        ob=bpy.data.objects[entry['name']];mesh=ob.data;index=0
        for group in entry['groups']:
            for tri in group['corners']:
                face=mesh.polygons[index];index+=1
                assert mesh.materials[face.material_index].name==str(group['material'])
                for li,v in zip(face.loop_indices,tri):
                    p=C.transposed()@(ob.matrix_world@mesh.vertices[mesh.loops[li].vertex_index].co)
                    uv=mesh.uv_layers.active.data[li].uv
                    geometry_error=max(geometry_error,float(np.max(abs(np.array([*p,uv.x,1-uv.y])-np.array(v)[[0,1,2,6,7]]))))
        assert index==len(mesh.polygons)
    assert geometry_error<3e-6,geometry_error
    dump('blend_validation.json',dict(blend=str(path),sha256=digest(path),reopened=True,cmp_sha256=DATA['source_cmp_sha256'],maximum_matrix_error=error,maximum_geometry_uv_error=geometry_error,render_device=device,actual_backface_culling=True))
    print('BLEND SAVED AND REOPENED',error,flush=True)


if __name__=='__main__':main()
