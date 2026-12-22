"""Exercise the mission actions with the staged Common.dll and a local ship fixture."""
import subprocess

from build_actions import ROOT, BIN
from build_mission import GAME, compiler_env
import check_mission
import check_mission_load


def main():
    act = (ROOT / 'src/Content/MissionAct.cpp').read_text(encoding='utf-8')
    server = (ROOT / 'src/Server/server_gameobject.cpp').read_text(encoding='utf-8')
    script = (ROOT / 'src/Content/MissionScript.cpp').read_text(encoding='utf-8')
    for action in ('Cloak', 'DestroyCloak', 'PlayerCanCloak', 'RequireCloakForLaunch', 'AutoMarkMissiles'):
        assert f'{{"Act_{action}", &NewTriggerAction<Act{action}>}}' in script
    test = (ROOT / 'tools/cloak/test_actions.cpp').read_text(encoding='utf-8')
    test = test.replace('// ACT_BASE', act[act.index('Act::Act('):act.index('void ActAnimation::Parse')])
    test = test.replace('// ACT_CLOAK', act[act.index('ActCloak::ActCloak('):act.index('// Act_LockDock')])
    test = test.replace('// SERVER_CLOAK', server[server.index('SERVER_API void __cdecl pub::SpaceObj::MissionCloak'):
                                                   server.index('// IObjAffect slot 22 (+0x58)')])
    save = script[script.index('void FMissionScript::SaveMissionState('):]
    load = script[script.index('void FMissionScript::LoadMissionState('):]
    test = test.replace('// SAVE_LOCK', save[save.index('if (CECloakingDevice::PlayerControlLocked'):
                                             save.index('// 06ebabde:')])
    test = test.replace('// CLEAR_RESTRICTIONS', script[script.index('void FMissionScript::ClearEquipmentRestrictions()'):
                                                        script.index('void FMissionScript::SetPlayer(')])
    test = test.replace('// RESET_LOCK', load[load.index('ClearEquipmentRestrictions();'):
                                              load.index('bool bMissionStateSeen')])
    test = test.replace('// LOAD_LOCK', load[load.index('if (Reader->is_value("auto_mark_missiles"))'):
                                             load.index('if (Reader->is_value("att_clamp"))')])
    nav = (ROOT / 'src/freelancer/Client/nav_bar.cpp').read_text(encoding='utf-8')
    test = test.replace('// LAUNCH_CHECK', nav[nav.index('bool CheckTractorAndCloakForLaunch()'):
                                               nav.index('FNavBarButton::FNavBarButton()')])
    test = test.replace('// NAV_CHECK', nav[nav.index('bool CheckLaunchEquipment()'):
                                            nav.index('// The service types FUN_004424f0')])
    hotspot = (ROOT / 'src/freelancer/Client/room_control_hotspot.cpp').read_text(encoding='utf-8')
    test = test.replace('// HOTSPOT_CHECK', hotspot[hotspot.index('void ExitDoorButton::Activate()'):
                                                    hotspot.index('void ExitDoorButton::Update(')])
    launch = (ROOT / 'src/Server/IServerImpl.cpp').read_text(encoding='utf-8')
    launch = launch[launch.index('void IServerImpl::PlayerLaunch('):]
    test = test.replace('// SERVER_LAUNCH', launch[launch.index('if ((p->exited_base_id'):
                                                   launch.index('// .text:06cefbb6')])
    source = BIN / 'test_actions.cpp'
    source.write_text(test, encoding='utf-8')
    compiler, env = compiler_env()
    env['PATH'] = str(GAME) + ';' + env['PATH']
    env['INCLUDE'] += ';' + str(ROOT / 'src/include') + ';' + str(ROOT / 'src/Content')
    (BIN / 'nomad_legacy_engine.ini').write_text('[Equipment]\ninternal_classes=1\n')
    for path in (source, ROOT / 'tools/cloak/test_native.cpp'):
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/MD', '/utf-8',
                        '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', path,
                        '/link', 'Common.lib', 'dacom.lib'], env=env, cwd=BIN, check=True)
    subprocess.run([BIN / 'test_actions.exe', ROOT / 'tools/cloak/launch_equipment.ini'], env=env, cwd=BIN, check=True)
    subprocess.run([BIN / 'test_native.exe', ROOT / 'tools/cloak/equipment.ini'], env=env, cwd=BIN, check=True)
    check_mission.main(BIN)
    check_mission_load.main(BIN)


if __name__ == '__main__':
    main()
