"""Check the Win7 startup dependencies without running the client or server."""
from pathlib import Path
import argparse
import re
import struct
import subprocess


GAME = Path('D:/Games/FL_MOD')
LAUNCHER = Path('D:/work/FLLauncher/build/NomadLauncher.exe')
VC = Path('C:/Program Files/Microsoft Visual Studio/2022/Community/VC')
NEW_APIS = {
    'BCryptHash', 'CreateFile2', 'GetSystemTimePreciseAsFileTime', 'GetTempPath2W',
    'GetDpiForWindow', 'SetProcessDpiAwarenessContext', 'GetCurrentThreadStackLimits',
    'GetThreadDescription', 'SetThreadDescription', 'GetOverlappedResultEx',
    'WaitOnAddress', 'WakeByAddressSingle', 'WakeByAddressAll', 'IsWow64Process2',
    'CreateDXGIFactory2', 'RoGetActivationFactory', 'RoInitialize', 'WindowsCreateString',
}


def dump(path, mode):
    return subprocess.check_output([dumpbin, '/nologo', mode, path]).decode('latin1')


def check(path, machine):
    with path.open('rb') as exe:
        exe.seek(60)
        exe.seek(int.from_bytes(exe.read(4), 'little'))
        header = exe.read(96)
    assert header[:4] == b'PE\0\0' and struct.unpack_from('<H', header, 4)[0] == machine, path
    assert struct.unpack_from('<HH', header, 24 + 48) <= (6, 1), path

    module = None
    for line in dump(path, '/imports').splitlines():
        if ' Summary' in line:
            break
        if re.fullmatch(r'    \S+\.dll\s*', line, re.I):
            module = line.strip().lower()
            assert not module.startswith(('api-ms-win-core-winrt', 'ext-ms-win-')), (path, module)
            assert module not in ('combase.dll', 'api-ms-win-core-synch-l1-2-0.dll'), (path, module)
            if machine == 0x8664:
                # The launcher must run before it can offer to install the x86 CRT.
                assert not module.startswith(('msvcp', 'vcruntime', 'api-ms-win-crt')), (path, module)
        match = re.fullmatch(r'\s+[0-9A-F]+ (\S+)', line)
        if not module or not match:
            continue
        name = match[1]
        assert name not in NEW_APIS, (path, module, name)
        if module in exports:
            assert name in exports[module], (path, module, name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launcher', type=Path, default=LAUNCHER)
    parser.add_argument('--client', type=Path, default=GAME/'bin/freelancer.exe')
    parser.add_argument('--vc', type=Path, default=VC)
    args = parser.parse_args()
    dumpbin = max(args.vc.glob('Tools/MSVC/14.4*/bin/Hostx64/x64/dumpbin.exe'))
    crt = max(args.vc.glob('Redist/MSVC/14.44.*/x86/Microsoft.VC143.CRT'))
    exports = {}
    for dll in ('msvcp140.dll', 'vcruntime140.dll'):
        exports[dll] = set(re.findall(r'^\s+\d+\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)',
                                      dump(crt/dll, '/exports'), re.M))
        assert exports[dll], dll
        check(crt/dll, 0x14c)

    check(args.launcher, 0x8664)
    names = (GAME/'BUILDS/bin_dependencies.txt').read_text(encoding='utf-8-sig').splitlines()
    count = 0
    for name in names:
        # lod_meshopt is a 64-bit asset authoring tool. The optional neural
        # renderer has separate OS and driver requirements.
        if name == 'bin/lod_meshopt.dll':
            continue
        if name.startswith('bin/') and name.count('/') == 1 and name.endswith(('.dll', '.exe')):
            check(args.client if name == 'bin/freelancer.exe' else GAME/name, 0x14c)
            count += 1
    assert count and 'bin/freelancer.exe' in names
    print(f'PASS: x64 launcher, {count} Win32 game binaries, v143 CRT exports, known incompatible imports')
