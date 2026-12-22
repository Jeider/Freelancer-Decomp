"""Compare the active renderer's light selection to the original x86 implementation."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'out/global_exclusion/shell/asf_hq/timing/runtime'
CLIENT = ROOT / 'src/freelancer/Client'
REFERENCE = '6417cdb362315dab9addca8bd14bc028c15a21fb'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def section(text, start, end):
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


def check(work):
    file = CLIENT / 'space_scene_obj_draw.cpp'
    old = subprocess.check_output(['git', 'show', REFERENCE + ':' + file.relative_to(ROOT).as_posix()],
                                  cwd=ROOT, encoding='utf8')
    source = file.read_text(encoding='utf8')
    reference = (section(old, '    struct FLightGridPayload', '    bool CameraHasWatchedObject') +
                 section(old, '    void LightGridResetPools', '    // FUN_00537c30 — reset') +
                 section(old, '    int LightTreeCollect', '    // FUN_00422440 is FogApply'))
    current = (section(source, '    FSpaceLightPreparation G_LightGrid', '    bool CameraHasWatchedObject') +
               section(source, 'void LightGridRebuild()', 'namespace\n{') +
               section(source, '    int CollectNearbyLights', '    // FUN_00422440 is FogApply'))
    (work / 'reference.inl').write_text(reference, encoding='utf8')
    (work / 'current.inl').write_text(current, encoding='utf8')
    compiler, env = compiler_env()
    env['TEMP'] = env['TMP'] = str(work)
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
                    '/DNOMINMAX', '/DFREELANCER_RP9', '/I' + str(CLIENT), '/I' + str(work),
                    HERE / 'check_light_grid.cpp', '/Fecheck.exe'], cwd=work, env=env, check=True)
    result = subprocess.run([work / 'check.exe'], cwd=work, env=env, check=True,
                            stdout=subprocess.PIPE, text=True, timeout=90)
    print(result.stdout)
    (OUT / 'light_grid.txt').write_text(result.stdout, encoding='utf8')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='grid_', dir=OUT) as directory:
        check(Path(directory))
