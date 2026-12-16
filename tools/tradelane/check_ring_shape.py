"""Check the menu preference, opt-in loader, animated CMPs and static classic together."""
import argparse
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from check_tc03 import GAME, ROOT, prepare_native_check

OUT = ROOT/'out/travel_settings/ring_shape'


def check(directory, installed):
    binary = directory/'bin'
    saves = directory/'SAVE'
    binary.mkdir()
    saves.mkdir()
    compiler, env = prepare_native_check(binary)
    data = GAME/'DATA' if installed else OUT/'install/DATA'
    if not installed:
        shutil.copyfile(OUT/'build/bin/Common.dll', binary/'Common.dll')
    (binary/'flplusplus.ini').write_text('[flplusplus]\nsave_in_directory = true\n')
    (binary/'nomad_legacy_engine.ini').write_text('[Render]\n')
    ale = (GAME/'DATA/FX/MISC/gf_TLR_powerout.ale').read_bytes()
    for sign in (-1, 1):
        start = ale.index(struct.pack('<f', 225*sign))
        assert struct.unpack_from('<f', ale, start+30)[0] == 125*sign
    sections = re.split(br'(?m)^\[', (data/'SOLAR/solararch.ini').read_bytes())
    with (binary/'rings.ini').open('wb') as test:
        for name in (b'Trade_Lane_Ring', b'Trade_Lane_Ring_Vertical'):
            section, = [s for s in sections if re.search(br'(?mi)^nickname\s*=\s*'+name+br'\s*$', s)]
            test.write(b'[Solar]\n')
            for line in section.splitlines():
                key = line.split(b'=')[0].strip().lower()
                if key in (b'nickname', b'type', b'da_archetype', b'mass', b'left_ring_anim', b'right_ring_anim',
                           b'physical_ring_anim', b'tradelane_model_vertical', b'tradelane_model_classic'):
                    test.write(line + b'\n')
    args = [compiler/'cl.exe', '/nologo', '/std:c++17', '/O2', '/MD', '/EHsc', '/Gy',
            '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', ROOT/'tools/tradelane/check_ring_shape.cpp',
            '/Fecheck.exe', '/link', '/OPT:REF', 'Common.lib', 'DALib.lib', 'dacom.lib']
    subprocess.run(args, cwd=binary, env=env, check=True)
    report = []
    for value, expected in [('', 0), ('1', 1), ('2', 2), ('0', 0), ('9', 0)]:
        key = 'tradelane_shape = '+value if value else ''
        (saves/'PerfOptions.ini').write_text('[Graphics]\n'+key+'\n')
        run = subprocess.run([binary/'check.exe', data, saves, str(expected)], cwd=binary,
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        line = (value or 'absent')+' '+run.stdout.decode(errors='replace')
        print(line, end='')
        run.check_returncode()
        assert ' PASS' in line
        report.append(line)
    (OUT/('installed.txt' if installed else 'staged.txt')).write_text(''.join(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', action='store_true')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        check(Path(tmp), args.installed)
