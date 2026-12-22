"""Build the story notification and WAV loader against the installed game ABI."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import struct
from check_light_grid import ROOT, OUT, compiler_env

build = OUT / 'build'
binary = build / 'bin'
game = Path('D:/Games/FL_MOD/bin')
msbuild = 'C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe'


def server_imports(compiler, env):
    dll = game / 'Server.dll'
    data = dll.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count = struct.unpack_from('<H', data, pe+6)[0]
    optional = struct.unpack_from('<H', data, pe+20)[0]
    segments = []
    for i in range(count):
        off = pe+24+optional+40*i
        size, start, raw = struct.unpack_from('<III', data, off+8)
        flags = struct.unpack_from('<I', data, off+36)[0]
        segments.append((start, start+max(size, raw), bool(flags & 0x20000000)))
    listing = subprocess.check_output([compiler/'dumpbin.exe', '/exports', dll], env=env, text=True)
    lines = ['LIBRARY Server.dll', 'EXPORTS']
    for ordinal, address, name in re.findall(r'^\s+(\d+)\s+[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)', listing, re.M):
        code = next(code for lo, hi, code in segments if lo <= int(address, 16) < hi)
        lines.append(f'    {name} @{ordinal}' + ('' if code else ' DATA'))
    assert len(lines) > 100
    definition = build / 'imports/Server.def'
    definition.write_text('\n'.join(lines)+'\n', encoding='ascii')
    subprocess.run([compiler/'lib.exe', '/nologo', '/machine:x86', '/def:'+str(definition),
                    '/out:'+str(binary/'Server.lib')], env=env, check=True)


if __name__ == '__main__':
    assert shutil.disk_usage(ROOT).free > 4 * 1024**3 and (binary/'Common.lib').exists()
    compiler, env = compiler_env()
    env['LIB'] = str(binary) + os.pathsep + env['LIB']
    server_imports(compiler, env)
    for project in ['Content', 'SoundManager']:
        obj = build/'obj'/project
        obj.mkdir(parents=True, exist_ok=True)
        args = [msbuild, ROOT/'src'/project/(project+'.vcxproj'), '/t:Build',
                '/p:Configuration=Release', '/p:Platform=Win32', '/p:PlatformToolset=v145',
                '/p:FreelancerRp9=1', '/p:FreelancerDlss5=1', '/p:FreelancerRpgWorld=1',
                '/p:Dx8SdkDir=C:/DXSDK', '/p:Dx9SdkDir=C:/DXSDK_Jun10',
                '/p:BuildProjectReferences=false', '/p:FlASanOutDir='+str(binary),
                '/p:OutDir='+str(binary)+'/', '/p:IntDir='+str(obj)+'/', '/m:4', '/nr:false', '/v:minimal', '/nologo']
        log = obj/'build.log'
        with log.open('wb') as stream:
            result = subprocess.run(args, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            print(log.read_text(encoding='utf-8', errors='replace')[-3500:])
        result.check_returncode()
        print('PASS', project, flush=True)
