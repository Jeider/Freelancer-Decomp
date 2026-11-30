"""Separate Blender-only opposed folding study; does not change static CMP."""
import hashlib
import json
import math
from pathlib import Path
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from blender_workspace import configure, configure_cycles_gpu

configure('ship_design')
OUT=Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_07'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'bw_pir_elite_b04.blend'))
configure('ship_design')
scene=bpy.context.scene
device=configure_cycles_gpu(scene)
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
parts=[o for o in scene.objects if o.type=='MESH' and o.get('Native semantic owner') and not o.hide_render]
wings=[o for o in parts if 'wingX' in o['Native semantic owner']]
fixed=[o for o in parts if o not in wings]


def eased(t):
    t=max(0.,min(1.,t));return t*t*(3-2*t)


def pose(obj,t):
    owner=obj['Native semantic owner'];side=-1 if 'port' in owner else 1
    upper='X01' in owner
    pivot=Vector((side*(2.66 if upper else 1.05),.12 if upper else -4.897,0))
    travel=(.95 if upper else .55)*eased(t/.23)
    turn=eased((t-(.23 if upper else .34))/(.64 if upper else .66))
    angle=math.radians((-55 if upper else 45)*side)*turn
    rotation=Matrix.Rotation(angle,3,'Z')
    r=C@rotation@C.transposed();p=C@pivot
    return Matrix.Translation(C@Vector((side*travel,0,0)))@Matrix.Translation(p)@r.to_4x4()@Matrix.Translation(-p)


def tree(obj,matrix):
    return BVHTree.FromPolygons([matrix@v.co for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons],all_triangles=True)


fixed_trees={o.name:tree(o,o.matrix_world) for o in fixed}
contacts=[]
for i in range(61):
    t=i/60
    moving={o.name:tree(o,pose(o,t)) for o in wings}
    for j,obj in enumerate(wings):
        current=moving[obj.name]
        for name,target in fixed_trees.items():
            hits=current.overlap(target)
            if hits:contacts.append(dict(phase=t,moving=obj.name,other=name,pairs=len(hits),stage='seat_withdrawal' if t<.24 else 'free_fold'))
        for other in wings[j+1:]:
            hits=current.overlap(moving[other.name])
            if hits:contacts.append(dict(phase=t,moving=obj.name,other=other.name,pairs=len(hits),stage='wing_to_wing'))
report=dict(device=device,sampled_poses=61,surface_contacts=contacts,
            free_fold_contacts=[c for c in contacts if c['stage']!='seat_withdrawal'],
            limitations=['Conceptual carriers not authored','No fitted weapons; weapon clearance not certified','Surface intersections sampled, not continuous swept-solid proof'],
            geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest())
(OUT/'motion_study_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('MOTION CONTACTS',len(contacts),'FREE FOLD',len(report['free_fold_contacts']),flush=True)
scene.timeline_markers.clear()
for frame,label in [(1,'FLIGHT'),(18,'CARRIERS OUT'),(70,'STOWED / PROPOSAL'),(85,'UNFOLD'),(154,'FLIGHT')]:scene.timeline_markers.new(label,frame=frame)
for frame in range(1,155):
    t=(frame-1)/69 if frame<=70 else (1 if frame<=85 else (154-frame)/69)
    for obj in wings:
        obj.rotation_mode='QUATERNION';obj.matrix_world=pose(obj,t)
        obj.keyframe_insert('location',frame=frame);obj.keyframe_insert('rotation_quaternion',frame=frame)
scene.frame_start=1;scene.frame_end=154;scene.render.fps=30
scene.render.resolution_x=1200;scene.render.resolution_y=900;scene.cycles.samples=24
camera=scene.camera
for frame,name in [(1,'motion_flight'),(38,'motion_mid'),(70,'motion_folded')]:
    scene.frame_set(frame);scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
center=C@Vector((0,-2,-1));camera.location=center+Vector((0,-40,0));camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=17
scene.render.filepath=str(OUT/'motion_folded_rear.png');bpy.ops.render.render(write_still=True)
scene.frame_set(1)
dest=OUT/'bw_pir_elite_b04_motion_study.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest))
bpy.ops.wm.open_mainfile(filepath=str(dest));assert bpy.context.scene.frame_end==154
report['blend_path']=str(dest);report['blend_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest();report['reopened']=True
(OUT/'motion_study_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
