"""Exercise the native INI reader, route state transitions and save format offline."""
import os
from pathlib import Path
import subprocess
import tempfile

from check_service import ROOT, OUT, compiler_env


def main():
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    source = Path(__file__).with_name('test_contracts.cpp').resolve()
    preview = ROOT / 'out/cargo_loading/economy/contracts/catalog.txt'
    installed = Path('D:/Games/FL_MOD/DATA/MISSIONS/CargoRoute/contracts.ini')
    with tempfile.TemporaryDirectory(dir=OUT, prefix='catalog_') as folder:
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/O2', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), str(source), '/Fe:check.exe',
                   '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib']
        subprocess.run(command, cwd=folder, env=env, check=True)
        for catalog in (preview, installed):
            print(f'Checking {catalog}', flush=True)
            subprocess.run([str(Path(folder) / 'check.exe'), str(catalog)], cwd=folder, env=env, check=True)


if __name__ == '__main__':
    main()
