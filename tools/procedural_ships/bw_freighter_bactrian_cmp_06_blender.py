"""Editable native-equivalent rig, swept checks and offline CMP/06 previews."""
import hashlib
import json
import math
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
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_cmp_06'
SOURCE=OUT.parent/'bf28_bactrian_05'
ORIGIN=Vector((0,0,-3.7075))

def point(value):
    return C@(Vector(value)-ORIGIN)



def write(name,data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native_matrix(owner,fold=0,cargo=0):
    if 'wing2' in owner:
        side=-1 if 'port' in owner else 1
        return Matrix.Translation(C@Vector((-side*2.15*fold,0,0)))
    if owner.startswith('baydoor'):
        side=1 if owner=='baydoor01_lod1' else -1
        lift=min(cargo/.18,1)
        slide=max((cargo-.18)/.82,0)
        return Matrix.Translation(C@Vector((side*(.19*lift+1.23*slide),.19*lift,0)))
    if owner.endswith('_lift'):
        side=-1 if 'port' in owner else 1
        lift=min(cargo/.18,1)
        return Matrix.Translation(C@Vector((side*.19*lift,.19*lift,0)))
    return Matrix.Identity(4)


def tree(obj,matrix=None):
    matrix=matrix if matrix is not None else Matrix.Identity(4)
    return BVHTree.FromPolygons([matrix@v.co for v in obj.data.vertices],
        [tuple(p.vertices) for p in obj.data.polygons],all_triangles=True,epsilon=0)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'bw_pir_freighter_bf28.blend'))
    configure('ship_design')
    scene=bpy.context.scene
    scene.name='Bactrian CMP06 | forward origin and fitted stern'
    for obj in scene.objects:
        if obj.type=='LIGHT':obj.location-=C@ORIGIN
    # Keep packed materials, references and source history; rebuild only the mesh.
    for obj in list(scene.objects):
        if obj.type=='MESH':
            bpy.data.objects.remove(obj,do_unlink=True)
    data=json.loads((OUT/'geometry.json').read_text('utf8'))
    rig=json.loads((OUT/'rig.json').read_text('utf8'))
    hp=json.loads((OUT/'hardpoint_proposal.json').read_text('utf8'))
    controllers={}
    collection=bpy.data.collections.new('Native CMP components | editable motion')
    scene.collection.children.link(collection)
    for name in ['Root']+[j['name'] for j in rig['joints']]:
        obj=bpy.data.objects.new(name,None)
        collection.objects.link(obj)
        obj.empty_display_type='PLAIN_AXES';obj.empty_display_size=.22
        obj['Native semantic owner']=name
        controllers[name]=obj
    objects={};entries={}
    for entry in data['objects']:
        obj,_=mesh_object(entry,entry['name'],position_decimals=7)
        obj.parent=controllers[entry['owner']]
        obj['Native semantic owner']=entry['owner']
        obj['Stage']='CMP06 user HP, forward origin, narrow trim and hull-derived engine'
        objects[obj.name]=obj;entries[obj.name]=entry
    hpcol=bpy.data.collections.new('Hardpoints | user authored, preserved')
    scene.collection.children.link(hpcol)
    for h in hp:
        o=bpy.data.objects.new(h['name'],None);hpcol.objects.link(o)
        r=C@Matrix([h['values']['Orientation'][i:i+3] for i in (0,3,6)])@C.transposed()
        o.matrix_world=r.to_4x4();o.location=C@Vector(h['values']['Position'])
        o.parent=controllers[h['owner']]
        o.empty_display_type='ARROWS';o.empty_display_size=.38
        o['Native semantic owner']=h['owner'];o['Placement method']=h['method']
        o['Hardpoint kind']=h['kind']
        if 'Min' in h['values']:
            o['Min degrees']=math.degrees(h['values']['Min'][0]);o['Max degrees']=math.degrees(h['values']['Max'][0])
    hpcol.hide_render=True

    def pose(fold=0,cargo=0):
        for owner,o in controllers.items():
            o.matrix_world=native_matrix(owner,fold,cargo)
        bpy.context.view_layer.update()

    # Surface intersections across both simultaneous wing movements and doors.
    fixed={n:tree(o) for n,o in objects.items() if not ('wing2' in entries[n]['owner'] or entries[n]['owner'].startswith('baydoor') or entries[n]['owner'].endswith('_lift'))}
    contacts=[];intended=[]
    for kind in ('wing','cargo'):
        moving={n:o for n,o in objects.items() if ('wing2' in entries[n]['owner'] if kind=='wing' else entries[n]['owner'].startswith('baydoor') or entries[n]['owner'].endswith('_lift'))}
        for i in range(81):
            phase=i/80
            currents={n:tree(o,native_matrix(entries[n]['owner'],phase if kind=='wing' else 0,phase if kind=='cargo' else 0)) for n,o in moving.items()}
            for n,current in currents.items():
                for other,target in fixed.items():
                    hits=current.overlap(target)
                    if hits:
                        row=dict(kind=kind,phase=phase,moving=n,fixed=other,pairs=len(hits))
                        ids=hits[0]
                        po=objects[n].data.polygons[ids[0]]
                        matrix=native_matrix(entries[n]['owner'],phase if kind=='wing' else 0,phase if kind=='cargo' else 0)
                        row['moving_triangle']=[list(C.transposed()@(matrix@objects[n].data.vertices[k].co)) for k in po.vertices]
                        po=objects[other].data.polygons[ids[1]]
                        row['fixed_triangle']=[list(C.transposed()@objects[other].data.vertices[k].co) for k in po.vertices]
                        if kind=='wing' and 'fixed slider rail' in other:
                            intended.append(row)
                        else:
                            contacts.append(row)
                for other,target in currents.items():
                    if other<=n or entries[n]['owner']==entries[other]['owner']:
                        continue
                    hits=current.overlap(target)
                    if hits:
                        contacts.append(dict(kind=kind,phase=phase,moving=n,fixed=other,pairs=len(hits)))
    cargo_obj=next(o for n,o in objects.items() if n.startswith('Cargo | continuous'))
    cargo_tree=tree(cargo_obj)
    probes=[]
    for start,direction in [((0,3.8,z),d) for z in (-4.2,-1.0,3.2) for d in ((1,0,0),(-1,0,0),(0,-1,0),(0,0,1),(0,0,-1))]:
        origin=point(start);ray=C@Vector(direction)
        hit=cargo_tree.ray_cast(origin,ray,20)
        assert hit[0] is not None,(start,direction)
        assert hit[1].dot(ray)<-.9,(start,direction,hit[1])
        probes.append(dict(origin=start,direction=direction,distance=hit[3],inward=True))
    # Inspect the complete inner wall height, not only the middle of the hold.
    for z in (-4.84,-3.3,-1.7,-.5,1.1,3.83):
        top=5.0 if -1.8<=z<=-.32 else 5.8
        for y in (2.52,3.8,top-.04):
            for direction in ((1,0,0),(-1,0,0),(0,-1,0)):
                start=(0,y,z);ray=C@Vector(direction)
                hit=cargo_tree.ray_cast(point(start),ray,20)
                assert hit[0] is not None and hit[1].dot(ray)<-.9,(start,direction)
                probes.append(dict(origin=start,direction=direction,distance=hit[3],inward=True))
    underside_rays=[]
    for side,label in ((-1,'Port'),(1,'Starboard')):
        obj=objects[label+' | cargo closed underside and end walls'];surface=tree(obj)
        for x in (.06,.35,.7,1.03):
            for z in (-4.84,-3.3,-2.2,-1.0,.4,2.0,3.83):
                start=(side*x,4.0,z);direction=C@Vector((0,1,0))
                hit=surface.ray_cast(point(start),direction,10)
                assert hit[0] is not None and hit[1].dot(direction)<-.6,(label,start)
                underside_rays.append(dict(side=label,origin=start,distance=hit[3]))
    report=dict(geometry_sha256=digest(OUT/'geometry.json'),poses_per_mechanism=81,
        contacts=contacts,intended_slider_contacts=intended,cargo_inward_rays=probes,
        leaf_underside_rays=underside_rays,rail_geometry_removed=True,
        limitations=['Sampled triangle intersections, not a continuous swept-solid proof.',
                     'Equipment meshes are not fitted; loaded weapon clearance needs a separate review.'])
    write('motion_check.json',report)
    print('MOTION',len(contacts),'unexpected records',len(intended),'intended slider contacts',flush=True)
    if '--check-only' in sys.argv:
        return
    assert not contacts,'Resolve motion_check.json before review export'

    device=configure_cycles_gpu(scene)
    scene.cycles.samples=24;scene.cycles.use_denoising=True
    scene.render.resolution_x=1440;scene.render.resolution_y=1000
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    cam=scene.camera
    for obj in scene.objects:
        if obj.type in ('LIGHT','CAMERA'):
            obj.hide_set(False)

    def view(center,direction,scale):
        center=point(center)
        cam.location=center+(C@Vector(direction)).normalized()*80
        cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.type='ORTHO';cam.data.ortho_scale=scale
    for name,fold,cargo,center,direction,scale in [
        ('flight',0,0,(0,1,-4),(-1,.8,-1.2),36),
        ('base',1,0,(0,1,-4),(-1,.8,-1.2),36),
        ('flight_rear',0,0,(0,1,1),(0,.3,1),22),
        ('base_rear',1,0,(0,1,1),(0,.3,1),22),
        ('cargo_full',0,1,(0,1,-4),(-1,.8,-1.2),36),
        ('cargo_open',0,1,(0,3,-.5),(-.25,1.9,-.35),13),
        ('cargo_half',0,.5,(0,3,-.5),(-.35,1.4,-.55),13),
        ('cargo_low',0,1,(0,5,-.4),(-.6,.65,-1),13),
        ('side_frame',0,0,(-2.8,3,-3.8),(-1,.32,-.12),10),
        ('starboard_frame',0,0,(2.8,3,-3.8),(1,.32,-.12),10),
        ('receiver',1,0,(-3,1.2,1.5),(-1,.3,1),12),
        ('rear_flank',0,0,(-2.2,2.4,5.6),(-1,.35,.3),9),
        ('rear_belly',0,0,(0,-1.7,6.1),(-.45,-1,.4),11),
        ('engines',0,0,(0,.6,6),(0,.1,1),17),
        ('engine_join',0,0,(0,.21,8.2),(-1,.35,1),11),
        ('engine_side',0,0,(-1,.21,8.2),(-1,0,0),10),
        ('engine_top',0,0,(0,.21,7.8),(0,1,0),11),
        ('side_profile',0,0,(0,1,-3),(-1,0,0),34),
        ('engine_rear',0,0,(0,.21,8.2),(0,0,1),9)]:
        pose(fold,cargo);view(center,direction,scale)
        # A camera-side fill makes the requested underside mapping readable.
        fill=bpy.data.objects.get('CMP06 underside review fill')
        if fill is None:
            light=bpy.data.lights.new('CMP06 underside review fill','AREA')
            fill=bpy.data.objects.new(light.name,light);scene.collection.objects.link(fill)
            light.energy=5500;light.shape='DISK';light.size=12
        fill.location=point((0,-10,8))
        fill.rotation_euler=((point((0,-1.7,6.1)))-fill.location).to_track_quat('-Z','Y').to_euler()
        fill.hide_render=name!='rear_belly'
        scene.render.filepath=str(OUT/(name+'.png'))
        if '--save-only' not in sys.argv:
            bpy.ops.render.render(write_still=True)
    # All named components have editable animation; HP empties inherit it.
    pose()
    for n,obj in objects.items():
        obj.hide_render=entries[n]['owner']=='main_engine'
    view((0,1,8.0),(.35,.25,1),10)
    scene.render.filepath=str(OUT/'main_engine_removed.png')
    if '--save-only' not in sys.argv:
        bpy.ops.render.render(write_still=True)
    for obj in objects.values():
        obj.hide_render=False
    scene.timeline_markers.clear()
    for frame,fold,cargo,label in [(1,0,0,'FLIGHT'),(46,1,0,'BASE / native zero pose'),
        (90,0,0,'FLIGHT'),(190,0,1,'HOLD OPEN / lateral slide'),(290,0,0,'HOLD CLOSED')]:
        pose(fold,cargo)
        for owner,obj in controllers.items():
            if 'wing2' in owner or owner.startswith('baydoor') or owner.endswith('_lift'):
                obj.rotation_mode='QUATERNION'
                obj.keyframe_insert('location',frame=frame)
                obj.keyframe_insert('rotation_quaternion',frame=frame)
        scene.timeline_markers.new(label,frame=frame)
    # Blender interpolates rotations with quaternions; use linear keys to match
    # native scalar channels and sample the pivot trajectory at each frame.
    for frame in range(1,291):
        fold=(frame-1)/45 if frame<=46 else (90-frame)/44 if frame<=90 else 0
        cargo=0 if frame<=90 else (frame-90)/100 if frame<=190 else (290-frame)/100
        pose(fold,cargo)
        for owner,obj in controllers.items():
            if 'wing2' in owner or owner.startswith('baydoor') or owner.endswith('_lift'):
                obj.keyframe_insert('location',frame=frame)
                obj.keyframe_insert('rotation_quaternion',frame=frame)
    scene.frame_start=1;scene.frame_end=290;scene.render.fps=30
    scene.frame_set(1);pose();view((0,1,-4),(-1,.8,-1.2),36)

    # Static dock scene has no actions. This exposes the exact native rest pose.
    base=bpy.data.scenes.new('BASE | native zero pose without playback')
    base.world=scene.world
    for name,obj in objects.items():
        other=obj.copy();other.data=obj.data
        other.parent=None;other.animation_data_clear()
        other.matrix_world=native_matrix(entries[name]['owner'],1,0)
        base.collection.objects.link(other)
    base['Native pose']='No script playback; wing and cargo Pris values=0'

    for name in ('geometry.json','manifest.json','authoring_controls.json','rig.json','hardpoint_proposal.json','motion_check.json','native_check.json','engine_join.json','straight_edge_check.json','mount_adjustments.json','hardpoint_changes.json'):
        text=bpy.data.texts.get(name) or bpy.data.texts.new(name)
        text.clear();text.write((OUT/name).read_text('utf8'))
    for path in (Path(__file__),HERE/'bw_freighter_bactrian_cmp_06.py'):
        text=bpy.data.texts.new(path.name);text.write(path.read_text('utf8'))
    note=bpy.data.texts.new('READ ME | CMP06 controls authority')
    note.write('Uninstalled mechanical proposal. 57 HP retained; CMP04 origin preserved. Terminal nozzle geometry and UV are exact CMP05; stern edges are straight. Six HP follow moved pads/skin.\n'
        'Frames 1 flight, 46 dock, 90 flight, 190 cargo open, 290 closed. Separate BASE scene has no playback.\n'
        'Edit hardpoints in review_open.cmp; reconcile those edits before the next export.\n'
        'LOD0 only. Final LOD, SUR, damage, loaded weapons and installation remain separate stages.\n')
    for obj in scene.objects:
        if obj.type in ('LIGHT','CAMERA'):
            obj.hide_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                s=area.spaces.active;s.shading.type='MATERIAL';s.overlay.show_extras=False
                s.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
                s.region_3d.view_distance=46;s.region_3d.view_location=point((0,1,-4))
    path=OUT/'bw_pir_freighter_bf28.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert len(bpy.data.scenes['BASE | native zero pose without playback'].objects)==len(objects)
    assert all(not o.animation_data for o in bpy.data.scenes['BASE | native zero pose without playback'].objects)
    assert len([o for o in bpy.context.scene.objects if o.get('Hardpoint kind')])==len(hp)
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    write('validation.json',dict(reopened=True,blend_sha256=digest(path),geometry_sha256=digest(OUT/'geometry.json'),
        hardpoints=len(hp),packed_images=sum(i.source=='FILE' for i in bpy.data.images),
        native_materials_only=True,static_base_scene=True,motion_unexpected_contacts=0,
        renderer=device,triangles=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])))
    print('CMP06 BLENDER REOPENED',flush=True)


if __name__=='__main__':
    main()
