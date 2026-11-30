"""Explicit user-requested copy of the accepted fighter CMP/SUR, and nothing else."""
import hashlib
import importlib.util
import json
import sys
from datetime import datetime,timezone
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/bw_family/fighter/bw_pir_fighter'
GAME=Path('D:/Games/FL_MOD')
PY=GAME/'Assets/Pythonlancer'


def sha(data):return hashlib.sha256(data).hexdigest()
def digest(path):return sha(path.read_bytes()) if path.is_file() else None


def main():
    release=json.loads((OUT/'release_manifest.json').read_text(encoding='utf8'))
    source_manifest=json.loads((OUT/'source_assets.json').read_text(encoding='utf8'))
    source=Path(source_manifest['destination']).resolve()
    assert source==PY/'assets/ships/border_world/bw_pir_fighter'
    names={'bw_pir_fighter.cmp','bw_pir_fighter.sur'}
    assert set(release['files'])==set(source_manifest['files'])==names
    validation=json.loads((OUT/'validation.json').read_text(encoding='utf8'))
    assert validation['cmp_sha256']==release['cmp_sha256']
    payload={}
    for name in sorted(names):
        raw=(source/name).read_bytes();entry=release['files'][name]
        assert sha(raw)==entry['sha256']==source_manifest['files'][name]['sha256']
        assert len(raw)==entry['bytes']
        relative='ships/border_world/bw_pir_fighter/'+name
        assert entry['data_relative']==relative
        payload[relative]=raw
    protected=[GAME/'DATA/SHIPS/shiparch.ini',*[Path(p) for p in release['materials']],
               *[Path(p['installed_path']) for p in release['shared_damage_dependencies']]]
    for dep in release['shared_damage_dependencies']:assert digest(Path(dep['installed_path']))==dep['sha256']
    before_protected={str(p):digest(p) for p in protected}
    spec=importlib.util.spec_from_file_location('fighter_data_api',PY/'tools/data_folder.py')
    api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api)
    folder=api.DataFolder(root=GAME)
    target=(GAME/'DATA/ships/border_world/bw_pir_fighter').resolve()
    for rel in payload:assert folder.data_path(rel).parent==target
    previous={rel:folder.data_path(rel).read_bytes() if folder.data_path(rel).is_file() else None for rel in payload}
    changed=[]
    try:
        for rel,raw in payload.items():
            if previous[rel]!=raw:folder.sync_data_file(rel,raw);changed.append(rel)
        for rel,raw in payload.items():assert digest(folder.data_path(rel))==sha(raw)
        assert before_protected=={str(p):digest(p) for p in protected}
    except Exception:
        for rel in reversed(changed):
            if previous[rel] is None:folder.remove_data_file(rel)
            else:folder.sync_data_file(rel,previous[rel])
        raise
    installed={rel:dict(path=str(folder.data_path(rel)),sha256=sha(raw),bytes=len(raw)) for rel,raw in payload.items()}
    report=dict(authorization='Explicit user request: перенеси CMP и SUR',time_utc=datetime.now(timezone.utc).isoformat(),
        files=installed,hashes_verified=True,only_cmp_sur_written=True,shiparch_and_materials_unchanged=True,
        protected=before_protected,game_launched=False,source_assets_preserved=str(source),cleanup=[])
    # Installed delivery copies and export intermediates are now redundant.
    expected={OUT/'assets'/name:release['files'][name]['sha256'] for name in names}
    intermediate=OUT/'authoring_animated.cmp'
    if intermediate.exists():expected[intermediate]=digest(intermediate)
    for path,wanted in expected.items():
        resolved=path.resolve();assert resolved.is_relative_to(OUT.resolve()) and resolved!=OUT.resolve()
        if not path.exists():continue
        assert not path.is_symlink() and digest(path)==wanted
        path.unlink();report['cleanup'].append(str(resolved))
    assets=OUT/'assets'
    if assets.exists() and not any(assets.iterdir()):assets.rmdir()
    (OUT/'installation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    release.update(installed=True,game_DATA_written=True,installation='installation.json',installed_files=installed)
    (OUT/'release_manifest.json').write_text(json.dumps(release,ensure_ascii=False,indent=2),encoding='utf8')
    print('INSTALLED AND HASH VERIFIED:',str(target))
    print('Only CMP/SUR written. INI, MAT, elite damage and source assets unchanged. Staging binaries cleaned.')


if __name__=='__main__':main()
