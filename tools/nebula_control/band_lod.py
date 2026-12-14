"""Check/build the fixed mesh LOD for [Band]; private desktop, no game launch."""
from pathlib import Path
import argparse, json, shutil, subprocess, sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/graphics_settings'), str(ROOT / 'tools/sun_halo')]
import audit_render as hidden
from early_disc import function
import check_asteroid_mesh as mesh
import build_asteroid_tooltip as client
import build_space_depth as shared

OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/lod/decor/band'
BUILD, PROBE = OUT / 'build', OUT / 'probe'
SOURCES = ('src/freelancer/Client/far_rocks.cpp',
           'src/freelancer/Client/asteroid_decor_data.h',
           'src/freelancer/Client/asteroid_lod_batches.inl',
           'src/freelancer/Client/asteroid_lod_policy.h',
           'src/freelancer/Client/asteroid_indexed_geometry.h',
           'src/freelancer/Client/asteroid_placement_updates.inl',
           'src/RP9/RP9MeshInstances.h', 'src/RP9/RP9ShaderManifest.h',
           'src/RP9/RP9Ex.cpp', 'src/RP9/RP9Ex.h', 'src/RP9/RP9SurfaceFade.h',
           'src/include/render/IRPLocalShadows.h',
           'src/freelancer/Client/procedural_asteroid_mesh.inl',
           'src/freelancer/Client/server_asteroid_fade.h',
           'src/freelancer/Client/space_scene_obj_draw.cpp',
           'src/freelancer/Client/nebula_volume.cpp',
           'DATA_EXTRA/SHADERS/asteroid_simple.hlsl', 'DATA_EXTRA/SHADERS/far_rocks.hlsl',
           'DATA_EXTRA/SHADERS/surface_material.hlsl',
           'tools/nebula_control/check_decor.cpp', 'tools/nebula_control/band_lod_cases.inl',
           'tools/nebula_control/near_fixed_lod_cases.inl',
           'tools/nebula_control/asteroid_placement_gpu_cases.inl',
           'tools/nebula_control/open_asteroid_fade_cases.inl',
           'tools/nebula_control/open_asteroid_spawn_cases.inl',
           'tools/nebula_control/check_asteroid_performance.cpp',
           'tools/shader_startup/install_animation.py',
           'src/include/tractor_magnet.h', 'src/freelancer/Client/player_magnet.cpp',
           'tools/nebula_control/band_lod.py')
SOURCES += tuple(str(p.relative_to(ROOT)).replace('\\', '/') for p in sorted((ROOT / 'src/Common').rglob('*'))
                 if p.suffix in ('.cpp', '.h', '.inl') and p.is_file())


def hashes():
    return {name: mesh.digest(ROOT / name) for name in SOURCES}


def run(name, args, env):
    with (OUT / (name + '.log')).open('wb') as stream:
        r = subprocess.run([str(x) for x in args], cwd=ROOT, env=env, stdout=stream,
                           stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                           timeout=240)
    if name != 'compile' or r.returncode:
        print((OUT / (name + '.log')).read_text(errors='replace')[-5000:], flush=True)
    r.check_returncode()


