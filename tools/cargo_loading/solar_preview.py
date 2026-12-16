"""Editable station review, with the three equipment meshes excluded from the station export."""
import hashlib
import json
from pathlib import Path

import blender_workspace
import bpy
import numpy as np
from mathutils import Matrix, Vector

blender_workspace.configure('stations')
TOPIC = Path(__file__).resolve().parents[2] / 'out/stations'
PLANT = TOPIC / 'solar_plant/solar_plant_big'
OUT = PLANT / 'cargo'
SOURCE = PLANT / 'solar_plant_big.blend'
FILE = OUT / 'solar_plant_big_cargo.blend'
CHECK = OUT / 'review.json'
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def build(model):
    assert digest(SOURCE) == read(PLANT / 'blend_review.json')['sha256']
    if FILE.exists() and (not CHECK.exists() or digest(FILE) != read(CHECK)['blend']):
        raise ValueError('Working scene edited. Review the manual changes before rebuilding.')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), load_ui=False, use_scripts=False)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.name = 'Tuebingen | Solar Plant Big'
    objects = bpy.data.objects
    reference = objects['Test | cargopod_hightech']
    reference.hide_render = True
    reference.hide_viewport = True
    cargo = bpy.data.collections.new('Loadout | exclude from CMP')
    scene.collection.children.link(cargo)
    for name, point in model['points'].items():
        hp = objects['HpFreight01'].copy()
        hp.name = name
        objects['HpFreight01'].users_collection[0].objects.link(hp)
        hp.location = C @ Vector(point['position'])
        hp.rotation_euler = (C @ Matrix(point['orientation']) @ C.transposed()).to_euler()
        hp['FL position'] = point['position']
        hp['FL orientation'] = [v for row in point['orientation'] for v in row]
        pod = bpy.data.objects.new('Loadout | ' + name, reference.data)
        cargo.objects.link(pod)
        pod.parent = hp
        pod.location = -(C @ Vector(model['pod_connect']))
        pod['commodity'] = 'comm_power_solar'
        pod['equipment'] = 'cargopod_hightech'

    cells = read(TOPIC / 'tool_cache/solar_native/cargo/review.json')
    assert cells['sur_sha256'] == model['sur_sha256']
    hulls = bpy.data.collections['SUR | Convex hulls']
    for ob in list(hulls.objects):
        if ob.parent.name == 'Root':
            bpy.data.objects.remove(ob, do_unlink=True)
    for index, cell in enumerate(cells['sur']['Root'], 1):
        vertices, ids = np.unique(np.array(cell).reshape(-1, 3), axis=0, return_inverse=True)
        mesh = bpy.data.meshes.new(f'SUR | Root {index:02}')
        mesh.from_pydata((vertices @ np.array(C).T).tolist(), [], ids.reshape(-1, 3).tolist())
        mesh.update()
        ob = bpy.data.objects.new(mesh.name, mesh)
        ob.parent = objects['Root']
        ob.display_type = 'WIRE'
        ob.show_in_front = True
        hulls.objects.link(ob)
    bpy.data.texts.new('Cargo | current hardpoints and resource mapping.json').write(json.dumps(model, indent=2))
    camera = bpy.data.cameras.new('Cargo rack')
    camera.type = 'ORTHO'
    camera.ortho_scale = 114
    scene.camera = bpy.data.objects.new(camera.name, camera)
    scene.collection.objects.link(scene.camera)
    focus = C @ Vector((0, -24, 108))
    scene.camera.location = focus + Vector((210, -295, 55))
    scene.camera.rotation_euler = (focus - scene.camera.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.cycles.samples = 12
    blender_workspace.configure_cycles_gpu(scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE), compress=True)


model = read(OUT / 'model.json')
build(model)
bpy.ops.wm.open_mainfile(filepath=str(FILE), load_ui=False, use_scripts=False)
blender_workspace.configure('stations')
scene = bpy.context.scene
gpu = blender_workspace.configure_cycles_gpu(scene)
for key, frame in [('deployed', 1), ('folded', 211)]:
    scene.frame_set(frame)
    for name, point in model['points'].items():
        hp = scene.objects[name]
        pod = scene.objects['Loadout | ' + name]
        contact = pod.matrix_world @ (C @ Vector(model['pod_connect']))
        assert hp.parent.name == 'Root' and (contact - C @ Vector(point['position'])).length < .001
    scene.render.filepath = str(OUT / (key + '.png'))
    bpy.ops.render.render(write_still=True)
result = dict(blend=digest(FILE), source=digest(SOURCE), cmp_sha256=model['sha256'],
              sur_sha256=model['sur_sha256'], gpu=gpu, reopened=True)
CHECK.write_text(json.dumps(result, indent=2))
print(result)
