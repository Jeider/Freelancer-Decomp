"""Build the paired trader and cargo route DLLs, preserving the installed ABI; no installation."""
from pathlib import Path
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
BUILD = OUT / 'build'
GAME = Path('D:/Games/FL_MOD/bin')
FILES = ('Server.dll', 'Server.pdb', 'Content.dll', 'Content.pdb')


def common_import_library(compiler, env, binary):
    # The repository's Common.lib may predate the installed cargo APIs.
    # Build the import table from the actual DLL, without copying/rebuilding it.
    dll = GAME / 'Common.dll'
    listing = subprocess.check_output([str(compiler / 'dumpbin.exe'), '/exports', str(dll)], env=env, text=True)
    data = dll.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, optional = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    sections = []
    for i in range(count):
        offset = pe + 24 + optional + i * 40
        size, rva, raw = struct.unpack_from('<III', data, offset + 8)
        executable = bool(struct.unpack_from('<I', data, offset + 36)[0] & 0x20000000)
        sections.append((rva, rva + max(size, raw), executable))
    rows = ['EXPORTS']
    for ordinal, address, name in re.findall(r'^\s+(\d+)\s+[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)', listing, re.M):
        code = next(code for low, high, code in sections if low <= int(address, 16) < high)
        rows.append(f'    {name} @{ordinal}' + ('' if code else ' DATA'))
    definition = BUILD / 'Common_exports.def'
    definition.write_text('\n'.join(rows) + '\n')
    subprocess.run([str(compiler / 'lib.exe'), '/nologo', '/machine:x86', '/def:' + str(definition),
                    '/name:Common.dll', '/out:' + str(binary / 'Common.lib')], env=env, check=True,
                   stdout=subprocess.DEVNULL)


def main():
    if shutil.disk_usage(ROOT).free < 3 * 1024**3:
        raise RuntimeError('Insufficient disk space')
    spec = importlib.util.spec_from_file_location('terminal_abi', ROOT / 'tools/tractor_magnet/build.py')
    abi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(abi)
    abi.OUT, abi.BUILD, abi.FILES = OUT, BUILD, FILES
    before = {name: abi.digest(GAME / name) for name in FILES}
    report_path = OUT / 'trader_prebuild.json'
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    required = {'courier_bar', 'cargo_loading', 'cargo_route'}
    passed = {f['name'] for f in report.get('features', []) if f['status'] == 'passed' and f.get('inputs')}
    checked = report.get('status') == 'passed' and required <= passed and all(
        Path(p).exists() and abi.digest(p) == h
        for feature in report.get('features', []) for p, h in feature['inputs'].items())
    if not checked:
        subprocess.run([sys.executable, '-B', 'tools/check_features.py', '--features', 'courier_bar', 'cargo_route', 'cargo_loading',
                        '--report', str(report_path)], cwd=ROOT, check=True)
    inputs = {}
    for feature in json.loads(report_path.read_text())['features']:
        inputs.update(feature['inputs'])
    for folder in ('src/Server', 'src/Content', 'src/include'):
        for path in (ROOT / folder).iterdir():
            if path.suffix in ('.h', '.cpp', '.inl', '.vcxproj'):
                inputs[str(path)] = abi.digest(path)
    binary = BUILD / 'bin'
    binary.mkdir(parents=True, exist_ok=True)
    for path in (ROOT / 'bin').glob('*.lib'):
        shutil.copy2(path, binary / path.name)
    compiler, env = abi.base.compiler_env()
    env['LIB'] = str(binary) + os.pathsep + env.get('LIB', '')
    common_import_library(compiler, env, binary)
    msbuild = 'C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe'
    exports = {}
    for project in ('Server', 'Content'):
        command = [msbuild, str(ROOT / 'src' / project / (project + '.vcxproj')), '/t:Build', '/p:Configuration=Release',
                   '/p:Platform=Win32', '/p:PlatformToolset=v145', '/p:FreelancerRp9=1', '/p:FreelancerDlss5=1',
                   '/p:FreelancerRpgWorld=1', '/p:Dx8SdkDir=C:/DXSDK', '/p:Dx9SdkDir=C:/DXSDK_Jun10',
                   '/p:BuildProjectReferences=false', '/p:FlASanOutDir=' + str(binary),
                   '/p:OutDir=' + str(binary) + '/', '/p:IntDir=' + str(BUILD / 'obj' / project) + '/',
                   '/m:4', '/nr:false', '/v:minimal', '/nologo']
        with (OUT / (project + '_build.log')).open('wb') as log:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            print((OUT / (project + '_build.log')).read_text(encoding='utf-8', errors='replace')[-6000:])
            result.check_returncode()
        exports[project] = abi.pin_exports(project + '.dll', project, compiler, env)
        print('Built:', project, flush=True)
    dependencies, count = abi.verify_imports(compiler, env)
    # Exercise the linked server with the real DATA before marking the pair ready.
    probe = Path(__file__).with_name('check_runtime.py')
    subprocess.run([sys.executable, '-B', str(probe), '--data', str(GAME.parent / 'DATA'),
                    '--server', str(binary / 'Server.dll'), '--report', str(BUILD / 'runtime_candidate.json')],
                   cwd=ROOT, check=True)
    assert before == {name: abi.digest(GAME / name) for name in FILES}, 'Installed binaries changed'
    assert all(abi.digest(p) == h for p, h in inputs.items()), 'Sources changed during build'
    (OUT / 'trader_prepared.json').write_text(json.dumps({
        'files': {name: {'before': before[name], 'after': abi.digest(binary / name)} for name in FILES},
        'sources': inputs, 'dependencies': dependencies, 'preserved_exports': exports,
        'verified_imports': count, 'scope': 'Trader and server route issue; no deployment'
    }, indent=2))
    print(f'Prepared Server.dll and Content.dll: {exports} exports preserved, {count} imports checked. Not installed.', flush=True)


if __name__ == '__main__':
    main()
