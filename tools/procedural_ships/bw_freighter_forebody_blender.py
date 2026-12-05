"""Working UV revision, fresh shared textures, and silhouette projection bake."""
import json
import sys
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from blender_workspace import configure, configure_cycles_gpu
configure('ship_design')
import bpy
import numpy as np
from mathutils import Vector
from rh_concept_b_final_blender import C, mesh_object
BASE = HERE.parents[1] / 'out/ship_design/bw_family/freighter'
OUT = BASE / 'prototypes/bf28_cmp_08'
SOURCE = BASE / 'bw_pir_freighter/lod_revision'
NAMES = ['BF28 | Broad flat prow with side bevels',
         'BF28 | Wide cabin terraces and outer chines',
         'BF28 | Short upper prow over lower blade']


def audit():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE / 'bw_pir_freighter.blend'))
    rows = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        if any(name in ob.name for name in NAMES) or 'Root' in ob.name or 'Upper shoulder' in ob.name:
            points = np.array([C.transposed() @ v.co for v in ob.data.vertices])
            rows.append(dict(name=ob.name, mesh=ob.data.name, parent=ob.parent.name if ob.parent else None,
                users=ob.data.users, triangles=len(ob.data.polygons), low=points.min(0).tolist(), high=points.max(0).tolist(),
                matrix=[list(row) for row in ob.matrix_world], materials=[m.name for m in ob.data.materials]))
    (OUT / 'blend_source_audit.json').write_text(json.dumps(rows, indent=2)+'\n')
    print('AUDITED', len(rows), flush=True)


def photos():
    import bw_freighter_lod_photos as projection
    projection.BASE = OUT
    projection.OUT = OUT
    projection.main()


def read(name):
    return json.loads((OUT / name).read_text('utf8'))


def animation():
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
            [(list(k.co), list(k.handle_left), list(k.handle_right), k.interpolation) for k in c.keyframe_points])
            for c in curves]
    return result


