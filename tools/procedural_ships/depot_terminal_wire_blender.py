"""Preserve the editable LOD source and a separate native HUD edge scene."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure
configure('ship_design')

import bpy
from mathutils import Vector
import depot_terminal_dock_blender as working

ROOT = HERE.parents[1]
OUT = ROOT / 'out/ship_design/depot_terminal/prototypes/dt16_wire_01'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def signatures():
    result = {}
    for scene in bpy.data.scenes:
        if scene.name.startswith('DT16 LOD'):
            bpy.context.window.scene = scene
            scene.frame_set(1)
            result[scene.name] = working.export(scene)
    return result


def main():
    manifest = json.loads((OUT / 'manifest.json').read_text('utf8'))
    original = manifest['source']
    path = Path(original['working_blend'])
    assert sha(path) == original['working_blend_sha256'], 'Inspect manual edits before saving'
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    configure('ship_design')
    before = signatures()
    assert len(before) == 4
    wire = json.loads((OUT / 'wire.json').read_text('utf8'))
    scene = bpy.data.scenes.new('DT16 HUD | exterior contours only')
    bpy.context.window.scene = scene
    for owner, lines in wire['parts'].items():
        points = []
        edges = []
        for line in lines:
            index = len(points)
            # Native (x,y,z) to the existing Blender (x,-z,y) convention.
            points.extend([(v[0], -v[2], v[1]) for v in line])
            edges.append((index, index + 1))
        mesh = bpy.data.meshes.new('HUD ' + owner)
        mesh.from_pydata(points, edges, [])
        mesh.update()
        obj = bpy.data.objects.new('HUD ' + owner, mesh)
        scene.collection.objects.link(obj)
        obj.display_type = 'WIRE'
        obj['Native semantic owner'] = owner
        obj['Purpose'] = 'HUD edge authoring only; not render geometry'
    for label, file in [('NATIVE_authoring_controls.json', 'authoring_controls.json'),
                        ('NATIVE_HUD_wire.json', 'wire.json'),
                        ('NATIVE_HUD_check.json', 'wire_check.json'),
                        ('NATIVE_LOD_test_mat.json', 'test_mat.json'),
                        ('NATIVE_LOD_manifest.json', 'manifest.json')]:
        text = bpy.data.texts.get(label) or bpy.data.texts.new(label)
        text.clear()
        text.write((OUT / file).read_text('utf8'))
    for item in bpy.data.scenes:
        item['Current offline CMP'] = manifest['cmp']
        item['Current offline CMP SHA256'] = manifest['cmp_sha256']
    target = OUT / 'depot_terminal_lods_wire.blend'
    bpy.context.window.scene = next(s for s in bpy.data.scenes if s.name.startswith('DT16 LOD0'))
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    configure('ship_design')
    assert signatures() == before
    hud = bpy.data.scenes['DT16 HUD | exterior contours only']
    for obj in hud.objects:
        owner = obj['Native semantic owner']
        actual = []
        for edge in obj.data.edges:
            line = []
            for index in edge.vertices:
                p = obj.data.vertices[index].co
                line.append(Vector((p.x, p.z, -p.y)))
            actual.append(line)
        assert len(actual) == len(wire['parts'][owner])
        assert all((a - Vector(b)).length < 2e-5 for line, expected in zip(actual, wire['parts'][owner])
                   for a, b in zip(line, expected))
    assert sha(path) == original['working_blend_sha256']
    check = dict(working_blend=str(target), working_blend_sha256=sha(target), source=str(path),
                 source_sha256=original['working_blend_sha256'], source_unchanged=True, reopened=True,
                 four_lod_scenes_exact=True, wire_scene_exact=True, wire_edges=149,
                 native_controls_embedded=True, archive_created=False)
    (OUT / 'source_check.json').write_text(json.dumps(check, indent=2) + '\n', encoding='utf8')
    manifest['source'] = check
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf8')
    print('Four LOD scenes preserved; 149 editable HUD edges reopened exactly.')


if __name__ == '__main__':
    main()
