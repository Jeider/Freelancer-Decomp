"""Editable BF28/01 scene, native motion review, GPU renders and saved-scene QA."""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
sys.path.insert(0,str(HERE))
from rh_concept_b_final_blender import mesh_object,C

REVISION=sys.argv[sys.argv.index('--revision')+1] if '--revision' in sys.argv else 'bf28_01'
assert REVISION in ('bf28_01','bf28_02')
OUT=HERE.parents[1]/'out/ship_design/bw_family/freighter/prototypes'/REVISION


def write(name,data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def main():
    raw=(OUT/'geometry.json').read_bytes();data=json.loads(raw)
    for path,sha in data['sources'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha,path
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene;scene.name='BW freighter '+REVISION+' | editable form review'
    material_nodes={}
    for key,m in data['materials'].items():
        mat=bpy.data.materials.new(key);mat.use_nodes=True;mat.use_backface_culling=True
        name=m['name'].lower();colour=(.56,.51,.40,1)
        if name.endswith('d') or 'grill' in name:colour=(.12,.135,.13,1)
        if 'glass' in name:colour=(.075,.19,.235,1)
        if name=='pir_bw_panel_256':colour=(.40,.36,.27,1)
        if name=='b04_review_ochre':colour=(.54,.285,.07,1)
        mat.diffuse_color=colour;mat['Native material']=m['name'];mat['External library']='bw_pir_ships.mat'
        nt=mat.node_tree;p=nt.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=colour
        p.inputs['Roughness'].default_value=.68;p.inputs['Metallic'].default_value=.15
        tex=None
        if m.get('image_path'):
            tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(m['image_path'],check_existing=True)
            tex.image.pack();tex.label='Native material; provisional UV outside unchanged cabin'
        # Backface culling is real in the offline Cycles views too.
        if 'two' not in m.get('kind','').lower():
            geo=nt.nodes.new('ShaderNodeNewGeometry');transparent=nt.nodes.new('ShaderNodeBsdfTransparent')
            mix=nt.nodes.new('ShaderNodeMixShader');nt.links.new(geo.outputs['Backfacing'],mix.inputs[0])
            nt.links.new(p.outputs['BSDF'],mix.inputs[1]);nt.links.new(transparent.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
        material_nodes[key]=(mat,p,tex,colour,m)
    def textures(enabled):
        for key,(mat,p,tex,colour,m) in material_nodes.items():
            inp=p.inputs['Base Color']
            for link in list(inp.links):mat.node_tree.links.remove(link)
            inp.default_value=colour
            if enabled and tex:
                mix=mat.node_tree.nodes.get('Native diffuse multiplier')
                if mix is None:
                    mix=mat.node_tree.nodes.new('ShaderNodeMixRGB');mix.name='Native diffuse multiplier'
                    mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
                    mix.inputs[2].default_value=tuple(m['colour'])+(1,)
                    mat.node_tree.links.new(tex.outputs['Color'],mix.inputs[1])
                mat.node_tree.links.new(mix.outputs[0],inp)
    root=bpy.data.collections.new('BF28 | editable geometry');scene.collection.children.link(root)
    cats={};objs={};entries={};stats=[]
    for e in data['objects']:
        cat=e['category']
        if cat not in cats:
            cats[cat]=bpy.data.collections.new(cat);root.children.link(cats[cat])
        obj,_=mesh_object(e,e['name']);objs[e['name']]=obj;entries[e['name']]=e
        for col in list(obj.users_collection):col.objects.unlink(obj)
        cats[cat].objects.link(obj)
        obj['Native semantic owner']=e['owner'];obj['Review stage']=REVISION+' unapproved shape'
        if cat=='Native rig helpers':obj.hide_render=True;obj.hide_set(True)
        bm=bmesh.new();bm.from_mesh(obj.data)
        stats.append(dict(name=obj.name,triangles=len(obj.data.polygons),
            boundary_edges=sum(ed.is_boundary for ed in bm.edges),
            inconsistent_edges=sum(ed.is_manifold and not ed.is_contiguous for ed in bm.edges),
            signed_volume=bm.calc_volume(signed=True)))
        bm.free()
    visible={n:o for n,o in objs.items() if entries[n]['category']!='Native rig helpers'}
    def matrix(m,phase):
        if m['kind']=='wing':return Matrix.Translation(C@Vector(m['translation'])*phase)
        q=Matrix(m['rotation']).to_quaternion();r=Quaternion((1,0,0,0)).slerp(q,phase).to_matrix()
        pivot=C@Vector(m['pivot']);br=C@r@C.transposed()
        return Matrix.Translation(pivot)@br.to_4x4()@Matrix.Translation(-pivot)
    def pose(wing=0,cargo=0):
        for n,o in objs.items():
            m=data['motion'].get(entries[n]['owner'])
            o.matrix_world=matrix(m,wing if m['kind']=='wing' else cargo) if m else Matrix.Identity(4)
        bpy.context.view_layer.update()
    def tree(o,transform=None):
        return BVHTree.FromPolygons([transform@v.co if transform is not None else v.co for v in o.data.vertices],
            [tuple(p.vertices) for p in o.data.polygons],all_triangles=True,epsilon=0)
    trees={n:tree(o) for n,o in visible.items()};contacts=[]
    for kind in ('wing','cargo'):
        moving={n:data['motion'][entries[n]['owner']] for n in visible
                if entries[n]['owner'] in data['motion'] and data['motion'][entries[n]['owner']]['kind']==kind}
        for i in range(31):
            phase=i/30
            for n,m in moving.items():
                current=tree(visible[n],matrix(m,phase))
                for other,t in trees.items():
                    if other==n or other in moving:continue
                    overlap=current.overlap(t)
                    if overlap:contacts.append(dict(kind=kind,phase=phase,moving=n,fixed=other,pairs=len(overlap)))
    rays=[]
    for probe_kind,origin,direction in [('cargo',*r) for r in data['cargo_ray_probes']]+[('cabin',*r) for r in data.get('cabin_ray_probes',[])]:
        ro=C@Vector(origin);rd=C@Vector(direction);hits=[]
        for n,t in trees.items():
            if entries[n]['owner'].startswith('baydoor'):continue
            loc,normal,index,distance=t.ray_cast(ro,rd,40)
            if loc is not None:hits.append((distance,n,list(C.transposed()@loc),normal.dot(rd)))
        assert hits,('Cargo missing wall',origin,direction)
        hit=min(hits);assert hit[3]<-.01,('Cargo inward facing',origin,hit)
        rays.append(dict(compartment=probe_kind,origin=origin,direction=direction,hit=hit))
    write('blender_validation.json',dict(geometry_sha256=hashlib.sha256(raw).hexdigest(),objects=stats,
        swept_samples_per_mechanism=31,sampled_motion_contacts=contacts,cargo_inward_ray_hits=rays,
        render_backface_culling=True))
    for name in ['manifest.json','authoring_controls.json']:
        txt=bpy.data.texts.new('BF28_'+name);txt.write((OUT/name).read_text(encoding='utf8'))
    native=bpy.data.texts.new('BF28_immutable_cabin_triangles.json')
    native.write(json.dumps([e for e in data['objects'] if e['category']=='Immutable native cabin'],separators=(',',':')))
    scripts=[HERE/'bw_freighter_bf28.py',Path(__file__)]
    if REVISION=='bf28_02':scripts.append(HERE/'bw_freighter_bf28_02.py')
    for path in scripts:
        txt=bpy.data.texts.new(path.name);txt.write(path.read_text(encoding='utf8'))
    txt=bpy.data.texts.new('READ ME | BF28 source and review')
    txt.write(REVISION+' - shape prototype, not artistic approval.\nNative cabin copied whole.\n'
        'Frame 1 flight; 46 wings stowed (native base rest); 80 flight; 180 bay open.\n'
        'All native HPs retained provisionally. Two roof hinge positions adapted to the flat wider roof.\n'
        'Native textures packed; external shared MAT required for CMP.\n'
        'No final damage/SUR/LODs or deployment. Authoring scripts and controls included as texts.\n')
    reference_collection=bpy.data.collections.new('Selected BF28 art | reference only')
    scene.collection.children.link(reference_collection)
    art=next(p for p in data['sources'] if p.endswith('bw_freighter_BF28_sheet.png'))
    im=bpy.data.images.load(art,check_existing=True);im.pack()
    ref=bpy.data.objects.new('BF28 selected art | untouched',None);ref.empty_display_type='IMAGE';ref.data=im
    ref.empty_display_size=20;ref.location=(25,0,0);reference_collection.objects.link(ref)
    ref.hide_render=True;ref.hide_set(True)
    write('render_device.json',configure_cycles_gpu(scene));scene.cycles.samples=24;scene.cycles.use_denoising=True
    scene.render.resolution_x=1440;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
    scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.08,.085,.10,1);bg.inputs[1].default_value=.55
    scene.view_settings.view_transform='AgX'
    studio=bpy.data.collections.new('Review studio | offline');scene.collection.children.link(studio)
    center=C@Vector((0,.65,-5.2))
    def area(name,loc,power,size):
        l=bpy.data.lights.new(name,'AREA');l.energy=power;l.shape='DISK';l.size=size
        o=bpy.data.objects.new(name,l);studio.objects.link(o);o.location=C@Vector(loc)
        o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
    area('Key',(-12,25,-18),10000,14);area('Fill',(16,13,-4),8000,15)
    area('Aft',(1,20,20),11000,12);area('Belly',(-9,-20,-8),7000,14)
    cd=bpy.data.cameras.new('Review camera');cam=bpy.data.objects.new('Review camera',cd)
    studio.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=500
    def view(direction):
        cam.location=center+(C@Vector(direction)).normalized()*70
        cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        inv=cam.rotation_euler.to_matrix().transposed()
        points=[inv@(o.matrix_world@v.co-center) for o in visible.values() if not o.hide_render for v in o.data.vertices]
        lo=Vector([min(p[i] for p in points) for i in range(3)]);hi=Vector([max(p[i] for p in points) for i in range(3)])
        shift=cam.rotation_euler.to_matrix()@Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,0))
        cam.location+=shift;cd.ortho_scale=max(hi.x-lo.x,(hi.y-lo.y)*4/3)*1.12
    views=[('form_front_34',(-1,.65,-1.15),0,0,False),('form_rear_34',(1,.55,1.35),0,0,False),
        ('form_side',(-1,0,0),0,0,False),('form_top',(0,1,.000001),0,0,False),
        ('form_rear',(0,0,1),0,0,False),('form_belly',(-1,-.8,-.65),0,0,False),
        ('form_folded',(-1,.75,-1.15),1,0,False),('form_hold',(-.65,1.6,-.25),0,1,False),
        ('texture_front_34',(-1,.65,-1.15),0,0,True),('texture_rear_34',(1,.55,1.35),0,0,True)]
    if '--quick' in sys.argv:views=views[:3]
    if '--only' in sys.argv:
        selected=sys.argv[sys.argv.index('--only')+1].split(',');views=[v for v in views if v[0] in selected]
    for name,direction,fold,door,tex in views:
        pose(fold,door);textures(tex);view(direction)
        scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
    for frame,fold,door in [(1,0,0),(46,1,0),(80,0,0),(180,0,1)]:
        pose(fold,door)
        for n,o in objs.items():
            if entries[n]['owner'] not in data['motion']:continue
            o.rotation_mode='QUATERNION';o.keyframe_insert('location',frame=frame);o.keyframe_insert('rotation_quaternion',frame=frame)
    for frame,label in [(1,'FLIGHT'),(46,'WINGS STOWED / BASE REST'),(80,'FLIGHT'),(180,'CARGO OPEN / 45 degrees')]:
        scene.timeline_markers.new(label,frame=frame)
    scene.frame_start=1;scene.frame_end=180;scene.frame_set(1);pose();textures(True);view((-1,.65,-1.15))
    # Keep the saved viewport uncluttered by studio lamps.
    for o in studio.objects:o.hide_set(True)
    for screen in bpy.data.screens:
        for area_ui in screen.areas:
            if area_ui.type=='VIEW_3D':
                s=area_ui.spaces.active;s.clip_end=500;s.shading.type='SOLID' if REVISION=='bf28_02' else 'MATERIAL'
                if REVISION=='bf28_02':s.shading.color_type='MATERIAL'
                s.overlay.show_extras=False;s.region_3d.view_distance=38;s.region_3d.view_location=center
                s.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
    path=OUT/'bw_pir_freighter_bf28.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert bpy.context.scene.frame_current==1
    assert all(n in bpy.data.objects for n in objs)
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE')
    write('blend_readback.json',dict(path=path.as_posix(),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        reopened=True,geometry_objects=len(objs),packed_images=sum(im.packed_file is not None for im in bpy.data.images),
        embedded_controls=True,frames=dict(flight=1,stowed=46,cargo_open=180),default_pose='flight'))
    print('BF28 BLENDER COMPLETE',flush=True)


if __name__=='__main__':main()
