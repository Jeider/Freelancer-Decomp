"""Compare the original gas mine with the RP9 shader in a hidden D3D9 window."""
from pathlib import Path
import struct
import subprocess
import sys

from build_asf_hq import compiler_env

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/gas_puff'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT / 'tools'))
from repair_panel_normals import leaves


def asset(name, suffix):
    data = (GAME / 'DATA/SOLAR' / name).read_bytes()
    return next(blob for path, _, blob in leaves(data)[1] if path.lower().endswith(suffix))


def main():
    volume = '--volume' in sys.argv
    out = OUT / 'volume' if volume else OUT
    out.mkdir(exist_ok=True, parents=True)
    cl, env = compiler_env()
    env['TEMP'] = env['TMP'] = str(out)
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(ROOT / 'bin') + ';' + env['PATH']
    sdk = Path('C:/Program Files (x86)/Windows Kits/10/bin')
    fxc = sorted(sdk.glob('10.*/x86/fxc.exe'))[-1]
    for profile in ('vs', 'ps'):
        subprocess.run([fxc, '/nologo', '/O3', '/E', profile.upper() + 'Main', '/T', profile + '_3_0',
                        '/Fo', profile + '.bin', '/Fc', profile + '.asm', ROOT / 'DATA_EXTRA/SHADERS/gas_puff.hlsl'],
                       env=env, cwd=out, check=True)
    if volume:
        import gas_puff_volume
        texture = out / 'cloud.bgra'
        if (not texture.exists() or texture.stat().st_size != 128**3 * 4 or
                texture.stat().st_mtime < Path(gas_puff_volume.__file__).stat().st_mtime):
            gas_puff_volume.bake(texture)
        shader = Path(__file__).with_name('gas_puff_volume.hlsl').resolve()
        for profile in ('vs', 'ps'):
            subprocess.run([fxc, '/nologo', '/O3', '/E', profile.upper() + 'Cloud', '/T', profile + '_3_0',
                            '/Fo', profile + '_cloud.bin', '/Fc', profile + '_cloud.asm', shader],
                           env=env, cwd=out, check=True)
    mesh = asset('asteroids/models/mine_gas.3db', '/vmeshdata')
    _, _, groups, count, fvf, verts = struct.unpack_from('<II4H', mesh)
    assert (groups, count, fvf, verts) == (1, 72, 0x112, 66)
    with (out / 'gas.mesh').open('wb') as stream:
        for index in struct.unpack_from('<72H', mesh, 28):
            x, y, z, _, _, _, u, v = struct.unpack_from('<8f', mesh, 172 + index * 32)
            stream.write(struct.pack('<8f', x, y, z, 0, 0, 0, u, v))
    (out / 'gas.tga').write_bytes(asset('ast_gas_mine.mat', '/new_gas.tganew_gas_alpha.tga/mip0'))
    exe = out / 'check.exe'
    subprocess.run([cl / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/DNOMINMAX',
                    '/D_CRT_SECURE_NO_WARNINGS', Path(__file__).with_suffix('.cpp').resolve(), '/Fe' + str(exe),
                    '/link', 'd3d9.lib', 'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],
                   env=env, cwd=out, check=True)
    args = [exe, 'volume'] if volume else [exe]
    test = subprocess.run(args, cwd=out, env=env, creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
    print(test.stderr.decode(errors='replace'))
    test.check_returncode()
    if '--movie' not in sys.argv:
        return
    clips = [('movie', 'gas_puff.mp4')]
    if volume:
        clips.append(('field', 'field.mp4'))
    for mode, filename in clips:
        with subprocess.Popen([*args, mode], cwd=out, env=env, stdout=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as renderer:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra',
                            '-s', '1280x480', '-r', '30', '-i', '-', '-c:v', 'libx264', '-crf', '15',
                            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', filename],
                           cwd=out, stdin=renderer.stdout, check=True)
            if renderer.wait():
                raise RuntimeError('GPU preview failed')
    if volume:
        page = Path(__file__).with_name('gas_puff_volume.html')
        (out / 'index.html').write_bytes(page.read_bytes())


if __name__ == '__main__':
    main()
