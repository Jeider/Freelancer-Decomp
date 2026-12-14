"""Open-space planet occlusion. Exercise the captured Omega-15 view without launching the game."""
from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/nebula_control'))
import exterior
from exterior import GAME, walker, job, digest

OUT = ROOT / 'out/graphics_settings/sun_halo/planet_occlusion/open_space'
BUILD = OUT / 'build'
for module in (exterior, walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD


CAPTURE = ROOT/'out/graphics_settings/sun_halo/boundary_capture'
SUN = CAPTURE/'25244_om15_sun.json'
DRAW = CAPTURE/'25244_om15_draw.json'
ART = GAME/'DATA/FX/sun.txm'
SHADERS = GAME/'DATA_EXTRA/SHADERS'
TOOLS = ROOT/'tools/sun_halo'


def inputs():
    files = [SUN, DRAW, ART, Path(__file__), TOOLS/'open_space_cases.cpp', TOOLS/'planet_edge_gpu.cpp']
    files += [SHADERS/n for n in ('planet_surface.hlsl', 'planet_atmosphere.hlsl', 'solar_halo_visibility.hlsli')]
    return {str(f): digest(f) for f in files}


def check():
    from generate_station_lods import read_tree, child
    client = job.read('client.json')
    assert client['sources'] == walker.client_sources()
    before = inputs()
    capture = json.loads(SUN.read_bytes())
    draws = json.loads(DRAW.read_bytes())
    star = capture['suns'][0]
    assert capture['G_FieldEnclosure'] == 0 and not any(any(r['halos']) for r in draws['draws'])
    assert star['StarGlow']['shape_name'] == 'glow2_ring' and star['StarGlow']['Field4C']
    shell = draws['atmosphere_samples'][0][0]
    assert shell['Viewport'][2:4] == [1366, 768]
    compiler, env = job.base.compiler_env()
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    env['PATH'] = 'C:/Windows/SysWOW64;' + env['PATH']
    cl = [compiler/'cl.exe', '/nologo', '/EHsc', '/MT', '/O2', '/std:c++17', '/DNOMINMAX']
    with tempfile.TemporaryDirectory(dir=OUT) as scratch:
        probe = Path(scratch)
        env['TEMP'] = env['TMP'] = scratch
        def run(name, args):
            job.run(name, args, env, probe)
        scene = (ROOT/'src/freelancer/Client/space_scene_obj_draw.cpp').read_text(encoding='utf-8-sig')
        stars = (ROOT/'src/freelancer/Client/star_sphere.cpp').read_text(encoding='utf-8-sig')
        header = (ROOT/'src/include/render/IRPPlanetSurface.h').read_text(encoding='utf-8-sig')
        types = (job.function(header, 'struct FRPPlanetSunHalo\n') + ';\n' +
                 job.function(header, 'struct FRPPlanetSunHalos\n') + ';\n' +
                 job.function(scene, 'struct FPlanetHaloBody') + ';\n')
        (probe/'halo_types.inl').write_text(types, encoding='utf-8')
        (probe/'halo_client.inl').write_text(
            job.function(scene, 'bool SpacePlanetInSunHalo(') +
            job.function(stars, 'void StarSpherePreparePlanetHalos('), encoding='utf-8')
        positions = capture['GFrameCamPos'] + capture['far_spheres'][0]['Centre']
        (probe/'view.txt').write_text(' '.join(map(str, positions)))
        run('client_probe', cl+['/I'+scratch, '/D_CRT_SECURE_NO_WARNINGS', TOOLS/'open_space_cases.cpp','/Feclient_cases.exe'])
        run('client_cases', [probe/'client_cases.exe'])
        radius, weight = map(float, (probe/'mask.txt').read_text().split())
        for name in ('planet_surface.hlsl','planet_atmosphere.hlsl'):
            (probe/name).write_bytes((SHADERS/name).read_bytes())
        helper = (SHADERS/'solar_halo_visibility.hlsli').read_bytes()
        (probe/'after.hlsli').write_bytes(helper)
        # Captured zero-weight masks returned unity for every ray.
        (probe/'before.hlsli').write_text('float PlanetHaloVisibility(float3 p){return 1.0;}\n')
        lib = child(read_tree(ART.read_bytes())[1][0], 'texture library')
        (probe/'glow2.tga').write_bytes(child(child(lib, star['StarGlow']['shape_name']), 'MIP0').blob)
        x,y,z = star['sphere']['WorldPos']
        params = [*shell['Pixel'][:4], x,y,-z,radius,1366,768, shell['Projection'][0],shell['Projection'][5], weight,0,0,0]
        (probe/'capture.txt').write_text(' '.join(map(str, params)))
        run('gpu_compile', cl+['/DOPEN_SPACE', TOOLS/'planet_edge_gpu.cpp','/Fehalo.exe','/link',
                                'd3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'])
        run('gpu', [probe/'halo.exe'])
    assert inputs() == before and client['sources'] == walker.client_sources()
    job.save('checks.json', dict(passed=True, files=client['files'], inputs=before, constants=params, game_launched=False))


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True, parents=True)
    job.hidden.run_hidden(action, __file__)
    if action == 'build':
        walker.build()
    elif action == 'check':
        check()
    elif action == 'install':
        client = job.read('client.json')
        result = job.read('checks.json')
        assert result['passed'] and result['files'] == client['files']
        assert result['inputs'] == inputs()
        exterior.install_client(client)
    else:
        raise ValueError(action)


if __name__ == '__main__':
    main()
