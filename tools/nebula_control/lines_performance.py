"""Synthetic camera paths in both rh_mnh ellipsoids, using the installed Lines field."""
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

import badlands_quality as quality
from badlands_quality import GAME, ROOT, reference, task


def rotation(angle):
    a = np.radians(angle)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def badlands_frames(probe, field):
    quality.OUT = probe
    case = quality.inputs()[1]
    profile = case['settings']
    raw = np.fromfile(case['constants'], '<f4').reshape(-1, 4)
    assert case['style'] == 'badlands' and raw[10, 0] == 74
    assert not raw[35, 1] and not raw[103, 3] and np.count_nonzero(raw[29:35, 1]) == 4
    system = reference.read(GAME/'DATA/UNIVERSE/SYSTEMS_MOD/RH_MUNCHEN/rh_mnh.ini')
    zones = {v['nickname'].lower(): v for n, v in reference.sections(system) if n == 'zone'}
    pixels = np.fromfile(field, '<u4', offset=16)
    assert pixels.size == 128**3
    histogram = np.bincount((pixels >> 16) & 255, minlength=256)
    above = np.cumsum(histogram[::-1])
    coverage, softness = map(float, raw[16, :2])
    lo = 255 - np.searchsorted(above, coverage * pixels.size)
    hi = 255 - np.searchsorted(above, coverage * (1 - softness) * pixels.size)
    raw[16, :2] = lo/255, 1/max((hi-lo)/255, .01)
    raw[91, 3] = raw[16, 0] + .5/raw[16, 1]
    scale = float(profile['resolution_scale'])
    w, h = 1360, 768
    lw, lh = int(w*scale), int(h*scale)
    raw[2, 1:] = h/w, .5/w, .5/h
    raw[36, :2] = lw, lh
    raw[78, 1] = 2*raw[2, 1]/lh
    raw[79, 3] = 1/5000
    frames = []
    for view in range(16):
        for number in (1, 2):
            zone = zones[f'zone_rh_mnh_neb{number}_nebula']
            centre = np.fromstring(zone['pos'], sep=',')
            radii = np.fromstring(zone['size'], sep=',')
            yaw = np.fromstring(zone['rotate'], sep=',')[1]
            c = raw[:112].copy()
            c[3:6, :3] = rotation(view*47 + number*18)
            c[7:10, :3] = rotation(-yaw) / radii[:, None]
            c[6, :3] = rotation(view*33) @ [0, 0, 500 + 960*view]
            assert np.linalg.norm(c[7:10, :3] @ c[6, :3])**2 + .0001 < c[89, 3]
            sun = -centre - c[6, :3]
            c[25, :3] = sun / np.linalg.norm(sun)
            c[27, :3] = c[25, :3] * [1, 1 + c[12, 3], 1]
            if view % 2:
                c[10, 0] = 64
            if view % 4 >= 2:
                c[35, 0] = 1
                c[37] = 0, 0, 500, 4
                c[45] = 1/3000, 0, 0, -1
                c[53] = 0, 1/3000, 0, 3004
                c[61] = 0, 0, 1/3000, 0
                c[108] = 0, 0, 500, 2250**2
            p = np.zeros((28, 4), dtype='<f4')
            p[0] = c[0]
            p[1] = lw, lh, 1/lw, 1/lh
            p[2] = .5/w, .5/h, .06, 0
            p[3] = raw[112]
            p[4:9] = c[1:6]
            p[14:18] = c[93:97]
            p[18, 2] = 1
            p[19:23] = c[6:10]
            p[19, 3] = 1
            p[23, :3] = p[24, :3] = np.array([10, 7, 30])/255
            p[25] = c[108]
            p[26] = 1, c[89, 3], c[10, 1], 0
            p[27] = c[106, 0], 1/c[106, 1], c[106, 1], 0
            frames.append(np.vstack((c, p)))
    return np.array(frames, dtype='<f4')


def shafts():
    shader = Path('DATA_EXTRA/SHADERS/nebula_sun_rays.hlsl')
    assert (ROOT/shader).read_bytes() == (GAME/shader).read_bytes()
    with tempfile.TemporaryDirectory(dir=task.OUT) as folder:
        temp = Path(folder)
        compiler, env = task.base.compiler_env()
        env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
        env['TMP'] = env['TEMP'] = folder
        task.run('shafts_compile', [compiler/'cl.exe', '/nologo', '/EHsc', '/MT', '/O2', '/std:c++17',
            '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I'+str(ROOT/'src/RP9'),
            ROOT/'tools/nebula_control/badlands_shafts_gpu.cpp',
            '/Fo'+str(temp/'gpu.obj'), '/Fe'+str(temp/'gpu.exe'), '/link', 'user32.lib', 'd3d9.lib',
            'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'], env)
        task.run('shafts', [temp/'gpu.exe', str(ROOT/shader.parent)+'/'], env, cwd=temp)
        for file in ('gpu.json', 'timings.csv'):
            shutil.copyfile(temp/file, task.OUT/('shafts_'+file))


if __name__ == '__main__':
    task.OUT = task.hidden.OUT = task.OUT/'integrator'
    task.OUT.mkdir(parents=True, exist_ok=True)
    task.hidden.run_hidden(sys.argv[1], __file__)
    if sys.argv[1] == 'shafts':
        shafts()
