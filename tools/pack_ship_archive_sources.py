"""Self-contained Blender archive copies. Original working scenes are never saved."""
import hashlib
from array import array
import json
from pathlib import Path
import shutil
import sys
import bpy
from blender_workspace import configure
from design_archive import ROOT, atomic_json, digest

configure('ship_design')
store = ROOT/'assets/design'
registry = json.loads((store/'retained_models.json').read_text('utf8'))
jobs = [(m, m['editable_scene'], m['model'], 'main') for m in registry['models']]
for model in registry['models']:
    for auxiliary in model.get('auxiliary_scenes', []):
        # A separate offline revision has its own CMP, controls and release evidence.
        revision = auxiliary.get('provenance', model)
        role = auxiliary.get('archive_role', 'damage_lods')
        assert revision['model'] == model['model'] and role.isidentifier()
        jobs.append((revision, auxiliary, model['model']+'_'+role, role))
probe = '--only' in sys.argv
if probe:
    names = set(sys.argv[sys.argv.index('--only')+1].split(','))
    jobs = [j for j in jobs if j[2] in names]
    assert {j[2] for j in jobs} == names, 'Unknown selected ship archive scene'
assert shutil.disk_usage(ROOT).free > sum(j[1]['bytes'] for j in jobs)*3 + 8*1024**3


def geometry_signature():
    result = {}
    for ob in sorted(bpy.data.objects, key=lambda o:o.name):
        data = dict(type=ob.type, matrix=[list(row) for row in ob.matrix_world],
                    parent=ob.parent.name if ob.parent else None)
        if ob.type == 'MESH':
            mesh = ob.data
            data.update(vertices=[list(v.co) for v in mesh.vertices],
                        edges=[list(e.vertices) for e in mesh.edges],
                        faces=[list(p.vertices) for p in mesh.polygons],
                        materials=[m.name if m else None for m in mesh.materials],
                        face_materials=[p.material_index for p in mesh.polygons],
                        uvs={uv.name:[list(item.uv) for item in uv.data] for uv in mesh.uv_layers},
                        normals=[list(n.vector) for n in mesh.corner_normals],
                        groups=[g.name for g in ob.vertex_groups],
                        weights=[[(g.group,g.weight) for g in v.groups] for v in mesh.vertices])
        if ob.type == 'ARMATURE':
            data['bones'] = [(b.name, b.parent.name if b.parent else None,
                              [list(row) for row in b.matrix_local]) for b in ob.data.bones]
        result[ob.name] = hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    return result


def image_hashes():
    result = {}
    for im in bpy.data.images:
        if im.source != 'FILE' or not (im.users or im.use_fake_user): continue
        if im.packed_file:
            data = bytes(im.packed_file.data)
        else:
            path = Path(bpy.path.abspath(im.filepath))
            assert path.is_file(), path
            data = path.read_bytes()
        result[im.name] = hashlib.sha256(data).hexdigest()
    return result


def animation_signature():
    result = {}
    for action in bpy.data.actions:
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, 'channelbags', []): curves.extend(bag.fcurves)
        if not curves: curves.extend(getattr(action, 'fcurves', []))
        result[action.name] = [(c.data_path,c.array_index,
            [(list(k.co),list(k.handle_left),list(k.handle_right),k.interpolation) for k in c.keyframe_points])
            for c in curves]
    return result


def image_pixels():
    result = {}
    for im in bpy.data.images:
        if im.source != 'FILE' or not (im.users or im.use_fake_user): continue
        pixels = array('f', [0.0])*len(im.pixels)
        im.pixels.foreach_get(pixels)
        result[im.name] = dict(size=list(im.size), channels=im.channels,
            color_space=im.colorspace_settings.name, alpha_mode=im.alpha_mode,
            pixels_sha256=hashlib.sha256(pixels.tobytes()).hexdigest())
    return result


results = []
for model, source_record, name, role in jobs:
    source = ROOT/source_record['path']
    before_sha = digest(source)
    assert before_sha == source_record['sha256'], 'Source changed; review before packing: '+str(source)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    configure('ship_design')
    before = geometry_signature()
    images = image_hashes()
    pixels = image_pixels()
    actions = animation_signature()
    # Blender drops unassigned source palettes on save, orphaning their images.
    # Retain those editable materials only in the archive copy.
    source_materials = [mat.name for mat in bpy.data.materials if not mat.users]
    for material in source_materials:
        bpy.data.materials[material].use_fake_user = True
    controls_path = ROOT/model['hardpoint_source']['path']
    assert digest(controls_path) == model['hardpoint_source']['sha256']
    controls = controls_path.read_text('utf8')
    texts = {
        'ARCHIVE_authoring_controls.json': controls,
        'ARCHIVE_provenance.json': json.dumps(model,ensure_ascii=False,indent=2),
        'ARCHIVE_README.md': (
            '# Editable ship source\n\nPacked textures; original geometry/UV/rig preserved.\n'
            'ARCHIVE_authoring_controls.json stores the latest user-authored HPs, Cmpnd and animation.\n'
            'These controls can be newer than scene empties: reconcile them before native export.\n'
            'No game installation or geometry regeneration was performed.\n'
            'Source: '+str(source)+'\nSHA256: '+before_sha+'\n')}
    for title, value in texts.items():
        block = bpy.data.texts.get(title) or bpy.data.texts.new(title)
        block.clear(); block.write(value)
    for im in bpy.data.images:
        if im.source == 'FILE' and not im.packed_file:
            raw = Path(bpy.path.abspath(im.filepath)).read_bytes()
            im.pack(data=raw,data_len=len(raw))
    bpy.ops.file.pack_all()
    target = ROOT/'out/ship_design/source_preservation/blender'/(name+'.blend')
    target.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    configure('ship_design')
    assert geometry_signature() == before, name+' geometry changed'
    assert all(bpy.data.materials[m].use_fake_user for m in source_materials)
    after_pixels = image_pixels()
    if after_pixels != pixels:
        atomic_json(store/'ship_pack_pixel_debug.json',dict(model=name,before=pixels,after=after_pixels))
    assert after_pixels == pixels, name+' texture pixels or color interpretation changed'
    raw_image_bytes_unchanged = image_hashes() == images
    assert animation_signature() == actions, name+' animation keys changed'
    assert all(im.packed_file for im in bpy.data.images if im.source == 'FILE')
    assert not bpy.data.libraries, name+' has linked Blender libraries'
    assert all(bpy.data.texts[title].as_string() == value for title,value in texts.items())
    assert digest(source) == before_sha
    results.append(dict(model=model['model'],role=role,
        source=source_record['path'],source_sha256=before_sha,
        path=target.relative_to(ROOT).as_posix(),sha256=digest(target),bytes=target.stat().st_size,
        geometry_uv_normals_weights_rig_unchanged=True,animation_keys_unchanged=True,
        mesh_edges_unchanged=True,
        image_pixels_unchanged=True,image_file_bytes_unchanged=raw_image_bytes_unchanged,
        packed_images=len(images),retained_source_materials=source_materials,external_image_dependencies=0,
        controls_sha256=model['hardpoint_source']['sha256'],original_unchanged=True))
    results[-1]['scene_triangles'] = {
        scene.name: sum(len(face.vertices)-2 for ob in scene.objects if ob.type == 'MESH'
                        for face in ob.data.polygons) for scene in bpy.data.scenes}
    print('PACKED_AND_REOPENED',name,results[-1]['bytes'],flush=True)
atomic_json(store/('packed_ship_probe.json' if probe else 'packed_ship_sources.json'),
            dict(scenes=results,originals_unchanged=True))
