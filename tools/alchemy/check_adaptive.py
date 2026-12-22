"""Compile and exercise the Win32 CPU geometry paths without starting the game."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    compiler, env = compiler_env()
    out = root / 'out/nomad_legacy_engine/adaptive_effects'
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() != out:
        raise ValueError(out)
    # Use the same writer as the DLL, with memory buffers in place of RP9 locks.
    source = (root / 'src/alchemy/alchemy_common.cpp').read_text(encoding='utf-8')
    start = source.index('    unsigned short AlSubmitVertex(')
    end = source.index('    static float FloatFromBits(', start)
    fixture = Path(__file__).with_name('adaptive_fixture.cpp').read_text(encoding='utf-8')
    fixture = fixture.replace('// VERTEX_WRITERS', source[start:end])
    draw = (root / 'src/alchemy/alchemy_appearances.cpp').read_text(encoding='utf-8')
    start = draw.index('    static bool DrawCameraRibbons(')
    end = draw.index('    void DACOM_API FAlchemy::FlushRibbons()', start)
    fixture = fixture.replace('// RIBBON_DRAWS', draw[start:end].replace('AlDrawContext', 'Device::AlDrawContext'))
    with tempfile.TemporaryDirectory(dir=out) as folder:
        build = Path(folder)
        (build / 'check.cpp').write_text(fixture, encoding='utf-8')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc', '/MD', '/utf-8',
                        '/arch:IA32', '/fp:precise', '/D_ITERATOR_DEBUG_LEVEL=1', '/DNOMINMAX',
                        '/I' + str(root / 'src/include'), '/I' + str(root / 'src/alchemy'),
                        '/I' + str(root / 'src/freelancer/Client'), 'check.cpp'], env=env, cwd=build, check=True)
        results = []
        for enabled in (0, 1):
            (build / 'nomad_legacy_engine.ini').write_text(f'[Render]\nparallel_effects = {enabled}\n')
            results.append(subprocess.check_output([build / 'check.exe', str(enabled)], cwd=build, text=True))
            print(results[-1], end='')
        (out / 'adaptive.txt').write_text(''.join(results), encoding='utf-8')


if __name__ == '__main__':
    main()
