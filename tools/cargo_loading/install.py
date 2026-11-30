"""Install verified code and a narrow port.ini test toggle; never writes DATA or launches."""
from pathlib import Path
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

def configuration(data):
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
        b'container_mass = 100',b'capture_speed = 2',b'capture_dwell = 0.3',
        b'align_seconds = 1.2',b'snap_seconds = 0.6',b''])
    return data+newline+section

def main():
    base.idle()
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
    ini=base.safe(GAME/'port.ini',GAME)
    old[ini]=ini.read_bytes();new[ini]=configuration(old[ini])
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
        configuration_hash=base.digest(ini),game_launched=False,data_written=False)
    (OUT/'installed.json').write_text(json.dumps(manifest,indent=2)+'\n')
    manifest['cleaned_bytes']=base.cleanup()
    # The native harness object is a task-owned compiler intermediate.
    for name in ('test_native.obj','test_native.pdb'):
        path=base.safe(OUT/'native'/name,OUT/'native')
        if path.exists():manifest['cleaned_bytes']+=path.stat().st_size;path.unlink()
    (OUT/'installed.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Installed Common/Server/client and CargoLoadingTest toggle; verified; cleaned',manifest['cleaned_bytes'],'bytes')

if __name__=='__main__':main()
