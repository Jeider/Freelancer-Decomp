"""Exercise the actual gas-mine draw, including overlap and scene depth."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

import numpy as np
from PIL import Image

from build_asf_hq import compiler_env

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/gas_puff/runtime'
SHADER = ROOT / 'DATA_EXTRA/SHADERS/gas_puff_volume.hlsl'
TEXTURE = ROOT / 'DATA_EXTRA/VOLUMETRIC/gas_puff.bin'
if '--baseline' in sys.argv:
    OUT = OUT / 'contrast/before'
    SHADER = Path('D:/Games/FL_MOD/DATA_EXTRA/SHADERS/gas_puff_volume.hlsl')
elif '--contrast' in sys.argv:
    OUT = OUT / 'contrast/after'


def frame(name):
    with Image.open(OUT / (name + '.png')) as img:
        return np.asarray(img.convert('RGB')).astype(int)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    cl, env = compiler_env()
    env['TEMP'] = env['TMP'] = str(OUT)
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(ROOT / 'bin') + ';' + env['PATH']
    exe = OUT / 'check.exe'
    subprocess.run([cl / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/DNOMINMAX',
                    '/D_CRT_SECURE_NO_WARNINGS', Path(__file__).with_suffix('.cpp').resolve(), '/Fe' + str(exe),
                    '/link', 'd3d9.lib', 'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],
                   env=env, cwd=OUT, check=True)
    args = [exe, SHADER, TEXTURE]
    subprocess.run(args, cwd=OUT, env=env, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    base = frame('overlap')
    empty = frame('empty')
    assert np.array_equal(base, frame('reverse'))
    assert np.array_equal(base, frame('paused'))
    assert np.array_equal(frame('behind'), empty)
    assert np.array_equal(frame('clip')[:, :480], empty[:, :480])
    assert np.array_equal(frame('clip')[:, 480:], base[:, 480:])
    assert (frame('flash') - base).max() > 25
    for name in ('medium', 'low', 'fog', 'front', 'back'):
        assert np.any(frame(name) != base), name
    front = frame('front') - empty
    back = frame('back') - empty
    overlap = (front.max(2) > 8) & (back.max(2) > 8)
    assert overlap.sum() > 1000
    loss = (front + back - (base - empty))[overlap].mean()
    assert loss > 0
    checks = {'overlap_pixels': int(overlap.sum()), 'attenuation': round(float(loss), 3),
              'order_independent': True, 'depth_clip': True, 'paused': True}
    for name in ('overlap', 'field', 'far', 'inside', 'aligned'):
        pixels = frame(name)
        changed = int((np.abs(pixels - empty).max(2) >= 5).sum())
        assert changed > 100
        assert (pixels.min(2) > 250).sum() == 0
        checks[name] = dict(changed=changed, peak=int(pixels.max()))
    sky = frame('sky')
    for name in ('bright', 'bright_field', 'bright_far', 'bright_medium', 'bright_low'):
        # Compare the same pixels against the unobscured sky. Subtract the
        # background before measuring local contrast between neighbours.
        delta = (frame(name) - sky).mean(axis=2)
        edge = np.hypot(*np.gradient(delta))
        checks[name] = dict(contrast=round(float(np.sqrt(np.mean(delta**2))), 3),
                            detail=round(float(np.sqrt(np.mean(edge**2))), 3),
                            visible=int((abs(delta) > 20).sum()))
        assert checks[name]['visible'] > 10
    checks['files'] = {str(f.relative_to(ROOT) if f.is_relative_to(ROOT) else f): hashlib.sha256(f.read_bytes()).hexdigest()
                       for f in (SHADER, TEXTURE, ROOT / 'src/freelancer/Client/gas_puff_geometry.h')}
    print(checks, flush=True)
    (OUT / 'gpu.json').write_text(json.dumps(checks, indent=2))
    if '--movie' not in sys.argv:
        return
    clips = [('movie', 'overlap.mp4')]
    if '--contrast' in sys.argv or '--baseline' in sys.argv:
        clips = [('bright', 'overlap.mp4'), ('approach', 'approach.mp4')]
    for mode, filename in clips:
        with subprocess.Popen([*args, mode], cwd=OUT, env=env, stdout=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as renderer:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra',
                            '-s', '960x540', '-r', '30', '-i', '-', '-c:v', 'libx264', '-crf', '15',
                            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', filename],
                           cwd=OUT, stdin=renderer.stdout, check=True)
            if renderer.wait():
                raise RuntimeError('GPU preview failed')


if __name__ == '__main__':
    main()
