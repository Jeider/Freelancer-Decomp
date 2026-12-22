"""Time the RP9 surface path in a private D3D9 fixture. Does not launch the game."""
from pathlib import Path
import csv
import hashlib
import json
import shutil
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

HERE = Path(__file__).parent.resolve()
OUT = ROOT / 'out/global_exclusion/shell/asf_hq/timing'
if len(sys.argv) > 1:
    if sys.argv[1] not in ('before', 'after', 'check'):
        raise SystemExit('Expected before, after or check')
    OUT = OUT / 'runtime' / sys.argv[1]
RP9 = ROOT / 'src/RP9'


def measure(work):
    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] = ';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper())
    win_sdk = next(Path(p).parent for p in env['INCLUDE'].split(';') if Path(p).name == 'um')
    env['INCLUDE'] += ';' + str(sdk / 'Include') + ';' + str(win_sdk / 'winrt')
    env['PATH'] = str(ROOT / 'bin') + ';' + env['PATH']
    env['TEMP'] = env['TMP'] = str(work)
    env['FREELANCER_SHADER_CACHE_DIR'] = str(work / 'cache')
    binary = work / 'bin'
    binary.mkdir()
    shaders = work / 'DATA_EXTRA/SHADERS'
    shaders.mkdir(parents=True)
    for name in ('surface_material.hlsl', 'rock_fog.hlsli', 'rock_relief.hlsli'):
        shutil.copyfile(ROOT / 'DATA_EXTRA/SHADERS' / name, shaders / name)
    # Reuse the same initialized device, lights and material as the object fog test.
    fixture = (ROOT / 'tools/nebula_control/check_object_fog.cpp').read_text(encoding='utf8')
    setup, marker, _ = fixture.partition(' auto render=[&](unsigned flags,bool expected)')
    assert marker and 'auto sample=' in setup
    (work / 'measure.cpp').write_text('#include "RP9Ex.h"\n#include "RP9DeviceCallCache.h"\n#include <chrono>\n' +
        setup + (HERE / 'measure_surface.inl').read_text(encoding='utf8'), encoding='utf8')
    flags = [compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
             '/DRP_DIRECT3D9', '/DFREELANCER_DLSS5', '/D_ITERATOR_DEBUG_LEVEL=1',
             '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX', '/I' + str(RP9), '/I' + str(ROOT / 'src/include')]

    def run(args):
        result = subprocess.run(args, cwd=work, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or args[0].name == 'measure.exe':
            print(result.stdout.decode('mbcs', errors='replace')[-2400:], flush=True)
        result.check_returncode()

    # RP9 asks Common for the user's graphics policy. Use only a local test implementation.
    run(flags + ['/LD', '/DCOMMON_EXPORTS', HERE / 'surface_preferences.cpp', '/Febin/Common.dll'])
    run(flags + ['measure.cpp', RP9 / 'RP9.cpp', RP9 / 'RP9Ex.cpp', RP9 / 'Mgsdb.cpp',
                 '/Febin/measure.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'),
                 'd3d9.lib', 'user32.lib', 'gdi32.lib', sdk / 'Lib/x86/d3dx9.lib',
                 sdk / 'Lib/x86/DxErr.lib', 'legacy_stdio_definitions.lib'])
    run([binary / 'measure.exe', work / 'samples.csv'])
    pixels = (work / 'pixels.bin').read_bytes()
    assert len(pixels) == 10 * 16 * 16 * 4 * 2
    with (work / 'samples.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    names = sorted({row['case'] for row in rows})
    assert len(names) == 10
    report = {}
    for name in names:
        samples = [row for row in rows if row['case'] == name]
        assert len(samples) == 31
        times = sorted(float(row['cpu_us_per_call']) for row in samples)
        report[name] = dict(median_us=statistics.median(times), p95_us=times[29],
                            median_writes=statistics.median(int(row['writes']) for row in samples))
    print(json.dumps(report, indent=2))
    sources = [Path(__file__), HERE / 'measure_surface.inl', HERE / 'surface_preferences.cpp',
               RP9 / 'RP9.cpp', RP9 / 'RP9Ex.cpp', RP9 / 'RP9Ex.h', RP9 / 'RP9DeviceCallCache.h', RP9 / 'RP9UserGraphics.h',
               ROOT / 'src/include/graphics_policy.h', ROOT / 'DATA_EXTRA/SHADERS/surface_material.hlsl',
               ROOT / 'tools/nebula_control/check_object_fog.cpp']
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    shutil.copyfile(work / 'samples.csv', OUT / 'surface_samples.csv')
    digest = hashlib.sha256(pixels).hexdigest()
    (OUT / 'surface_cpu.json').write_text(json.dumps(dict(cases=report, sources=hashes, pixels=digest), indent=2) + '\n')
    if OUT.name in ('after', 'check'):
        baseline = json.loads((OUT.parent / 'before/surface_cpu.json').read_text())
        assert baseline['pixels'] == digest, 'Color or fog coverage changed'
        print('Matched all reference colors and coverage', digest)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    assert shutil.disk_usage(OUT).free > 2 * 1024**3
    with tempfile.TemporaryDirectory(prefix='rp9_cpu_', dir=OUT) as directory:
        measure(Path(directory))
