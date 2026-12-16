"""Validate staged Common against actual installed train assets using a headless harness."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading'
BUILD=OUT/'build'
GAME=Path('D:/Games/FL_MOD')
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=GAME/'DATA')
    parser.add_argument('--build-dir',type=Path,default=BUILD)
    parser.add_argument('--transport-data',type=Path,default=OUT/'transports/DATA')
    options=parser.parse_args()
    data=options.data.resolve()
    build=options.build_dir.resolve()
    compiler,env=compiler_env();env['PATH']=str(GAME/'bin')+';'+env['PATH']
    work=OUT/'native';work.mkdir(parents=True,exist_ok=True)
    (work/'check_dacom.ini').write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(GAME/'bin')+'\\\n[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n[System]\n[Engine]\nHardpoint\nAnimation\n')
    exe=build/'bin/cargo_loading_check.exe'
    args=[str(compiler/'cl.exe'),'/nologo','/std:c++17','/EHsc','/MD','/O2',
          '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'src/Common'),
          str(ROOT/'tools/cargo_loading/test_native.cpp'),'/Fe:'+str(exe),'/Fo:'+str(work/'test_native.obj'),
          '/link','/LIBPATH:'+str(build/'bin'),'/LIBPATH:'+str(ROOT/'bin'),'Common.lib','DALib.lib','dacom.lib']
    staged=options.transport_data.resolve()
    assert (staged/'SHIPS/UTILITY/CARGO_TRANSPORTS/ge_transport_player.cmp').is_file(), 'Prepare transport assets first'
    # Keep the test's dependency overlay separate from the ship package. Changing
    # DALib's root invalidates the old cached container, so it must exist here too.
    transport_data=work/'transport_data'
    for name in ('ge_transport_player','ge_large_transport_player'):
        for suffix in ('.cmp','.sur'):
            relative=Path('SHIPS/UTILITY/CARGO_TRANSPORTS')/(name+suffix)
            target=transport_data/relative;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(staged/relative,target)
    for suffix in ('.3db','.sur'):
        relative=Path('Equipment/models/commodities/crates_old')/('pod_rawmats'+suffix)
        target=transport_data/relative;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(data/relative,target)
    for name,cmd in [('compile',args),('run',[str(exe),str(data),str(transport_data)])]:
        result=subprocess.run(cmd,cwd=work,env=env,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        (work/(name+'.log')).write_bytes(result.stdout+result.stderr)
        text=(result.stdout+result.stderr).decode('utf-8',errors='replace');print(text,flush=True)
        result.check_returncode()
    inputs=[build/'bin/Common.dll',ROOT/'tools/cargo_loading/test_native.cpp',Path(__file__),data/'EQUIPMENT/comm_equip.ini',
            data/'SOLAR/loadouts.ini',data/'SOLAR/solararch.ini',data/'UNIVERSE/SYSTEMS_MOD/KU_TAGAKI/ku_tgk.ini',
            data/'EQUIPMENT/GENERATED/comm_equip.ini']
    inputs += [ROOT/'src/include/cargo_route_state.h', ROOT/'src/include/cargo_route_save.h']
    inputs.extend(p for p in (transport_data/'SHIPS/UTILITY/CARGO_TRANSPORTS').iterdir() if p.suffix in ('.cmp','.sur'))
    for prefix in ('SHIPS/UTILITY/FREIGHT_TRAIN/train_wagons','SHIPS/UTILITY/FREIGHT_TRAIN/train_locomotive',
                   'SOLAR/asteroids_mod/ku_tgk/ku_tgk_xast_gen','Equipment/models/commodities/crates_old/pod_rawmats',
                   'SOLAR/DOCKABLE/gas_miner_b_lod','SHIPS/UTILITY/MINING/mining_with_panels',
                   'SOLAR/DOCKABLE/manufacturing_platform_lod','Equipment/models/commodities/crates_old/pod_transparts',
                   'Equipment/models/commodities/crates_old/pod_refinedmats',
                   'SOLAR/ASTEROIDS/MODELS/ast_beryl_30'):
        inputs.extend(data/(prefix+e) for e in ('.cmp','.3db','.sur') if (data/(prefix+e)).exists())
    (OUT/'native_checked.json').write_text(json.dumps(dict(status='passed',inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}),indent=2)+'\n')

if __name__=='__main__':main()
