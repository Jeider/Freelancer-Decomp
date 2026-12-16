"""Verify the console tool and optionally compare Pythonlancer's voice IDs."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
from types import ModuleType


ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / 'out/createid/createid.exe'


def run(*args):
    return subprocess.check_output([EXE, *args], cwd=EXE.parent, text=True, encoding='ascii')


def check_formats():
    # Reference output from CreateID 2.02. No game installation is needed.
    assert run('rh_mnh_61') == '2474272070\trh_mnh_61\n'
    assert run('-h', '-oc', 'rh_mnh_61', 'nn_hbr2_help1', 'li01_01_base/Bar') == (
        '2474272070,0x937a6546,"rh_mnh_61"\n'
        '2865053770,0xaac5404a,"nn_hbr2_help1"\n'
        '2729128783,0xa2ab334f,"li01_01_base/Bar"\n'
    )
    assert run('-fhm', '-oc', 'Fc_Lh_Grp') == '     19485,    0x4c1d,      19485,"Fc_Lh_Grp"\n'
    assert run('-h', '-oi', 'a') == '2685146119 = a, a\n'
    assert run('-hm', '-om', 'a') == '2685146119 = "a"\t# 0xa00c1407  -1609821177\n'
    assert run('--', '-abc') == run('-h', '-oc', '--', '-abc').split(',')[0] + '\t-abc\n'
    assert run('A' * 255).split()[0] == run('a' * 256).split()[0]
    print('PASS: nickname, location, faction, signed and hexadecimal output')


def check_pythonlancer(game):
    project = game / 'Assets/Pythonlancer'
    sys.modules['settings'] = ModuleType('settings')
    sys.path.insert(0, str(project))
    from tools.create_id import CreateId
    from tools.dispatcher_files import audio_key

    names = set()
    for path in (game / 'DATA/AUDIO').glob('voices*.ini'):
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            match = re.match(r'^\s*msg\s*=\s*([^;]+)', line, re.I)
            if match:
                names.add(match[1].strip())
    assert names, 'No voice names found'
    names = sorted(names)
    for start in range(0, len(names), 120):
        batch = names[start:start + 120]
        rows = run('-h', '-oc', '--', *batch).splitlines()
        for name, row in zip(batch, rows, strict=True):
            number, hex_id, label = row.split(',', 2)
            assert label == f'"{name}"'
            assert CreateId.get_int_id(name) == number, name
            assert CreateId.get_hex_id(name) == hex_id, name
            assert CreateId.get_audio_id(name) == '0x' + hex_id[2:].upper(), name
            assert audio_key(str(game), name) == hex_id, name
    print(f'PASS: {len(names)} distinct voice names match Pythonlancer')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, help='Read voice names and Pythonlancer from this game folder')
    args = parser.parse_args()
    check_formats()
    if args.game:
        check_pythonlancer(args.game.resolve())
