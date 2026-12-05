"""Editable native-equivalent rig, swept checks and offline CMP/01 previews."""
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
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_cmp_01'
SOURCE=OUT.parent/'bf28_bactrian_05'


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
        p=C@Vector((side*1.28,5.8,0))
        lift=min(cargo/.18,1)
        turn=max((cargo-.18)/.82,0)
        r=C@Matrix.Rotation(-side*math.radians(65)*turn,3,'Z')@C.transposed()
        shift=C@Vector((side*.42*lift,.42*lift,0))
        return Matrix.Translation(shift+p)@r.to_4x4()@Matrix.Translation(-p)
    if owner.endswith('_lift'):
        side=-1 if 'port' in owner else 1
        lift=min(cargo/.18,1)
        return Matrix.Translation(C@Vector((side*.42*lift,.42*lift,0)))
    return Matrix.Identity(4)


def tree(obj,matrix=None):
    matrix=matrix if matrix is not None else Matrix.Identity(4)
    return BVHTree.FromPolygons([matrix@v.co for v in obj.data.vertices],
        [tuple(p.vertices) for p in obj.data.polygons],all_triangles=True,epsilon=0)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'bw_pir_freighter_bf28.blend'))
    configure('ship_design')
    scene=bpy.context.scene
    scene.name='Bactrian CMP01 | flight and native mechanisms'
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
        obj['Stage']='CMP01 automatically fitted HP and proposed mechanics'
        objects[obj.name]=obj;entries[obj.name]=entry
    hpcol=bpy.data.collections.new('Hardpoints | automatic proposal, editable')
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
        for i in range(41):
            phase=i/40
            currents={n:tree(o,native_matrix(entries[n]['owner'],phase if kind=='wing' else 0,phase if kind=='cargo' else 0)) for n,o in moving.items()}
            for n,current in currents.items():
                for other,target in fixed.items():
                    hits=current.overlap(target)
                    if hits:
                        row=dict(kind=kind,phase=phase,moving=n,fixed=other,pairs=len(hits))
                        if kind=='wing' and 'fixed slider rail' in other:
                            intended.append(row)
                        else:
                            contacts.append(row)
                for other,target in currents.items():
                    if other<=n or entries[n]['owner']==entries[other]['owner'] or 'cargo lift shoes' in n or 'cargo lift shoes' in other:
                        continue
                    hits=current.overlap(target)
                    if hits:
                        contacts.append(dict(kind=kind,phase=phase,moving=n,fixed=other,pairs=len(hits)))
    cargo_obj=next(o for n,o in objects.items() if n.startswith('Cargo | continuous'))
    cargo_tree=tree(cargo_obj)
    probes=[]
    for start,direction in [((0,3.8,z),d) for z in (-4.2,-1.0,3.2) for d in ((1,0,0),(-1,0,0),(0,-1,0),(0,0,1),(0,0,-1))]:
        origin=C@Vector(start);ray=C@Vector(direction)
        hit=cargo_tree.ray_cast(origin,ray,20)
        assert hit[0] is not None,(start,direction)
        assert hit[1].dot(ray)<-.9,(start,direction,hit[1])
        probes.append(dict(origin=start,direction=direction,distance=hit[3],inward=True))
    report=dict(geometry_sha256=digest(OUT/'geometry.json'),poses_per_mechanism=41,
        contacts=contacts,intended_slider_contacts=intended,cargo_inward_rays=probes,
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
        center=C@Vector(center)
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
        ('receiver',1,0,(-3,1.2,1.5),(-1,.3,1),12)]:
        pose(fold,cargo);view(center,direction,scale)
        scene.render.filepath=str(OUT/(name+'.png'))
        if '--save-only' not in sys.argv:
            bpy.ops.render.render(write_still=True)
    # All named components have editable animation; HP empties inherit it.
    scene.timeline_markers.clear()
    for frame,fold,cargo,label in [(1,0,0,'FLIGHT'),(46,1,0,'BASE / native zero pose'),
        (90,0,0,'FLIGHT'),(190,0,1,'HOLD OPEN / 65 degrees'),(290,0,0,'HOLD CLOSED')]:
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
    base['Native pose']='No script playback; wing Pris value=0, cargo Rev value=0'

    for name in ('geometry.json','manifest.json','authoring_controls.json','rig.json','hardpoint_proposal.json','motion_check.json','native_check.json'):
        text=bpy.data.texts.get(name) or bpy.data.texts.new(name)
        text.clear();text.write((OUT/name).read_text('utf8'))
    for path in (Path(__file__),HERE/'bw_freighter_bactrian_cmp_01.py'):
        text=bpy.data.texts.new(path.name);text.write(path.read_text('utf8'))
    note=bpy.data.texts.new('READ ME | CMP01 controls authority')
    note.write('Uninstalled mechanical proposal. Current authoring_controls.json supersedes historical BF28/02 HPs.\n'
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
                s.region_3d.view_distance=46;s.region_3d.view_location=C@Vector((0,1,-4))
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
    print('CMP01 BLENDER REOPENED',flush=True)


if __name__=='__main__':
    main()
