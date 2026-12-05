"""Explicit, single-model archival selection for the installed BF28 LOD revision."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from design_archive import Archive, ROOT, atomic_json, digest
import bw_freighter_final as d

STORE = ROOT / 'assets/design'
REVISION = d.OUT / 'lod_revision'
MODEL = 'bw_pir_freighter'


def read(path):
    return json.loads(path.read_text('utf8'))


def record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=digest(path), bytes=path.stat().st_size)


def prepare():
    installed = read(REVISION / 'installation.json')
    source = REVISION / (MODEL + '.blend')
    cmp = REVISION / (MODEL + '.cmp')
    controls = REVISION / 'authoring_controls.json'
    assert digest(source) == read(REVISION / 'blend_check.json')['sha256']
    assert digest(cmp) == installed['sha256'] == digest(Path(installed['game']))
    assert digest(Path(installed['source'])) == installed['sha256']
    assert read(controls) == d.prototype.old.controls.extract(cmp)
    registry = read(STORE / 'retained_models.json')
    row = next(item for item in registry['models'] if item['model'] == MODEL)
    old = copy.deepcopy(row)
    assert digest(ROOT / row['manual_review_cmp']['path']) == row['manual_review_cmp']['sha256']
    assert row['editable_scene']['path'] != source.relative_to(ROOT).as_posix(), 'Already selected'
    row['superseded_archive_selections'] = [*old.get('superseded_archive_selections', []),
        {key: value for key, value in old.items() if key != 'superseded_archive_selections'}]
    row.update(status='installed_bf28_native_part_fix_and_794_lod2',
               editable_scene=record(source), hardpoint_source=record(controls),
               hardpoint_provenance=record(cmp), release_evidence=record(REVISION / 'installation.json'),
               lod_triangles=[42585, 14629, 794], hardpoints=59,
               archive_authorization='2026-12-03: explicitly back up bw_pir_freighter only',
               notes='Installed Part* correction; 794-triangle atlas LOD2; all 59 HP and animations preserved. '
                     'Three editable LODs and five survivor assemblies. Textures packed. Original out preserved.')
    atomic_json(STORE / 'retained_models.json', registry)
    atomic_json(REVISION / 'archive_selection.json', dict(model=MODEL, previous=old, selected=row,
                installed_cmp_sha256=installed['sha256'], original_working_files_unchanged=True))
    print('SELECTED ONLY', MODEL, source)


def register_packed():
    probe = read(STORE / 'packed_ship_probe.json')
    assert len(probe['scenes']) == 1
    row = probe['scenes'][0]
    assert row['model'] == MODEL and row['role'] == 'main'
    assert digest(ROOT / row['path']) == row['sha256']
    assert digest(ROOT / row['source']) == row['source_sha256']
    assert row['external_image_dependencies'] == 0 and row['original_unchanged']
    assert row['scene_triangles']['Exported LOD2 | flight'] == 794
    assert row['scene_triangles']['Exported LOD0 | flight'] == 42585
    assert row['scene_triangles']['Exported LOD1 | flight'] == 14629
    assert len([name for name in row['scene_triangles'] if name.startswith('Survivor | ')]) == 5
    assert row['geometry_uv_normals_weights_rig_unchanged'] and row['animation_keys_unchanged']
    assert row['image_pixels_unchanged']
    packed = read(STORE / 'packed_ship_sources.json')
    index = next(i for i, item in enumerate(packed['scenes']) if item['model'] == MODEL and item['role'] == 'main')
    packed['scenes'][index] = row
    atomic_json(STORE / 'packed_ship_sources.json', packed)
    index_path = ROOT / 'docs/ru/ship_design/archive_blender_index.md'
    lines = index_path.read_text('utf8').splitlines()
    archived = Archive().current_path(row['path'])
    for i, line in enumerate(lines):
        if line.startswith('| bw_pir_freighter / main |'):
            lines[i] = f"| {MODEL} / main | [{archived}]({archived.as_posix()}) | `{row['sha256']}` |"
    index_path.write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('REGISTERED ONLY', MODEL, row['sha256'], row['bytes'])
    print(json.dumps(row['scene_triangles'], indent=2))


def save():
    packed = next(row for row in read(STORE / 'packed_ship_sources.json')['scenes'] if row['model'] == MODEL)
    selected = [packed['path'], 'assets/design/retained_models.json', 'assets/design/packed_ship_sources.json',
                'docs/ru/ship_design/archive_blender_index.md', 'docs/ru/ship_design/bw_freighter_final.md',
                'docs/ru/design_sources.md', 'AGENTS.md',
                'docs/ru/ship_design/model_work_experience.md',
                (REVISION / 'README.md').relative_to(ROOT).as_posix(),
                (REVISION / 'ARCHIVE.md').relative_to(ROOT).as_posix()]
    archive = Archive()
    # Exact paths only: no inventory walk over ship_design, artwork or other ships.
    assert all(archive.selected(path) for path in selected)
    archive.config = dict(archive.config, sources=[dict(path=path, topic='ship_design') for path in selected])
    _, before = archive.latest()
    result = archive.snapshot(label='User requested bw_pir_freighter only: installed Part fix and 794 LOD2')
    _, after = archive.latest()
    assert set(before) <= set(after)
    assert all(after[path] == row for path, row in before.items() if path not in selected)
    for path in selected:
        assert digest(archive.current_path(path)) == digest(ROOT / path) == after[path]['sha256']
    atomic_json(REVISION / 'archive_receipt.json', dict(model=MODEL, snapshot=result['manifest'],
        selected_files=selected, archive_blend=str(archive.current_path(packed['path'])),
        blend_sha256=packed['sha256'], bytes=packed['bytes'], verified=True,
        other_archive_entries_unchanged=True, original_working_files_unchanged=True,
        full_archive_scan=False, off_disk_backup=False))
    print('MODEL BACKUP VERIFIED', archive.current_path(packed['path']))


if __name__ == '__main__':
    {'prepare': prepare, 'register': register_packed, 'save': save}[sys.argv[1]]()
