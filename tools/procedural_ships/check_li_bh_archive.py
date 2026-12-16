"""Check the December Liberty and Bounty Hunter source copies without saving them."""
import json
import sys
import bpy
from mathutils import Matrix, Vector
from blender_workspace import configure
from design_archive import ROOT, Archive, digest, atomic_json

configure('ship_design')
out = ROOT / 'out/ship_design/source_preservation/current_results_20261217'
source = ROOT / 'out/ship_design/source_preservation/blender'
ships = json.loads((out / 'selection.json').read_text('utf8'))['models']
ships.append(ships[-1]['auxiliary_scenes'][0]['provenance'])
basis = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    configure('ship_design')


def materials():
    return {m.name: [(node.name, node.image.name) for node in m.node_tree.nodes
                     if node.type == 'TEX_IMAGE' and node.image]
            for m in bpy.data.materials if m.node_tree}


def text(name):
    return json.loads(bpy.data.texts[name].as_string())


def triangles(objects):
    return sum(len(f.vertices) - 2 for ob in objects if ob.type == 'MESH' for f in ob.data.polygons)


def check_ship(row):
    model = row['model']
    cols = bpy.data.collections
    scene = bpy.context.scene
    controls = text('ARCHIVE_authoring_controls.json')
    assert text('ARCHIVE_provenance.json') == row
    assert controls == json.loads((ROOT / row['hardpoint_source']['path']).read_text('utf8'))
    assert controls['source']['sha256'] == row['hardpoint_provenance']['sha256']
    assert len(controls['hardpoints']) == row['hardpoints']
    assert not bpy.data.libraries and all(im.packed_file for im in bpy.data.images if im.source == 'FILE')
    assert len(bpy.data.actions) > 0
    wire = None
    if model.startswith('bh_'):
        native = text('BHF20_controls.json')
        damage = [c for c in cols if c.name.startswith('Damage ')]
        assert len(damage) == 12
        levels = [triangles(scene.objects) - sum(triangles(c.objects) for c in damage),
                  triangles(cols['LOD1'].objects), triangles(cols['LOD2'].objects)]
        levels[0] -= sum(levels[1:])
    elif model == 'li_pir_freighter':
        native = text('LF47_controls.json')
        origins = text('HUD_wire.json')['origins']
        scene = bpy.data.scenes['li_pir_freighter   LF47 09']
        bpy.context.window.scene = scene
        scene.frame_set(1)
        cols['11   Hardpoints'].hide_viewport = False
        bpy.context.view_layer.update()
        assert len([s for s in bpy.data.scenes if s.name.startswith('Loss   ')]) == 4
        wire = sum(len(o.data.edges) for o in bpy.data.scenes['HUD   LF47 09   Wire 01'].objects if o.type == 'MESH')
        assert wire == 682
        levels = [triangles(scene.objects) - triangles(cols['09   Survivor damage'].all_objects)
                  - triangles(cols['Damage   LOD1'].all_objects),
                  triangles(cols['LOD1   Static flight'].objects), triangles(cols['LOD2   Static flight'].objects)]
        levels[0] -= sum(levels[1:])
    else:
        native = text('controls.json')
        wire = sum(len(o.data.edges) for o in cols['HUD wire'].objects)
        assert wire == 190
        levels = []
        for i in range(3):
            assert len([c for c in cols if c.name.startswith(f'LOD{i} Damage ')]) == 5
            levels.append(sum(triangles(c.objects) for c in cols if c.name.startswith(f'LOD{i} Intact ')))
    assert levels == row['lod_triangles'], (model, levels)
    for key in ('hardpoints', 'components', 'control_trees'):
        assert native[key] == controls[key], (model, key)
    for h in controls['hardpoints']:
        ob = scene.objects[h['name']]
        pos = Vector(h['values']['Position'])
        if model == 'li_pir_freighter':
            assert ob['source_part'] == h['owner']
            pos += Vector(origins[h['owner']])
            actual = ob.matrix_world.translation
        else:
            assert ob.parent.name == h['owner']
            actual = ob.location
        assert (actual - basis @ pos).length < .00001, (model, ob.name)
        if model == 'li_pir_elite':
            assert tuple(ob['Orientation']) == tuple(h['values']['Orientation'])
    return dict(model=model, status=row['status'], lod_triangles=levels, wire_edges=wire,
                hardpoints=row['hardpoints'], native_controls_exact=True, packed=True,
                actions=len(bpy.data.actions), materials=len(materials()))


def verify():
    archived = '--archived' in sys.argv
    archive = Archive()
    reports = []
    for row in ships:
        original = ROOT / row['editable_scene']['path']
        assert digest(original) == row['editable_scene']['sha256']
        load(original)
        before = materials()
        name = row['model']
        if row['status'] == 'offline_ingame_03':
            name += '_offline_ingame_03'
        path = source / (name + '.blend')
        if archived:
            path = archive.current_path(path.relative_to(ROOT).as_posix())
        load(path)
        assert before == materials(), name
        report = check_ship(row)
        report.update(path=str(path), sha256=digest(path))
        reports.append(report)
        print('VERIFIED', name, report['lod_triangles'], report['hardpoints'], flush=True)
    atomic_json(out / ('archived_check.json' if archived else 'packed_check.json'), reports)


if __name__ == '__main__':
    verify()
