"""Install the three-vehicle yard after the user's Pythonlancer compilation."""
from pathlib import Path
import argparse
import json
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading'
GAME=Path('D:/Games/FL_MOD')
sys.path.insert(0,str(ROOT/'tools/cargo_loading'))
from install_transports import section_key
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT,base.BUILD=OUT,OUT/'build'
sys.path.insert(0,str(GAME/'Assets/Pythonlancer'))
from tools.data_folder import DataFolder


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    manifest=json.loads((OUT/'prepared.json').read_text())
    native=json.loads((OUT/'native_checked.json').read_text())
    for key,file in [('checks','checks.json'),('prebuild','prebuild.json')]:
        assert base.digest(OUT/file)==manifest[key],file
    assert native['status']=='passed'
    assert native['inputs'][str(OUT/'build/bin/Common.dll')]==manifest['files']['Common.dll']['after']
    for path,value in {**manifest['sources'],**native['inputs']}.items():
        assert base.digest(Path(path))==value,'Checked input changed: '+path
    for name,value in manifest['dependencies'].items():
        assert base.digest(GAME/'bin'/name)==value,'Dependency changed: '+name
    shiparch=GAME/'DATA/SHIPS/shiparch.ini'
    loadouts=GAME/'DATA/SHIPS/loadout_msn.ini'
    assert 'nickname = ge_train_test_player' in shiparch.read_text(), 'Compile Pythonlancer: test locomotive is missing'
    assert 'boarding_trailer = ge_train_wagons' in shiparch.read_text()
    assert shiparch.read_text().count('cargo_mount = HpCargo')>=6
    assert shiparch.read_text().count(', 0, -1, 0')>=6,'Compile corrected underside mounts'
    ships=re.split(r'(?m)(?=^\[Ship\])',shiparch.read_text())
    for name,count in (('ge_transport_player',2),('ge_large_transport_player',4)):
        block=next(s for s in ships if re.search(r'(?m)^nickname\s*=\s*'+name+r'\s*$',s))
        block=block.split('[CollisionGroup]')[0]
        assert re.search(r'(?m)^num_exhaust_nozzles\s*=\s*3\s*$',block), 'Compile Pythonlancer: three transport nozzles'
        for index in range(1,count+1):
            assert f'cargo_mount = HpCargo{index:02}, 0, -1, 0, 18' in block, 'Compile Pythonlancer: lowered cargo approach'
    assert 'nickname = ge_train_test_player' in loadouts.read_text(), 'Compile Pythonlancer: test loadout is missing'
    untouched={str(p):base.digest(p) for p in (shiparch,loadouts,GAME/'DATA/EQUIPMENT/misc_equip.ini')}
    old,new={},{}
    for name,values in manifest['files'].items():
        dst=base.safe(GAME/'bin'/name,GAME);src=OUT/'build/bin'/name
        assert base.digest(dst)==values['before'] and base.digest(src)==values['after'],name
        old[dst]=dst.read_bytes();new[dst]=src.read_bytes()
    solar=base.safe(GAME/'DATA/SOLAR/cargo_transports.ini',GAME)
    old[solar]=solar.read_bytes();new[solar]=(OUT/'transports/DATA/SOLAR/cargo_transports.ini').read_bytes()
    config=base.safe(GAME/'bin/nomad_legacy_engine.ini',GAME)
    old[config]=config.read_bytes()
    new[config]=section_key(section_key(old[config],b'CargoLoadingTest',b'enabled',b'1'),b'CargoLoadingTest',b'vehicle',b'all')
    print('Verified 10-file update: runtime, parked archetypes and all three test vehicles')
    if not args.apply:return
    base.idle()
    assert all(p.read_bytes()==v for p,v in old.items()),'Installation target changed'
    folder=DataFolder(root=GAME);written=[]
    def write(p,data):
        if p==solar:folder.sync_data_file('SOLAR/cargo_transports.ini',data)
        else:p.write_bytes(data)
    try:
        for p,data in new.items():written.append(p);write(p,data)
        for p,data in new.items():assert p.read_bytes()==data,str(p)
        for p,value in untouched.items():assert base.digest(Path(p))==value,p
        base.verify_resource(GAME/'bin/freelancer.exe')
    except BaseException:
        for p in reversed(written):write(p,old[p])
        raise
    report=dict(installed=True,files={str(p):base.digest(p) for p in new},unchanged=untouched,
        game_launched=False,pythonlancer_run=False,vehicle='all',native_validation=native)
    record=OUT/'transports/yard_installed.json'
    record.write_text(json.dumps(report,indent=2)+'\n')
    old.clear();new.clear()
    report['cleaned_bytes']=base.cleanup()
    # Only task-owned compiler outputs and the failed earlier diagnostic harness.
    for directory in (OUT/'bottom_check',OUT/'native',OUT/'miner_cargo/reputation'):
        for p in directory.rglob('*'):
            p=base.safe(p,OUT)
            if p.is_file() and p.suffix.lower() in ('.dll','.pdb','.exe','.obj','.lib','.exp','.cmp','.sur','.3db'):
                size=p.stat().st_size;stamp=p.stat().st_mtime_ns
                assert p.stat().st_mtime_ns==stamp
                p.unlink();report['cleaned_bytes']+=size
    record.write_text(json.dumps(report,indent=2)+'\n')
    print('Installed, verified and cleaned:',report['cleaned_bytes'],'bytes')


if __name__=='__main__':main()
