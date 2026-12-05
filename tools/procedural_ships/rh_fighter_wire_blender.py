"""Keep the HUD lines editable beside the existing fighter Blender scenes."""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import blender_workspace
blender_workspace.configure('ship_design')

import bpy
from mathutils import Matrix, Vector

ROOT = HERE.parents[1]
BASE = ROOT / 'out/ship_design/rh_fighter/rh_pir_fighter'
OUT = BASE / 'wire_revision'
SOURCE = BASE / 'rh_pir_fighter.blend'
TARGET = OUT / 'rh_pir_fighter_wire.blend'
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def signature(mesh):
    h = hashlib.sha256()
    for v in mesh.vertices:
        h.update(str(tuple(v.co)).encode())
    for edge in mesh.edges:
        h.update(str(tuple(edge.vertices)).encode())
    for face in mesh.polygons:
        h.update(str((tuple(face.vertices), face.material_index, face.use_smooth)).encode())
    for layer in mesh.uv_layers:
        for loop in layer.data:
            h.update(str(tuple(loop.uv)).encode())
    return h.hexdigest()


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    blender_workspace.configure('ship_design')
    if '--inspect' in sys.argv:
        print(json.dumps(dict(scenes=[s.name for s in bpy.data.scenes],
            texts=[t.name for t in bpy.data.texts],
            hp=[dict(name=o.name, parent=o.parent.name if o.parent else None,
                     properties=dict(o.items())) for o in bpy.data.objects
                if 'hpengine' in o.name.lower()],
            images=[dict(name=i.name, packed=bool(i.packed_file), path=i.filepath)
                    for i in bpy.data.images]), default=str, indent=2), flush=True)
        return

    before = {m.name: signature(m) for m in bpy.data.meshes}
    manifest = json.loads((OUT/'manifest.json').read_text('utf8'))
    wire = json.loads((OUT/'wire.json').read_text('utf8'))
    controls = json.loads((OUT/'authoring_controls.json').read_text('utf8'))
    hp_changes = []
    for hp in controls['hardpoints'].values():
        obj = bpy.data.objects[hp['name']]
        assert obj.parent.name == hp['owner']
        position = struct.unpack('<3f', bytes.fromhex(hp['leaves']['Position']))
        values = struct.unpack('<9f', bytes.fromhex(hp['leaves']['Orientation']))
        rotation = Matrix([values[i:i+3] for i in (0, 3, 6)])
        matrix = (C @ rotation @ C.transposed()).to_4x4()
        matrix.translation = C @ Vector(position)
        error = max(abs(a-b) for x, y in zip(matrix, obj.matrix_basis) for a, b in zip(x, y))
        if error > 2e-6:
            hp_changes.append(hp['name'])
        obj.matrix_basis = matrix
        obj['native_leaves'] = json.dumps(hp['leaves'])
    scene = bpy.data.scenes.new('HUD wire - revision 01')
    scene['native_cmp'] = str(OUT/'rh_pir_fighter.cmp')
    scene['native_cmp_sha256'] = manifest['sha256']
    scene['pose'] = 'Static flight wire, damage owners unchanged'
    scene['source_status'] = 'Editable offline working source; not an archive final'
    for owner, lines in wire['parts'].items():
        if not lines:
            continue
        points, edges, indices = [], [], {}
        for line in lines:
            pair = []
            for p in line:
                key = tuple(p)
                if key not in indices:
                    indices[key] = len(points)
                    points.append(C @ Vector(p))
                pair.append(indices[key])
            edges.append(pair)
        mesh = bpy.data.meshes.new('HUD_' + owner)
        mesh.from_pydata(points, edges, [])
        mesh.update()
        obj = bpy.data.objects.new('HUD_' + owner, mesh)
        scene.collection.objects.link(obj)
        obj['native_owner'] = owner
        obj['native_pose'] = 'static flight'
        obj.display_type = 'WIRE'
        obj.hide_render = True

    # Current CMP leaves are authoritative, including the later exhaust alignment.
    for name in ('authoring_controls.json', 'wire.json', 'manifest.json'):
        text = bpy.data.texts.new('WIRE_' + name)
        text.write((OUT/name).read_text('utf8'))
    note = bpy.data.texts.new('WIRE_README.md')
    note.write('HUD revision 01, 3 December 2026.\n\n'
               'The HUD wire scene contains editable edges in Blender coordinates.\n'
               'Original geometry, UV, rig, LOD and damage scenes are preserved.\n'
               'Authoritative native HP/Cons/Animation: WIRE_authoring_controls.json.\n'
               'Source-scene HP empties are reconciled to these current native controls.\n'
               'This is unpublished working source, not a replacement of the archived final.\n')
    after = {name: signature(bpy.data.meshes[name]) for name in before}
    assert before == after
    # Keep texture paths valid when saving into the new working subdirectory.
    for image in bpy.data.images:
        if image.filepath and not image.packed_file:
            image.filepath = bpy.path.abspath(image.filepath)
    if bpy.context.window:
        bpy.context.window.scene = scene
    scene_name = scene.name
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    bpy.ops.wm.open_mainfile(filepath=str(TARGET))
    assert {name: signature(bpy.data.meshes[name]) for name in before} == before
    count = sum(len(o.data.edges) for o in bpy.data.scenes[scene_name].objects if o.type == 'MESH')
    assert count == sum(len(v) for v in wire['parts'].values())
    report = dict(file=str(TARGET), sha256=hashlib.sha256(TARGET.read_bytes()).hexdigest(),
                  original_meshes_preserved=len(before), editable_wire_edges=count,
                  cmp_sha256=manifest['sha256'], reopened=True, archive_updated=False,
                  source_empties_reconciled=hp_changes)
    (OUT/'blender_check.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
