"""Interior selector equivalence, timings and GPU checks on an invisible desktop."""
from pathlib import Path
import argparse, json, os, shutil, subprocess, sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/graphics_settings'), str(Path(__file__).parent)]
import audit_render as audit
import performance as perf

OUT = ROOT / 'out/base_interiors/performance/materials'
BUILD = OUT / 'build'
PROBE = OUT / 'probe'
perf.OUT, perf.BUILD, perf.PROBE = OUT, BUILD, PROBE
perf.FILES = ('RP9.dll', 'RP9.pdb', 'freelancer.exe', 'freelancer.pdb')
perf.SOURCES = (*perf.SOURCES, 'src/freelancer/Client/room_control.cpp',
                'src/freelancer/Client/room_draw_layers.h')
audit.OUT = OUT


def build():
    print('Free GiB:', round(shutil.disk_usage(ROOT).free / 1024**3, 2), flush=True)
    assert shutil.disk_usage(ROOT).free > 4 * 1024**3
    sources = {name: perf.base.digest(ROOT / name) for name in perf.SOURCES}
    subprocess.run([sys.executable, '-B', ROOT / 'tools/shader_startup/build.py',
                    '--build-dir', BUILD], cwd=ROOT, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert sources == {name: perf.base.digest(ROOT / name) for name in perf.SOURCES}, 'Sources changed during compilation'
    shared = perf.shared
    shared.OUT, shared.BUILD, shared.FILES, shared.SOURCES = OUT, BUILD, perf.FILES, perf.SOURCES
    shared.PROJECTS = (('RP9', 'RP9.dll'), ('freelancer', 'freelancer.exe'))
    sys.argv.append('--pin-only')
    shared.main()


def measure(label):
    global fixture_args, fixture_env
    manifest = perf.read('build.json')
    for name, digest in manifest['sources'].items():
        assert perf.base.digest(ROOT / name) == digest, name
    (PROBE / 'bin').mkdir(parents=True, exist_ok=True)
    maps = PROBE / 'DATA_EXTRA/ROOM_MATERIALS'
    maps.mkdir(parents=True, exist_ok=True)
    for name in ('profiles.txt', 'finishes.ini'):
        shutil.copy2(perf.GAME / 'DATA_EXTRA/ROOM_MATERIALS' / name, maps / name)
    (PROBE / 'bin/nomad_legacy_engine.ini').write_text('[Render]\nroom_materials = 1\n')
    compiler, env = perf.base.compiler_env()
    env['INCLUDE'] = ';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper()) + ';C:/DXSDK_Jun10/Include'
    env['INCLUDE'] += ';C:/Program Files (x86)/Windows Kits/10/Include/10.0.26100.0/winrt'
    env['PATH'] = str(perf.GAME / 'bin') + ';' + env['PATH']
    env['TEMP'] = env['TMP'] = str(PROBE)
    env['FREELANCER_SHADER_CACHE_DIR'] = str(PROBE / 'cache')
    args = [compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17',
            '/DRP_DIRECT3D9', '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
            '/DNOMINMAX', '/DFREELANCER_DLSS5', '/I' + str(ROOT / 'src/RP9'),
            '/I' + str(ROOT / 'src/include'), ROOT / 'tools/base_interiors/check_material_performance.cpp',
            '/Fobin/materials.obj', '/Febin/materials.exe',
            *[BUILD / 'obj/RP9' / (n + '.obj') for n in ('RP9', 'RP9Ex', 'Mgsdb')],
            '/link', '/LTCG', '/LIBPATH:' + str(ROOT / 'bin'), 'dacom.lib', 'd3d9.lib',
            'ddraw.lib', 'version.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib',
            'C:/DXSDK_Jun10/Lib/x86/DxErr.lib', 'legacy_stdio_definitions.lib', 'user32.lib', 'gdi32.lib']
    if label != 'baseline':
        args.insert(1, '/DINTERIOR_OPTIMIZED')
    fixture_args, fixture_env = args, env
    perf.run(label + '_compile', args, env)
    perf.run(label, [PROBE / 'bin/materials.exe'], env)
    return [line for line in (OUT / (label + '.log')).read_text().splitlines() if line.startswith('STATE ')]


def baseline():
    assert not (OUT / 'baseline.log').exists(), 'Preserve the original baseline'
    files = perf.FILES
    perf.FILES = ('RP9.dll', 'RP9.pdb')
    perf.build()
    perf.FILES = files
    measure('baseline')


def check():
    expected = [line for line in (OUT / 'baseline.log').read_text().splitlines() if line.startswith('STATE ')]
    actual = measure('optimized')
    assert expected and actual == expected, (expected, actual)
    print('PASS: all material selection snapshots match the original')
    perf.check()
    args = [ROOT / 'tools/base_interiors/check_interior_faults.cpp' if str(x).endswith('check_material_performance.cpp')
            else '/Fobin/faults.obj' if x == '/Fobin/materials.obj'
            else '/Febin/faults.exe' if x == '/Febin/materials.exe' else x for x in fixture_args]
    perf.run('faults_compile', args, fixture_env)
    perf.run('faults', [PROBE / 'bin/faults.exe'], fixture_env)
    perf.base.BUILD = BUILD
    dependencies, imports = perf.base.verify_imports()
    embedded = perf.base.verify_resource(BUILD / 'bin/freelancer.exe')
    data = perf.read('checks.json')
    data['selectors'] = perf.base.digest(OUT / 'optimized.log')
    data['fixture'] = perf.base.digest(ROOT / 'tools/base_interiors/check_material_performance.cpp')
    data['fault_fixture'] = perf.base.digest(ROOT / 'tools/base_interiors/check_interior_faults.cpp')
    data['faults'] = perf.base.digest(OUT / 'faults.log')
    data['dependencies'], data['imports'], data['embedded_bytes'] = dependencies, imports, embedded
    perf.save('checks.json', data)


def verify_checks():
    checks = perf.read('checks.json')
    for field, file in (('gpu_log', OUT / 'check_gpu.log'), ('selectors', OUT / 'optimized.log'),
                        ('faults', OUT / 'faults.log'),
                        ('fixture', ROOT / 'tools/base_interiors/check_material_performance.cpp'),
                        ('fault_fixture', ROOT / 'tools/base_interiors/check_interior_faults.cpp')):
        assert checks[field] == perf.base.digest(file), field
    for name, digest in checks['dependencies'].items():
        assert perf.base.digest(perf.GAME / 'bin' / name) == digest, name


def prepare():
    verify_checks()
    perf.prepare()


def install():
    verify_checks()
    perf.install()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('baseline', 'build', 'check', 'prepare', 'install'))
    action = parser.parse_args().action
    audit.run_hidden(action, __file__)
    {'baseline': baseline, 'build': build, 'check': check,
     'prepare': prepare, 'install': install}[action]()
