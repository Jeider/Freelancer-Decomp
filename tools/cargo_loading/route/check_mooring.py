"""Run native fixture mooring in IVP; never launch the game or change DATA."""
from pathlib import Path
import json
import hashlib
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    env['PATH'] = str(GAME / 'bin') + os.pathsep + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT, prefix='mooring_') as folder:
        work = Path(folder)
        (work / 'check_dacom.ini').write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' +
            str(GAME / 'bin') + '\\\n[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n[System]\n[Engine]\nHardpoint\nAnimation\n')
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD', '/O2',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(ROOT / 'src/include'),
                   '/I' + str(ROOT / 'src/Common'), str(Path(__file__).with_name('test_mooring.cpp')),
                   '/Fe:mooring.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'DALib.lib', 'dacom.lib']
        for name, args in [('compile', command), ('run', [str(work / 'mooring.exe'), str(GAME / 'DATA')])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True, timeout=180,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            (OUT / ('mooring_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            print((result.stdout + result.stderr).decode(errors='replace'))
            result.check_returncode()
    paths = [Path(__file__), Path(__file__).with_name('test_mooring.cpp'), GAME / 'bin/Common.dll',
             GAME / 'DATA/SOLAR/DOCKABLE/space_docking_fixture.3db',
             GAME / 'DATA/SHIPS/UTILITY/FREIGHT_TRAIN/train_locomotive.cmp']
    (OUT / 'mooring_checked.json').write_text(json.dumps(dict(status='passed',
        inputs={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}), indent=2) + '\n')


if __name__ == '__main__':
    main()
