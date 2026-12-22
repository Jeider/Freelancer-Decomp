"""Compile the actual NPC decision functions against small offline fixtures."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def function(file, signature):
    source = (ROOT / 'src' / file).read_text(encoding='utf-8')
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2] + '\n'


def main():
    common = 'Common/'
    code = function(common + 'common_dockbehavior.cpp', 'bool DockBehavior::CheckCanProceed()')
    code += 'namespace CmnTrain {\n'
    code += function(common + 'common_train.cpp', 'bool IsHead(')
    code += function(common + 'common_train.cpp', 'bool WithinHullRange(')
    code += '}\n'
    code += function(common + 'common_buzzbehavior.cpp', 'static bool IsPlayerTrain(')
    code += function(common + 'common_buzzbehavior.cpp', 'int BuzzBehavior::EvaluateReadiness()')
    code += function('Content/MissionObjList.cpp', 'bool FObjListAmbushDelay::Execute(')
    code += function('Content/BehaviorCmds.cpp', 'void FContentShipBase::CancelDirectives()')
    code += function('Content/BehaviorCmds.cpp', 'void FContentShipBase::ReleaseActiveDirective()')
    code += function('Content/NpcShip.cpp', 'void FContentNpcShip::combat_state_notification(')

    compiler, env = compiler_env()
    out = ROOT / 'out/tradelane_docking'
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp = Path(folder)
        (tmp / 'npc_decisions.inl').write_text(code, encoding='utf-8')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/utf-8',
                        '/I' + str(tmp), '/I' + str(ROOT / 'src/Common'),
                        Path(__file__).with_suffix('.cpp')], cwd=tmp, env=env, check=True)
        subprocess.run([tmp / 'check_npc.exe'], cwd=tmp, env=env, check=True, timeout=15)


if __name__ == '__main__':
    main()
