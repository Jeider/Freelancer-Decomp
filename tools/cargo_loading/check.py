"""Offline loading policy tests and native x86 compilation. Never starts the game."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading'
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
SOURCES=('src/Common/common_cargo_loading.cpp','src/Common/cargo_loading_math.h',
         'src/Common/common_archetype_ships.cpp',
         'src/Common/cargo_loading_native.h','src/include/cargo_loading.h','src/include/cargo_loading_bridge.h',
         'src/Common/common_cloot.cpp','src/Common/common_cetractor.cpp','src/Common/common_tractor_magnet.cpp',
         'src/Common/common_cequip.cpp','src/include/common_cequip.h',
         'src/Common/common_train.cpp','src/Common/common_train.h','src/Common/common_csimple.cpp',
         'src/Server/server_cargo_loading.cpp','src/Server/server_loot.cpp',
         'src/Server/server_train_yard.cpp',
         'src/Server/server_cargo_loading.h','src/Server/cargo_transport.inl',
         'src/Server/cargo_delivery.inl','tools/cargo_loading/delivery.ini',
         'src/Server/player_ship_transfer.inl','src/Server/ship_cache.cpp',
         'src/include/player_ship_transfer.h','src/include/cargo_loading_ids.h',
         'src/Content/TrainCourier.cpp','src/Content/DockQueues.cpp','src/freelancer/Client/player_train.cpp',
         'src/freelancer/Client/hud_maneuvers.cpp',
         'src/freelancer/Client/player_spawn.cpp','src/freelancer/Client/space_camera.cpp',
         'src/freelancer/Client/space_camera.h','src/freelancer/Client/client_gameobj.cpp',
         'src/freelancer/Client/player_cargo_loading.cpp','src/freelancer/Client/player_cargo_loading.h',
         'src/freelancer/Client/space_state.cpp','tools/cargo_loading/test_math.cpp','tools/cargo_loading/check.py',
         'tools/cargo_loading/install.py','tools/cargo_loading/check_transport.py',
         'tools/cargo_loading/transport_fixture.h','tools/cargo_loading/test_transport.cpp')
SOURCES+=('tools/cargo_loading/camera_fixture.h','tools/cargo_loading/test_camera.cpp')
SOURCES+=('tools/cargo_loading/test_transfer_equipment.cpp',)
SOURCES+=('src/Common/cargo_avoidance.h','tools/cargo_loading/test_avoidance.cpp')
SOURCES+=('tools/cargo_loading/spawn_fixture.h','tools/cargo_loading/test_spawn.cpp')
SOURCES+=('src/freelancer/Client/space_scene_obj_draw.cpp','tools/cargo_loading/check_surface.py',
          'tools/cargo_loading/surface_fixture.h','tools/cargo_loading/test_surface.cpp')
SOURCES+=('tools/cargo_loading/check_delivery.py','tools/cargo_loading/delivery_fixture.h',
          'tools/cargo_loading/test_delivery.cpp','tools/cargo_loading/prepare_delivery.py')
SOURCES+=('src/freelancer/Client/hud_target_panel.cpp','src/freelancer/Client/hud_cargo_actions.inl')
SOURCES+=('src/freelancer/Client/hud_contact_list.cpp','src/freelancer/Client/player_train.h',
          'src/Common/common_behaviormanager.cpp','src/Content/RpgSpace.cpp',
          'tools/cargo_loading/boarding_fixture.h','tools/cargo_loading/test_boarding.cpp')

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/cargo_loading/check_delivery.py')],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/cargo_loading/check_surface.py')],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/cargo_loading/check_transport.py')],cwd=ROOT,check=True)
    before={str(ROOT/p):hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCES}
    before.update(json.loads((OUT/'delivery/checked.json').read_text())['inputs'])
    spec=importlib.util.spec_from_file_location('cargo_install_config',ROOT/'tools/cargo_loading/install.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    raw=b'[Other]\r\nmagnet_offset = 12, 34, -567\r\n'
    configured=module.configuration(raw)
    assert configured.startswith(raw) and module.configuration(configured)==configured
    raw=b'[Other]\nkeep=7\n[CargoLoadingTest]\ncapture_speed = 4'
    assert module.configuration(raw)==raw+b'\nenabled = 1\n'
    raw=b'[CargoLoadingTest]\nenabled = 0\ncontainer_mass = 350\n[Other]\nkeep=7\n'
    assert module.configuration(raw)==raw.replace(b'enabled = 0',b'enabled = 1')
    delivery=module.configuration(raw,True)
    assert module.configuration(delivery,True)==delivery and b'[CargoDeliveryTest]' in delivery
    custom=delivery.replace(b'travel_seconds = 5',b'travel_seconds = 8')
    assert module.configuration(custom,True)==custom
    print('PASS: isolated config update, custom settings, newline handling, idempotence',flush=True)
    compiler,env=compiler_env()
    flags=['WIN32','_MBCS','FREELANCER_RPG_WORLD','FREELANCER_PLAYER_FLIGHT_ACTIONS','FREELANCER_FLSHARP',
           'FREELANCER_PARTICLE_FX','FREELANCER_PRECISE_RENDER','FREELANCER_LANGUAGE','FREELANCER_MOD_PLUGINS',
           'FREELANCER_EQUIPMENT_SLOTS','FREELANCER_PLAYER_AUTO_TURRETS','FREELANCER_ADOXA','FREELANCER_DBG_OPTIONS',
           'FREELANCER_FLPLUSPLUS','FREELANCER_JFLP','FREELANCER_HUD_INVENTORY_VIEW','FREELANCER_HUD_STATUS_VIEW',
           'FREELANCER_HUD_TARGET_VIEW','FREELANCER_WALK_MODE','FREELANCER_RP9','FREELANCER_WIDESCREEN_SUPPORT',
           'FREELANCER_ENABLE_TICK_PROFILE=0']
    args=[str(compiler/'cl.exe'),'/nologo','/std:c++17','/EHsc','/MD','/arch:IA32',
          '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',
          *('/I'+str(ROOT/p) for p in ['src/include','src/Common','src/Server','src/Content','src/IMEUI','src/freelancer/Client'])]
    with tempfile.TemporaryDirectory(prefix='checks_',dir=OUT) as temp:
        def run(name,command):
            result=subprocess.run(command,cwd=temp,env=env,capture_output=True)
            (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
            print('PASS:',name,flush=True)
        run('math_compile',args+['/W4','/WX',str(ROOT/'tools/cargo_loading/test_math.cpp'),'/Fe:test.exe'])
        run('math',[str(Path(temp)/'test.exe')])
        run('avoidance_compile',args+['/W4','/WX',str(ROOT/'tools/cargo_loading/test_avoidance.cpp'),'/Fe:avoidance.exe'])
        run('avoidance',[str(Path(temp)/'avoidance.exe')])
        for file in SOURCES:
            if not file.startswith('src/') or not file.endswith('.cpp'):continue
            export='COMMON_EXPORTS' if '/Common/' in file else 'SERVER_EXPORTS' if '/Server/' in file else 'CONTENT_EXPORTS' if '/Content/' in file else 'FREELANCER_EXPORTS'
            run(Path(file).stem,args+['/Zs','/D'+export,*('/D'+d for d in flags),str(ROOT/file)])
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in before.items())
    (OUT/'checks.json').write_text(json.dumps(dict(status='passed',inputs=before),indent=2)+'\n')

if __name__=='__main__':main()