def save():
    import bw_elite_final_blender as work
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE / 'bw_pir_freighter.blend'))
    configure('ship_design')
    scene = bpy.data.scenes['Bactrian FINAL | accepted animation']
    bpy.context.window.scene = scene
    scene.frame_set(1)
    before_actions = animation()
    hp = {o.name:(o.parent.name, [list(row) for row in o.matrix_basis])
          for o in scene.objects if o.get('Hardpoint kind')}
    assert len(hp)==59
    data = read('input.json')
    work.DATA = data
    work.materials()
    atlas = bpy.data.materials['3960283937']
    tex = next(n for n in atlas.node_tree.nodes if n.type=='TEX_IMAGE')
    tex.image = bpy.data.images.load(str(OUT / 'bw_pir_freighter_projection_lod.png'))

    changed = NAMES+[o['name'] for o in data['objects'] if ' | Upper shoulder | ' in o['name']]
    replacement = []
    for entry in data['objects']:
        if entry['name'] not in changed:
            continue
        old = bpy.data.objects[entry['name']].data
        instances = [o for o in bpy.data.objects if o.type=='MESH' and o.data==old]
        temporary, _ = mesh_object(entry, 'UV08 | '+entry['name'], position_decimals=7)
        for ob in instances:
            ob.data = temporary.data
        replacement.append(dict(object=entry['name'], instances=[o.name for o in instances], triangles=len(temporary.data.polygons)))
        bpy.data.objects.remove(temporary, do_unlink=True)
        bpy.data.meshes.remove(old)
    worlds = read('exported_world.json')
    for level in (0, 1):
        for owner in ('Root', 'bf28_crown_lod1'):
            ob = bpy.data.objects['LOD'+str(level)+' | '+owner]
            old = ob.data
            temporary, _ = mesh_object(dict(groups=worlds[level][owner]), 'UV08 exported', position_decimals=7)
            ob.data = temporary.data
            bpy.data.objects.remove(temporary, do_unlink=True)
            bpy.data.meshes.remove(old)
    scene.name = 'Bactrian CMP08 | forebody UV review'
    for filename in ('authoring_controls.json', 'manifest.json', 'validation.json', 'uv_check.json', 'ramp_uv_check.json'):
        text = bpy.data.texts.get(filename) or bpy.data.texts.new(filename)
        text.clear()
        text.write((OUT / filename).read_text('utf8'))
    note = bpy.data.texts.get('FINAL SOURCE | Bactrian')
    note.clear()
    note.write('WORKING CMP08 UV REVIEW. Continuous forebody shoulders and front crown ramp.\n'
        'Fresh user BW palette; all 59 HP and native animation preserved. Three LODs, five survivor scenes.\n'
        'Separate DDS is supplied for manual replacement of the existing shared projection atlas.\n'
        'Offline only; installed files and the explicitly archived final are unchanged.\n')
    for image in list(bpy.data.images):
        if image.source=='FILE' and image.users==0:
            bpy.data.images.remove(image)
        elif image.source=='FILE' and not image.packed_file:
            image.pack()
    assert animation()==before_actions
    path = OUT / 'bw_pir_freighter.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert animation()==before_actions
    for name, (parent, matrix) in hp.items():
        ob = bpy.context.scene.objects[name]
        assert ob.parent.name==parent and [list(row) for row in ob.matrix_basis]==matrix
    counts = {}
    for s in bpy.data.scenes:
        counts[s.name] = sum(len(o.data.polygons) for o in s.objects if o.type=='MESH' and not o.hide_render)
    for level in range(3):
        assert counts['Exported LOD'+str(level)+' | flight']==read('validation.json')['lod_triangles'][level]
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    for entry in data['objects']:
        if entry['name'] not in changed:
            continue
        mesh = bpy.data.objects[entry['name']].data
        triangles = np.concatenate([g['corners'] for g in entry['groups']])
        assert len(mesh.polygons)==len(triangles)
        for face, triangle in zip(mesh.polygons, triangles):
            for loop, corner in zip(face.loop_indices, triangle):
                point = C.transposed()@mesh.vertices[mesh.loops[loop].vertex_index].co
                assert (point-Vector(corner[:3])).length < 2e-6
                assert (mesh.uv_layers.active.data[loop].uv-Vector((corner[6],1-corner[7]))).length < 1e-6
    report = dict(reopened=True, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        cmp_sha256=read('validation.json')['cmp_sha256'], packed_images=True,
        hardpoints=59, animation_keys_exact=True, revised_meshes_uv_verified=True,
        updated_meshes=replacement, scene_triangles=counts, archived=False)
    (OUT / 'blend_check.json').write_text(json.dumps(report, indent=2)+'\n')
    print('WORKING BLEND REOPENED', counts, flush=True)


def preview():
    bpy.ops.wm.open_mainfile(filepath=str(OUT / 'bw_pir_freighter.blend'))
    configure('ship_design')
    scene = bpy.data.scenes['Exported LOD0 | flight']
    bpy.context.window.scene = scene
    device = configure_cycles_gpu(scene)
    scene.cycles.samples=32
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1500
    scene.render.resolution_y=1000
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='Standard'
    cam = scene.camera
    for ob in scene.objects:
        if ob.type in ('LIGHT', 'CAMERA'):
            ob.hide_set(False)
    views = [('starboard_close', (1.3,1.9,-8.6), (1,.6,-.32), 14.5),
             ('port_close', (-1.3,1.9,-8.6), (-1,.6,-.32), 14.5),
             ('nose_top', (0,1.7,-8), (.2,1,-.15), 19),
             ('overview', (0,1,-1.3), (-1,.7,-1.2), 36)]
    for name, center, direction, scale in views:
        target = C@Vector(center)
        cam.location = target+(C@Vector(direction)).normalized()*80
        cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.type='ORTHO'
        cam.data.ortho_scale=scale
        scene.render.filepath=str(OUT / (name+'.png'))
        bpy.ops.render.render(write_still=True)
    (OUT / 'preview_check.json').write_text(json.dumps(dict(device=device, source='Saved/reopened exported LOD0', views=[v[0] for v in views]), indent=2)+'\n')


if __name__ == '__main__':
    {'audit': audit, 'photos': photos, 'save': save, 'preview': preview}[sys.argv[sys.argv.index('--')+1]]()
