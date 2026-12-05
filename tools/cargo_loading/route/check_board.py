"""Run actual bar/cargo window methods against a recording UI/server boundary."""
from pathlib import Path
import subprocess
import sys
import tempfile

from check_service import block, compiler_env, ROOT, OUT


def main():
    vendor = (ROOT / 'src/freelancer/Client/nn_mission_vendor.cpp').read_text()
    cargo = (ROOT / 'src/freelancer/Client/nn_cargo_contract.cpp').read_text()
    parts = ['#include "board_fixture.h"']
    for method in ('bool NnMissionVendor::Create(', 'bool NnMissionVendor::CreateBoard(',
                   'void NnMissionVendor::RefreshRows(', 'void NnMissionVendor::ShowSelected('):
        parts.append(block(vendor, method))
    parts.append(block(cargo, 'namespace\n'))
    parts.append('#include "test_board.cpp"')
    compiler, env = compiler_env()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='board_') as folder:
        work = Path(folder)
        (work / 'check.cpp').write_text('\n'.join(parts))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc',
                   '/D_CRT_SECURE_NO_WARNINGS', '/I' + str(ROOT / 'src/include'),
                   '/I' + str(Path(__file__).parent), 'check.cpp', '/Fe:check.exe']
        for name, args in [('compile', command), ('run', [str(work / 'check.exe')])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (OUT / ('board_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
        print((OUT / 'board_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
