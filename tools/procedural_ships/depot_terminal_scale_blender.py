"""Editable SCALE02 source, native-size cargo references and matched review views."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure, configure_cycles_gpu
configure('ship_design')
import bpy
import numpy as np
from mathutils import Matrix, Vector
from depot_terminal_dock_blender import C, export, native

OUT = HERE.parents[1] / 'out/ship_design/depot_terminal/prototypes/dt16_scale_02'
BASE = OUT.parent / 'dt16_wire_01'
FACTOR = 2.0
OFFSET = Vector((0, -30 + 26.9 * FACTOR, 0))
NUMS = {135985979, 4068125644}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def main():
    previous = json.loads((BASE / 'manifest.json').read_text('utf8'))
    original = Path(previous['source']['working_blend'])
    assert sha(original) == previous['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(original), load_ui=False, use_scripts=False)
    configure('ship_design')
    scenes = sorted([s for s in bpy.data.scenes if s.name.startswith('DT16 LOD')], key=lambda s:s.name)
    for scene in scenes:
        scene.frame_set(1)
    bpy.context.view_layer.update()
    actions = set()
    changed = set()
    cargo = []
    for scene in scenes:
        bpy.context.window.scene = scene
        level = int(scene.name[8])
        for obj in scene.objects:
            if obj in changed:
                continue
            changed.add(obj)
            if obj.type == 'EMPTY' and obj.name.startswith('Hp'):
                obj.location *= 1.2
                continue
            if obj.type != 'MESH':
                continue
            if not obj.get('assembly'):
                if obj.name.startswith('Scale cargo'):
                    world = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
                    center = sum(world, Vector()) / 8
                    target = center * 1.2
                    if center.z < 0:
                        target.z = -21.6 + 9.959045886993408/2 + .12
                    obj.location += target - center
                    cargo.append(obj.name)
                continue
            owner = obj['Native semantic owner']
            obj.data = obj.data.copy()
            native_matrix = C.transposed().to_4x4() @ obj.matrix_world
            inverse = native_matrix.inverted()
            points = [native_matrix @ v.co for v in obj.data.vertices]
            if owner == 'lower_tower':
                points = [p * FACTOR + OFFSET for p in points]
                if level:
                    top = max(p.y for p in points)
                    for p in points:
                        if abs(p.y - top) < .02:
                            p.y = -30
            else:
                points = [p * 1.2 for p in points]
            for v, point in zip(obj.data.vertices, points):
                v.co = inverse @ point
            if owner.startswith('dock_front_'):
                uv = obj.data.uv_layers.active.data
                for face in obj.data.polygons:
                    if int(obj.data.materials[face.material_index]['native_material_crc']) not in NUMS:
                        continue
                    for li in face.loop_indices:
                        u, v = uv[li].uv
                        if .275 < u < .49 and .76 < 1-v < .98:
                            uv[li].uv.x -= .25
            if owner.startswith('dock_') and obj.animation_data:
                actions.add(obj.animation_data.action)
            obj.data.update()
    for action in actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        if curve.data_path == 'location':
                            for key in curve.keyframe_points:
                                key.co.y *= 1.2
                                key.handle_left.y *= 1.2
                                key.handle_right.y *= 1.2
    near = scenes[0]
    bpy.context.window.scene = near
    geometry = json.loads((OUT / 'geometry.json').read_text('utf8'))
    for hp in geometry['hardpoints']:
        if hp['name'] in near.objects:
            continue
        obj = bpy.data.objects.new(hp['name'], None)
        near.collection.objects.link(obj)
        obj.empty_display_type = 'ARROWS'
        obj.empty_display_size = 1.5
        obj.matrix_world = C.to_4x4() @ Matrix(hp['orientation']).to_4x4() @ C.transposed().to_4x4()
        obj.location = C @ Vector(hp['position'])
        obj['Purpose'] = 'Native-size container visual center, animation route target'
    wire = json.loads((OUT / 'wire.json').read_text('utf8'))
    hud = bpy.data.scenes['DT16 HUD | exterior contours only']
    for obj in hud.objects:
        lines = wire['parts'][obj['Native semantic owner']]
        for v, p in zip(obj.data.vertices, [p for line in lines for p in line]):
            v.co = C @ Vector(p)
        obj.data.update()
    manifest = json.loads((OUT / 'manifest.json').read_text('utf8'))
    for name, label in [('authoring_controls', 'NATIVE_authoring_controls.json'),
                        ('wire', 'NATIVE_HUD_wire.json'), ('wire_check', 'NATIVE_HUD_check.json'),
                        ('scale_check', 'NATIVE_scale_check.json'), ('container_routes', 'NATIVE_container_routes.json'),
                        ('manifest', 'NATIVE_LOD_manifest.json')]:
        text = bpy.data.texts.get(label) or bpy.data.texts.new(label)
        text.clear();text.write((OUT / (name + '.json')).read_text('utf8'))
    for scene in scenes:
        scene.frame_set(1)
        scene['Current offline CMP'] = manifest['cmp']
        scene['Current offline CMP SHA256'] = manifest['cmp_sha256']
    bpy.context.window.scene = near
    target = OUT / 'depot_terminal_scaled.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    configure('ship_design')
    # Compare editable triangles to the actual CMP, retaining per-part material identity.
    from mathutils.kdtree import KDTree
    checks = []
    for level in range(4):
        scene = next(s for s in bpy.data.scenes if s.name.startswith(f'DT16 LOD{level}'))
        bpy.context.window.scene = scene
        scene.frame_set(1)
        actual = export(scene)
        expected = json.loads((OUT / f'readback_lod{level}.json').read_text('utf8'))['groups']
        count = 0
        for group in expected:
            corners = [c for obj in actual['objects'] if obj['owner'] == group['part']
                       for g in obj['groups'] if g['material'] == group['material'] for t in g['corners'] for c in t]
            a = np.array(corners);b = np.array(group['corners']).reshape(-1, 8)
            assert len(a) == len(b), (level, group['part'])
            tree = KDTree(len(a))
            for index, row in enumerate(a):
                tree.insert(row[:3], index)
            tree.balance()
            for row in b:
                matches = tree.find_range(row[:3], .00015)
                assert any(np.max(abs(a[index, 6:8] - row[6:8])) < .00001 for _, index, _ in matches), (level, group['part'], row.tolist())
            count += len(b)//3
        checks.append(dict(level=level, triangles=count, cmp_positions_uv_match=True))
    report = dict(working_blend=str(target), working_blend_sha256=sha(target), source=str(original),
                  source_sha256=sha(original), reopened=True, checks=checks, native_size_cargo=cargo,
                  hardpoints=70, archive_created=False)
    write('source_check.json', report)
    manifest['source'] = report
    write('manifest.json', manifest)
    if '--no-render' in sys.argv:
        return
    # Render the edited working scene. No changes after this point are saved to the Blend.
    near = next(s for s in bpy.data.scenes if s.name.startswith('DT16 LOD0'))
    bpy.context.window.scene = near
    gpu = configure_cycles_gpu(near)
    near.cycles.samples = 20
    near.render.resolution_x = 1100;near.render.resolution_y = 1000
    near.render.resolution_percentage = 100
    for label, direction, center, width in [
        ('whole', (-1,.5,1.3), (0,-30,0), 330),
        ('base', (-1,.9,1.5), (0,0,0), 260),
        ('front_dock_1', (.08,.05,1), (0,-12,74), 58),
        ('rear_dock_2', (.08,.05,-1), (0,-12,-81), 58),
        ('lower_join', (1,-.35,1), (0,-36,0), 170)]:
        native.aim(near, direction, center, width)
        near.render.filepath = str(OUT / (label + '.png'))
        bpy.ops.render.render(write_still=True)
    write('preview_check.json', dict(gpu=gpu, cmp_sha256=manifest['cmp_sha256'], source='Reopened matching working Blend', views=5))
    print('Saved and reopened four LODs, 70 HP, 149 HUD lines; native-size cargo references.', flush=True)


if __name__ == '__main__':
    main()
