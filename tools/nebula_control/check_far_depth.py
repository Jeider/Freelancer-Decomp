"""Build the standalone D3D9 far-rock test, using the Tagaki asteroid model."""
from pathlib import Path
import math
import os
import struct
import subprocess
import sys

from build_asf_hq import compiler_env

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from repair_panel_normals import leaves, triangles

OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/far_depth/probe'
GAME = Path('D:/Games/FL_MOD')
MODEL = GAME / 'DATA/SOLAR/ASTEROIDS_MOD/ku_tgk/ast_ktgk_nrml_a.3db'


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    data = next(b for path, _, b in leaves(MODEL.read_bytes())[1] if path.endswith('/VMeshData'))
    _, _, groups = triangles(data)
    vertices = [list(struct.unpack('<8f', v)) for v in groups[0]]
    center = [(min(axis) + max(axis)) / 2 for axis in list(zip(*vertices))[:3]]
    radius = max(math.dist(v[:3], center) for v in vertices)
    with (OUT / 'rock.bin').open('wb') as stream:
        stream.write(struct.pack('<I', len(vertices)))
        for v in vertices:
            v[:3] = [(v[k] - center[k]) / radius for k in range(3)]
            stream.write(struct.pack('<8f', *v))

    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] = str(sdk / 'Include') + ';' + env['INCLUDE']
    command = [compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/DNOMINMAX',
               '/I' + str(ROOT / 'src/RP9'), Path(__file__).with_suffix('.cpp'),
               '/Fo' + str(OUT / 'check.obj'), '/Fe' + str(OUT / 'check.exe'), '/link',
               sdk / 'Lib/x86/d3dx9.lib', 'd3d9.lib', 'user32.lib']
    run(command, OUT, env)


def run(command, directory, env):
    result = subprocess.run(command, cwd=directory, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    print(result.stdout.decode('utf-8', errors='replace'), flush=True)
    result.check_returncode()


if __name__ == '__main__':
    if '--run' not in sys.argv:
        build()
    if '--build' not in sys.argv:
        env = dict(os.environ)
        env['PATH'] = str(ROOT / 'bin') + ';' + env['PATH']
        shaders = GAME if '--installed' in sys.argv else ROOT
        print('Shader root', shaders, flush=True)
        run([OUT / 'check.exe', OUT / 'rock.bin'], shaders, env)
