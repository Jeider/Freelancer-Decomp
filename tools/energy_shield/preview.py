"""Render the M03 shield outside the game, using the local mission's static geometry."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'out/stations/energy_shield/feeds'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
sys.path.insert(0, str(ROOT / 'tools/procedural_ships'))
from build_asf_hq import compiler_env
from style_audit import DATA, load, sections


def rotation(value):
    q = np.fromstring(value, sep=',')
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def scene():
    solars = {v['nickname'][0]: v for k, v in sections(DATA / 'SOLAR/solararch.ini') if k == 'solar'}
    objects = {v['nickname'][0]: v for k, v in sections(DATA / 'MISSIONS/M03/m03.ini') if k == 'msnsolar'}
    centre = np.fromstring(objects['kgb']['position'][0], sep=',')
    basis = rotation(objects['kgb']['orientation'][0])
    models = {}
    vertices = [bytearray(), bytearray(), bytearray()]
    for name in ('kgb', 'dock1', 'dock2', 'gen1', 'gen1_laser', 'gen2', 'gen2_laser'):
        obj = objects[name]
        arch = obj['archetype'][0]
        if arch not in models:
            data = solars[arch]
            models[arch] = load(dict(model=data['da_archetype'][0], materials=data['material_library']))
        groups, materials, _ = models[arch]
        offset = (np.fromstring(obj['position'][0], sep=',') - centre) @ basis
        orient = rotation(obj['orientation'][0]).T @ basis
        if name == 'gen1_laser':
            assert np.allclose(offset, [5000, 0, 0])
        if name == 'gen2_laser':
            assert np.allclose(offset, [-5000, 0, 0])
        group_index = 1 if name.startswith('gen1') else 2 if name.startswith('gen2') else 0
        for group in groups:
            v = group['corners'].reshape(-1, 8)
            pos = v[:, :3] @ orient + offset
            normals = v[:, 3:6] @ orient
            # At this distance the station spans a few dozen pixels. Sample the
            # supplied materials per vertex and use a simple warm key and blue fill.
            mat = materials[group['material']]
            im = mat['image']
            uv = np.floor((v[:, 6:8] % 1) * im.size).astype(int)
            rgb = np.array([im.getpixel(tuple(coord))[:3] for coord in uv]) * mat['colour']
            key = np.maximum(0, normals @ [0.69, 0.6, -0.4])
            fill = np.maximum(0, normals @ [-0.8, 0.3, -0.45])
            light = [0.14, 0.16, 0.2] + np.outer(key, [2.4, 1.6, 0.85]) + np.outer(fill, [0.32, 0.68, 0.92])
            if 'Et' in mat['kind']:
                light += [1.4, 1.3, 0.85]
            colour = np.clip(rgb * light * 0.62, 0, 255).astype('u1')
            mesh = np.empty(len(pos), dtype=[('xyz', '<f4', 3), ('bgra', 'u1', 4)])
            mesh['xyz'] = pos
            mesh['bgra'][:, :3] = colour[:, ::-1]
            mesh['bgra'][:, 3] = 255
            vertices[group_index].extend(mesh.tobytes())
    counts = [len(group) // 16 for group in vertices]
    return struct.pack('<3I', *counts) + b''.join(vertices)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] += ';' + str(sdk / 'Include')
    env['LIB'] += ';' + str(sdk / 'Lib/x86')
    with tempfile.TemporaryDirectory(prefix='shield_') as work:
        exe = Path(work) / 'preview.exe'
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc', '/MT',
                        HERE / 'preview.cpp', '/link', 'd3d9.lib', 'd3dx9.lib', 'user32.lib'],
                       env=env, cwd=work, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        geometry = scene()
        subprocess.run([exe], cwd=ROOT, input=geometry, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if '--video' not in sys.argv:
            return
        with subprocess.Popen([exe, '--video'], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as renderer:
            renderer.stdin.write(geometry)
            renderer.stdin.close()
            try:
                subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo',
                                '-pixel_format', 'bgra', '-video_size', '1920x1080', '-framerate', '60',
                                '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '15',
                                '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT / 'shield.mp4'],
                               stdin=renderer.stdout, check=True)
            finally:
                renderer.stdout.close()
            if renderer.wait():
                raise RuntimeError('D3D9 preview failed')


if __name__ == '__main__':
    main()
