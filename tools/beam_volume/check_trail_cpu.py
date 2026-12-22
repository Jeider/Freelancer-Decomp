"""Verify the production Win32 beam colour conversion and camera ribbons offline."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = root / 'src/alchemy'
tools = Path(__file__).resolve().parent
out = root / 'out/global_exclusion/shell/asf_hq/timing'
out.mkdir(parents=True, exist_ok=True)
source = (src / 'alchemy_appearances.cpp').read_text(encoding='utf8')
start = source.index('    static unsigned long BeamColourByte(')
end = source.index('    // FUN_06206020', start)
pack = (tools / 'trail_cpu.cpp').read_text().replace('// PRODUCTION_PACK', source[start:end])
frame = source.index('    FCameraRibbon FLBeamAppearance::CameraRibbonFrame()')
queue = source.index('    bool FLBeamAppearance::QueueCameraRibbon()', frame)
start = source.index('    void FLBeamAppearance::FillCameraRibbon()', queue)
end = source.index('    #pragma float_control', start)
ribbon = (tools / 'ribbon_fixture.cpp').read_text().replace('// PRODUCTION_EMITTER', source[frame:queue]+source[start:end])

with tempfile.TemporaryDirectory(dir=out, prefix='ale_check_') as directory:
    work = Path(directory)
    (work / 'pack.cpp').write_text(pack, encoding='utf8')
    (work / 'ribbon.cpp').write_text(ribbon, encoding='utf8')
    vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Auxiliary/Build/vcvars32.bat')
    flags = f'/nologo /EHsc /O2 /MD /std:c++17 /arch:IA32 /D_ITERATOR_DEBUG_LEVEL=1 /I"{src}" /I"{root / "src/include"}"'
    (work / 'check.cmd').write_text(
        f'@echo off\ncall "{vc}" >nul || exit /b 1\n'
        f'cl {flags} /fp:fast /Oi /c "{src / "alchemy_math.cpp"}" || exit /b 1\n'
        f'cl {flags} /fp:precise pack.cpp alchemy_math.obj || exit /b 1\n'
        f'cl {flags} /fp:precise ribbon.cpp || exit /b 1\n'
        'pack.exe || exit /b 1\nribbon.exe || exit /b 1\n')
    run = subprocess.run(['cmd', '/c', 'check.cmd'], cwd=work, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    report = run.stdout.decode('mbcs', errors='replace')
    print(report)
    run.check_returncode()
    (out / 'trail_cpu.txt').write_text(report, encoding='utf8')
