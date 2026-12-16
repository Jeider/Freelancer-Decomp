"""Exercise the client's IDS and RDL readers on exported Pythonlancer XML without starting the game."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
game = Path('D:/Games/FL_MOD')
work = root / 'out/localization/equipment'
sys.path.insert(0, str(root / 'tools/nebula_control'))
sys.path.insert(0, str(root / 'tools/room_materials'))
from build_asf_hq import compiler_env
import import_installed


def main(folder, resources=game):
    pairs = len(ET.parse(folder / 'equipment_en.xml').findall('String'))
    content = folder / 'content_en.xml'
    strings = len(ET.parse(content).findall('String')) if content.exists() else 0
    cards = len(ET.parse(content).findall('Infocard')) if content.exists() else 0
    assert pairs
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, prefix='test_') as temp:
        out = Path(temp)
        binary = out / 'bin'
        binary.mkdir()
        localization = out / 'DATA_EXTRA/LOCALIZATION'
        localization.mkdir(parents=True)
        for pattern in ('equipment_*.xml', 'content_*.xml', 'story_*.xml'):
            for file in folder.glob(pattern):
                shutil.copyfile(file, localization / file.name)
        if not (localization / 'story_de.xml').exists():
            shutil.copyfile(game / 'DATA_EXTRA/LOCALIZATION/story_de.xml', localization / 'story_de.xml')

        import_installed.OUT = out
        import_installed.main()
        vc, env = compiler_env()
        sdk = next(Path(p).parent for p in env['INCLUDE'].split(';') if Path(p).name == 'um')
        env['INCLUDE'] += ';' + str(sdk / 'winrt')
        env['PATH'] = str(game / 'bin') + ';' + env['PATH']
        exe = out / 'check_equipment.exe'
        subprocess.run([
            vc / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/Gy', '/MD', '/utf-8',
            '/D_CRT_SECURE_NO_WARNINGS', '/D_ITERATOR_DEBUG_LEVEL=1',
            '/I' + str(root / 'src/freelancer/Client'),
            '/I' + str(root / 'src/include'), '/I' + str(root / 'src/Content'),
            Path(__file__).with_suffix('.cpp').resolve(), '/Fe' + str(exe), '/link',
            '/OPT:REF', 'Common.lib', 'ole32.lib', 'user32.lib', 'gdi32.lib'
        ], cwd=out, env=env, check=True)
        subprocess.run([exe, binary, str(pairs), game / 'EXE/EquipResources.dll', str(strings), str(cards),
                        resources.resolve()],
                       cwd=out, env=env, check=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else game / 'DATA_EXTRA/LOCALIZATION',
         Path(sys.argv[2]) if len(sys.argv) > 2 else game)
