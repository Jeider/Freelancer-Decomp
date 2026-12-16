"""Update the existing editable scene's rack controls. Render matched mounted poses."""
from pathlib import Path
import hashlib
import json
import bpy
import blender_workspace
from mathutils import Matrix, Vector

blender_workspace.configure('stations')
OUT = Path(__file__).resolve().parents[2]/'out/cargo_loading/route/manufacturing_platform/intake_03'
PREVIOUS = OUT.parent/'intake_02'
SCENE = OUT/'manufacturing_platform_cargo.blend'
source = json.loads((OUT/'review/scene.json').read_text())
C = Matrix(((1,0,0),(0,0,-1),(0,1,0)))
center = C @ Vector(source['center'])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def camera(target, direction, width):
    ob = scene.camera
    focus = center+C @ Vector(target)
    ob.location = focus+(C @ Vector(direction)).normalized()*760
    ob.rotation_euler = (focus-ob.location).to_track_quat('-Z','Y').to_euler()
    ob.data.type = 'ORTHO'
    ob.data.ortho_scale = width
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 960


def render(name):
    scene.render.filepath = str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)


check = OUT/'blend.json'
if SCENE.exists():
    assert digest(SCENE)==json.loads(check.read_text())['sha256']
old = json.loads((PREVIOUS/'blend.json').read_text())
assert digest(PREVIOUS/SCENE.name)==old['sha256']
assert old['model']==source['model']['previous_sha256']
bpy.ops.wm.open_mainfile(filepath=str(PREVIOUS/SCENE.name),load_ui=False,use_scripts=False)
blender_workspace.configure('stations')
scene = bpy.context.scene
gpu = blender_workspace.configure_cycles_gpu(scene)
scene.frame_set(26)
scene.cycles.samples = 18
bpy.data.collections['Freight'].hide_render = True
camera((-51,36,0),(-1,.16,-.16),47)
render('before')
for name,hp in source['points'].items():
    ob = scene.objects[name]
    if name.startswith('HpCargo'):
        change = source['model']['moved'][name]
        assert (ob.location - C @ Vector(change['before'])).length < .0001
        ob.location = C @ Vector(hp['position'])
        ob.rotation_euler = (C @ Matrix(hp['rotation']) @ C.transposed()).to_euler()
for key in ('model','points'):
    text = bpy.data.texts[key+'.json']
    text.clear()
    text.write(json.dumps(source[key],indent=2))
bpy.context.view_layer.update()
bpy.data.collections['Freight'].hide_render = False
bpy.ops.wm.save_as_mainfile(filepath=str(SCENE), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False,use_scripts=False)
blender_workspace.configure('stations')
scene = bpy.context.scene
gpu = blender_workspace.configure_cycles_gpu(scene)
for name,hp in source['points'].items():
    ob = scene.objects[name]
    assert ob.parent.name == hp['owner']
    assert (ob.location - C @ Vector(hp['position'])).length < .0001
    expected = C @ Matrix(hp['rotation']) @ C.transposed()
    assert all((a-b).length<.0001 for a,b in zip(ob.matrix_basis.to_3x3(),expected))
for frame in (1,26,51,67,100):
    scene.frame_set(frame)
    for i in range(1,9):
        hull = scene.objects[f'Loadout {i:02}']
        axis = hull.matrix_world.to_3x3() @ Vector((0,0,1))
        radial = hull.matrix_world.translation-center
        radial.x = 0
        assert axis.dot(radial.normalized()) > .9999
report = dict(reopened=True,sha256=digest(SCENE),model=source['model']['sha256'],gpu=gpu,
              hp=64,levels=3,rotating_load_checks=40)
check.write_text(json.dumps(report,indent=2))
scene.frame_set(26)
bpy.data.collections['Freight'].hide_render = True
render('after')
camera((-45,35,0),(-.32,.37,-1),53)
render('side')
camera((-45,0,0),(-1,.08,-.035),154)
render('drum')
camera((-48,34,0),(-1,.085,-.04),29)
render('contact')
camera((-46,5,0),(-1,.42,-.45),173)
render('racks')
print(report,flush=True)
