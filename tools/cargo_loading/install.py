"""Install verified code and a narrow nomad_legacy_engine.ini test toggle; never writes DATA or launches."""
from pathlib import Path
import argparse
import json
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading'
BUILD=OUT/'build'
GAME=Path('D:/Games/FL_MOD/bin')
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT,base.BUILD=OUT,BUILD

def configuration(data, delivery=False):
    if delivery and not re.search(rb'(?im)^\[CargoDeliveryTest\]',data):
        newline=b'\r\n' if b'\r\n' in data else b'\n'
        section=(ROOT/'tools/cargo_loading/delivery.ini').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',newline)
        data+=newline+section
    newline=b'\r\n' if b'\r\n' in data else b'\n'
    pattern=rb'(?im)^\[CargoLoadingTest\][^\r\n]*\r?\n(?:(?!\[).*(?:\r?\n|$))*'
    found=re.search(pattern,data)
    if found:
        section=found.group()
        if re.search(rb'(?im)^\s*enabled\s*=',section):
            section=re.sub(rb'(?im)^(\s*enabled\s*=)[^\r\n]*',rb'\g<1> 1',section)
        else:section+=(b'' if section.endswith(b'\n') else newline)+b'enabled = 1'+newline
        return data[:found.start()]+section+data[found.end():]
    section=newline.join([b'[CargoLoadingTest]',b'enabled = 1',b'rim_clearance = 3',
        b'container_mass = 100',
        b'align_seconds = 1.2',b'snap_seconds = 0.6',b''])
    return data+newline+section

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--delivery',action='store_true',help='Install the prepared rear-intake test and localized resources')
    parser.add_argument('--code-only',action='store_true',help='Preserve nomad_legacy_engine.ini and install only verified binaries and symbols')
    parser.add_argument('--test-stand',action='store_true',help='Explicitly enable the preserved cargo test stand')
    args=parser.parse_args()
    if args.code_only and (args.delivery or args.test_stand):parser.error('--code-only cannot enable test stands')
    base.idle()
    # A successful code build does not prove that the configured text DLLs are current.
    from route.resources import verify_installed
    verify_installed()
    manifest=json.loads((OUT/'prepared.json').read_text())
    assert base.digest(OUT/'checks.json')==manifest['checks']
    assert base.digest(OUT/'prebuild.json')==manifest['prebuild']
    native=json.loads((OUT/'native_checked.json').read_text())
    assert base.digest(OUT/'native_checked.json')==manifest['native_checks']
    assert native['status']=='passed'
    for path,value in {**manifest['sources'],**native['inputs']}.items():
        assert base.digest(Path(path))==value,'Changed checked input: '+path
    for name,value in manifest['dependencies'].items():
        assert base.digest(GAME/name)==value,'Changed dependency: '+name
    old,new={},{}
    for name,values in manifest['files'].items():
        destination=base.safe(GAME/name,GAME);source=base.safe(BUILD/'bin'/name,BUILD)
        assert base.digest(destination)==values['before'],'Installed binary changed: '+name
        assert base.digest(source)==values['after'],'Staged binary changed: '+name
        old[destination]=destination.read_bytes();new[destination]=source.read_bytes()
    ini=base.safe(GAME/'nomad_legacy_engine.ini',GAME)
    if args.delivery or args.test_stand:
        old[ini]=ini.read_bytes();new[ini]=configuration(old[ini],args.delivery)
    resources=None
    if args.delivery:
        resources=json.loads((OUT/'delivery/resources/manifest.json').read_text())
        for relative,values in resources['files'].items():
            destination=base.safe(GAME.parent/relative,GAME.parent)
            source=base.safe(Path(values['staged']),OUT/'delivery/resources')
            assert base.digest(destination)==values['before'],'Resource source changed: '+str(destination)
            assert base.digest(source)==values['after'],'Staged resource changed: '+str(source)
            old[destination]=destination.read_bytes();new[destination]=source.read_bytes()
    written=[];base.idle()
    assert all(path.read_bytes()==data for path,data in old.items()),'Installation targets changed'
    try:
        for path,data in new.items():written.append(path);path.write_bytes(data)
        for path,data in new.items():assert path.read_bytes()==data,'Installed bytes differ: '+str(path)
        base.verify_resource(GAME/'freelancer.exe')
    except BaseException:
        for path in reversed(written):path.write_bytes(old[path])
        raise
    old.clear()
    manifest.update(installed=True,native_validation=native,configuration=str(ini),
        configuration_hash=base.digest(ini),game_launched=False,data_written=False,delivery_resources=resources)
    (OUT/'installed.json').write_text(json.dumps(manifest,indent=2)+'\n')
    manifest['cleaned_bytes']=base.cleanup()
    # The native harness object is a task-owned compiler intermediate.
    for name in ('test_native.obj','test_native.pdb'):
        path=base.safe(OUT/'native'/name,OUT/'native')
        if path.exists():manifest['cleaned_bytes']+=path.stat().st_size;path.unlink()
    if resources:
        for values in resources['files'].values():
            path=base.safe(Path(values['staged']),OUT/'delivery/resources')
            if path.suffix.lower()=='.dll':manifest['cleaned_bytes']+=path.stat().st_size;path.unlink()
    (OUT/'installed.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Installed verified game modules; nomad_legacy_engine.ini '+('updated' if args.delivery or args.test_stand else 'preserved')+'; cleaned',manifest['cleaned_bytes'],'bytes')

if __name__=='__main__':main()
