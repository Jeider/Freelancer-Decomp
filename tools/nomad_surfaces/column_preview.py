"""Render the M08 energy column with RP9 Release objects in an isolated folder."""
from pathlib import Path
import os
import shutil
import struct
import subprocess
import sys

from audit_system import DATA, ROOT, utf, walk

OUT = ROOT / 'out/graphics_settings/lair_column'
BUILD = OUT / 'build'
BIN = BUILD / 'bin'
SOURCE = Path(__file__).with_suffix('.cpp')


def main():
    if shutil.disk_usage(ROOT).free < 2 * 1024**3:
        raise RuntimeError('Insufficient disk space for preview')
    shader = Path('DATA_EXTRA/SHADERS/lair_column.hlsl')
    (BUILD / shader).parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(ROOT / shader, BUILD / shader)
    _, nodes = utf.read_tree((DATA / 'SOLAR/MISC/toroid_lair_energy.3db').read_bytes())
    mesh = next(n.blob for n in walk(nodes) if n.name == 'VMeshData')
    assert struct.unpack_from('<4H', mesh, 8) == (1, 4800, 0x312, 4800)
    assert struct.unpack_from('<I', mesh, 16)[0] == utf.crc('lair_super_energy')
    indices = struct.unpack_from('<4800H', mesh, 28)
    vertices = mesh[28 + 2 * len(indices):]
    (BUILD / 'mesh.bin').write_bytes(b''.join(vertices[i*48:(i+1)*48] for i in indices))
    (BUILD / 'toroid3.dds').write_bytes(next(n.blob for n in walk(nodes) if n.name == 'MIPS'))

    vc = sorted(Path('C:/Program Files/Microsoft Visual Studio').glob('*/Community/VC/Tools/MSVC/*'))[-1]
    sdk = Path('C:/Program Files (x86)/Windows Kits/10')
    version = sorted(p.name for p in (sdk/'Include').iterdir() if (p/'um/Windows.h').exists())[-1]
    dx = Path('C:/DXSDK_Jun10')
    env = dict(os.environ, FREELANCER_SHADER_CACHE_DIR=str(BUILD/'cache'))
    env['INCLUDE'] = ';'.join(map(str, [vc/'include', sdk/f'Include/{version}/ucrt',
        sdk/f'Include/{version}/shared', sdk/f'Include/{version}/um', dx/'Include', ROOT/'src/RP9', ROOT/'src/include']))
    env['LIB'] = ';'.join(map(str, [vc/'lib/x86', sdk/f'Lib/{version}/ucrt/x86', sdk/f'Lib/{version}/um/x86', BIN]))
    env['PATH'] = str(ROOT/'bin') + ';' + env['PATH']
    objects = [BUILD / 'obj/RP9' / (n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')]
    exe = BIN / 'column_preview.exe'
    if not exe.exists() or any(p.stat().st_mtime > exe.stat().st_mtime for p in [Path(__file__), SOURCE, *objects]):
        subprocess.run([vc/'bin/Hostx64/x86/cl.exe', '/nologo', '/O2', '/std:c++17', '/EHsc', '/MD',
            '/DRP_DIRECT3D9', '/DFREELANCER_DLSS5', '/D_ITERATOR_DEBUG_LEVEL=1', '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS',
            SOURCE, '/Fe'+str(exe), *objects, '/link', '/LTCG', 'dacom.lib', 'user32.lib', 'd3d9.lib',
            'gdi32.lib', 'ddraw.lib', 'version.lib', 'legacy_stdio_definitions.lib', dx/'Lib/x86/d3dx9.lib',
            dx/'Lib/x86/DxErr.lib'], cwd=BUILD, env=env, check=True)
    video = '--video' in sys.argv
    frames = 240 if video else 1
    output = OUT / ('column.mp4' if video else 'column.png')
    args = ['-vcodec', 'libx264', '-crf', '15', '-pix_fmt', 'yuv420p', '-movflags', '+faststart'] if video else []
    with subprocess.Popen([exe, str(frames)], cwd=BUILD, env=env, stdout=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as renderer:
        result = subprocess.run(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgra',
            '-s','1440x810','-r','30','-i','-', '-frames:v', str(frames), *args, output],
            stdin=renderer.stdout, creationflags=subprocess.CREATE_NO_WINDOW)
        renderer.stdout.close()
        if renderer.wait():
            raise RuntimeError(f'Preview failed {renderer.returncode}')
        result.check_returncode()
    print(output)


if __name__ == '__main__':
    main()
