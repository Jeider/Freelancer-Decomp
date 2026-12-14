"""Exercise saved-container migration with native Commodity and CargoPod archetypes."""
from pathlib import Path
import os
import subprocess
import tempfile

from check_service import block, compiler_env, ROOT, OUT


def main():
    source = (ROOT / 'src/Server/cargo_route_runtime.inl').read_text()
    client = (ROOT / 'src/freelancer/Client/player_cargo_loading.cpp').read_text()
    compiler, env = compiler_env()
    env['PATH'] = 'D:/Games/FL_MOD/bin' + os.pathsep + env['PATH']
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='models_') as folder:
        work = Path(folder)
        start = client.index('struct PodInstance {')
        end = client.index('void refreshEquipment(', start)
        (work / 'pod_visuals.inl').write_text(client[start:end] + block(client, 'void refreshEquipment('))
        (work / 'check.cpp').write_text('#include "test_models.cpp"\n' + block(source, 'bool routeResolveModels('))
        (work / 'equipment.ini').write_text('''[CargoPod]
nickname = cargopod_rawmats
hit_pts = 100
[CargoPod]
nickname = cargopod_consumer
hit_pts = 300
[CargoPod]
nickname = cargopod_munitions
hit_pts = 200
[Commodity]
nickname = comm_basic_water
pod_appearance = cargopod_rawmats
[Commodity]
nickname = comm_basic_consumer
pod_appearance = cargopod_consumer
[Commodity]
nickname = comm_basic_weapons
pod_appearance = cargopod_munitions
[Commodity]
nickname = comm_missing_pod
''')
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/MD',
                   '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                   '/I' + str(ROOT / 'src/include'), '/I' + str(Path(__file__).parent), '/I' + str(work),
                   'check.cpp', '/Fe:check.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'dacom.lib']
        for name, args in [('compile', command), ('run', [str(work / 'check.exe'), str(work / 'equipment.ini')])]:
            result = subprocess.run(args, cwd=work, env=env, capture_output=True)
            (OUT / ('models_' + name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
        print((OUT / 'models_run.log').read_text(), end='')


if __name__ == '__main__':
    main()
