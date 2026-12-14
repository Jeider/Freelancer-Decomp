"""Check freight visibility and destruction with the production functions at a small engine boundary."""
from pathlib import Path
import subprocess
import tempfile

from check_service import block, compiler_env, ROOT, OUT


def main():
    server = (ROOT / 'src/Server/server_cargo_loading.cpp').read_text()
    runtime = (ROOT / 'src/Server/cargo_route_runtime.inl').read_text()
    client = (ROOT / 'src/freelancer/Client/client_gameobj.cpp').read_text()
    functions = [
        block(client, 'float FClientGameobj::Slot178('),
        block(server, 'CEqObj* carrier('),
        block(runtime, 'void routeCloseService('),
        block(runtime, 'void routeRemoveVehicle('),
        block(server, 'void CargoLoadingDestroyed('),
    ]
    compiler, env = compiler_env()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT, prefix='fleet_') as folder:
        work = Path(folder)
        (work / 'fleet_runtime.inl').write_text('\n'.join(functions))
        command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc',
                   '/I' + str(ROOT / 'src/Common'), '/I' + str(ROOT / 'src/include'), '/I' + folder,
                   str(Path(__file__).with_name('test_fleet.cpp')), '/Fe:check.exe']
        subprocess.run(command, cwd=work, env=env, check=True)
        result = subprocess.run([str(work / 'check.exe')], cwd=work, env=env, capture_output=True)
        (OUT / 'fleet_smoke.log').write_bytes(result.stdout + result.stderr)
        print((result.stdout + result.stderr).decode(errors='replace'), end='')
        result.check_returncode()


if __name__ == '__main__':
    main()
