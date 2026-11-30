"""Publish the reviewed single CMP after the user's explicit DATA request."""
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/ship_design/bw_family/vheavy_fighter/bw_pir_vheavy_fighter/base_pose'
GAME = Path('D:/Games/FL_MOD')
PY = GAME/'Assets/Pythonlancer'
RELATIVE = 'ships/border_world/bw_pir_vheavy_fighter/bw_pir_vheavy_fighter.cmp'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(path, root):
    assert path.resolve().is_relative_to(root.resolve()) and path.resolve() != root.resolve()
    for p in (path, *path.parents):
        assert not p.is_symlink() and not p.is_junction(), p
    return path


def read(name):
    return json.loads((OUT/name).read_text('utf8'))


def save(name, value):
    checked(OUT/name, OUT).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def prepare():
    manifest = read('manifest.json')
    source = checked(Path(manifest['output']['path']), OUT)
    target = checked(GAME/'DATA'/RELATIVE, GAME/'DATA')
    assert str(target) == manifest['source']['path']
    assert sha(source) == manifest['output']['sha256']
    assert sha(target) == manifest['source']['sha256'], 'Live model changed since review'
    assert read('blend_check.json')['cmp_sha256'] == sha(source)
    assert manifest['checks']['native_rest_equals_launch_start']
    protected = {p: sha(Path(p)) for p in manifest['protected'] if Path(p) != target}
    plan = dict(source=str(source), target=str(target), relative=RELATIVE,
        before=sha(target), after=sha(source), bytes=source.stat().st_size,
        protected=protected, authorization='User explicitly requested: ставь в DATA')
    save('installation_plan.json', plan)
    print('READY: one reviewed CMP ->', target, flush=True)


def apply():
    plan = read('installation_plan.json')
    source = checked(Path(plan['source']), OUT)
    target = checked(Path(plan['target']), GAME/'DATA')
    assert plan['relative'] == RELATIVE and target == GAME/'DATA'/RELATIVE
    assert sha(source) == plan['after'] and sha(target) == plan['before']
    assert all(sha(Path(p)) == h for p, h in plan['protected'].items())
    backup = checked(OUT/'installation_transaction.cmp', OUT)
    assert not backup.exists(), 'Inspect unfinished installation transaction'
    backup.write_bytes(target.read_bytes())
    assert sha(backup) == plan['before']
    spec = importlib.util.spec_from_file_location('bw_base_pose_data_folder', PY/'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    data = module.DataFolder(root=GAME)
    assert data.data_path(RELATIVE) == target.resolve()
    data.sync_data_file(RELATIVE, source.read_bytes())
    assert sha(target) == plan['after']
    assert all(sha(Path(p)) == h for p, h in plan['protected'].items())
    report = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        installed=True, authorization=plan['authorization'], target=str(target),
        before=plan['before'], sha256=sha(target), bytes=target.stat().st_size,
        installed_hash_verified=True, only_one_DATA_cmp_written=True,
        INI_MAT_SUR_damage_unchanged=True, pythonlancer_unchanged=True,
        game_launched=False, protected=plan['protected'])
    save('installation.json', report)
    # Exact verified task files only; preserve the editable Blender and source data.
    assert sha(backup) == plan['before'] and sha(source) == sha(target)
    checked(backup, OUT).unlink()
    checked(source, OUT).unlink()
    report.update(transaction_backup_removed=True, staged_cmp_removed=True)
    save('installation.json', report)
    print('INSTALLED AND SHA256 VERIFIED:', target, sha(target), flush=True)


if __name__ == '__main__':
    {'--plan': prepare, '--apply': apply}[sys.argv[1]]()
