"""Exercise the client's radial fade and the production shader on a hidden D3D9 device."""
from pathlib import Path
import subprocess
import tempfile

from check_object_volume import ROOT, GAME, compiler_env, function


def main():
    source = ROOT / 'src/freelancer/Client/nebula_object_fade.inl'
    shader_dir = ROOT / 'DATA_EXTRA/SHADERS'
    out = ROOT / 'out/graphics_settings/nebula_object_fog/distant_surfaces'
    out.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    env['INCLUDE'] = ';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper()) + ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(ROOT / 'bin') + ';' + str(GAME / 'bin') + ';' + env['PATH']

    with tempfile.TemporaryDirectory(dir=out) as folder:
        probe = Path(folder)
        env['TEMP'] = env['TMP'] = folder
        code = function(source.read_text(encoding='utf-8-sig'), 'void SetObjectFadeRange(')
        (probe / 'object_range.inl').write_text(code, encoding='utf-8')
        (probe / 'cache').mkdir()
        exe = probe / 'distance.exe'
        command = [str(compiler / 'cl.exe'), '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17',
                   '/utf-8', '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/Isrc/RP9', '/Isrc/include',
                   '/I' + folder, 'tools/nebula_control/check_object_distance.cpp',
                   '/Fo' + str(probe / 'distance.obj'), '/Fe' + str(exe), '/link',
                   'd3d9.lib', 'user32.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib']
        subprocess.run(command, cwd=ROOT, env=env, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        result = subprocess.run([exe, str(shader_dir) + '/', probe / 'cache'], cwd=probe, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        print(result.stdout, end='')
        result.check_returncode()
        assert 'PASS monotone radial fade' in result.stdout


if __name__ == '__main__':
    main()
