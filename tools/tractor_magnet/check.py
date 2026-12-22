"""Offline magnet regression and native x86 compilation. Never launches the game."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/tractor_magnet'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main(native_only=False):
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = [ROOT/'src'/p for p in ('Common/common_tractor_magnet.cpp', 'Common/tractor_magnet_math.h',
              'include/tractor_magnet.h', 'include/solar_animation.h', 'include/common_cequip.h', 'Common/common_cetractor.cpp',
              'IVP/ivp_physics/ivp_surface_manager.h',
              'Common/common_archetype.cpp', 'Common/common_archetype_equipment.cpp',
              'Common/common_archetypeloader.cpp', 'freelancer/Client/player_magnet.cpp',
              'freelancer/Client/player_magnet.h', 'freelancer/Client/hud_skills.cpp', 'freelancer/Client/hud_skills.h',
              'freelancer/Client/space_state.cpp', 'freelancer/Client/cli_tractor_beam.cpp',
              'freelancer/Client/cli_tractor_beam.h', 'freelancer/Client/player_magnet_controls.cpp',
              'freelancer/Client/player_magnet_controls.h', 'freelancer/Client/magnet_rotation_drag.h',
              'freelancer/Client/input_manager.cpp', 'freelancer/Client/player_behavior.cpp',
              'Common/cargo_loading_math.h', 'Common/cargo_loading_native.h', 'Common/train_joint_math.h')]
    inputs += [Path(__file__).with_name(p) for p in ('check.py', 'fixture.h', 'test.cpp', 'client_fixture.h', 'test_client.cpp',
                                                   'controls_fixture.h', 'test_controls.cpp')]
    inputs += [ROOT/'tools/hardware_skills/fixture.h', ROOT/'src/freelancer/Client/hud_tilt_math.h']
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    compiler, env = compiler_env()
    defines = ['FREELANCER_RPG_WORLD', 'FREELANCER_PLAYER_FLIGHT_ACTIONS', 'FREELANCER_FLSHARP',
               'FREELANCER_PARTICLE_FX', 'FREELANCER_PRECISE_RENDER', 'FREELANCER_LANGUAGE',
               'FREELANCER_MOD_PLUGINS', 'FREELANCER_EQUIPMENT_SLOTS', 'FREELANCER_PLAYER_AUTO_TURRETS',
               'FREELANCER_ADOXA', 'FREELANCER_DBG_OPTIONS', 'FREELANCER_FLPLUSPLUS', 'FREELANCER_JFLP',
               'FREELANCER_HUD_INVENTORY_VIEW', 'FREELANCER_HUD_STATUS_VIEW', 'FREELANCER_HUD_TARGET_VIEW',
               'FREELANCER_WALK_MODE', 'FREELANCER_RP9', 'FREELANCER_WIDESCREEN_SUPPORT',
               'FREELANCER_ENABLE_TICK_PROFILE=0', '_MBCS', 'WIN32']
    base = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
            '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', '/arch:IA32',
            *('/I'+str(ROOT/p) for p in ['src/include', 'src/Common', 'src/Content',
                                       'src/IMEUI', 'src/freelancer/Client'])]
    with tempfile.TemporaryDirectory(prefix='check_', dir=OUT) as temporary:
        checks = []
        if not native_only:
            production=(ROOT/'src/Common/common_tractor_magnet.cpp').read_text()
            source='#include "fixture.h"\n'+ '\n'.join(line for line in production.splitlines() if not line.startswith('#include "'))
            source+='\n'+Path(__file__).with_name('test.cpp').read_text()
            Path(temporary,'test.cpp').write_text(source)
            command=base+['/W4','/WX','/DCOMMON_EXPORTS','/I'+str(Path(__file__).parent),'test.cpp','/Fetest.exe']
            for name,cmd in [('regression_compile',command),('regression_run',[str(Path(temporary,'test.exe'))])]:
                result=subprocess.run(cmd,cwd=temporary,env=env,capture_output=True)
                (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
                if result.returncode:
                    print((result.stdout+result.stderr).decode(errors='replace'))
                    result.check_returncode()
                print('PASS:',name,flush=True)
                checks.append(name)
            controls=(ROOT/'src/freelancer/Client/player_magnet_controls.cpp').read_text()
            native=(ROOT/'src/Common/cargo_loading_native.h').read_text().replace('#include "common_cobject.h"','')
            Path(temporary,'cargo_native_test.h').write_text(native)
            source='#include "controls_fixture.h"\n'
            source+='\n'.join(line for line in controls.splitlines() if not line.startswith('#include "'))+'\n'
            source+=Path(__file__).with_name('test_controls.cpp').read_text()
            Path(temporary,'controls.cpp').write_text(source)
            command=base+['/W4','/WX','/I'+str(Path(__file__).parent),'/I'+temporary,'controls.cpp','/Fecontrols.exe']
            for name,cmd in [('controls_compile',command),('controls_run',[str(Path(temporary,'controls.exe'))])]:
                result=subprocess.run(cmd,cwd=temporary,env=env,capture_output=True)
                (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
                if result.returncode:
                    print((result.stdout+result.stderr).decode(errors='replace'))
                    result.check_returncode()
                print('PASS:',name,flush=True)
                checks.append(name)
            client=(ROOT/'src/freelancer/Client/player_magnet.cpp').read_text()
            source='#include "client_fixture.h"\n'
            for body in (production,client):
                source+='\n'.join(line for line in body.splitlines() if not line.startswith('#include "'))+'\n'
            source+=Path(__file__).with_name('test_client.cpp').read_text()
            Path(temporary,'client.cpp').write_text(source)
            command=base+['/W4','/WX','/DCOMMON_EXPORTS','/I'+str(Path(__file__).parent),'client.cpp','/Feclient.exe']
            for name,cmd in [('client_compile',command),('client_run',[str(Path(temporary,'client.exe'))])]:
                result=subprocess.run(cmd,cwd=temporary,env=env,capture_output=True)
                (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
                if result.returncode:
                    print((result.stdout+result.stderr).decode(errors='replace'))
                    result.check_returncode()
                print('PASS:',name,flush=True)
                checks.append(name)
        for name in ['Common/common_tractor_magnet.cpp', 'Common/common_cetractor.cpp',
                     'Common/common_archetype_equipment.cpp', 'Common/common_archetype.cpp', 'Common/common_archetypeloader.cpp',
                     'freelancer/Client/player_magnet.cpp', 'freelancer/Client/hud_skills.cpp',
                     'freelancer/Client/space_state.cpp', 'freelancer/Client/cli_tractor_beam.cpp',
                     'freelancer/Client/player_magnet_controls.cpp', 'freelancer/Client/input_manager.cpp',
                     'freelancer/Client/player_behavior.cpp']:
            export = 'COMMON_EXPORTS' if name.startswith('Common/') else 'FREELANCER_EXPORTS'
            cmd = base + ['/W3', '/Zs', '/D'+export, *('/D'+d for d in defines), str(ROOT/'src'/name)]
            result = subprocess.run(cmd, cwd=temporary, env=env, capture_output=True)
            (OUT/(Path(name).stem+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:
                print((result.stdout+result.stderr).decode(errors='replace'))
                result.check_returncode()
            print('PASS:', name, flush=True)
            checks.append(name)
    assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}, 'Inputs changed during checks'
    report='native_checks.json' if native_only else 'checks.json'
    (OUT/report).write_text(json.dumps(dict(status='passed', checks=checks, inputs=before,
        scope='Production controller/parser with physics boundary doubles; native x86 syntax; no game or visual run.'), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-only', action='store_true')
    main(parser.parse_args().native_only)
