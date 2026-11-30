"""Remove rejected per-ship MAT dependencies; never write game DATA."""
import argparse
import difflib
import hashlib
import json
import re
import sys

sys.dont_write_bytecode = True
import bw_elite_final as d
from bw_elite_final_install import checked, validate_materials

PY = d.GAME / 'Assets/Pythonlancer'
ASSETS = PY / 'assets/ships/border_world/bw_pir_elite'
TEMPLATE = 'templates/hardcoded_inis/shiparch/playerships/bw_pir_elite.ini'
REJECTED = ('bw_pir_elite_details.mat', 'bw_pir_elite_lods.mat')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def resources(path):
    result = {}
    for key, node in d.f.mesh.walk(d.tree(path)[1]):
        if node.children:
            continue
        key = key.lower()
        for library in ('material library/', 'texture library/'):
            if library in key:
                result[key[key.index(library):]] = digest(node.blob)
                break
    assert result, path
    return result


def stripped(raw):
    for name in REJECTED:
        pattern = rb'(?im)^[ \t]*material_library[ \t]*=[^\r\n]*' + re.escape(name.encode()) + rb'[ \t]*(?:\r*\n|$)'
        raw = re.sub(pattern, b'', raw)
    return raw


def prepare():
    target = checked(PY, TEMPLATE)
    before = target.read_bytes()
    after = stripped(before)
    assert before != after, 'Template is already corrected; do not repeat the cleanup'
    actual = resources(d.MAT)
    proof = {}
    for name in REJECTED:
        src = checked(ASSETS, name)
        leaves = resources(src)
        assert all(actual.get(k) == v for k,v in leaves.items()), ('Shared MAT does not contain identical resources', name)
        proof[name] = dict(sha256=d.f.digest(src), resources=leaves)
    validation = validate_materials(ASSETS)
    assert validation['materials_resolve']
    stage = checked(d.OUT, 'pythonlancer/' + TEMPLATE)
    stage.parent.mkdir(parents=True, exist_ok=True)
    stage.write_bytes(after)
    report = dict(shared_mat=str(d.MAT), shared_sha256=d.f.digest(d.MAT),
                  template_before=digest(before), template_after=digest(after),
                  identical_material_and_texture_leaves=proof, validation=validation,
                  live_DATA_written=False, requires_user_pythonlancer_build=True)
    d.dump(d.OUT / 'shared_materials_check.json', report)
    (d.OUT / 'shared_materials.patch').write_text(''.join(difflib.unified_diff(
        before.decode('utf8').splitlines(True), after.decode('utf8').splitlines(True),
        fromfile=str(target), tofile=str(stage))), encoding='utf8')
    print('VERIFIED shared material AND texture bytes; template correction staged, no DATA writes', flush=True)
    return before, after, report


def apply():
    before, after, report = prepare()
    protected = {p:d.f.digest(p) for p in (d.MAT, d.ENV, d.GAME / 'DATA/SHIPS/shiparch.ini')}
    target = checked(PY, TEMPLATE)
    assert target.read_bytes() == before
    source_manifest = checked(ASSETS, 'manifest.json')
    source_data = json.loads(source_manifest.read_text(encoding='utf8'))
    for name in REJECTED:
        p = checked(ASSETS, name)
        assert d.f.digest(p) == report['identical_material_and_texture_leaves'][name]['sha256']
    target.write_bytes(after)
    assert target.read_bytes() == after
    source_data['files'] = {k:v for k,v in source_data['files'].items() if k not in REJECTED}
    source_data['material_policy'] = 'Use shared bw_pir_ships.mat only; per-ship MAT files are prohibited'
    assert len(source_data['files']) == 14
    source_manifest.write_text(json.dumps(source_data, indent=2) + '\n', encoding='utf8')
    for name in REJECTED:
        checked(ASSETS, name).unlink()
    for filename in ('source_assets.json', 'release_manifest.json'):
        manifest = d.read(filename)
        manifest['files'] = {k:v for k,v in manifest['files'].items() if k not in REJECTED}
        manifest['material_policy'] = source_data['material_policy']
        manifest['shared_materials_verified'] = 'shared_materials_check.json'
        assert len(manifest['files']) == 14
        d.dump(d.OUT / filename, manifest)
    changes = d.read('source_changes.json')
    changes[TEMPLATE]['after'] = digest(after)
    d.dump(d.OUT / 'source_changes.json', changes)
    # Recreate the overall source patch so it cannot reintroduce the rejected lines.
    world = checked(PY, 'world/ship.py').read_bytes()
    oldworld = world.replace(b"class PirateStiletto(Stiletto):\n    SHIPARCH_TEMPLATE = 'bw_pir_elite'", b'class PirateStiletto(Stiletto):', 1)
    assert digest(oldworld) == changes['world/ship.py']['before']
    patch = []
    for rel, old, new in (('world/ship.py', oldworld, world), (TEMPLATE, b'', after)):
        patch.extend(difflib.unified_diff(old.decode('utf8').splitlines(True), new.decode('utf8').splitlines(True), fromfile='a/' + rel, tofile='b/' + rel))
    (d.OUT / 'pythonlancer.patch').write_text(''.join(patch), encoding='utf8')
    review = d.OUT / 'shiparch_review.ini'
    review.write_bytes(stripped(review.read_bytes()))
    assert all(d.f.digest(p) == v for p,v in protected.items())
    assert not list(ASSETS.glob('*.mat'))
    report.update(applied=True, source_assets=14, removed_source_duplicates=list(REJECTED),
                  template_path=str(target), protected={str(k):v for k,v in protected.items()})
    d.dump(d.OUT / 'shared_materials_check.json', report)
    print('APPLIED: shared MAT only; two template lines and two source MAT duplicates removed. Live INI and shared MAT unchanged.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    apply() if args.apply else prepare()
