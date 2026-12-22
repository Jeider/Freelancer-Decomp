"""Editable motion study. Run through tools/blender_workspace.py."""
from pathlib import Path
import sys
import json
import math
import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import blender_workspace
blender_workspace.configure('base_interiors')
OUT = ROOT / 'out/base_interiors/doors'
WORK = OUT / 'measurements'
FPS = 25
BASIS = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
scheduled = {}


def animate(scene, name, triangles, times, poses, material, indices):
    vertices, faces = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices.tolist(), [], faces.reshape(-1, 3).tolist())
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    obj['native_object'] = name
    scene.collection.objects.link(obj)
    obj.rotation_mode = 'QUATERNION'
    previous = None
    samples = []
    for i in indices:
        pose = poses[i]
        q = (BASIS @ Matrix(pose[:9].reshape(3, 3))).to_quaternion()
        if previous is not None:
            q.make_compatible(previous)
        previous = q
        samples.append([1 + FPS*(times[i]-times[0]), pose[9], -pose[11], pose[10], *q])
    samples = np.asarray(samples, np.float32)
    action = bpy.data.actions.new(scene.name + ' ' + name)
    obj.animation_data_create()
    obj.animation_data.action = action
    slot = action.slots.new(id_type='OBJECT', name=obj.name)
    obj.animation_data.action_slot = slot
    layer = action.layers.new('Movement')
    strip = layer.strips.new(type='KEYFRAME')
    bag = strip.channelbags.new(slot)
    for path, offset, count in (('location', 1, 3), ('rotation_quaternion', 4, 4)):
        for k in range(count):
            values = samples[:, offset + k]
            take = [0, -1] if np.ptp(values) < 1e-7 else np.arange(len(values))
            curve = bag.fcurves.new(data_path=path, index=k)
            curve.keyframe_points.add(len(take))
            coords = samples[take][:, [0, offset+k]]
            curve.keyframe_points.foreach_set('co', coords.ravel())
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
            curve.update()
    scheduled[obj.name] = (scene.name, len(faces)//3, samples[[0, len(samples)//2, -1]])
    return obj


def study(scene, deck, name, gate, ship, item=None):
    cycle = item is None
    stem = deck['deck'] + '_' + name
    scene.name = ('Cycle ' if cycle else 'THN ') + stem
    scene.use_fake_user = True
    scene.render.fps = FPS
    scene['source'] = deck['source']
    scene['library'] = deck['library']
    raw = np.load(WORK / (stem + ('_cycle' if cycle else '') + '.npz'))
    data = raw if cycle else np.load(WORK / (stem + '_review.npz'))
    times, poses = data['times'], data['poses']
    if cycle:
        k = int(data['split'])
        marks = {'Open':0., 'Hold':times[k-1], 'Close':times[k], 'Closed':times[-1]}
    else:
        p = item['schedule']
        marks = {'THN':0., 'Open':p['start_s'], 'Ready':p['ready_s'], 'First':p['first_s'],
                 'Last':p['last_s'], 'Close':p['close_s'], 'Cut':p['scene_s']}
        scene['ship'] = str(raw['ship'])
        scene['script'] = deck['binding'][name]
    indices = set(range(0, len(times), 4))
    indices.add(len(times)-1)
    for label, t in marks.items():
        if t is not None and t <= times[-1] + .001:
            indices.add(int(np.argmin(abs(times-t))))
            scene.timeline_markers.new(label, frame=round(1+(t-times[0])*FPS))
    indices = sorted(indices)
    for j, part in enumerate(raw['names']):
        animate(scene, str(part), raw['part'+str(j)], times, poses[:, j], gate, indices)
    if not cycle:
        obj = animate(scene, str(raw['ship']), raw['body'], times, data['motion'], ship, indices)
        if times[0] < 0 and name == 'land':
            for visible, f in ((False, 1), (True, 1-times[0]*FPS)):
                obj.hide_viewport = obj.hide_render = not visible
                obj.keyframe_insert('hide_viewport', frame=f)
                obj.keyframe_insert('hide_render', frame=f)
    scene.frame_start = 1
    scene.frame_end = math.ceil(1+(times[-1]-times[0])*FPS)
    scene.frame_set(1)


def original_cycles(first, gate):
    folder = OUT / 'by_door'
    groups = json.loads((folder / 'motion.json').read_text(encoding='utf8'))
    for i, group in enumerate(groups):
        scene = first if not i else bpy.data.scenes.new('Door')
        scene.name = group['deck'] + ' ' + group['group']
        scene.use_fake_user = True
        scene.render.fps = FPS
        scene['close_source'] = group['close_source']
        seconds = group['seconds']
        ready = seconds['open']
        close = ready + seconds.get('hold', 1.)
        scene['preview_hold_only'] = 'hold' not in seconds
        times = np.r_[np.linspace(0, ready, 101), np.linspace(close, close+seconds['close'], 101)]
        poses = np.array(group['opening'] + group['closing'])
        for j, name in enumerate(group['names']):
            mesh = np.array(group['triangles'][j]).reshape(-1, 3, 3)
            animate(scene, name, mesh, times, poses[:, j], gate, range(len(times)))
        for label, t in [('Open', 0), ('Hold', ready), ('Close', close), ('Closed', times[-1])]:
            scene.timeline_markers.new(label, frame=round(1+t*FPS))
        scene.frame_end = math.ceil(1+times[-1]*FPS)
        scene.frame_set(1)
    return bpy.data.scenes['rh_starke_station_deck gate']


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('base_interiors')
    gate = bpy.data.materials.new('Door')
    gate.diffuse_color = (.86, .38, .11, 1)
    ship = bpy.data.materials.new('PlayerShip')
    ship.diffuse_color = (.07, .58, .69, 1)
    original = '--by-door' in sys.argv
    entries = [] if original else json.loads((OUT/'manifest.json').read_text(encoding='utf8'))['decks']
    first = bpy.context.scene
    for deck in entries:
        for name in deck['gates']:
            scene = first if not scheduled else bpy.data.scenes.new('Cycle')
            study(scene, deck, name, gate, ship)
        for mode, value in deck['scenes'].items():
            study(bpy.data.scenes.new('Passage'), deck, mode, gate, ship, value)
    initial = original_cycles(first, gate) if original else bpy.data.scenes['Cycle rh_starke_station_deck_exit']
    bpy.context.window.scene = initial
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active.region_3d
            view.view_location = (0, -33.68 if original else 33.65, 5)
            view.view_distance = 45
            view.view_rotation = (.70710678, .70710678, 0, 0)
            view.view_perspective = 'ORTHO'
    file = OUT / ('by_door/doors.blend' if original else 'doors.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(file), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(file))
    assert len(bpy.data.scenes) == (17 if original else 44)
    for name, (room, count, samples) in scheduled.items():
        obj = bpy.data.scenes[room].objects[name]
        assert len(obj.data.polygons) == count
        action = obj.animation_data.action
        bag = action.layers[0].strips[0].channelbags[0]
        for j, curve in enumerate(list(bag.fcurves)[:7]):
            for sample in samples:
                assert abs(curve.evaluate(sample[0])-sample[1+j]) < .0001, name
    print('Reopened', file, len(bpy.data.scenes), 'scenes,', len(scheduled), 'animated objects')


if __name__ == '__main__':
    main()
