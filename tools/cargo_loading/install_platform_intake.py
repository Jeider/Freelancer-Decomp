"""Publish only the revised mplatform_cargo CMP. Preserve the existing registration and SUR."""
from pathlib import Path
import hashlib
import json
import sys
import subprocess

from build_platform_intake import CMP, SUR, SOURCE, HASH, SUR_HASH, MAT, DATA, OUT, INSTALLED, panels
from check_platform_native import SOLAR, data_folder

if '--racks' in sys.argv:
    from build_platform_racks import OUT, CMP, SUR, LOADOUTS, PODS

CATALOG = Path('SOLAR/solararch.ini')
RECEIPT = OUT/'installation.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((OUT/name).read_text())


def check_path(path, root):
    assert path.is_absolute() and path.is_relative_to(root) and path == path.resolve()
    for entry in [path, *path.parents]:
        assert not entry.is_symlink() and not entry.is_junction()


def main():
    report = read('checks.json')
    native = read('native.json')
    blend = read('blend.json')
    assert panels.digest(SOURCE) == HASH and panels.digest(SOURCE.with_suffix('.sur')) == SUR_HASH
    assert panels.digest(MAT) == report['shared_mat']
    assert panels.digest(CMP) == report['sha256'] == native['sha256'] == blend['model']
    assert blend['reopened'] and panels.digest(OUT/(CMP.stem+'.blend')) == blend['sha256']
    assert panels.digest(SUR) == report['sur'] == SUR_HASH
    assert native['identical_pose_samples'] == 278 and native['hp'] == 64
    assert not RECEIPT.exists()
    model = read('model.json')
    route = read('terminal_checked.json')
    assert route['status'] == 'passed' and route['foundry_inputs'][str(CMP)] == report['sha256']
    if '--racks' in sys.argv:
        assert blend['rotating_load_checks']==40
        assert native['loadouts']==38 and native['pickups']==304
        assert panels.digest(LOADOUTS)==report['loadout_sha256']
        for name,pod in report['pods'].items():
            assert panels.digest(PODS/(name+'.3db'))==pod['sha256']
    else:
        assert len(blend['visibility']) == 6 and all(not row['open'] for row in blend['visibility'])
    for filename,digest in route['foundry_inputs'].items():
        assert panels.digest(Path(filename)) == digest
    folder = data_folder(DATA.parent)
    key = Path('SOLAR/DOCKABLE/manufacturing_platform_cargo.cmp')
    target = folder.data_path(key)
    assert target == INSTALLED
    check_path(target,DATA)
    check_path(CMP,OUT)
    before = target.read_bytes()
    after = CMP.read_bytes()
    assert sha(before) == model['previous_sha256']
    assert sha(after) == model['sha256']
    assert panels.digest(target.with_suffix('.sur')) == SUR_HASH
    catalog = folder.data_path(CATALOG)
    snippet = SOLAR.read_bytes().strip().replace(b'\r',b'')
    original = catalog.read_bytes()
    assert original.replace(b'\r',b'').count(snippet) == 1
    receipt = dict(archetype='mplatform_cargo',path=str(target),before=sha(before),after=sha(after),
                   original=HASH,sur=SUR_HASH,shared_mat=report['shared_mat'],catalog=sha(original))
    print(json.dumps(receipt,indent=2))
    if sys.argv[1:] not in (['--apply'],['--racks','--apply']):
        return
    running = subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    assert not any(b'"'+s+b'.exe"' in running for s in (b'freelancer',b'freelancer_window',b'flserver'))
    assert target.read_bytes() == before
    try:
        folder.sync_data_file(key,after)
        assert panels.digest(target) == model['sha256']
        assert panels.digest(target.with_suffix('.sur')) == SUR_HASH
        assert catalog.read_bytes() == original
        assert panels.digest(SOURCE) == HASH and panels.digest(MAT) == report['shared_mat']
        RECEIPT.write_text(json.dumps(receipt,indent=2))
    except BaseException:
        current = target.read_bytes()
        if current != before and after.startswith(current):
            folder.sync_data_file(key,before)
            assert target.read_bytes() == before
        raise
    print('PASS: cargo CMP installed and verified, stock station, SUR, catalog and MAT unchanged')


if __name__ == '__main__':
    main()
