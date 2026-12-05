"""Exercise the production rear intake with the server-world boundary replaced."""
from pathlib import Path
import configparser
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading/delivery'
DATA=Path('D:/Games/FL_MOD/DATA')
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    config=configparser.ConfigParser();config.read(ROOT/'tools/cargo_loading/delivery.ini')
    sys.path.insert(0,str(ROOT/'tools/train_courier'))
    from export import sections,one
    commodities=DATA/'EQUIPMENT/GENERATED/comm_equip.ini'
    shells=DATA/'EQUIPMENT/comm_equip.ini'
    shiparch=DATA/'SHIPS/shiparch.ini'
    loadouts=DATA/'SHIPS/loadout_msn.ini'
    supply=config['CargoDeliveryTest']
    goods={one(s,'nickname'):s for k,s in sections(commodities) if k=='commodity'}
    for i in range(1,5):
        good=goods[supply[f'commodity_{i}']]
        assert int(one(good,'units_per_container'))==int(supply['units_per_container'])
    assert supply['shell'] in {one(s,'nickname') for k,s in sections(shells) if k=='cargopod'}
    carrier=next(s for k,s in sections(shiparch) if k=='ship' and one(s,'nickname')==supply['carrier'])
    assert len(carrier['cargo_mount'])==4
    loadout=next(s for k,s in sections(loadouts) if k=='loadout' and one(s,'nickname')==one(carrier,'boarding_loadout'))
    mounts={value.split(',')[0].strip().lower() for value in carrier['cargo_mount']}
    assert all(not mounts.intersection(part.strip().lower() for part in value.split(',')[1:]) for value in loadout['equip'])
    inputs={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in (commodities,shells,shiparch,loadouts)}
    source='#include "'+(ROOT/'tools/cargo_loading/delivery_fixture.h').as_posix()+'"\n'
    source+='struct Setup {Setup() {\n'
    for key,value in config['CargoDeliveryTest'].items():
        source+=f'config[{json.dumps(key)}]={json.dumps(value)};\n'
    source+='}} setup;\n'
    source+='#include "'+(ROOT/'src/Server/cargo_delivery.inl').as_posix()+'"\n'
    source+=(ROOT/'tools/cargo_loading/test_delivery.cpp').read_text()
    compiler,env=compiler_env()
    with tempfile.TemporaryDirectory(dir=OUT,prefix='check_') as folder:
        test=Path(folder)/'delivery.cpp';test.write_text(source)
        compile=[str(compiler/'cl.exe'),'/nologo','/std:c++17','/EHsc','/W4','/WX','/D_CRT_SECURE_NO_WARNINGS',
                 '/I'+str(ROOT/'src/Common'),str(test),'/Fe:delivery.exe']
        for name,cmd in [('compile',compile),('run',[str(Path(folder)/'delivery.exe')])]:
            result=subprocess.run(cmd,cwd=folder,env=env,capture_output=True)
            (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
    (OUT/'checked.json').write_text(json.dumps(dict(status='passed',inputs=inputs,
        scope='Actual seed data; production Hail permissions, one operator with two concurrent bays, next-pickup fallthrough, rejected-cargo carrier routing, water/consumer receipts, two owners, cancellation and reset. World lookup, physics and destroy mocked; native geometry checked separately.'),indent=2)+'\n')
    print('PASS: Hail quotas, autonomous intake, one/two operators, next pickup, rejected carrier return and water/consumer receipts',flush=True)


if __name__=='__main__':main()
