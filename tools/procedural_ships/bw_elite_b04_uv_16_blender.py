"""Update only UV/material slots in the saved UV15 scenes; render baydoor views."""
import sys, json, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Vector
from rh_concept_b_final_blender import C

OUT = Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_uv_16'
SOURCE = OUT.parent/'b04_uv_15'
data = json.loads((OUT/'geometry.json').read_text(encoding='utf8'))
manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
changed = set(manifest['authored_changes'])
reports = []


def transforms():
    rows = {}
    for frame in (1, 31, 61):
        bpy.context.scene.frame_set(frame); bpy.context.view_layer.update()
        rows[frame] = {o.name: np.array(o.matrix_world).tolist() for o in bpy.context.scene.objects
                      if o.get('Hardpoint name') or o.get('Native semantic owner')}
    bpy.context.scene.frame_set(1)
    return rows


def verify_meshes():
    count = 0; maximum = 0.
    for entry in data['objects']:
        obj = bpy.data.objects[entry['name']]; mesh = obj.data; i = 0
        for group in entry['groups']:
            for t in group['corners']:
                poly = mesh.polygons[i]; i += 1
                assert mesh.materials[poly.material_index].name == str(group['material'])
                for loop, expected in zip(poly.loop_indices, t):
                    p = C.transposed()@mesh.vertices[mesh.loops[loop].vertex_index].co
                    uv = mesh.uv_layers.active.data[loop].uv
                    error = max(np.max(abs(np.array(p)-expected[:3])), np.max(abs(np.array([uv.x, 1-uv.y])-expected[6:8])))
                    maximum = max(maximum, float(error))
        assert i == len(mesh.polygons); count += i
    assert maximum < 2e-6
    return dict(triangles=count, maximum_position_uv_error=maximum)


for name in ('bw_pir_elite_b04.blend', 'bw_pir_elite_b04_animated.blend'):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE/name)); scene = bpy.context.scene
    original_pose = transforms()
    before_vertices = {o.name: [tuple(v.co) for v in o.data.vertices] for o in scene.objects if o.type=='MESH'}
    for entry in data['objects']:
        if entry['name'] not in changed: continue
        mesh = bpy.data.objects[entry['name']].data
        slots = list(dict.fromkeys(str(g['material']) for g in entry['groups']))
        mesh.materials.clear()
        for slot in slots: mesh.materials.append(bpy.data.materials[slot])
        i = 0
        for group in entry['groups']:
            for triangle in group['corners']:
                poly = mesh.polygons[i]; i += 1
                poly.material_index = slots.index(str(group['material']))
                for loop, corner in zip(poly.loop_indices, triangle):
                    mesh.uv_layers.active.data[loop].uv = (corner[6], 1-corner[7])
        assert i == len(mesh.polygons)
    assert before_vertices == {o.name: [tuple(v.co) for v in o.data.vertices] for o in scene.objects if o.type=='MESH'}
    scene.frame_set(1)
    path = OUT/name
    bpy.ops.wm.save_as_mainfile(filepath=str(path)); bpy.ops.wm.open_mainfile(filepath=str(path))
    assert original_pose == transforms(), 'HP or component pose changed'
    assert sum(bool(o.get('Hardpoint name')) for o in bpy.context.scene.objects) == 57
    reports.append(dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), reopened=True,
        source=str(SOURCE/name), source_sha256=hashlib.sha256((SOURCE/name).read_bytes()).hexdigest(),
        geometry_vertices_exact=True, hp_and_component_poses_exact=True, readback=verify_meshes()))

scene = bpy.context.scene; cam = scene.camera
device = blender_workspace.configure_cycles_gpu(scene)
scene.render.resolution_x=1600; scene.render.resolution_y=1200; scene.render.resolution_percentage=100
scene.cycles.samples=32
doors = [o for o in scene.objects if o.get('Native semantic owner', '').startswith('baydoor')]


def render(name, center, direction, scale):
    center = C@Vector(center); cam.location = center+(C@Vector(direction)).normalized()*25
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.ortho_scale=scale
    scene.render.filepath=str(OUT/(name+'.png')); bpy.ops.render.render(write_still=True)


render('baydoor_top', (0, 1.7, 1.4), (0, 1, .001), 3.8)
render('baydoor_oblique', (0, 1.5, 1.35), (-.5, 1, -.45), 4.3)
render('roof_context', (0, 1.0, .7), (-.25, 1, -.2), 7.7)
for obj in doors: obj.hide_render=True
render('cargo_inside', (0, 1.35, 1.4), (-.22, 1, -.16), 3.0)
render('cargo_walls', (0, 1.30, 1.4), (.35, 1, .30), 3.1)
for obj in doors: obj.hide_render=False
hidden=[]
for obj in scene.objects:
    if obj.type=='MESH' and obj not in doors:
        hidden.append((obj, obj.hide_render)); obj.hide_render=True
render('leaf_backs', (0, 1.7, 1.4), (0, -1, .15), 2.8)
for obj, state in hidden: obj.hide_render=state
# The interior views hide leaves/other parts only for inspection. Saved blends
# above retain the complete closed flight assembly and original wing actions.
(OUT/'blend_validation.json').write_text(json.dumps(dict(exports=reports, user_hardpoints=57,
    geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
    render_backface_culling=True, render_device=device), indent=2), encoding='utf8')
print('UV16 scenes saved/reopened; geometry/HP/wing poses preserved', flush=True)
