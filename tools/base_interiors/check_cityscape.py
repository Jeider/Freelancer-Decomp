"""Check Cityscape and control views in the RU game data without launching the client."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
OUT = ROOT / 'out/base_interiors/cityscape'
GAME = Path('D:/Games/FL_MOD')
DATA = GAME / 'DATA'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
sys.path.insert(0, str(ROOT / 'tools/room_materials'))
from build_asf_hq import compiler_env
import import_installed


def records(path, section):
    text = re.sub(r';.*', '', path.read_text('latin1'))
    for block in re.split(r'(?m)^\s*\[', text):
        name, _, content = block.partition(']')
        if name.lower() == section:
            yield {k.lower(): v.strip() for k, v in re.findall(r'(?m)^(\w+)\s*=(.*)', content)}


def rooms():
    # Independent of the renderer's set names. Includes the intro sharing California.
    cities = {
        'br_avl_01_base', 'br_cam_01_base', 'br_wrw_01_base',
        'li_mnh_01_base', 'li_cal_01_base', 'li_for_01_base', 'li_col_01_base',
        'rh_biz_01_base', 'rh_ber_01_base', 'rh_stut_01_base',
        'ku_hkd_01_base', 'ku_hns_01_base', 'ku_ksu_01_base',
    }
    found = set()
    cases = []
    for base in records(DATA / 'UNIVERSE/universe.ini', 'base'):
        nickname = base['nickname'].lower()
        if 'file' not in base or not (DATA / base['file']).is_file():
            continue
        for room in records(DATA / base['file'], 'room'):
            name = room['nickname'].lower()
            if name in ('cityscape', 'planetscape'):
                if nickname in ('intro1_base', 'intro2_base', 'intro3_base'):
                    continue  # These only play a script and have no room camera.
            elif nickname != 'rh_biz_01_base' or name not in ('bar', 'equipment', 'shipdealer'):
                continue
            city = name == 'cityscape' and nickname in cities
            if city:
                found.add(nickname)
            case = (nickname, room['nickname'], room['file'], 'city' if city else 'control')
            if case not in cases:
                cases.append(case)
    assert found == cities
    assert any(case[0] == 'the_intro_base' for case in cases)
    assert any(case[1].lower() == 'planetscape' for case in cases)
    return cases


def block(path, signature):
    source = (CLIENT / path).read_text('utf8')
    start = source.index(signature)
    end = source.index('{', start)
    depth = 1
    while depth:
        end += 1
        depth += (source[end] == '{') - (source[end] == '}')
    return source[start:end+1] + '\n'


def main():
    cases = rooms()
    OUT.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    env['PATH'] = str(GAME / 'bin') + ';' + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        tmp = Path(work)
        import_installed.OUT = tmp / 'imports'
        import_installed.main()
        functions = block('engine_init.cpp', 'I3DMathEngine* __cdecl Acquire3DMathEngine()')
        functions += block('room_control.cpp', 'float RoomCameraTargetFov(')
        functions += block('room_control.cpp', 'void InstallRoomDataCamera(')
        (tmp / 'cityscape.inc').write_text(functions, encoding='utf8')
        config = tmp / 'engine.cfg'
        config.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(GAME / 'bin') +
                          '\\\n[Libraries]\nReadFile.dll\nx86math.dll\n' + str(GAME / 'bin/EngBase.dll') +
                          '\nThorn.dll\n[Engine]\nAnimation\nHardpoint\n')
        for wide in (True, False):
            options = ['/DFREELANCER_WIDESCREEN_SUPPORT'] if wide else []
            subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MD', '/utf-8',
                            '/D_ITERATOR_DEBUG_LEVEL=1', '/arch:IA32', '/O2', *options,
                            '/I' + str(ROOT / 'src/include'), '/I' + str(CLIENT), '/I' + work,
                            Path(__file__).with_suffix('.cpp').resolve(), CLIENT / 'room_camera.cpp',
                            '/Fecheck.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'),
                            import_installed.OUT / 'Common.lib', 'DALib.lib', 'dacom.lib'],
                           cwd=tmp, env=env, check=True)
            command = [tmp / 'check.exe', config, DATA]
            for case in cases:
                command.extend(case)
            result = subprocess.run(command, cwd=tmp, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=60)
            mode = 'wide' if wide else 'retail'
            (OUT / (mode + '.log')).write_bytes(result.stdout)
            if result.returncode:
                print(result.stdout[-1200:].decode(errors='replace'))
            result.check_returncode()
            assert result.stdout.count(b'PASS ') == len(cases)
            print(f'PASS {mode}: {len(cases)} rooms, 8 resolutions each')


if __name__ == '__main__':
    main()
