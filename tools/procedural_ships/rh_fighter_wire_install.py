"""Install the explicitly accepted HUD wire CMP; no generation or MAT writes."""
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import rh_fighter_wire as w

d, f = w.d, w.f
PY = d.GAME / 'Assets/Pythonlancer'
RELATIVE = 'ships/rheinland/rh_pir_fighter/rh_pir_fighter.cmp'
BW = d.GAME / 'DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp'
BW_SOURCE = PY / 'assets/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp'
BW_NOTE = d.ROOT / 'out/ship_design/bw_family/freighter/bw_pir_freighter/manual_controls/hpmount_20261203.json'


def checked(path, root):
    raw = path.absolute()
    for parent in (raw, *raw.parents):
        assert not parent.is_symlink() and not parent.is_junction(), parent
    result = raw.resolve()
    assert result != root.resolve() and result.is_relative_to(root.resolve())
    return result


def note_bw_mount():
    _, live = d.tree(BW)
    _, previous = d.tree(BW_SOURCE)
    current, old = d.hardpoints(live), d.hardpoints(previous)
    changed = [key for key, hp in current.items()
               if key not in old or hp['leaves'] != old[key]['leaves'] or hp['owner'] != old[key]['owner']]
    assert changed == ['hpmount']
    a = {path: node.blob for path, node in f.mesh.walk(live)}
    b = {path: node.blob for path, node in f.mesh.walk(previous)}
    changed_leaves = [p for p in set(a) | set(b) if a.get(p) != b.get(p)]
    d.dump(BW_NOTE, dict(recorded_at=datetime.now(timezone.utc).isoformat(),
        authority='User-edited live CMP; take current DATA controls before any later BW export',
        source=str(BW), source_sha256=f.digest(BW), previous_source=str(BW_SOURCE),
        previous_source_sha256=f.digest(BW_SOURCE), hardpoint=current['hpmount'],
        previous_hardpoint=old['hpmount'], changed_hp=changed, changed_leaves=sorted(changed_leaves),
        no_bw_files_written=True, archive_updated=False))
    print('BW HpMount recorded:', current['hpmount']['position'], flush=True)


def plan():
    manifest = json.loads((w.OUT/'manifest.json').read_text('utf8'))
    stage = checked(w.TARGET, w.OUT)
    live = checked(d.GAME/'DATA'/RELATIVE, d.GAME/'DATA')
    assert f.digest(stage) == manifest['sha256']
    assert f.digest(live) == manifest['source_sha256'], 'Reconcile current game edits first'
    _, old = d.tree(live)
    _, new = d.tree(stage)
    check = w.check(old, new, w.authored_root()[0])
    assert check == manifest['validation']
    blend = json.loads((w.OUT/'blender_check.json').read_text('utf8'))
    assert blend['cmp_sha256'] == manifest['sha256']
    assert f.digest(Path(blend['file'])) == blend['sha256']
    protected = [d.MAT, d.ENV, d.GAME/'DATA/SHIPS/shiparch.ini',
                 PY/'tools/data_folder.py', BW, BW_SOURCE]
    protected += [p for p in live.parent.iterdir() if p.is_file() and p != live]
    return dict(stage=str(stage), target=str(live), data_relative=RELATIVE,
        sha256=manifest['sha256'], before_sha256=manifest['source_sha256'], validation=check,
        protected={str(p): f.digest(p) for p in protected},
        authorization='2026-12-03: устраивает. устанавливай.',
        only_one_game_cmp=True, pythonlancer_assets_changed=False)


def prepare():
    prepared = plan()
    note_bw_mount()
    d.dump(w.OUT/'installation_plan.json', prepared)
    print('READY:', prepared['target'], prepared['sha256'], flush=True)


def apply():
    expected = json.loads((w.OUT/'installation_plan.json').read_text('utf8'))
    assert plan() == expected, 'Installation inputs changed'
    spec = importlib.util.spec_from_file_location('rh_wire_data_folder', PY/'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=d.GAME)
    target = Path(expected['target'])
    before = target.read_bytes()
    payload = w.TARGET.read_bytes()
    try:
        folder.sync_data_file(RELATIVE, payload)
        assert f.digest(target) == expected['sha256']
        _, installed = d.tree(target)
        _, old = f.mesh.read_tree(before)
        assert w.check(old, installed, w.authored_root()[0]) == expected['validation']
        assert all(f.digest(Path(path)) == digest for path, digest in expected['protected'].items())
    except Exception:
        folder.sync_data_file(RELATIVE, before)
        raise
    del before, payload
    d.dump(w.OUT/'installation.json', dict(expected,
        installed=True, installed_at=datetime.now(timezone.utc).isoformat(),
        hash_and_readback_verified=True, shared_mat_unchanged=True, ini_unchanged=True,
        sur_damage_unchanged=True, bw_user_edit_unchanged=True, game_launched=False,
        archive_updated=False, rollback_copies_retained=False,
        original_working_out_preserved=True))
    print('INSTALLED and verified:', target, flush=True)


if __name__ == '__main__':
    {'--prepare': prepare, '--apply': apply}[sys.argv[1]]()
