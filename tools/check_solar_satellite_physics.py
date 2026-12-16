"""Exercise the satellite with real Common, EngBase and IVP outside the game."""
import argparse
import importlib.util
import json
import subprocess
import tempfile
import shutil
from pathlib import Path
from check_solar_satellite import ROOT,DATA,CACHE,ASSETS,sha,compiler_env
from build_solar_satellite import OUT

def check(directory,installed,check_build,current=False):
    compiler,env = compiler_env()
    staged = CACHE/'build/bin'
    engine = DATA.parent/'bin'
    runtime = engine if installed else staged
    env['PATH'] = str(runtime)+';'+str(engine)+';'+env['PATH']
    env['INCLUDE'] = str(ROOT/'src/include')+';'+str(ROOT/'src/Common')+';'+env['INCLUDE']
    env['LIB'] = str(directory)+';'+str(ROOT/'bin')+';'+env['LIB']
    spec = importlib.util.spec_from_file_location('route',ROOT/'tools/cargo_loading/route/build.py')
    route = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(route)
    route.BUILD = directory
    if installed:
        route.common_import_library(compiler,env,directory)
    else:
        shutil.copyfile(staged/'Common.lib',directory/'Common.lib')
    (directory/'check_dacom.ini').write_text(
        '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(DATA.parent/'bin')+'\\\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n'
        '[System]\n[Engine]\nHardpoint\nAnimation\nVMeshWire\n')
    source = ROOT/'tools/solar_satellite_physics.cpp'
    args = [compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc','/Gy',
            '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',source,
            '/Fephysics.exe','/link','/OPT:REF','Common.lib','DALib.lib','dacom.lib']
    subprocess.run(args,cwd=directory,env=env,check=True)
    root = DATA if installed else directory/'data'
    target = root/'SOLAR/MISC/ACTIVATOR'
    if current:
        configs = [DATA/'SOLAR/solararch.ini',DATA/'EQUIPMENT/select_equip.ini','--current']
    else:
        configs = [OUT/'solararch.ini',OUT/'select_equip.ini']
    if installed and not current:
        receipt = json.loads((OUT/'installation.json').read_text())
        for path,value in receipt['preserved_models'].items():
            assert sha(Path(path))==value,path
        for path,record in receipt['targets'].items():
            if check_build or Path(path).is_relative_to(DATA):
                assert sha(Path(path))==record['after'],path
        for path in (DATA/'SOLAR/solararch.ini',DATA/'EQUIPMENT/select_equip.ini'):
            text = path.read_text(encoding='latin1')
            assert text.count((OUT/path.name).read_text().strip())==1
        print('PASS original pair preserved, big generator and both starter variants installed')
    elif not installed:
        target.mkdir(parents=True)
        for file in ASSETS.iterdir():
            if file.suffix in ('.cmp','.sur'):
                shutil.copyfile(file,target/file.name)
    result = subprocess.run([directory/'physics.exe',root,*configs],
                            cwd=directory,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
    print(result.stdout.decode(errors='replace'))
    result.check_returncode()
    files = [runtime/'Common.dll',*sorted(target.glob('*.cmp')),*sorted(target.glob('*.sur'))]
    log = OUT.parent/'integration_08/installed_physics.log' if current else OUT/('installed_physics.log' if installed else 'physics.log')
    log.parent.mkdir(exist_ok=True)
    log.write_bytes(''.join(f'{p.name} {sha(p)}\n' for p in files).encode()+result.stdout)

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--installed',action='store_true',help='check the complete installation receipt')
    mode.add_argument('--installed-data',action='store_true',help='check DATA after independent game rebuilds')
    mode.add_argument('--current',action='store_true',help='test current starter definitions and live generator mounts')
    args = parser.parse_args()
    CACHE.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        check(Path(tmp),args.installed or args.installed_data or args.current,args.installed,args.current)
