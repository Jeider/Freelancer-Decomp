"""Offline renderer audit. Private desktop; no game launch or installation."""
from pathlib import Path
import argparse, ctypes, json, os, shutil, subprocess, sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/render_audit'
PROBE = OUT / 'probe'
BUILD = OUT / 'build'


def run_hidden(action, entry=None):
    ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    if os.environ.get('FL_RENDER_AUDIT_DESKTOP'):
        return
    from ctypes import wintypes as W
    u = ctypes.WinDLL('user32', use_last_error=True)
    u.CreateDesktopW.argtypes = (W.LPCWSTR, W.LPCWSTR, ctypes.c_void_p, W.DWORD, W.DWORD, ctypes.c_void_p)
    u.CreateDesktopW.restype = W.HANDLE
    u.CloseDesktop.argtypes = (W.HANDLE,)
    name = 'FreelancerRenderAudit_' + str(os.getpid())
    desktop = u.CreateDesktopW(name, None, None, 0, 0x01ff, None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    env = os.environ.copy()
    env['FL_RENDER_AUDIT_DESKTOP'] = name
    si = subprocess.STARTUPINFO()
    si.lpDesktop = name
    OUT.mkdir(parents=True, exist_ok=True)
    log = OUT / (action + '_hidden.log')
    try:
        with log.open('wb') as f:
            r = subprocess.run([sys.executable, '-B', entry or __file__, action], cwd=ROOT,
                               env=env, startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW,
                               stdout=f, stderr=subprocess.STDOUT, timeout=1800)
    finally:
        u.CloseDesktop(desktop)
    print(log.read_text(errors='replace')[-5500:])
    raise SystemExit(r.returncode)


def module():
    sys.path.insert(0, str(ROOT / 'tools/base_interiors'))
    import performance
    performance.OUT, performance.PROBE, performance.BUILD = OUT, PROBE, BUILD
    return performance


def build():
    module().build()


def check():
    p = module()
    m = json.loads((OUT / 'build.json').read_text())
    for name, digest in m['sources'].items():
        assert p.base.digest(ROOT / name) == digest, name
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / 'bin').mkdir(exist_ok=True)
    maps = PROBE / 'DATA_EXTRA/ROOM_MATERIALS'
    maps.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p.GAME / 'DATA_EXTRA/ROOM_MATERIALS/finishes.ini', maps / 'finishes.ini')
    shutil.copy2(p.GAME / 'DATA_EXTRA/ROOM_MATERIALS/profiles.txt', maps / 'profiles.txt')
    # This fixture has its own INI; no profile or user settings are changed.
    (PROBE / 'bin/nomad_legacy_engine.ini').write_text('[Render]\nplanet_atmosphere = 1\nroom_materials = 1\n')
    compiler, env = p.base.compiler_env()
    env['INCLUDE'] = ';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper()) + ';C:/DXSDK_Jun10/Include'
    env['PATH'] = str(p.GAME / 'bin') + ';' + env['PATH']
    env['TEMP'] = env['TMP'] = str(PROBE)
    args = [compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17',
            '/DRP_DIRECT3D9', '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
            '/DNOMINMAX', '/DFREELANCER_DLSS5', '/I' + str(ROOT / 'src/RP9'),
            '/I' + str(ROOT / 'src/include'), ROOT / 'tools/graphics_settings/audit_render.cpp',
            '/Fobin/audit.obj', '/Febin/audit.exe',
            *[BUILD / 'obj/RP9' / (n + '.obj') for n in ('RP9', 'RP9Ex', 'Mgsdb')],
            '/link', '/LTCG', '/LIBPATH:' + str(ROOT / 'bin'), 'dacom.lib', 'd3d9.lib',
            'ddraw.lib', 'version.lib', 'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib',
            'C:/DXSDK_Jun10/Lib/x86/DxErr.lib', 'legacy_stdio_definitions.lib', 'user32.lib', 'gdi32.lib']
    p.run('compile', args, env)
    p.run('measure', [PROBE / 'bin/audit.exe'], env)
    (OUT / 'checks.json').write_text(json.dumps({'build': p.base.digest(OUT / 'build.json'),
        'fixture': p.base.digest(ROOT / 'tools/graphics_settings/audit_render.cpp'),
        'measurement': p.base.digest(OUT / 'measure.log')}, indent=2))


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('action', choices=('build', 'check'))
    action = a.parse_args().action
    run_hidden(action)
    globals()[action]()
