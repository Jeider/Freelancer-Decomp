"""One-time six-file DATA publication explicitly requested by the user.

No INI/MAT writes, generator run or game launch. All DATA writes use DataFolder.
"""
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/bw_family/vheavy_fighter/bw_pir_vheavy_fighter'
GAME = Path('D:/Games/FL_MOD')
PY = GAME / 'Assets/Pythonlancer'
NAME = 'bw_pir_vheavy_fighter'
SOURCE = PY / 'assets/ships/border_world' / NAME
TARGET = GAME / 'DATA/ships/border_world' / NAME


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(path, root):
    assert path.resolve().is_relative_to(root.resolve()) and path.resolve() != root.resolve()
    for p in (path, *path.parents):
        assert not p.is_symlink() and not p.is_junction(), ('Reparse path', p)
    return path


def save(name, data):
    checked(OUT / name, OUT).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def prepare():
    manifest = json.loads((OUT / 'release_manifest.json').read_text('utf8'))
    assert manifest['model'] == NAME and manifest['source_integration_applied']
    expected = {NAME + '.cmp', NAME + '.sur'} | {
        NAME + '_dmg_' + wing + ext
        for wing in ('port_wing02', 'star_wing02') for ext in ('.3db', '.sur')}
    assert set(manifest['files']) == expected
    protected = {GAME / 'DATA/SHIPS/shiparch.ini': sha(GAME / 'DATA/SHIPS/shiparch.ini')}
    payload = {}
    for name, row in manifest['files'].items():
        src = checked(SOURCE / name, SOURCE)
        dst = checked(TARGET / name, GAME / 'DATA')
        assert row['data_relative'] == 'ships/border_world/' + NAME + '/' + name
        assert sha(src) == row['sha256'] and src.stat().st_size == row['bytes']
        # Do not overwrite an unreviewed user model. Identical retries are safe.
        assert not dst.exists() or sha(dst) == row['sha256'], ('Unexpected existing model', dst)
        payload[row['data_relative']] = src.read_bytes()
    for row in manifest['existing_materials']:
        p = Path(row['path']); assert sha(p) == row['sha256']; protected[p] = row['sha256']
    for row in manifest['shared_damage']:
        for key, hashkey in (('source', 'sha256'), ('sur_source', 'sur_sha256')):
            p = GAME / 'DATA/ships/border_world/bw_pir_elite' / Path(row[key]).name
            assert sha(p) == row[hashkey], ('Shared damage differs', p)
            protected[p] = row[hashkey]
    expected_ini = json.loads((OUT / 'source_readback.json').read_text('utf8'))['generation_sha256']
    assert protected[GAME / 'DATA/SHIPS/shiparch.ini'] == expected_ini, 'Inspect changed INI before publication'
    save('data_installation_plan.json', dict(target=str(TARGET), files=manifest['files'],
        authorization='User explicitly requested: в DATA то положи',
        existing_ini_already_matches=True, protected={str(p): h for p, h in protected.items()}))
    return manifest, payload, protected


def apply():
    manifest, payload, protected = prepare()
    spec = importlib.util.spec_from_file_location('bw_vheavy_data_folder', PY / 'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    live = module.DataFolder(root=GAME)
    written = []
    for relative, data in payload.items():
        dst = live.data_path(relative)
        if not dst.exists():
            live.sync_data_file(relative, data)
            written.append(relative)
        assert sha(dst) == hashlib.sha256(data).hexdigest()
    assert all(sha(p) == h for p, h in protected.items())
    report = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        target=str(TARGET), files=manifest['files'], copied=written,
        authorization='User explicitly requested: в DATA то положи',
        existing_ini_already_matches=True, shiparch_unchanged=True, shared_materials_unchanged=True,
        shared_damage_verified=True, game_launched=False, installed_hashes_verified=True)
    save('installation.json', report)
    # Only this release's verified staging binaries; preserve editable/source files.
    removed = []
    for name, row in manifest['files'].items():
        p = checked(OUT / 'assets' / name, OUT / 'assets')
        if p.is_file():
            assert sha(p) == row['sha256'] == sha(TARGET / name)
            p.unlink(); removed.append(str(p))
    report.update(staging_binaries_removed=removed, rollback_copies_created=False)
    save('installation.json', report)
    manifest.update(installed=True, live_DATA_written=True, installed_asset_root=str(TARGET),
        installation_report='installation.json', staging_binaries_removed=True,
        shiparch_unchanged=True, game_launched=False)
    save('release_manifest.json', manifest)
    print('INSTALLED AND HASH VERIFIED:', TARGET, '; six assets, INI/MAT unchanged', flush=True)


if __name__ == '__main__':
    if sys.argv[1:] == ['--apply']: apply()
    elif sys.argv[1:] == ['--plan']:
        prepare(); print('PLAN: six verified assets; current INI and shared dependencies already match')
    else: raise SystemExit('Use --plan or --apply only after an explicit DATA installation request')
