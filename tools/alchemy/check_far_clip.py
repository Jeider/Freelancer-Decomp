"""Exercise the client EffectType parser and both ALE passes in an isolated x86 scene."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def section(source, start, end):
    offset = source.index(start)
    return source[offset:source.index(end, offset)]


def main():
    types = (CLIENT / 'effect_type_info.cpp').read_text(encoding='utf-8')
    links = (CLIENT / 'effect_type_list.cpp').read_text(encoding='utf-8')
    draw = (CLIENT / 'space_scene_obj_draw.cpp').read_text(encoding='utf-8')
    fixture = Path(__file__).with_name('far_clip_fixture.cpp').read_text(encoding='utf-8')
    fixture = fixture.replace('// TYPE_PARSER', section(types, 'float G_EffectTypeFarClip', 'bool LoadEffectLodSection'))
    fixture = fixture.replace('// LIVE_LIST', section(links, 'FEffectTypeBucket G_EffectTypeBuckets', 'void EffectTypeListKillAll'))
    fixture = fixture.replace('// QUEUE_SORT', section(draw, '    constexpr int kSortInsertThreshold', '    void SortBuckets'))
    fixture = fixture.replace('// PARTICLES', section(draw, '    struct FDistantParticles', '    // FUN_004f7480(Cam'))
    fixture = fixture.replace('// PREPARE', section(draw, '    FDistantParticles Distant;', '    SortBuckets();'))
    assert 'EffectTypeBucketWalk(Cam, ClampedDt, T, SuppressedVisual, Distant, 0.f, Ribbons);' in draw
    compiler, env = compiler_env()
    out = ROOT / 'out/nomad_legacy_engine/ale_far_clip'
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() != out:
        raise ValueError(out)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        build = Path(folder)
        (build / 'test.cpp').write_text(fixture, encoding='utf-8')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc', '/utf-8',
                        '/arch:IA32', '/fp:precise', '/I' + str(CLIENT), 'test.cpp'],
                       env=env, cwd=build, check=True)
        subprocess.run([build / 'test.exe'], cwd=build, check=True)


if __name__ == '__main__':
    main()