def check():
    PROBE.mkdir(parents=True, exist_ok=True)
    sources = hashes()
    code = (ROOT / SOURCES[0]).read_text(encoding='utf-8')
    assert 'if(UsesFixedAsteroidLod(P))SelectFixedAsteroidLod(M,P.bNebulaLocal?2u:1u);' in code
    assert 'f.P.bDebris && !UsesFixedAsteroidLod(f.P) && !PrepareLocalLods(' in code
    production = '''using GENRESULT=HRESULT;
struct FFarParams {bool bDebris=false,bDebrisField=false,bNebulaLocal=false;};
struct IRPDrawEx {
 IDirect3DDevice9* device=nullptr;FRp9MeshInstances renderer;
 unsigned calls=0,lastCount=0;FRPExBuffer* lastPlacement=nullptr;
 HRESULT DrawExIndexedMeshInstances(FRPExBuffer* geometry,FRPExBuffer* indices,FRPExBuffer* placement,
   unsigned vertices,unsigned indexCount,unsigned first,unsigned count){
  ++calls;lastCount=count;lastPlacement=placement;
  return renderer.Draw(device,geometry->vb,placement->vb,vertices,first,count,indices->ib,indexCount);
 }
};
'''
    for signature in ('bool UsesFixedAsteroidLod(', 'void SelectFixedAsteroidLod(', 'GENRESULT DrawMeshBatch('):
        production += function(code, signature) + '\n'
    (PROBE / 'band_production.inl').write_text(production, encoding='utf-8')
    mat = mesh.DATA / 'SOLAR/ASTEROIDS_MOD/om15/ast_om15.mat'
    library = mesh.leaves(mat.read_bytes())[1]
    texture_name = next(b.rstrip(b'\0').decode('ascii') for n, _, b in library if n.lower().endswith('/dt_name'))
    texture = next(b for n, _, b in library if n.lower().endswith('/' + texture_name.lower() + '/mips')
                   or n.lower().endswith('/' + texture_name.lower() + '/mip0'))
    tex = PROBE / 'om15.texture'
    tex.write_bytes(texture)
    compiler, env = mesh.compiler_env()
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper()) + ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(ROOT / 'bin') + ';D:/Games/FL_MOD/bin;' + env['PATH']
    env['TEMP'] = env['TMP'] = str(PROBE)
    env['PYTHONIOENCODING'] = 'utf-8'
    exe = PROBE / 'check.exe'
    run('compile', [compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
        '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/DBAND_LOD_CHECK', '/Isrc/RP9', '/I' + str(PROBE),
        ROOT / 'tools/nebula_control/check_decor.cpp', '/Fo' + str(PROBE / 'check.obj'), '/Fe' + str(exe),
        '/link', 'd3d9.lib', 'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env)
    run('result', [exe, str(ROOT / 'DATA_EXTRA/SHADERS') + '/', PROBE / 'cache', tex, OUT / 'preview'], env)
    run('placement', [sys.executable, '-B', ROOT / 'tools/nebula_control/check_asteroid_performance.py',
                      '--out', PROBE / 'placement'], env)
    assert sources == hashes(), 'Sources changed during checks'
    (OUT / 'checks.json').write_text(json.dumps({'passed': True, 'game_launched': False,
        'sources': sources, 'assets': {str(mat): mesh.digest(mat)},
        'log': mesh.digest(OUT / 'result.log')}, indent=2))


def build():
    free = shutil.disk_usage(ROOT).free
    print('Free GiB:', round(free / 1024**3, 2), flush=True)
    assert free > 4 * 1024**3
    sources = hashes()
    checks = json.loads((OUT / 'checks.json').read_text())
    assert checks['passed'] and checks['sources'] == sources
    subprocess.run([sys.executable, '-B', ROOT / 'tools/shader_startup/build.py', '--common', '--build-dir', BUILD],
                   cwd=ROOT, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    shared.OUT, shared.BUILD, shared.SOURCES = OUT, BUILD, SOURCES
    shared.FILES = ('Common.dll', 'Common.pdb', 'RP9.dll', 'RP9.pdb', 'freelancer.exe', 'freelancer.pdb')
    shared.PROJECTS = (('Common', 'Common.dll'), ('RP9', 'RP9.dll'), ('freelancer', 'freelancer.exe'))
    previous = sys.argv
    sys.argv = [str(shared.__file__), '--pin-only']
    try:
        shared.main()
    finally:
        sys.argv = previous
    assert sources == hashes(), 'Sources changed during compilation'
    client.base.BUILD = BUILD
    dependencies, imports = client.base.verify_imports(('Common.dll', 'RP9.dll', 'freelancer.exe'))
    animation = client.base.verify_resource(BUILD / 'bin/freelancer.exe')
    (OUT / 'build.json').write_text(json.dumps({'sources': sources, 'checks': mesh.digest(OUT / 'checks.json'),
        'binaries': {n: mesh.digest(BUILD / 'bin' / n) for n in shared.FILES},
        'dependencies': dependencies, 'verified_imports': imports, 'embedded_animation_bytes': animation,
        'installed': False, 'game_launched': False}, indent=2))
    print('PASS client/renderer built, installed exports and imports checked; game files unchanged', flush=True)


def check_native():
    built = json.loads((OUT / 'build.json').read_text())
    assert built['sources'] == hashes()
    native = PROBE / 'native'
    (native / 'bin').mkdir(parents=True, exist_ok=True)
    shaders = native / 'DATA_EXTRA/SHADERS'
    shaders.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'DATA_EXTRA/SHADERS/surface_material.hlsl', shaders / 'surface_material.hlsl')
    (native / 'bin/nomad_legacy_engine.ini').write_text('[Render]\nrock_debug = 0\n')
    source = (ROOT / 'tools/nebula_control/check_object_fog.cpp').read_text()
    source = '#include "server_asteroid_fade.h"\n' + source[:source.index(' for(float keep:')]
    source += '\n#include "asteroid_spawn_cases.inl"\n#include "open_asteroid_spawn_cases.inl"\nreturn 0;\n}\n'
    (native / 'route.cpp').write_text(source)
    compiler, env = mesh.compiler_env()
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper()) + ';C:/DXSDK_Jun10/Include'
    sdk = Path('C:/Program Files (x86)/Windows Kits/10/Include')
    version = sorted(p for p in sdk.iterdir() if (p / 'um/Windows.h').exists())[-1]
    env['INCLUDE'] += ';' + str(version / 'winrt')
    env['PATH'] = 'D:/Games/FL_MOD/bin;' + env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR'] = str(native / 'cache')
    env['TMP'] = env['TEMP'] = str(native)
    exe = native / 'bin/route.exe'
    run('native_compile', [compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
        '/DRP_DIRECT3D9', '/DFREELANCER_DLSS5', '/D_ITERATOR_DEBUG_LEVEL=1', '/DASTEROID_SPAWN_CHECK',
        '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/Isrc/RP9', '/Isrc/include', '/Isrc/freelancer/Client',
        '/Itools/nebula_control', native / 'route.cpp', '/Fo' + str(native / 'route.obj'), '/Fe' + str(exe),
        *[BUILD / 'obj/RP9' / (n + '.obj') for n in ('RP9', 'RP9Ex', 'Mgsdb')], '/link', '/LTCG',
        '/LIBPATH:' + str(ROOT / 'bin'), 'd3d9.lib', 'user32.lib', 'gdi32.lib', 'dacom.lib', 'ddraw.lib', 'version.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib', 'C:/DXSDK_Jun10/Lib/x86/DxErr.lib', 'legacy_stdio_definitions.lib'], env)
    run('native_result', [exe, OUT / 'native_preview.png'], env)
    assert built['sources'] == hashes()
    (OUT / 'native_checks.json').write_text(json.dumps({'passed': True, 'build': mesh.digest(OUT / 'build.json'),
        'log': mesh.digest(OUT / 'native_result.log'), 'game_launched': False}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'build', 'check_native'))
    action = parser.parse_args().action
    hidden.OUT = OUT
    hidden.run_hidden(action, __file__)
    globals()[action]()
