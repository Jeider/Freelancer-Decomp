"""Preserve the complete editable ELITE2 and inspect its actual native rest pose."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure, configure_cycles_gpu
configure('ship_design')

import hashlib
import json
from array import array
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = HERE.parents[1]
NAME = 'bw_pir_vheavy_fighter'
OUT = ROOT/'out/ship_design/bw_family/vheavy_fighter'/NAME/'base_pose'
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
poses = json.loads((OUT/'poses.json').read_text('utf8'))
manifest = json.loads((OUT/'manifest.json').read_text('utf8'))
controls = (OUT/'authoring_controls.json').read_text('utf8')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def matrix(rt):
    r, t = rt
    result = (C @ Matrix(r) @ C.transposed()).to_4x4()
    result.translation = C @ Vector(t)
    return result


def mesh_signatures():
    result = {}
    for mesh in bpy.data.meshes:
        values = dict(vertices=[list(v.co) for v in mesh.vertices],
            faces=[list(p.vertices) for p in mesh.polygons],
            materials=[m.name if m else None for m in mesh.materials],
            face_materials=[p.material_index for p in mesh.polygons],
            uv={uv.name: [list(p.uv) for p in uv.data] for uv in mesh.uv_layers},
            normals=[list(n.vector) for n in mesh.corner_normals])
        result[mesh.name] = hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()
    return result


def animation_signature():
    result = {}
    for action in bpy.data.actions:
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, 'channelbags', []):
                    curves.extend(bag.fcurves)
        if not curves:
            curves.extend(getattr(action, 'fcurves', []))
        result[action.name] = [(c.data_path, c.array_index,
            [(list(k.co), list(k.handle_left), list(k.handle_right), k.interpolation)
             for k in c.keyframe_points]) for c in curves]
    return result


def pixel_hashes():
    result = {}
    for im in bpy.data.images:
        if im.source != 'FILE' or not (im.users or im.use_fake_user):
            continue
        pixels = array('f', [0.])*len(im.pixels)
        im.pixels.foreach_get(pixels)
        result[im.name] = hashlib.sha256(pixels.tobytes()).hexdigest()
    return result


def frame_error(scene, objects):
    error = 0.
    bpy.context.window.scene = scene
    for frame, expected in poses['frames'].items():
        scene.frame_set(int(frame))
        for name, ob in objects.items():
            error = max(error, float(np.max(np.abs(np.array(ob.matrix_world)-np.array(matrix(expected[name.lower()]))))))
    scene.frame_set(61)
    assert error < 2e-5, error
    return error


def main():
    registry = json.loads((ROOT/'assets/design/retained_models.json').read_text('utf8'))
    model = next(m for m in registry['models'] if m['model'] == 'bw_pir_elite2')
    source = ROOT/model['editable_scene']['path']
    assert digest(source) == model['editable_scene']['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    configure('ship_design')
    scene = bpy.data.scenes['01 Animated ship - flight 61']
    bpy.context.window.scene = scene
    scene.frame_set(61)
    original_mesh = mesh_signatures()
    original_actions = animation_signature()
    original_pixels = pixel_hashes()
    objects = {ob['Native semantic owner']: ob for ob in scene.objects if 'Native semantic owner' in ob}
    assert len(objects) == len(poses['rest'])
    animation_error = frame_error(scene, objects)
    # Existing baked motion is intentionally unchanged; corrected native joint
    # bases and scalar curves are preserved exactly in the export control text.
    for name in ('bw_port_sidebar_lod1', 'bw_star_sidebar_lod1'):
        ob = objects[name]
        parent = ob.parent['Native semantic owner']
        rest = matrix(poses['rest'][parent.lower()]).inverted() @ matrix(poses['rest'][name])
        ob['Native zero pose matrix'] = [x for row in rest for x in row]
        ob['Native Revolute limits radians'] = [-0.41887903213500977, 0.]
    for h in json.loads(controls)['hardpoints']:
        ob = scene.objects.get(h['name'])
        assert ob is not None, h['name']
        for key in ('Min', 'Max', 'Axis'):
            if key in h['values']:
                ob['Native HP '+key] = h['values'][key]
    texts = {'ARCHIVE_authoring_controls.json': controls,
        'ARCHIVE_provenance.json': json.dumps(dict(model=NAME, status='offline_base_pose_fix',
            source_blender=model['editable_scene'], source_cmp=manifest['source'],
            output_cmp=manifest['output'], installed=False), indent=2),
        'BASE_POSE_README.md': '# ELITE2 native base pose\n\n'
            'The no-playback default now equals the folded pose. Sidebar rest orientation is rotated 24 degrees; '
            'scalar channels and limits are shifted by -24 degrees. Flight animation remains identical.\n'
            'Use ARCHIVE_authoring_controls.json for native export; do not export the old Cons defaults.\n'
            'The original animated scene, all three LODs and damage scenes are retained. '
            'The additional base scene shares their mesh data. Gun limits are 15 inward / 60 outward.\n'
            'This file and the corrected CMP are offline; DATA and Pythonlancer have not been changed.\n'}
    for name, value in texts.items():
        block = bpy.data.texts.get(name) or bpy.data.texts.new(name)
        block.clear()
        block.write(value)
    base = bpy.data.scenes.new('02 Native base pose - no playback')
    bpy.context.window.scene = base
    copies = {}
    for name, ob in objects.items():
        clone = ob.copy()
        clone.name = name+' [base]'
        clone.animation_data_clear()
        base.collection.objects.link(clone)
        copies[name] = clone
    for name, ob in objects.items():
        copies[name].parent = copies.get(ob.parent['Native semantic owner']) if ob.parent else None
    for ob in scene.objects:
        if 'Hardpoint name' in ob:
            clone = ob.copy()
            clone.name = ob.name+' [base]'
            clone.animation_data_clear()
            base.collection.objects.link(clone)
            clone.parent = copies[ob.parent['Native semantic owner']]
        elif ob.type in ('LIGHT', 'CAMERA'):
            base.collection.objects.link(ob)
    base.camera = scene.camera.copy()
    base.camera.data = scene.camera.data.copy()
    base.collection.objects.link(base.camera)
    base.world = scene.world
    gpu = configure_cycles_gpu(base)
    base.cycles.samples = 24
    base.cycles.use_denoising = True
    base.render.resolution_x = 1280
    base.render.resolution_y = 960
    base.render.resolution_percentage = 100
    base.render.image_settings.file_format = 'PNG'
    base.view_settings.view_transform = 'Standard'
    base.view_settings.look = 'None'
    center = C @ Vector((0, -1.7, -2.6))
    base.camera.location = center + (C @ Vector((10, 5, -12))).normalized()*50
    base.camera.rotation_euler = (center-base.camera.location).to_track_quat('-Z', 'Y').to_euler()
    base.camera.data.ortho_scale = 23
    base.camera.data.type = 'ORTHO'
    for label, transforms in [('before', poses['before_rest']), ('after', poses['rest'])]:
        for name, ob in copies.items():
            parent = ob.parent['Native semantic owner'] if ob.parent else None
            world = matrix(transforms[name.lower()])
            ob.matrix_basis = matrix(transforms[parent.lower()]).inverted() @ world if parent else world
        base.view_layers[0].update()
        error = max(float(np.max(np.abs(np.array(ob.matrix_world)-np.array(matrix(transforms[name.lower()])))))
                    for name, ob in copies.items())
        assert error < 2e-5, error
        base.render.filepath = str(OUT/('base_'+label+'.png'))
        bpy.ops.render.render(write_still=True)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.overlay.show_extras = False
            area.spaces.active.shading.type = 'MATERIAL'
            area.spaces.active.shading.show_backface_culling = True
    bpy.ops.file.pack_all()
    target = OUT/(NAME+'.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    configure('ship_design')
    assert mesh_signatures() == original_mesh, 'Mesh/UV changed'
    assert animation_signature() == original_actions, 'Baked animation changed'
    assert pixel_hashes() == original_pixels, 'Texture pixels changed'
    assert bpy.data.texts['ARCHIVE_authoring_controls.json'].as_string() == controls
    assert all(im.packed_file for im in bpy.data.images if im.source == 'FILE')
    scene = bpy.data.scenes['01 Animated ship - flight 61']
    objects = {ob['Native semantic owner']: ob for ob in scene.objects if 'Native semantic owner' in ob}
    animation_error = max(animation_error, frame_error(scene, objects))
    base = bpy.data.scenes['02 Native base pose - no playback']
    bpy.context.window.scene = base
    base.view_layers[0].update()
    rest_error = max(float(np.max(np.abs(np.array(ob.matrix_world)-np.array(matrix(poses['rest'][ob['Native semantic owner'].lower()])))))
                     for ob in base.objects if 'Native semantic owner' in ob)
    assert rest_error < 2e-5, rest_error
    assert digest(source) == model['editable_scene']['sha256']
    report = dict(source_blender=str(source), source_unchanged=True,
        blend=str(target), sha256=digest(target), bytes=target.stat().st_size,
        cmp_sha256=manifest['output']['sha256'], saved_reopened=True,
        geometry_uv_normals_all_lods_damage_unchanged=True, animation_keys_unchanged=True,
        used_texture_pixels_unchanged=True, external_textures=0, native_controls_embedded=True,
        sampled_blender_frames=221, max_animation_matrix_error=animation_error,
        max_native_base_pose_matrix_error=rest_error, device=gpu, installed=False)
    (OUT/'blend_check.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    print('BASE_POSE_BLEND_VERIFIED', json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
