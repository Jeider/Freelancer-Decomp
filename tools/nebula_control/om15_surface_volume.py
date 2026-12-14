"""Build and validate foreground fog for ordinary nebulae with the Omega-15 fixture."""
from pathlib import Path
import argparse
import shutil
import struct
import sys

import asteroid_visual_transition as task
import check_object_volume as volume
import check_physical_asteroid_fog as physical


ROOT = task.ROOT
OUT = ROOT / 'out/graphics_settings/nebula_object_fog/foreground'
BUILD, PROBE = OUT / 'build', OUT / 'probe'
for module in (task, task.base, task.probe, task.perf):
    module.OUT, module.BUILD, module.PROBE = OUT, BUILD, PROBE
task.probe.hidden.OUT = OUT
task.SHADERS = ('asteroid_simple.hlsl', 'far_rocks.hlsl', 'nebula_volume.hlsl', 'nebula_composite.hlsl')
task.perf.SOURCES = tuple(sorted(set(task.perf.SOURCES) | {
    'src/freelancer/Client/nebula_volume.h', 'src/freelancer/Client/nebula_volume.cpp',
    'src/freelancer/Client/nebula_object_fade.inl', 'DATA_EXTRA/SHADERS/nebula_volume.hlsli',
    'src/RP9/RP9Ex.cpp', 'src/freelancer/Client/space_scene_obj_draw.cpp', 'src/freelancer/Client/far_rocks.cpp',
    'tools/nebula_control/om15_surface_volume.py', 'tools/nebula_control/check_object_volume.py',
    'tools/nebula_control/object_volume_cases.inl', 'tools/nebula_control/object_fade_cases.inl',
    'tools/nebula_control/solar_fog_cases.inl', 'tools/nebula_control/check_physical_asteroid_fog.py',
    *('DATA_EXTRA/SHADERS/' + name for name in task.SHADERS)}))


def assets():
    mesh = task.probe.mesh
    directory = mesh.DATA / 'SOLAR/ASTEROIDS_MOD/om15'
    model, library = directory / 'ast_o15_nrml_a.3db', directory / 'ast_om15.mat'
    nodes = mesh.leaves(model.read_bytes())[1]
    materials = mesh.leaves(library.read_bytes())[1]
    texture_names = {mesh.crc(n.split('/')[-2]): b.rstrip(b'\0').decode('ascii').lower()
                     for n, _, b in materials if n.lower().endswith('/dt_name')}
    for label, marker in [('om15', '.lod0-'), ('om15_lod2', '_l2_')]:
        blob, = [b for n, _, b in nodes if n.lower().endswith('/vmeshdata') and marker in n.lower()]
        _, descriptors, groups = mesh.triangles(blob)
        corners, = groups
        texture = texture_names[descriptors[0][0]]
        if label == 'om15':
            diffuse = texture
            data = next(b for n, _, b in materials + nodes
                        if n.lower().endswith(('/' + diffuse + '/mips', '/' + diffuse + '/mip0')))
            (PROBE / 'om15.texture').write_bytes(data)
        else:
            assert texture == diffuse
        (PROBE / (label + '.bin')).write_bytes(struct.pack('<I', len(corners)) + b''.join(corners))
    return {str(p): mesh.digest(p) for p in (model, library)}


def check_volume():
    physical.OUT = PROBE / 'queue'
    physical.cpu_check()
    volume.OUT, volume.PROBE, volume.BUILD = OUT / 'optics', PROBE / 'volume', BUILD
    volume.OUT.mkdir(exist_ok=True)
    volume.REPAIR_OBJECT_DEPTH = True
    volume.ALLOW_SHADER_CHANGES = task.SHADERS
    volume.main()


def check_materials():
    PROBE.mkdir(parents=True, exist_ok=True)
    inputs = assets()
    task.probe.SHADERS = tuple(p.name for p in (ROOT / 'DATA_EXTRA/SHADERS').iterdir()
                               if p.suffix in ('.hlsl', '.hlsli'))
    cases = PROBE / 'foreground.inl'
    cases.write_text('#define OBJECT_FADE_SKIP_WARMUP\n#define OMEGA15_SURFACE_CHECK\n#include "object_fade_cases.inl"\n')
    task.probe.check(False, cases.as_posix())
    shutil.copyfile(OUT / 'gpu.log', OUT / 'asteroids.log')
    shutil.copyfile(OUT / 'comparison.png', OUT / 'asteroids.png')
    task.probe.check(False, 'solar_fog_cases.inl')
    checks = task.perf.read('checks.json')
    checks['assets'].update(inputs)
    checks['dependencies'], checks['imports'] = task.base.verify_imports(task.FILES[::2])
    checks['embedded_bytes'] = task.base.verify_resource(BUILD / 'bin/freelancer.exe')
    checks['asteroids'] = task.base.digest(OUT / 'asteroids.log')
    task.perf.save('checks.json', checks)


def prepare():
    optics = OUT / 'optics/checks.json'
    import json
    report = json.loads(optics.read_text())
    assert report['passed'] and report['binary'] == task.base.digest(BUILD / 'bin/freelancer.exe')
    for source, digest in report['sources'].items():
        assert task.base.digest(ROOT / source) == digest, source
    for path, digest in report['guards'].items():
        assert task.base.digest(Path(path)) == digest, path
    built = task.perf.read('build.json')
    for name, info in built['exports'].items():
        assert task.base.digest(task.GAME / 'bin' / name) == info['before'], name
    task.prepare()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'pin', 'volume', 'materials', 'prepare', 'install', 'verify'))
    action = parser.parse_args().action
    task.probe.hidden.run_hidden(action, __file__)
    if action == 'pin':
        shared = task.perf.shared
        shared.OUT, shared.BUILD, shared.FILES, shared.SOURCES = OUT, BUILD, task.FILES, task.perf.SOURCES
        shared.PROJECTS = (('RP9', 'RP9.dll'), ('freelancer', 'freelancer.exe'))
        sys.argv.append('--pin-only')
        shared.main()
    elif action == 'volume':
        check_volume()
    elif action == 'materials':
        check_materials()
    elif action == 'prepare':
        prepare()
    else:
        getattr(task, action)()
