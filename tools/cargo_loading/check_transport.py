"""Execute the production transport transfer and inventory merge with world boundaries mocked."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/cargo_loading/transports'
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


def function(source,name):
    start=source.index(name+'(')
    start=source.rfind('\n',0,start)+1
    opening=source.index('{',start)
    depth=1;end=opening+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}')
        end+=1
    return source[start:end]+'\n'


def check_equipment(compiler, env, work, *args):
    cache = (ROOT / 'src/Server/ship_cache.cpp').read_text()
    transfer = (ROOT / 'src/Server/player_ship_transfer.inl').read_text()
    names = ('ValidName', 'CopyName', 'FindById', 'HexNibble', 'HexDecode', 'ShipCache_TryRead')
    source = ''.join(function(cache, name) for name in names)
    source += function(transfer, 'PrepareTransferEquipment')
    (work / 'transfer_equipment.inc').write_text(source)
    command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
               '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
               '/I' + str(ROOT / 'src/include'), '/I' + str(work),
               str(Path(__file__).with_name('test_transfer_equipment.cpp').resolve()),
               '/Fe:equipment.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'dacom.lib']
    env = dict(env, PATH='D:/Games/FL_MOD/bin' + os.pathsep + env['PATH'])
    subprocess.run(command, cwd=work, env=env, check=True)
    subprocess.run([str(work / 'equipment.exe'), *args], cwd=work, env=env, check=True)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    transport=(ROOT/'src/Server/cargo_transport.inl').read_text()
    server=(ROOT/'src/Server/server_cargo_loading.cpp').read_text()
    source='#include "'+str(ROOT/'tools/cargo_loading/transport_fixture.h').replace('\\','/')+'"\n'
    for name in ('transportCargo','parkedEquipment','snapshotTransport','boardingTransport','vehicleEquipmentId','canLeaveTransport','leaveTransport'):
        source+=function(transport,name)
    source+=function(server,'transferVehicle')
    source+=function(server,'CargoLoadingTrailer')
    source+=function(server,'CargoLoadingShipTransfer')
    source+=function((ROOT/'src/Server/server_train_yard.cpp').read_text(),'TrainYardBridge')
    source+=(ROOT/'tools/cargo_loading/test_transport.cpp').read_text()
    compiler,env=compiler_env()
    with tempfile.TemporaryDirectory(dir=OUT,prefix='checks_') as folder:
        test=Path(folder)/'transport.cpp';test.write_text(source)
        command=[str(compiler/'cl.exe'),'/nologo','/std:c++17','/EHsc','/W4','/WX',str(test),'/Fe:transport.exe']
        for name,cmd in [('compile',command),('run',[str(Path(folder)/'transport.exe')])]:
            result=subprocess.run(cmd,cwd=folder,env=env,capture_output=True)
            (OUT/('transfer_'+name+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
        camera=(ROOT/'src/freelancer/Client/space_camera.cpp').read_text()
        source='#include "'+str(ROOT/'tools/cargo_loading/camera_fixture.h').replace('\\','/')+'"\n'
        source+=function(camera,'PlayerRequiresExternalCamera')
        source+=function(camera,'GetDockingCameraTransform')
        source+=(ROOT/'tools/cargo_loading/test_camera.cpp').read_text()
        test.write_text(source)
        for name,cmd in [('camera_compile',command),('camera_run',[str(Path(folder)/'transport.exe')])]:
            result=subprocess.run(cmd,cwd=folder,env=env,capture_output=True)
            (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
        source='#include "'+str(ROOT/'tools/cargo_loading/boarding_fixture.h').replace('\\','/')+'"\n'
        transfer=(ROOT/'src/Server/player_ship_transfer.inl').read_text()
        source+=function(transfer,'SpaceTransferBoardRange')
        source+=function(transfer,'PlaceCargoExit')
        common=(ROOT/'src/Common/common_cargo_loading.cpp').read_text()
        source+='namespace CargoLoading {\n'+function(common,'IsTransport')+function(common,'exitHullOverlaps')+'}\n'
        behavior=(ROOT/'src/Common/common_behaviormanager.cpp').read_text()
        source+=function(behavior,'IsRestrictedTransportManeuver')
        source+=function(behavior,'IsTransportPassage')
        source+=function(behavior,'IBehaviorManager::external_player_evaluate')
        source+=function(behavior,'IBehaviorManager::set_current_directive')
        source+=(ROOT/'tools/cargo_loading/test_boarding.cpp').read_text()
        test.write_text(source)
        for name,cmd in [('boarding_compile',command),('boarding_run',[str(Path(folder)/'transport.exe')])]:
            result=subprocess.run(cmd,cwd=folder,env=env,capture_output=True)
            (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
        source='#include "'+str(ROOT/'tools/cargo_loading/spawn_fixture.h').replace('\\','/')+'"\n'
        source+=function(transport,'transportCargo')
        source+=function(transport,'parkedEquipment')
        source+=function(transport,'parkTransport')
        source+=function(transport,'prepareTransport')
        source+=(ROOT/'tools/cargo_loading/test_spawn.cpp').read_text()
        test.write_text(source)
        command.insert(1,'/I'+str(ROOT/'src/Common'))
        for name,cmd in [('spawn_compile',command),('spawn_run',[str(Path(folder)/'transport.exe')])]:
            result=subprocess.run(cmd,cwd=folder,env=env,capture_output=True)
            (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
            if result.returncode:print((result.stdout+result.stderr).decode(errors='replace'));result.check_returncode()
        check_equipment(compiler, env, Path(folder))
    (OUT/'transfer_checked.json').write_text(json.dumps(dict(status='passed',scope='Production transfer, cached equipment IDs, cargo/equipment merge, ownership, retry and travel restrictions; world/UI mocked'),indent=2)+'\n')
    print('PASS: transport transfer, cargo merge, autosave yard reuse, camera, boarding radius, F3 trade lanes and dock/formation restrictions')


if __name__=='__main__':main()
