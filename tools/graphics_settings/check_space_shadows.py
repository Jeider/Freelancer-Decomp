"""Offline shadow audit: extracted CPU preparation and isolated D3D9 clear cost.

Does not build/install the game or change renderer quality. Native probes run on
the existing private-desktop runner, including compiler error dialogs.
"""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/graphics_settings/space_depth/shadows'
PROBE = OUT/'probe'
sys.path.insert(0, str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env
sys.path.insert(0, str(ROOT/'tools/graphics_settings'))
import audit_render


def function(source, marker):
    start = source.index(marker)
    end = source.index('{', start)+1
    depth = 1
    while depth:
        depth += (source[end] == '{')-(source[end] == '}')
        end += 1
    return source[start:end]


def main():
    if 'G_ShadowComponentMotion' not in (ROOT/'src/freelancer/Client/space_scene_obj_draw.cpp').read_text():
        # Original extracted fixture/logs remain under baseline/. The active path
        # now registers components on events and has its own lifecycle checks.
        import shadow_solar_events
        shadow_solar_events.check()
        return
    assert shutil.disk_usage(ROOT).free > 1024**3
    PROBE.mkdir(parents=True, exist_ok=True)
    source = (ROOT/'src/freelancer/Client/space_scene_obj_draw.cpp').read_text(encoding='utf-8-sig')
    start = source.index('    struct FShadowComponentMotion')
    end = source.index('    bool NearShadowComponentVisible', start)
    components = source[start:end]
    start = source.index('        G_ShadowSolarCasters.clear();', source.index('    IRPLocalShadows* BuildLocalShadows'))
    end = source.index('        bool SplitNear=', start)
    prepare = source[start:end]
    fixture = (ROOT/'tools/graphics_settings/space_shadow_cpu.cpp').read_text()
    fixture = fixture.replace('// EXTRACT_COMPONENTS', components)
    fixture = fixture.replace('// EXTRACT_PREPARE', prepare)
    (PROBE/'cpu.cpp').write_text(fixture)
    compiler, env = compiler_env()
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    env['TEMP'] = env['TMP'] = str(PROBE)
    env['PYTHONIOENCODING'] = 'utf-8'
    common = [compiler/'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17',
              '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX']
    def run(name, args):
        with (OUT/(name+'.log')).open('wb') as stream:
            result = subprocess.run(args, cwd=PROBE, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW, timeout=120)
        print((OUT/(name+'.log')).read_text(errors='replace')[-5000:], flush=True)
        result.check_returncode()
    run('cpu_build', common+[PROBE/'cpu.cpp', '/Focpu.obj', '/Fecpu.exe'])
    run('cpu', [PROBE/'cpu.exe'])
    run('gpu_build', common+[ROOT/'tools/graphics_settings/space_shadow_gpu.cpp', '/Fogpu.obj', '/Fegpu.exe',
                            '/link', 'd3d9.lib', 'user32.lib'])
    run('gpu', [PROBE/'gpu.exe'])
    inputs = [ROOT/'src/freelancer/Client/space_scene_obj_draw.cpp', ROOT/'src/RP9/RP9Ex.cpp',
              Path(__file__), ROOT/'tools/graphics_settings/space_shadow_cpu.cpp',
              ROOT/'tools/graphics_settings/space_shadow_gpu.cpp']
    report = {'scope': 'Extracted production CPU component collection/prune/sort/hash, stub engine getters. '
                       'GPU lower-bound clear/state passes at production map sizes, no caster geometry or receiver filter.',
              'game_launched': False, 'installed': False,
              'sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
    (OUT/'checks.json').write_text(json.dumps(report, indent=2))
    for p in PROBE.iterdir():
        assert p.resolve().is_relative_to(PROBE.resolve()) and not p.is_symlink() and not p.is_junction()
        if p.is_file() and p.suffix.lower() in ('.exe', '.obj', '.pdb', '.ilk'):
            p.unlink()


if __name__ == '__main__':
    audit_render.OUT = OUT
    audit_render.run_hidden('check', str(Path(__file__).resolve()))
    main()
