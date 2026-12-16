"""Standalone EngBase and SUR checks, no game executable."""
from pathlib import Path
import json
import importlib.util
import subprocess
import sys
import tempfile
import numpy as np
from build_platform_intake import CMP, SOURCE, OUT, DATA, DRUM, panels, HASH, SUR_HASH
from build_asf_hq import compiler_env

ROOT = panels.ROOT
BIN = DATA.parent/'bin'
SOLAR = Path(__file__).parent/'route/mplatform_cargo.ini'


def data_folder(root):
    source = DATA.parent/'Assets/Pythonlancer/tools/data_folder.py'
    spec = importlib.util.spec_from_file_location('data_folder',source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DataFolder(root=root)


def run(path, installed=False, out=OUT):
    model = json.loads((out/'model.json').read_text())
    review = json.loads((out/'review/scene.json').read_text())
    assert panels.digest(path) == review['model']['sha256'] == model['sha256']
    assert panels.digest(SOURCE) == HASH and panels.digest(path.with_suffix('.sur')) == SUR_HASH
    compiler, env = compiler_env()
    env['INCLUDE'] = str(ROOT/'src/include')+';'+env['INCLUDE']
    env['LIB'] = str(ROOT/'bin')+';'+env['LIB']
    env['PATH'] = str(BIN)+';'+env['PATH']
    with tempfile.TemporaryDirectory(dir=out) as directory:
        build = Path(directory)
        env['TMP'] = env['TEMP'] = directory
        cfg = build/'dacom.ini'
        cfg.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(BIN)+'\\\n'
                       '[Libraries]\nReadFile.dll\nx86math.dll\n'+str(BIN/'EngBase.dll')+'\n'
                       +str(BIN/'RendComp.dll')+'\n[Engine]\nAnimation\nHardpoint\nVMeshWire\n')

        def invoke(*args):
            result = subprocess.run(args,cwd=build,env=env,capture_output=True,timeout=60)
            if result.returncode:
                print((result.stdout+result.stderr).decode(errors='replace')[-800:])
                result.check_returncode()
            return result.stdout.decode(errors='replace')

        for exe,source in [('play',Path(__file__).with_name('platform_intake_native.cpp')),
                           ('wire',ROOT/'tools/procedural_ships/check_depot_terminal_native.cpp')]:
            invoke(compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc',source,
                   '/Fe'+exe+'.exe','/link','DALib.lib','dacom.lib')
        poses = []
        root = []
        for cmp in (SOURCE,path):
            rows = []
            for name, point in review['points'].items():
                position = point['position']
                rotation = point['rotation']
                if cmp == SOURCE and name in model['moved']:
                    change = model['moved'][name]
                    position = change['before']
                    rotation = change.get('rotation_before',rotation)
                row = name+' '+' '.join(map(str, position+np.ravel(rotation).tolist()))
                if cmp == path and point['owner'] == 'Root':
                    root.append(row)
                rows.append(point['owner']+' '+row)
            expected = build/'points.txt'
            expected.write_text('\n'.join(rows)+'\n')
            log = invoke(build/'play.exe',cfg,cmp,expected)
            poses.append([s for s in log.splitlines() if s.startswith(('POSE ','SCRIPT '))])
        assert poses[0] == poses[1] and len(poses[0]) == 558
        angles = {tuple(line.split()[6:]) for line in poses[0] if DRUM in line}
        assert len(angles) > 40
        expected.write_text('\n'.join(['2','Root 0 0 0', DRUM+' '+' '.join(map(str,review['center'])),
                                       str(len(root)),*root,'2','Root 495', DRUM+' 84'])+'\n')
        wire = invoke(build/'wire.exe',cfg,path,expected)
        assert wire.count('PASS WIRE') == 2
        # The retail SUR includes double-sided individual triangles. Use
        # the station's own IVP body, not the convex-only train export check.
        from route import build as route
        route.BUILD = build
        route.common_import_library(compiler,env,build)
        env['INCLUDE'] = str(ROOT/'src/Common')+';'+env['INCLUDE']
        env['LIB'] = str(build)+';'+env['LIB']
        (build/'check_dacom.ini').write_text(
            '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(BIN)+'\\\n'
            '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n'
            '[System]\n[Engine]\nHardpoint\nAnimation\nVMeshWire\n')
        invoke(compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc','/Gy',
               '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',
               Path(__file__).with_name('platform_intake_physics.cpp'),
               '/Fephysics.exe','/link','/OPT:REF','Common.lib','DALib.lib','dacom.lib')
        root_data = DATA
        if not installed:
            stage = data_folder(build)
            for asset in (path,path.with_suffix('.sur')):
                stage.sync_data_file('SOLAR/DOCKABLE/'+asset.name,asset.read_bytes())
            root_data = build/'DATA'
        sur = invoke(build/'physics.exe',root_data,SOLAR)
        print(sur)
        result = dict(cmp=str(path), sha256=model['sha256'], sur_sha256=SUR_HASH,
                      hp=64, identical_pose_samples=278, scripts=2, wire=[495,84],
                      engine=panels.digest(BIN/'EngBase.dll'))
        filename = 'installed_native' if installed else 'native'
        if 'HpCargo01' in model['moved']:
            from build_platform_racks import LOADOUTS, PODS
            checks = json.loads((out/'checks.json').read_text())
            assert panels.digest(LOADOUTS) == checks['loadout_sha256']
            if not installed:
                # Only the standalone harness uses this temporary model root.
                assets = [DATA/'SOLAR/asteroids_mod/ku_tgk/ku_tgk_xast_gen.3db',
                          DATA/'SHIPS/UTILITY/FREIGHT_TRAIN/train_wagons.cmp']
                assets.extend(PODS/(name+'.3db') for name in checks['pods'])
                for asset in assets:
                    for file in (asset,asset.with_suffix('.sur')):
                        stage.sync_data_file(file.relative_to(DATA),file.read_bytes())
            invoke(compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc','/Gy',
                   '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',
                   Path(__file__).with_name('test_native.cpp'),'/Feracks.exe',
                   '/link','/OPT:REF','Common.lib','DALib.lib','dacom.lib')
            runs = []
            for name in checks['loadouts']:
                log = invoke(build/'racks.exe',root_data,'--platform',name,DATA)
                assert log.count('Rib ')==8 and 'PASS: '+name+', 8 beam-tip pickups' in log
                runs.append(log)
            (out/(filename+'_racks.log')).write_text('\n'.join(runs))
            result.update(loadouts=len(runs),pickups=8*len(runs))
        (out/(filename+'.log')).write_text(wire+'\n'+sur+'\n'+'\n'.join(poses[1]))
        (out/(filename+'.json')).write_text(json.dumps(result,indent=2))
        print(result)


if __name__ == '__main__':
    if '--racks' in sys.argv:
        from build_platform_racks import CMP, OUT
    installed = '--installed' in sys.argv or not CMP.exists()
    run(SOURCE.with_name(CMP.name) if installed else CMP, installed, OUT)
