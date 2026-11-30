import sys,json,hashlib,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bw_elite_b04_blender as review
review.OUT=review.OUT.parent/'b04_uv_14'
review.FORM_ONLY=True;review.REAR_PRIORITY=True;review.TEXTURED=True
original_mesh_object=review.mesh_object
def exact_mesh_object(*args,**kwargs):
    kwargs['position_decimals']=10
    return original_mesh_object(*args,**kwargs)
review.mesh_object=exact_mesh_object
review.main()
import bpy
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from rh_concept_b_final_blender import C
scene=bpy.context.scene;cam=scene.camera
parts=[o for o in scene.objects if o.type=='MESH' and o.get('Native semantic owner') and not o.hide_render]
wings=[o for o in parts if 'wingX' in o['Native semantic owner']]
def pose(o,t):
    name=o['Native semantic owner'];side=-1 if 'port' in name else 1
    if 'X01' in name:return Matrix.Translation(C@Vector((-side*.85,0,0))*t)
    p=C@Vector((side*1.58,-5.05,-.4955));r=C@Matrix.Rotation(math.radians(90)*side*t,3,'Z')@C.transposed()
    return Matrix.Translation(p)@r.to_4x4()@Matrix.Translation(-p)
def tree(o,m):return BVHTree.FromPolygons([m@v.co for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons],all_triangles=True)
fixed={o.name:tree(o,o.matrix_world) for o in parts if o not in wings};contacts=[]
for i in range(31):
    for o in wings:
        tr=tree(o,pose(o,i/30))
        for name,t in fixed.items():
            hits=tr.overlap(t)
            if hits:contacts.append(dict(phase=i/30,wing=o.name,other=name,pairs=len(hits)))
for name,center,direction,scale in [
    ('nose_top',(0,.20,-7.4),(-.35,1,-.25),7.2),
    ('lower_side_close',(-.8,-4.85,-1.6),(-1,.12,-.10),5.7),
    ('lower_belly_close',(0,-5.55,-.7),(-.15,-1,.25),5.5),
    ('lower_engine_close',(0,-4.9,.8),(-.25,.5,1),4.5),
    ('upper_engine_below',(0,.1,5.8),(-.25,-.65,1),5.7),
    ('upper_side_grille',(-1.7,.6,3.9),(-1,.2,.4),4.8),
    ('nose_seat_port',(-1.8,-.1,-4.9),(-1,.05,0),5.4),
    ('nose_seat_star',(1.8,-.1,-4.9),(1,.05,0),5.4),
    ('baydoor_top',(0,1.8,1.3),(.05,1,-.1),4.1),
    ('belly_strip',(-1.6,-.7,1.6),(-1,-.8,.1),8.0),
    ('nose_join',(0,.20,-5.48),(-1,.50,-.5),5.2),
    ('lower_wedge_profile',(0,-4.95,-1.45),(-1,0,0),6.6),
    ('wing_top',(4.8,.1,.0),(.1,1,.01),6.0),
    ('exhaust_match',(0,.5,5.5),(-1,.65,1.5),5.7),
    ('cockpit_under',(0,-.85,-3.5),(-.20,-1,-.15),5.4),
    ('front_root_close',(0,.8,-2.2),(0,1,-.4),8),
    ('lower_structure',(0,-4.5,-1.3),(-1,.35,-1),8),
    ('underside',(0,-2,0),(.2,-1,.3),15),
    ('arch_side',(-2,.3,-1.0),(-1,.15,-.2),8),
    ('rear_roof',(0,1.4,3.0),(-1,1.1,1.6),7),
    ('upper_wing_under',(-4.8,-.35,0),(-.3,-1,.15),5.8),
    ('lower_wing_under',(-3.3,-5.5,-.2),(-.1,-1,-.1),5.5),
    ('keel_side',(-.6,-2.7,0),(-1,.05,0),6.3),
    ('arch_front_profile',(0,.2,-2.0),(0,.04,-1),8),
    ('nose_side',(0,-.1,-8.55),(-1,.08,-.03),8),
    ('lower_wing_top',(3.3,-5.0,-.3),(.1,1,.05),5.2),
    ('cockpit_fillet',(-1.4,.35,-2.05),(-.40,1,-.65),4.0)]:
    if '--quick' in sys.argv and name not in ('nose_top','nose_join','lower_wedge_profile','wing_top','lower_wing_top','arch_front_profile','exhaust_match','keel_side'):continue
    center=C@Vector(center);cam.location=center+(C@Vector(direction)).normalized()*(3 if name=='lower_wing_top' else 25)
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
    scene.render.filepath=str(review.OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
scene.timeline_markers.clear()
for frame,label in [(1,'FLIGHT'),(61,'STOWED'),(81,'EXTEND'),(141,'FLIGHT')]:scene.timeline_markers.new(label,frame=frame)
for frame in range(1,142):
    t=(frame-1)/60 if frame<=61 else (1 if frame<=81 else (141-frame)/60)
    t=t*t*(3-2*t)
    for o in wings:
        o.rotation_mode='QUATERNION';o.matrix_world=pose(o,t)
        o.keyframe_insert('location',frame=frame);o.keyframe_insert('rotation_quaternion',frame=frame)
scene.frame_start=1;scene.frame_end=141;scene.render.fps=30
center=C@Vector((0,-1.7,-1));cam.location=center+(C@Vector((-1,.6,1.2))).normalized()*30
cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=18
for frame,name in [(1,'motion_flight'),(31,'motion_middle'),(61,'motion_folded')]:
    scene.frame_set(frame);scene.render.filepath=str(review.OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
scene.frame_set(1);path=review.OUT/'bw_pir_elite_b04_animated.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path));bpy.ops.wm.open_mainfile(filepath=str(path))
report=dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),reopened=True,sampled_poses=31,contacts=contacts,
    intentional_receivers=[n for n in fixed if any(k in n for k in ('Wing_receiver','Lower_local_wing_land','Compact_lower_gondola','Lower_Native_BW'))],
    limitations=['Offline prototype; equipment hardpoints not fitted','Wing-root surface intersections with solid receivers are intentional per user request; no engineered slots'])
(review.OUT/'motion_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('CONTACT SUMMARY',sorted(set((c['wing'],c['other']) for c in contacts)),flush=True)

