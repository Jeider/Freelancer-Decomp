"""Offline D3D9 comparison using the client [Exterior] geometry and installed TXM files."""
from pathlib import Path
import subprocess
import tempfile
import struct
import hashlib
import json
import sys

from build_asf_hq import compiler_env

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
GAME = Path('D:/Games/FL_MOD')
OUT = ROOT / 'out/graphics_settings/nebula_exterior/sigma8/ribbons'
SHADER = ROOT / 'DATA_EXTRA/SHADERS/nebula_exterior.hlsl'


def mips(path, texture):
    data = path.read_bytes()
    header = struct.unpack_from('<14I', data)
    tree, names, base = header[2], header[6], header[9]

    def read(offset, parent):
        while True:
            sibling, name, flags, _, child, _, _, size = struct.unpack_from('<8I', data, tree + offset)
            start = names + name
            key = data[start:data.index(0, start)].decode('ascii')
            if flags & 16 and child:
                yield from read(child, key)
            elif parent == texture and key.startswith('MIP'):
                yield key, data[base + child:base + child + size]
            if not sibling:
                break
            offset = sibling

    return dict(read(0, ''))


def build(work, filename):
    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] = str(sdk / 'Include') + ';' + env['INCLUDE']
    env['LIB'] = str(sdk / 'Lib/x86') + ';' + env['LIB']
    source = (CLIENT / 'cli_nebula.cpp').read_text(encoding='utf-8')
    geometry = source[source.index('void NebulaOrientBolts('):source.index('void FNebulaEffect::Update(')]
    geometry += source[source.index('namespace\n{', source.index('void NebulaUpdate(')):
                       source.index('\n}', source.index('void NebulaDrawBolts(')) + 2]
    exterior = (CLIENT/'nebula_exterior.cpp').read_text(encoding='utf-8')
    volume = (CLIENT/'nebula_volume.cpp').read_text(encoding='utf-8')
    detail = exterior[exterior.index('float NearbyDetail('):exterior.index('\n        }', exterior.index('float NearbyDetail('))+10]
    mix = volume[volume.index('float ExteriorVolumeMix('):volume.index('\n    }', volume.index('float ExteriorVolumeMix('))+6]
    textures = GAME / 'DATA/SOLAR/NEBULA'
    profiles = exterior[exterior.index('struct FRibbons'):exterior.index('struct FField')]
    (work / 'lens.inl').write_text(exterior[exterior.index('struct FLensVertex'):exterior.index('std::vector<FWin3DVertex>')])
    (work / 'geometry.inl').write_text(geometry, encoding='utf-8')
    (work / 'distance.inl').write_text(detail + '\n' + mix + '\n' + profiles, encoding='utf-8')
    for file, name in [('edge', 'edge_circle'), ('edge', 'edge_exterior'),
                       ('generic', 'nebula_circle2'), ('generic_exterior', 'generic_exterior'),
                       ('crow_main', 'crow_circle'), ('crow_exterior', 'crow_exterior'),
                       ('walker', 'walker_exterior'), ('walker', 'walker_circle'),
                       ('white', 'white_exterior'), ('white', 'white_circle')]:
        if filename.stem == 'sigma8_exterior' and file not in ('edge', 'generic', 'generic_exterior'):
            continue
        levels = mips(textures / (file + '.txm'), name)
        if 'MIPS' in levels:
            (work / f'{name}.dds').write_bytes(levels['MIPS'])
            continue
        for i in range(7):
            (work / f'{name}_{i}.tga').write_bytes(levels[f'MIP{i}'])
    build = subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/O2', '/EHsc', '/MT', '/utf-8',
                    '/I' + str(work), filename, '/link', 'd3d9.lib', 'd3dx9.lib', 'user32.lib'],
                   cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    if build.returncode:
        print(build.stdout.decode('cp1251', 'replace'))
        build.check_returncode()
    return env


def preview():
    OUT.mkdir(exist_ok=True, parents=True)
    filename = Path(__file__).with_suffix('.cpp')
    with tempfile.TemporaryDirectory(prefix='sigma8_exterior_') as folder:
        work = Path(folder)
        env = build(work, filename)
        target = work if '--compare' in sys.argv else OUT
        result = subprocess.run([work / 'sigma8_exterior.exe', SHADER, target], cwd=work, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        report = result.stdout.decode('utf-8', 'replace')
        print(report)
        result.check_returncode()
        if '--compare' in sys.argv:
            from PIL import Image, ImageChops
            maxima = {}
            for path in work.glob('neb*_both_*.png'):
                with Image.open(OUT / path.name) as old, Image.open(path) as new:
                    diff = ImageChops.difference(old.convert('RGB'), new.convert('RGB'))
                    maxima[path.name] = max(high for low, high in diff.getextrema())
            print('Maximum RGB differences relative to Sigma-8 ribbons', maxima)
            assert len(maxima) == 18 and max(maxima.values()) <= 1
            return
        if '--frames' in sys.argv:
            return
        for field in [4, 1, 2, None]:
            output = OUT / (f'neb{field}_fixed.mp4' if field else 'flight.mp4')
            args = [work / 'sigma8_exterior.exe', SHADER, OUT, '--video']
            if field:
                args.append(str(field))
            with subprocess.Popen(args, cwd=work, env=env,
                                  stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as frames:
                subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo',
                                '-pix_fmt', 'bgra', '-s', '1440x810', '-r', '30', '-i', '-', '-an',
                                '-vcodec', 'libx264', '-preset', 'fast', '-crf', '12', '-pix_fmt', 'yuv420p',
                                '-movflags', '+faststart', output], stdin=frames.stdout,
                               check=True, creationflags=subprocess.CREATE_NO_WINDOW)
                assert frames.wait() == 0
        files = [SHADER, CLIENT/'cli_nebula.cpp', CLIENT/'nebula_exterior.cpp', CLIENT/'nebula_volume.cpp', filename,
                 SHADER.parent/'nebula_volume.hlsl', CLIENT/'win3d_immediate.cpp']
        evidence = dict(gpu=report, sources={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files})
        (OUT / 'gpu.json').write_text(json.dumps(evidence, indent=2))
        (OUT / 'index.html').write_bytes(Path(__file__).with_suffix('.html').read_bytes())


if __name__ == '__main__':
    preview()
