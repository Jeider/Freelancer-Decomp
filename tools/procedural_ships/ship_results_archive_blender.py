"""Reconcile the manual BW mount in a separate source copy; verify both packed ships."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from blender_workspace import configure
configure('ship_design')
import bpy
from mathutils import Matrix, Vector
from ship_results_archive import OUT, SOURCES, MODELS, ROOT, atomic_json, digest, read
from rh_fighter_wire_blender import signature
from bw_freighter_forebody_blender import animation

C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def basis(hp):
    values = hp['values']
    r = values['Orientation']
    m = (C @ Matrix([r[i:i+3] for i in (0, 3, 6)]) @ C.transposed()).to_4x4()
    m.translation = C @ Vector(values['Position'])
    return m


def hp_check(controls):
    for hp in controls['hardpoints']:
        ob = bpy.data.objects[hp['name']]
        assert ob.parent.name == hp['owner'], hp['name']
        error = max(abs(a-b) for x, y in zip(ob.matrix_basis, basis(hp)) for a, b in zip(x, y))
        assert error < 2e-6, (hp['name'], error)


def objects():
    return {o.name: (o.parent.name if o.parent else None, [list(r) for r in o.matrix_basis])
            for o in bpy.data.objects}


def meshes():
    return {m.name: (signature(m), hashlib.sha256(str([tuple(n.vector) for n in m.corner_normals]).encode()).hexdigest())
            for m in bpy.data.meshes}


def prepare():
    source, sha = SOURCES['bw_pir_freighter']
    assert digest(source) == sha
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    configure('ship_design')
    original_objects, original_meshes, original_actions = objects(), meshes(), animation()
    controls = read(OUT / 'bw_pir_freighter_controls.json')
    mount = next(h for h in controls['hardpoints'] if h['name'] == 'HpMount')
    bpy.data.objects['HpMount'].matrix_basis = basis(mount)
    bpy.context.view_layer.update()
    hp_check(controls)
    changed = [name for name, value in original_objects.items() if objects()[name] != value]
    assert changed == ['HpMount'], changed
    block = bpy.data.texts['authoring_controls.json']
    block.clear()
    block.write(json.dumps(controls, ensure_ascii=False, indent=2))
    proposal = bpy.data.texts.get('hardpoint_proposal.json')
    if proposal:
        rows = json.loads(proposal.as_string())
        for row in rows:
            if row['name'] == 'HpMount':
                row['values'] = mount['values']
                row['method'] = 'User-authored installed CMP, 3 December 2026'
        proposal.clear()
        proposal.write(json.dumps(rows, ensure_ascii=False, indent=2))
    note = bpy.data.texts.get('FINAL SOURCE | Bactrian')
    note.clear()
    note.write('Accepted CMP08 forebody UV source, archived by explicit request on 3 December 2026.\n'
        'Manual HpMount from the installed CMP is reconciled: native (0, -4.3, 0.5).\n'
        'Authoritative controls: authoring_controls.json; packed archive also has ARCHIVE_authoring_controls.json.\n'
        'Three ship LODs, five survivor assemblies, native animations and current pale textures retained.\n'
        'The new projection atlas is packed here; its manual merge into shared MAT was pending at installation.\n'
        'Original working Blend and game files are unchanged by this archive preparation.\n')
    assert meshes() == original_meshes and animation() == original_actions
    assert all(im.packed_file for im in bpy.data.images if im.source == 'FILE')
    target = OUT / 'bw_pir_freighter_current.blend'
    assert not target.exists(), 'Do not overwrite a prepared source'
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    configure('ship_design')
    hp_check(controls)
    assert meshes() == original_meshes and animation() == original_actions
    assert [n for n, value in original_objects.items() if objects()[n] != value] == ['HpMount']
    assert digest(source) == sha
    atomic_json(OUT / 'bw_blender_check.json', dict(file=str(target), sha256=digest(target),
        source_sha256=sha, reopened=True, hardpoints=59, only_hp_transform_changed=changed,
        meshes_uv_normals_unchanged=True, animation_keys_unchanged=True, original_unchanged=True))
    print('BW CURRENT SOURCE REOPENED; ONLY HpMount CHANGED', flush=True)


def verify():
    reports = []
    for model in MODELS:
        path = ROOT / 'out/ship_design/source_preservation/blender' / (model+'.blend')
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        configure('ship_design')
        controls = read(OUT / (model+'_controls.json'))
        assert json.loads(bpy.data.texts['ARCHIVE_authoring_controls.json'].as_string()) == controls
        hp_check(controls)
        assert all(im.packed_file for im in bpy.data.images if im.source == 'FILE')
        report = dict(model=model, sha256=digest(path), all_hp_empties_match_native=True,
            hardpoints=len(controls['hardpoints']), scenes=[s.name for s in bpy.data.scenes])
        if model == 'rh_pir_fighter':
            scene = bpy.data.scenes['HUD wire - revision 01']
            count = sum(len(o.data.edges) for o in scene.objects if o.type == 'MESH')
            assert count == 299
            report['editable_wire_edges'] = count
        reports.append(report)
    atomic_json(OUT / 'packed_native_check.json', dict(reopened=True, ships=reports))
    print('BOTH PACKED SHIPS: ALL HP MATCH; EDITABLE WIRE VERIFIED', flush=True)


if __name__ == '__main__':
    verify() if '--verify' in sys.argv else prepare()
