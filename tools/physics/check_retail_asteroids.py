"""Exercise the staged Common.dll with an isolated field and a real rock SUR."""
from pathlib import Path
import struct
import subprocess
import sys

from check_gravity import function

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/physics/retail_asteroid_fields/check'
BIN = OUT.parent / 'build/bin'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def binary_field(enabled):
    strings = b'Field\0cube_size\0empty_cube_frequency\0destructible\0Cube\0asteroid\0test_rock\0'
    data = struct.pack('<HH', strings.index(b'Field'), 3)
    data += struct.pack('<HBBi', strings.index(b'cube_size'), 1, 1, 400)
    data += struct.pack('<HBBf', strings.index(b'empty_cube_frequency'), 1, 2, 0.5)
    data += struct.pack('<HBBi', strings.index(b'destructible'), 1, 0, enabled)
    data += struct.pack('<HH', strings.index(b'Cube'), 1)
    data += struct.pack('<HBBI', strings.index(b'asteroid'), 7, 3, strings.index(b'test_rock'))
    for value in (0.6, 0.2, -0.2, 45, 10, 20):
        data += struct.pack('<Bf', 2, value)
    return struct.pack('<4sII', b'BINI', 1, 12 + len(data)) + data + strings


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assert (BIN / 'Common.dll').is_file() and (BIN / 'Common.lib').is_file()
    models = GAME / 'DATA/SOLAR/ASTEROIDS/MODELS'
    assert (models / 'ast_minedout_30.sur').is_file()
    compiler, env = compiler_env()
    env['PATH'] = str(BIN) + ';' + str(GAME / 'bin') + ';' + env['PATH']
    (OUT / 'check_dacom.ini').write_text(
        '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(GAME / 'bin') + '\\\n\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n\n'
        '[System]\n\n[Engine]\nHardpoint\nAnimation\n')
    (OUT / 'universe.ini').write_text(
        '[System]\nnickname = test\nmsg_id_prefix = test\nfile = system.ini\npos = 1, 1\n')
    (OUT / 'system.ini').write_text(
        '[SystemInfo]\nname = test\n[Zone]\nnickname = rocks\npos = 0,0,0\nshape = SPHERE\nsize = 40000\n'
        '[Zone]\nnickname = other\npos = 0,0,0\nshape = SPHERE\nsize = 40000\n')
    (OUT / 'models.ini').write_text(
        '[Asteroid]\nnickname = test_rock\nDA_archetype = ast_minedout_30.3db\nhit_pts = 100\n')
    (OUT / 'enabled.bini').write_bytes(binary_field(True))
    (OUT / 'disabled.bini').write_bytes(binary_field(False))
    server = 'src/Server/server_classes.cpp'
    obj = 'src/Server/server_gameobject.cpp'
    methods = [
        function(obj, 'void GameObject::munition_hit('),
        function(obj, 'void GameObject::explosion_hit('),
        function(obj, 'bool GameObject::damage_hull('),
        function(server, 'static bool DestructibleRock('),
        function(server, 'void MedAsteroid::munition_hit('),
        function(server, 'void MedAsteroid::explosion_hit('),
        function(server, 'void MedAsteroid::apply_damage_list('),
    ]
    (OUT / 'damage.inl').write_text(''.join(methods), encoding='utf-8')
    client = 'src/freelancer/Client/cli_asteroid.cpp'
    network = [
        function(server, 'void FSrvAsteroidField::load('),
        function(server, 'void RequestFieldDamage('),
        function(server, 'void FSrvAsteroidField::publish_damage()'),
        function(client, 'bool CliAsteroidReceiveDamage('),
    ]
    (OUT / 'network.inl').write_text(''.join(network), encoding='utf-8')
    command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD', '/utf-8',
               '/D_ITERATOR_DEBUG_LEVEL=1', '/I' + str(ROOT / 'src/include'),
               '/I' + str(ROOT / 'src/freelancer/Client'), '/I' + str(OUT),
               str(Path(__file__).with_suffix('.cpp').resolve()), '/Fecheck.exe',
               '/link', str(BIN / 'Common.lib'), '/LIBPATH:' + str(ROOT / 'bin'),
               'DALib.lib', 'dacom.lib']
    subprocess.run(command, cwd=OUT, env=env, check=True)
    result = subprocess.run([str(OUT / 'check.exe'), str(models)], cwd=OUT, env=env,
                            capture_output=True, timeout=30)
    report = result.stdout.decode(errors='replace')
    print(report)
    print(result.stderr.decode(errors='replace'))
    result.check_returncode()
    assert Path(report.splitlines()[0]).resolve() == (BIN / 'Common.dll').resolve()


if __name__ == '__main__':
    main()
