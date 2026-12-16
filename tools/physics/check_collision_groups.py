"""Test a Common.dll build against the installed panel CMP without starting the game."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bin', type=Path, help='Use a staged build instead of the installed Common.dll')
    parser.add_argument('--game', type=Path, default=Path('D:/Games/FL_MOD'))
    args = parser.parse_args()
    game = args.game.resolve()
    binary = args.bin.resolve() if args.bin else game / 'bin'
    out = ROOT / 'out/physics/collision_groups/check'
    out.mkdir(parents=True, exist_ok=True)
    model = game / 'DATA/SOLAR/MISC/HACKER'
    assert (model / 'hacker_01_layer_01.cmp').is_file()
    assert (binary / 'Common.dll').is_file()
    assert not (out / 'Common.dll').exists()
    compiler, env = compiler_env()
    env['PATH'] = str(binary) + ';' + str(game / 'bin') + ';' + env['PATH']
    (out / 'check_dacom.ini').write_text(
        '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(game / 'bin') + '\\\n\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n\n'
        '[System]\n\n[Engine]\nHardpoint\nAnimation\n'
    )
    imports = binary / 'Common.lib'
    if not imports.exists():
        imports = ROOT / 'bin/Common.lib'
    command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
               '/D_ITERATOR_DEBUG_LEVEL=1', '/I' + str(ROOT / 'src/include'),
               str(Path(__file__).with_suffix('.cpp').resolve()), '/Fecheck.exe',
               '/link', str(imports), '/LIBPATH:' + str(ROOT / 'bin'),
               'DALib.lib', 'dacom.lib']
    with tempfile.TemporaryDirectory(dir=out) as build:
        subprocess.run(command, cwd=build, env=env, check=True)
        with (out / 'result.log').open('wb') as log:
            result = subprocess.run([str(Path(build) / 'check.exe'), str(model)], cwd=out, env=env,
                                    stdout=log, stderr=subprocess.STDOUT, timeout=30)
    report = (out / 'result.log').read_text(errors='replace')
    print(report)
    result.check_returncode()
    assert Path(report.splitlines()[0]).resolve() == (binary / 'Common.dll').resolve()


if __name__ == '__main__':
    main()
