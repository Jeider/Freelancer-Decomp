"""Offline panel-only SUR correction for the cargo version of solar_plant_big."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

import build_solar as cargo
from solar_plant_export import ROOT,DATA,mesh,sha,read_cmp,save
from depot_terminal_dt16_cmp import sur_check
import solar_plant_collision as collision

sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env

WORK = ROOT/'out/stations/tool_cache/solar_panel_physics'
OUT = cargo.OUT/'panel_physics'


def native_test(before,after):
    compiler,env = compiler_env()
    env['PATH'] = str(DATA.parent/'bin')+';'+env['PATH']
    env['LIB'] = str(ROOT/'bin')+';'+env['LIB']
    env['INCLUDE'] = str(ROOT/'src/include')+';'+str(ROOT/'src/Common')+';'+env['INCLUDE']
    (WORK/'check_dacom.ini').write_text(
        '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(DATA.parent/'bin')+'\\\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n'
        '[System]\n[Engine]\nHardpoint\nAnimation\n')
    source = Path(__file__).with_suffix('.cpp')
    args = [compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc',
            '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',source,
            '/Fecheck.exe','/link','Common.lib','DALib.lib','dacom.lib']
    subprocess.run(args,cwd=WORK,env=env,check=True)
    for name,folder in [('before',before),('after',after)]:
        result = subprocess.run([WORK/'check.exe',folder,name],cwd=WORK,env=env,
                                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        (OUT/(name+'.log')).write_bytes(result.stdout)
        print(result.stdout.decode(errors='replace')[-1600:])
        result.check_returncode()


def main():
    before = cargo.OUT/cargo.MODEL
    original = before.with_suffix('.sur')
    source = json.loads((cargo.OUT/'model.json').read_text())
    assert sha(before)==source['sha256'] and sha(original)==source['sur_sha256']
    WORK.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True)
    levels,joints,flat,owners = read_cmp(before)
    panels = {mesh.crc(j['name']):j['name'] for j in joints
              if j['name'] in collision.BLADES and j['kind']=='rev'}
    assert len(panels)==4

    # Preserve the exact installed convex hulls and tree order, including door policy.
    data = original.read_bytes()
    chunks = dict(sur_check.read_sur(data))
    for pid in panels:
        assert [tag for tag,value in chunks[pid]]==[b'exts',b'surf']
        header = struct.pack('<II',pid,2)+b'exts'
        assert data.count(header)==1
        data = data.replace(header,struct.pack('<II',pid,3)+b'!fxdexts')
    target = OUT/original.name
    target.write_bytes(data)
    updated = dict(sur_check.read_sur(data))
    assert updated.keys()==chunks.keys()
    for pid,records in chunks.items():
        assert updated[pid]==([(b'!fxd',b'')]+records if pid in panels else records)
    ports = collision.verify(target,levels,joints,flat)
    rack = cargo.verify_rack(target,joints,flat,owners)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp)
        # Regression check for future exports, independently of the byte-preserving fix.
        rebuilt = folder/'rebuild.sur'
        collision.collision(rebuilt,levels[0],joints)
        collision.verify(rebuilt,levels,joints,flat)
        shutil.copyfile(before,folder/before.name)
        shutil.copyfile(target,folder/target.name)
        native_test(before.parent,folder)
    save(OUT/'report.json',dict(cmp_sha256=sha(before),before=sha(original),after=sha(target),
         separate=list(panels.values()),same_surface_payloads=True,ports=ports,rack=rack,
         native=['before.log','after.log'],common=sha(DATA.parent/'bin/Common.dll')))
    print('PASS',target,sha(target))


if __name__=='__main__':
    main()
