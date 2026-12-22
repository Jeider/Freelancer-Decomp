"""Use the staged Common.dll, native INI parser, mission actions and HUD geometry."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools/cloak'))
from build_mission import GAME, compiler_env

bin_dir = root / 'out/radar/mission/build/bin'
tests = root / 'tools/radar'


def main():
    act = (root / 'src/Content/MissionAct.cpp').read_text(encoding='utf-8')
    script = (root / 'src/Content/MissionScript.cpp').read_text(encoding='utf-8')
    fixture = (tests / 'test_mission_radar.cpp').read_text()
    for action in ['RadarRange', 'RadarDetection', 'RadarDangerZone']:
        assert f'{{"Act_{action}", &NewTriggerAction<Act{action}>}}' in script
    fixture = fixture.replace('// ACT_BASE', act[act.index('Act::Act('):act.index('void ActAnimation::Parse')])
    fixture = fixture.replace('// RADAR_ACTIONS', act[act.index('static bool ParseRadarDistance('):act.index('ActCloak::ActCloak(')])
    start = script.rindex('namespace', 0, script.index('struct RadarZone'))
    fixture = fixture.replace('// RADAR_RULES', script[start:script.index('void FMissionScript::ClearEquipmentRestrictions()')])
    fixture = fixture.replace('// SAVE_RADAR', script[script.index('auto const Radar = MissionRadars.find(this);'):
                                                      script.index('if (CECloakingDevice::PlayerControlLocked')])
    fixture = fixture.replace('// LOAD_RADAR', script[script.index('if (Reader->is_value("radar_range"))'):
                                                      script.index('if (Reader->is_value("auto_mark_missiles"))')])
    source = bin_dir / 'test_mission_radar.cpp'
    source.write_text(fixture, encoding='utf-8')
    compiler, env = compiler_env()
    env['PATH'] = str(GAME) + ';' + env['PATH']
    for folder in ('src/include', 'src/Content', 'src/freelancer/Client'):
        env['INCLUDE'] += ';' + str(root / folder)
    subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/MD', '/utf-8',
                    '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', source,
                    '/link', 'Common.lib', 'dacom.lib'], env=env, cwd=bin_dir, check=True)
    subprocess.run([source.with_suffix('.exe')], env=env, cwd=bin_dir, check=True)
    for name in ('deployment', 'projection', 'vectors', 'symbols'):
        source = tests / f'test_{name}.cpp'
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/MT', '/W4', '/WX',
                        source], env=env, cwd=bin_dir, check=True)
        subprocess.run([bin_dir / f'test_{name}.exe'], env=env, cwd=bin_dir, check=True)


if __name__ == '__main__':
    main()
