"""Offline UV15 review with saved user HP guides and existing wing motion."""
import sys, json, hashlib, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bw_elite_b04_blender as review
review.OUT = review.OUT.parent/'b04_uv_15'
review.FORM_ONLY = True; review.REAR_PRIORITY = True; review.TEXTURED = True
original_mesh_object = review.mesh_object


def exact_mesh_object(*args, **kwargs):
    kwargs['position_decimals'] = 10
    return original_mesh_object(*args, **kwargs)


review.mesh_object = exact_mesh_object
review.main()
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from rh_concept_b_final_blender import C

OUT = review.OUT
scene = bpy.context.scene; cam = scene.camera
parts = [o for o in scene.objects if o.type == 'MESH' and o.get('Native semantic owner') and not o.hide_render]
wings = [o for o in parts if 'wingX' in o['Native semantic owner']]


def pose(owner, t):
    side = -1 if 'port' in owner else 1
    if 'wingX' not in owner: return Matrix.Identity(4)
    if 'X01' in owner: return Matrix.Translation(C@Vector((-side*.85, 0, 0))*t)
    p = C@Vector((side*1.58, -5.05, -.4955))
    r = C@Matrix.Rotation(math.radians(90)*side*t, 3, 'Z')@C.transposed()
    return Matrix.Translation(p)@r.to_4x4()@Matrix.Translation(-p)


hp_collection = bpy.data.collections.new('User hardpoints | UV14 review_open | toggle visibility')
scene.collection.children.link(hp_collection)
guides = []
hp_records = json.loads((OUT/'hardpoints.json').read_text(encoding='utf8'))
for hp in hp_records:
    obj = bpy.data.objects.new('HP__'+hp['name'], None); hp_collection.objects.link(obj)
    obj.empty_display_type = 'ARROWS'; obj.empty_display_size = .16
    rotation = C@Matrix(hp['world_orientation'])@C.transposed()
    transform = rotation.to_4x4(); transform.translation = C@Vector(hp['world_position'])
    obj.matrix_world = transform
    obj['Hardpoint name'] = hp['name']; obj['Hardpoint kind'] = hp['kind']
    obj['Semantic owner'] = hp['owner']
    obj['Authoritative source'] = 'UV14 review_open, user edited, SHA256 08ab111f3bb346bd...'
    obj.hide_render = True; obj.hide_set(True)
    guides.append((obj, transform.copy(), hp['owner']))


VIEWS = [
    ('front_root_close', (0, .8, -2.2), (0, 1, -.4), 8),
    ('front_review', (0, .8, -1.9), (0, .42, -1), 7.8),
    ('arch_front_profile', (0, .2, -2), (0, .04, -1), 8),
    ('arch_top_port', (-2.0, .9, -.8), (-.20, 1, -.4), 5.2),
    ('arch_top_star', (2.0, .9, -.8), (.20, 1, -.4), 5.2),
    ('cockpit_fillet_port', (-1.4, .35, -2.05), (-.40, 1, -.65), 4.0),
    ('cockpit_fillet_star', (1.4, .35, -2.05), (.40, 1, -.65), 4.0),
    ('arch_side_port', (-2, .3, -1), (-1, .15, -.2), 6),
    ('arch_side_star', (2, .3, -1), (1, .15, -.2), 6),
]


def render_view(name, center, direction, scale):
    center = C@Vector(center)
    cam.location = center+(C@Vector(direction)).normalized()*25
    cam.rotation_euler = (center-cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = scale
    scene.render.filepath = str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)


for view in VIEWS:
    if '--quick' in sys.argv and view[0] not in ('front_root_close', 'front_review', 'arch_top_port', 'cockpit_fillet_port'): continue
    render_view(*view)

# Save the static review including the user HP collection, then reopen it.
scene.frame_set(1)
path = OUT/'bw_pir_elite_b04.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path))
static_report = json.loads((OUT/'blend_readback.json').read_text(encoding='utf8'))
static_report.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), user_hardpoints=len(guides))
(OUT/'blend_readback.json').write_text(json.dumps(static_report, indent=2), encoding='utf8')


def tree(o, m):
    return BVHTree.FromPolygons([m@v.co for v in o.data.vertices],
        [tuple(p.vertices) for p in o.data.polygons], all_triangles=True)


fixed = {o.name: tree(o, o.matrix_world) for o in parts if o not in wings}
contacts = []
for i in range(31):
    for obj in wings:
        tr = tree(obj, pose(obj['Native semantic owner'], i/30))
        for name, fixed_tree in fixed.items():
            hits = tr.overlap(fixed_tree)
            if hits: contacts.append(dict(phase=i/30, wing=obj.name, other=name, pairs=len(hits)))
scene.timeline_markers.clear()
for frame, label in [(1, 'FLIGHT'), (61, 'STOWED'), (81, 'EXTEND'), (141, 'FLIGHT')]:
    scene.timeline_markers.new(label, frame=frame)
for frame in range(1, 142):
    t = (frame-1)/60 if frame <= 61 else (1 if frame <= 81 else (141-frame)/60)
    t = t*t*(3-2*t)
    for obj in wings:
        obj.rotation_mode = 'QUATERNION'; obj.matrix_world = pose(obj['Native semantic owner'], t)
        obj.keyframe_insert('location', frame=frame); obj.keyframe_insert('rotation_quaternion', frame=frame)
    for obj, original, owner in guides:
        if 'wingX' not in owner: continue
        obj.rotation_mode = 'QUATERNION'; obj.matrix_world = pose(owner, t)@original
        obj.keyframe_insert('location', frame=frame); obj.keyframe_insert('rotation_quaternion', frame=frame)
scene.frame_start = 1; scene.frame_end = 141; scene.render.fps = 30
if '--quick' not in sys.argv:
    for frame, name in [(1, 'motion_flight'), (31, 'motion_middle'), (61, 'motion_folded')]:
        scene.frame_set(frame); render_view(name, (0, -1.7, -1), (-1, .6, 1.2), 18)
scene.frame_set(1)
path = OUT/'bw_pir_elite_b04_animated.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path))
bpy.ops.wm.open_mainfile(filepath=str(path))
assert len([o for o in bpy.context.scene.objects if o.get('Hardpoint name')]) == 57
report = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    reopened=True, sampled_poses=31, contacts=contacts, user_hardpoints=57,
    intentional_receivers=[n for n in fixed if any(k in n for k in ('Wing_receiver', 'Lower_local_wing_land', 'Compact_lower_gondola', 'Lower_Native_BW'))],
    limitations=['Offline visual prototype; HP coordinates preserved from user CMP',
                 'Wing-root intersections with solid receivers are intentional'])
(OUT/'motion_validation.json').write_text(json.dumps(report, indent=2), encoding='utf8')
# Verify the final static save too, including its added HP guides.
bpy.ops.wm.open_mainfile(filepath=str(OUT/'bw_pir_elite_b04.blend'))
assert len([o for o in bpy.context.scene.objects if o.get('Hardpoint name')]) == 57
print('UV15 saved/reopened, 57 HP guides, 31 poses', flush=True)
