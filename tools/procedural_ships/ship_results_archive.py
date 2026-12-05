"""Explicit two-ship source checkpoint requested on 3 December 2026. No deployment."""
import copy
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from design_archive import Archive, ROOT, atomic_json, digest
from archive_authoring_controls import extract

STORE = ROOT / 'assets/design'
OUT = ROOT / 'out/ship_design/source_preservation/current_results_20261203'
RH = ROOT / 'out/ship_design/rh_fighter/rh_pir_fighter/wire_revision'
BW = ROOT / 'out/ship_design/bw_family/freighter/prototypes/bf28_cmp_08'
MANUAL = ROOT / 'out/ship_design/bw_family/freighter/bw_pir_freighter/manual_controls'
MODELS = ('rh_pir_fighter', 'bw_pir_freighter')
SOURCES = {
    'rh_pir_fighter': (RH / 'rh_pir_fighter_wire.blend',
        '65b24f7c2b58948da8cfc00de02ca02733dfef0779c79cbde29ca422fda18a29'),
    'bw_pir_freighter': (BW / 'bw_pir_freighter.blend',
        'abd5e2f748558e03b41d2397316fcc7452037a66bddbbb9f56abe472e44f1c55'),
}
INSTALLED = {
    'rh_pir_fighter': (Path('D:/Games/FL_MOD/DATA/ships/rheinland/rh_pir_fighter/rh_pir_fighter.cmp'),
        'dc5b56c01d46c216f55504a7c8b2badcaa3ef41625363ace9313010a097d3e50'),
    'bw_pir_freighter': (Path('D:/Games/FL_MOD/DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp'),
        '5b74accb540b78d8a78a11dd82628e56510a1fd26d8b396d03b9d9fa3a4509ab'),
}


def read(path):
    return json.loads(path.read_text('utf8'))


def record(path):
    name = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
    return dict(path=name, sha256=digest(path), bytes=path.stat().st_size)


def extract_controls():
    assert shutil.disk_usage(ROOT).free > 9 * 1024**3
    before = read(STORE / 'retained_models.json')
    assert not (OUT / 'selection.json').exists(), 'This dated checkpoint already exists'
    for model in MODELS:
        source, sha = SOURCES[model]
        cmp, cmp_sha = INSTALLED[model]
        assert digest(source) == sha and digest(cmp) == cmp_sha
        data = extract(cmp)
        assert data['validation']['hardpoints'] == (55 if model == MODELS[0] else 59)
        atomic_json(OUT / (model + '_controls.json'), data)
    assert read(RH / 'installation.json')['sha256'] == INSTALLED[MODELS[0]][1]
    assert read(BW / 'installation.json')['sha256'] == 'ef779d938cdb548b5cf7e2cf461b142db14c765c36a8727f40a6aa37ac4d5cf6'
    old = extract(BW / 'bw_pir_freighter.cmp')
    new = read(OUT / 'bw_pir_freighter_controls.json')
    changed = [(a['name'], a['values'], b['values']) for a, b in zip(old['hardpoints'], new['hardpoints']) if a != b]
    assert len(changed) == 1 and changed[0][0] == 'HpMount'
    assert old['control_trees'] == new['control_trees']
    atomic_json(OUT / 'selection.json', dict(models=MODELS, registry_before=before,
        installed={name: record(INSTALLED[name][0]) for name in MODELS},
        original_sources={name: record(SOURCES[name][0]) for name in MODELS},
        authorization='User explicitly requested archiving the current results of these ships; no global snapshot.'))
    print('EXTRACTED', MODELS, 'free GiB', round(shutil.disk_usage(ROOT).free / 1024**3, 1))


def prepare():
    selection = read(OUT / 'selection.json')
    registry = read(STORE / 'retained_models.json')
    assert registry == selection['registry_before'], 'Registry changed during preparation'
    report = read(OUT / 'bw_blender_check.json')
    assert report['reopened'] and report['only_hp_transform_changed'] == ['HpMount']
    bw_source = OUT / 'bw_pir_freighter_current.blend'
    assert digest(bw_source) == report['sha256']
    for row in registry['models']:
        model = row['model']
        if model not in MODELS:
            continue
        source, sha = SOURCES[model]
        assert digest(source) == sha
        old = copy.deepcopy(row)
        row['superseded_archive_selections'] = [*old.get('superseded_archive_selections', []),
            {key: value for key, value in old.items() if key != 'superseded_archive_selections'}]
        evidence = (RH if model == MODELS[0] else BW) / 'installation.json'
        row.update(editable_scene=record(source if model == MODELS[0] else bw_source),
            hardpoint_source=record(OUT / (model + '_controls.json')),
            hardpoint_provenance=selection['installed'][model],
            installed_cmp=selection['installed'][model],
            installation_evidence=record(evidence), release_evidence=record(evidence),
            archive_authorization=selection['authorization'],
            hardpoints=55 if model == MODELS[0] else 59,
            lod_triangles=[16997, 4005, 373] if model == MODELS[0] else [43189, 15089, 794])
        if model == MODELS[0]:
            row.update(status='installed_wire_revision_01_archived', editable_wire_edges=299,
                notes='Accepted and installed HUD wire; editable edge scene plus original three LODs, damage assemblies and animation. Packed native controls match the installed CMP.')
        else:
            row.update(status='installed_cmp08_plus_user_hpmount_archived',
                manual_control_evidence=record(MANUAL / 'hpmount_20261203.json'),
                notes='CMP08 forebody UV, pale user palette, three LODs and five survivor assemblies. Latest installed HpMount reconciled into the editable copy. New LOD atlas pixels are packed; manual MAT merge was pending at installation. Original prototypes retained.')
        for asset in row.get('external_release_assets', []):
            path = Path(asset['path'])
            if path.resolve() == INSTALLED[model][0].resolve():
                asset.update(record(path))
            else:
                assert digest(path) == asset['sha256'], 'External release asset changed: ' + str(path)
    atomic_json(STORE / 'retained_models.json', registry)
    print('SELECTED ONLY', MODELS)


