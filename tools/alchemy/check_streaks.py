"""Exercise the actual Alchemy quad builder in an isolated x86 draw context."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    source = (ROOT / 'src/alchemy/alchemy_appearances.cpp').read_text(encoding='utf-8')
    header = (ROOT / 'src/alchemy/alchemy_appearances.h').read_text(encoding='utf-8')
    decl = header.index('        struct FSprite\n')
    begin = source.index('    FxBasicAppearance::FSprite FxBasicAppearance::SampleSprite(')
    end = source.index('\n    }', source.index('    void FxBasicAppearance::FillQuadGeometry()')) + 6
    fixture = Path(__file__).with_name('streak_fixture.cpp').read_text()
    fixture = fixture.replace('// SPRITE_FIELDS', header[decl:header.index('        void FillQuadGeometry();', decl)])
    compiler, env = compiler_env()
    out = ROOT / 'out/nomad_legacy_engine/alchemy_streaks'
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() != out:
        raise ValueError(out)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        build = Path(folder)
        (build / 'streak.cpp').write_text(fixture.replace('// QUAD_BUILDER', source[begin:end]))
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc',
                        '/arch:IA32', '/fp:precise', 'streak.cpp'], env=env, cwd=build, check=True)
        subprocess.run([build / 'streak.exe'], cwd=build, check=True)


if __name__ == '__main__':
    main()
