"""Fill missing native rock LODs for the Pythonlancer installation, offline."""
from pathlib import Path
import json
import shutil
import struct
import io
import uuid
import native_asteroid_lods as a
import check_native_asteroid_lods as check
from audit_native_asteroid_world import OUT

EXCLUDE = {
    'solar/asteroids_mod/debris/debris_box_2025.cmp': 'Authored cargo-container wreck, not a rock',
    'solar/asteroids/models/mine_spike_minedout.3db': 'Mine',
    'solar/asteroids/models/mine_gas.3db': 'Mine',
    'solar/asteroids/models/mine_radiate1.3db': 'Mine/mission generator',
    'solar/asteroids/models/mine_spike1.3db': 'Mine',
    'solar/asteroids_mod/upsilon2/nebula_mine.3db': 'Mine',
    'solar/asteroids_mod/dyson/dyson_medium_box_fixed2.3db': 'Dyson architecture',
    'solar/asteroids_mod/dyson/dyson_box_detail_fixed.3db': 'Dyson architecture',
    'solar/asteroids_mod/dyson/dyson_medium_box.3db': 'Dyson architecture',
    'solar/asteroids_mod/dyson/dyson_medium_box_airlock.3db': 'Dyson architecture',
    'solar/asteroids_mod/dyson/dyson_medium_box_fixed.3db': 'Dyson architecture',
}


def main():
    assert shutil.disk_usage(a.ROOT).free > 2 * 1024**3
    inventory = json.loads((OUT / 'inventory.json').read_text())
    old = json.loads((a.OUT / 'manifest.json').read_text())['models']
    missing = {}
    for rel, r in inventory['models'].items():
        if rel in old or rel in EXCLUDE or '/lod_trial/' in rel: continue
        assert a.digest(Path(r['path']).read_bytes()) == r['sha256'], rel
        entries = [e for e in inventory['registry'] if e['model'] == rel]
        missing[rel] = dict(r, kind='static', config_entries=entries)
        missing[rel]['materials'] = sorted({m for e in entries for m in e['values'].get('material_library', [])})
    print('Additional real-rock models:', len(missing), flush=True)
    dll = a.build_simplifier()
    a.OUT = OUT / 'additional'
    a.OUT.mkdir(parents=True, exist_ok=True)
    record_path = a.OUT / 'manifest.json'
    if record_path.exists():
        records = json.loads(record_path.read_text())['models']
        assert set(records) == set(missing)
        for rel, r in records.items():
            assert a.digest(Path(r['path']).read_bytes()) == r['sha256']
            assert missing[rel]['sha256'] == r['source_sha256']
        print('Reusing completed additional LOD generation', flush=True)
    else:
        records = a.generate(missing, dll)
    for r in records.values():
        _, roots, _ = check.load_levels(Path(r['path']))
        vertices = [0] * len(r['levels'])
        for path, node in a.walk(roots):
            if path.lower().endswith('/vmeshref'):
                level = int(path.split('/Level')[-1].split('/')[0])
                vertices[level] += struct.unpack_from('<H', node.blob, 10)[0]
        assert all(x > y for x, y in zip(vertices, vertices[1:])), r['path']
        r['vertices'] = vertices
    # This old ice mining base already references one absent material (19 LOD0
    # triangles). Keep that original CRC untouched. A labelled white diagnostic
    # surface in the offline probe lets us compare its geometry without inventing
    # a new game material or silently dropping those faces.
    material_data = check.material_data
    unresolved = {}
    def preview_materials(record):
        props, textures, hashes = material_data(record)
        required = {g['material'] for p in a.model(Path(record['source']))[2] for g in p['groups']}
        absent = required - set(props)
        if absent:
            assert Path(record['source']).name == 'ice_crystal_base.3db' and absent == {4196360814}
            unresolved[str(record['source'])] = sorted(absent)
            name = '__offline_missing_material.png'
            blob = io.BytesIO();check.Image.new('RGB', (4, 4), 'white').save(blob, format='PNG')
            textures[name] = blob.getvalue()
            for key in absent: props[key] = {'type': b'DcDt\0', 'dt_name': name.encode()+b'\0'}
        return props, textures, hashes
    check.material_data = preview_materials
    record_path.write_text(json.dumps(dict(installed=False, models=records), indent=2), encoding='utf-8')
    check.OUT = a.OUT
    check.PROBE, check.REVIEW = a.OUT / 'gpu', a.OUT / 'review'
    check.main()
    # Reject the collapsed wedge/plate proxies observed in the full 12-view
    # review. Keep the requested range policy, rather than hiding bad shapes
    # behind repeated terminal ranges. Export again with a fresh private salt.
    review = json.loads((a.OUT / 'checks.json').read_text())['models']
    changed = False
    for rel, record in records.items():
        contour = review[rel]['contours']
        keep = [i for i, row in enumerate(contour) if i == 0 or row['worst_px_at_68px_radius'] <= 16]
        if len(keep) == len(record['levels']): continue
        header, roots, source_parts = a.model(Path(record['source']))
        _, _, generated = check.load_levels(Path(record['path']))
        for part, built in zip(source_parts, generated): part['levels'] = [built['levels'][i] for i in keep]
        _, switches = a.switch_distances(source_parts, roots, len(keep))
        salt = uuid.uuid4().hex[:12]
        blob, mapping = a.export_model(header, roots, source_parts, switches, salt)
        a.data_folder().sync_data_file(rel, blob)
        record.setdefault('rejected_proxy_contours', []).extend(contour[i] for i in range(len(contour)) if i not in keep)
        for key in ('levels', 'vertices', 'candidate_levels'): record[key] = [record[key][i] for i in keep]
        for part in record['parts']: part['levels'] = [part['levels'][i] for i in keep]
        record.update(sha256=a.digest(blob), salt=salt, resource_mapping=mapping, switch2=switches,
            validation=a.verify_export(Path(record['source']), Path(record['path']), source_parts))
        changed = True
    if changed:
        record_path.write_text(json.dumps(dict(installed=False, models=records), indent=2), encoding='utf-8')
        check.main()
    report = json.loads((a.OUT / 'checks.json').read_text())
    report['existing_unresolved_materials_previewed_white'] = unresolved
    (a.OUT / 'checks.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('PASS additional models and GPU review; no installation or game launch')


if __name__ == '__main__': main()