def register_packed():
    rows = read(STORE / 'packed_ship_probe.json')['scenes']
    assert len(rows) == 2 and {r['model'] for r in rows} == set(MODELS)
    packed = read(STORE / 'packed_ship_sources.json')
    index_path = ROOT / 'docs/ru/ship_design/archive_blender_index.md'
    lines = index_path.read_text('utf8').splitlines()
    for row in rows:
        assert row['role'] == 'main'
        assert digest(ROOT / row['path']) == row['sha256']
        assert digest(ROOT / row['source']) == row['source_sha256']
        assert row['external_image_dependencies'] == 0 and row['original_unchanged']
        for flag in ('geometry_uv_normals_weights_rig_unchanged', 'animation_keys_unchanged',
                     'mesh_edges_unchanged', 'image_pixels_unchanged'):
            assert row[flag]
        if row['model'] == MODELS[1]:
            for level, count in enumerate((43189, 15089, 794)):
                assert row['scene_triangles']['Exported LOD'+str(level)+' | flight'] == count
            assert len([n for n in row['scene_triangles'] if n.startswith('Survivor | ')]) == 5
        else:
            assert 'HUD wire - revision 01' in row['scene_triangles']
        pos = next(i for i, item in enumerate(packed['scenes']) if item['model'] == row['model'] and item['role'] == 'main')
        packed['scenes'][pos] = row
        archived = Archive().current_path(row['path'])
        for i, line in enumerate(lines):
            if line.startswith('| '+row['model']+' / main |'):
                lines[i] = f"| {row['model']} / main | [{archived}]({archived.as_posix()}) | `{row['sha256']}` |"
        print('PACKED', row['model'], row['bytes'], row['scene_triangles'])
    atomic_json(STORE / 'packed_ship_sources.json', packed)
    index_path.write_text('\n'.join(lines)+'\n', encoding='utf8')


def save():
    rows = [r for r in read(STORE / 'packed_ship_sources.json')['scenes'] if r['model'] in MODELS]
    selected = [r['path'] for r in rows] + [
        'assets/design/retained_models.json', 'assets/design/packed_ship_sources.json',
        'docs/ru/ship_design/archive_blender_index.md', 'docs/ru/design_sources.md',
        'docs/ru/ship_design/model_work_experience.md', 'docs/ru/design_work_log_index.md',
        'docs/ru/ship_design/rh_pir_fighter_wireframe_review.md',
        'docs/ru/ship_design/bw_freighter_forebody_uv.md', 'AGENTS.md',
        (OUT / 'ARCHIVE.md').relative_to(ROOT).as_posix()]
    archive = Archive()
    assert all(archive.selected(path) for path in selected)
    archive.config = dict(archive.config, discover_editable_out_topics=False,
        sources=[dict(path=path, topic='ship_design') for path in selected])
    _, before = archive.latest()
    result = archive.snapshot(label='Explicit two-ship archive: RH fighter accepted wire; BW freighter CMP08 and user HpMount')
    _, after = archive.latest()
    assert set(before) <= set(after)
    assert all(after[path] == row for path, row in before.items() if path not in selected)
    for path in selected:
        assert digest(archive.current_path(path)) == digest(ROOT / path) == after[path]['sha256']
    for row in rows:
        previous = before[row['path']]
        assert digest(archive.locate(row['path'], previous)) == previous['sha256']
    selection = read(OUT / 'selection.json')
    for records in (selection['installed'], selection['original_sources']):
        for rec in records.values():
            assert digest(ROOT / rec['path']) == rec['sha256']
    registry = read(STORE / 'retained_models.json')
    assert [r for r in registry['models'] if r['model'] not in MODELS] == [
        r for r in selection['registry_before']['models'] if r['model'] not in MODELS]
    atomic_json(OUT / 'archive_receipt.json', dict(models=MODELS, snapshot=result['manifest'],
        selected_files=selected, archived=[dict(path=str(archive.current_path(r['path'])),
            sha256=r['sha256'], bytes=r['bytes']) for r in rows],
        verified=True, other_archive_entries_unchanged=True, previous_versions_verified=True,
        originals_and_installed_cmp_unchanged=True, full_archive_scan=False, off_disk_backup=False))
    print('TWO SHIP SOURCES ARCHIVED AND VERIFIED', result['manifest'])


if __name__ == '__main__':
    {'extract': extract_controls, 'prepare': prepare, 'register': register_packed, 'save': save}[sys.argv[1]]()
