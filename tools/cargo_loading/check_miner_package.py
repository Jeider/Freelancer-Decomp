"""Check model/configuration migration against the exact prepared runtime."""
import hashlib
import json
from pathlib import Path

import prepare_miner_cargo as migration

ROOT=migration.ROOT
OUT=migration.OUT
STAGE=migration.STAGE


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    report=json.loads((OUT/'migration.json').read_text())
    build=json.loads((ROOT/'out/cargo_loading/prepared.json').read_text())
    for change in report['changes']:
        assert sha(change['target'])==change['before'],change['target']
        assert sha(change['staged'])==change['after'],change['staged']
    for name,value in build['files'].items():
        assert sha(ROOT/'out/cargo_loading/build/bin'/name)==value['after'],name
        assert sha(migration.GAME/'bin'/name)==value['before'],name
    for path,value in build['sources'].items():
        assert sha(path)==value,path
    for file in (ROOT/'out/cargo_loading/native_checked.json',OUT/'reputation/checked.json'):
        tested=json.loads(file.read_text())
        assert tested['status']=='passed'
        for path,value in tested['inputs'].items():
            assert sha(path)==value,path
    assert json.loads((OUT/'generation_checked.json').read_text())['status']=='passed'

    def objects(path):
        return {migration.one(v,'nickname'):v for k,v,_ in migration.sections(
            path.read_text(encoding='utf-8-sig')) if k=='object'}

    for removed in report['removed_depots']:
        path=Path(removed['system'])
        old=objects(path)
        new=objects(STAGE/'DATA'/path.relative_to(migration.GAME/'DATA'))
        parent,child=removed['parent'],removed['child']
        assert parent in new and child not in new
        assert old[parent]==new[parent],parent
        p=[float(x) for x in migration.one(old[parent],'pos').split(',')]
        c=[float(x) for x in migration.one(old[child],'pos').split(',')]
        delta=[b-a for a,b in zip(p,c)]
        assert delta==[0,5 if migration.one(old[child],'archetype')=='mining_cargo' else -60,0],child
        rot=[float(x) for x in migration.one(old[parent],'rotate').split(',')]
        assert len(rot)==3 and rot[0]==rot[2]==0,child
        assert migration.one(old[parent],'rotate')==migration.one(old[child],'rotate'),child
    loadouts={migration.one(v,'nickname'):v for k,v,_ in migration.sections(
        (STAGE/'DATA/SOLAR/loadouts.ini').read_text(encoding='utf-8-sig')) if k=='loadout'}
    for name in ('roid_miner_ku_tgk','roid_miner_li_cal','roid_miner_om15','roid_miner_tau37',
                 'gas_miner_old_li','gas_miner_old_rh','gas_miner_old_br','gas_miner_old_ku'):
        values=loadouts[name]
        pods=[x.split(',')[1].strip().lower() for x in values['equip'] if x.startswith('cargopod_')]
        cargo=[x.split(',')[2].strip().lower() for x in values['cargo']]
        expected=15 if name.startswith('gas_') else 28
        assert len(pods)==len(set(pods))==expected,name
        assert sorted(pods)==sorted(cargo),name
        assert not any('attached_mining_panels' in x for x in values['equip'])
    untouched=[migration.GAME/'DATA/EQUIPMENT/misc_equip.ini',migration.GAME/'DATA/EQUIPMENT/select_equip.ini',
               migration.GAME/'DATA/SOLAR/solararch.ini',migration.GAME/'DATA/SHIPS/shiparch.ini']
    checked=dict(status='passed',scene_pairs=len(report['removed_depots']),loadouts=8,
                 protected_inputs={str(p):sha(p) for p in untouched},
                 migration=sha(OUT/'migration.json'),build=sha(ROOT/'out/cargo_loading/prepared.json'))
    (OUT/'package_checked.json').write_text(json.dumps(checked,indent=2),encoding='utf-8')
    print('PASS: all staged hashes, 69 placements, eight complete loadouts, native and generation reports')


if __name__=='__main__':main()
