"""Build the Win32 RP9 texture test and replay the Sigma-8 background in isolation.

First run tools/shader_startup/build.py --renderer-only --build-dir out/graphics_settings/texture_precision/build.
The camera fit comes from the original Sigma-8 seam study.
"""
from pathlib import Path
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
OUT = ROOT / 'out/graphics_settings/texture_precision'
BUILD = OUT / 'release/build' if '--release' in sys.argv else OUT / 'build'
SRC = OUT / 'release/src' if '--release' in sys.argv else ROOT / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
from repair_panel_normals import leaves


def make_scene(work):
    # The Sigma-8 background consists of two opaque, vertex-tinted clouds.
    asset = GAME / 'DATA/SOLAR/STARS_MOD/sig8_nebula.cmp'
    data = asset.read_bytes()
    nodes = {p[3:]: b for p, _, b in leaves(data)[1]}

    def mesh(part, file):
        name = nodes[f'Cmpnd/{part}/File name'].rstrip(b'\0').decode()
        ref = nodes[name + '/VMeshPart/VMeshRef']
        start, count, first, length, group, groups = struct.unpack_from('<6H', ref, 8)
        assert start == first == group == 0 and groups == 1
        model = nodes[f'VMeshLibrary/data.solar.starsphere.{file}.lod0-142.vms/VMeshData']
        n, indices, fvf, verts = struct.unpack_from('<4H', model, 8)
        assert fvf == 0x142 and count <= verts and length == struct.unpack_from('<H', model, 24)[0]
        offset = 16 + 12*n
        faces = np.frombuffer(model, '<H', length, offset)
        vb = np.frombuffer(model, '<f4', count*6, offset + 2*indices).reshape(count, 6)
        center = np.array(struct.unpack_from('<3f', ref, 44))
        return vb, faces, center

    # Reuse the angles fitted to the user's view in the seam study.
    yaw, pitch, roll = .73437026, .09141058, -.072648
    c, s = np.cos(yaw), np.sin(yaw)
    forward = np.array([s*np.cos(pitch), np.sin(pitch), c*np.cos(pitch)])
    right = np.array([-c, 0, s])
    up = np.cross(right, forward)
    basis = np.array([right*np.cos(roll) + up*np.sin(roll), up*np.cos(roll) - right*np.sin(roll), forward])
    edge, triangles, center = mesh('Part_neb_edge', 'starsphere_bw06_fp7')
    clouds, base, _ = mesh('Root', 'starsphere_rh02')
    fix = np.array(struct.unpack_from('<12f', nodes['Cmpnd/Cons/Fix'], 128))
    xyz = edge[:, :3] @ fix[3:].reshape(3, 3).T + fix[:3] + center
    for target, vertices, faces, positions in [('edge', edge, triangles, xyz),
                                                ('clouds', clouds, base, clouds[:, :3] + center)]:
        buffer = vertices.copy()
        buffer[:, :3] = positions @ basis.T
        buffer[faces].tofile(work / (target + '.vb'))
    (work / 'clouds.dds').write_bytes(nodes['Texture library/clouds_rh/MIPS'])

    prefix = 'Texture library/polynebgreen3.tga021108133220/MIP'
    count = sum(key.startswith(prefix) for key in nodes)
    pixels = 0
    for i in range(count):
        blob = nodes[prefix + str(i)]
        w, h, bits, flags = struct.unpack_from('<HHBB', blob, 12)
        assert blob[:3] == b'\0\0\2' and w == h == 2048 >> i and flags & 0x30 == 0
        assert bits in (24, 32)
        # Match DecodeTgaTexture's bottom-up storage. Expand opaque RGB only in
        # the temporary fixture so both test inputs have exactly the same colours.
        src = np.frombuffer(blob, 'u1', w*h*(bits//8), 18).reshape(w*h, bits//8)
        bgra = np.full((w*h, 4), 255, dtype=np.uint8)
        bgra[:, :bits//8] = src
        bgra.tofile(work / f'edge{i}.bgra')
        pixels += w*h
    return dict(asset=str(asset), sha256=hashlib.sha256(data).hexdigest(),
                levels=count, rgb_pixels=pixels)


def main():
    # Match the exact MSVC toolset that wrote the link-time code generation objects.
    state = (BUILD/'obj/RP9/RP9.tlog/RP9.lastbuildstate').read_text(encoding='utf-8-sig')
    version = state.split('VCToolsVersion=')[1].split(':')[0]
    windows = state.split('TargetPlatformVersion=')[1].split(':')[0]
    vc = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC') / version
    compiler = vc/'bin/Hostx64/x86'
    kits = Path('C:/Program Files (x86)/Windows Kits/10')
    include = kits/'Include'/windows
    lib = kits/'Lib'/windows
    sdk = Path('C:/DXSDK_Jun10')
    env = dict(os.environ)
    env['INCLUDE'] = ';'.join(map(str, [vc/'include', include/'ucrt', include/'shared', include/'um', sdk/'Include']))
    env['LIB'] = ';'.join(map(str, [vc/'lib/x86', lib/'ucrt/x86', lib/'um/x86']))
    env['PATH'] = ';'.join(map(str, [compiler, kits/'bin'/windows/'x86', GAME/'bin', env['PATH']]))
    source = Path(__file__).with_suffix('.cpp')
    args = [compiler/'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/DRP_DIRECT3D9',
            '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX', '/DFREELANCER_DLSS5',
            '/I'+str(SRC/'RP9'), '/I'+str(SRC/'include'), source, '/Fecheck.exe',
            *[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9', 'RP9Ex', 'Mgsdb')],
            '/link', '/LTCG', '/LIBPATH:'+str(ROOT/'bin'), 'dacom.lib', 'd3d9.lib', 'ddraw.lib',
            'version.lib', sdk/'Lib/x86/d3dx9.lib', sdk/'Lib/x86/DxErr.lib',
            'legacy_stdio_definitions.lib', 'user32.lib', 'gdi32.lib']
    assert (BUILD/'obj/RP9/RP9.obj').stat().st_mtime >= (SRC/'RP9/RP9.cpp').stat().st_mtime
    with tempfile.TemporaryDirectory(prefix='probe_', dir=OUT) as folder:
        work = Path(folder)
        env['TEMP'] = env['TMP'] = folder
        env['FREELANCER_SHADER_CACHE_DIR'] = folder
        opts = dict(cwd=work, env=env, creationflags=subprocess.CREATE_NO_WINDOW, timeout=120)
        compile_test = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **opts)
        if compile_test.returncode:
            print(compile_test.stdout.decode('cp1251', errors='replace'), flush=True)
            compile_test.check_returncode()
        report = make_scene(work)
        run = subprocess.run([work/'check.exe', str(report['levels'])], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, **opts)
        print(run.stdout.decode('cp1251', errors='replace'), flush=True)
        run.check_returncode()
        assert b'PASS' in run.stdout
        (OUT / 'gpu.log').write_bytes(run.stdout)
        for file in ('legacy.png', 'full.png'):
            (OUT/file).write_bytes((work/file).read_bytes())
    before = np.array(Image.open(OUT/'legacy.png').convert('RGB')).astype(int)
    after = np.array(Image.open(OUT/'full.png').convert('RGB')).astype(int)
    delta = np.abs(after - before)
    assert before.shape == (768, 1360, 3) and np.any(delta)
    report.update(changed_pixels=int(np.any(delta, axis=2).sum()), peak_rgb=int(delta.max()),
                  overhead_bytes=report['rgb_pixels']*2,
                  renderer_sha256=hashlib.sha256((BUILD/'bin/RP9.dll').read_bytes()).hexdigest())
    print(report)
    (OUT / 'gpu.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    os.chdir(ROOT)
    main()
