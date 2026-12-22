"""Replay ship tracks and sample actual CMP joint matrices, without a renderer."""
from pathlib import Path
import subprocess
import sys
import tempfile
from contextlib import contextmanager
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = Path('D:/Games/FL_MOD/DATA')
BIN = DATA.parent / 'bin'
OUT = ROOT / 'out/base_interiors/doors'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env
sys.path.insert(0, str(ROOT / 'tools/room_materials'))
import import_installed


@contextmanager
def sampler(doors=False, sound=False):
    OUT.mkdir(exist_ok=True, parents=True)
    compiler, env = compiler_env()
    env['INCLUDE'] += ';C:/DXSDK/Include'
    env['PATH'] = str(BIN) + ';' + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT, prefix='sample_') as folder:
        tmp = Path(folder)
        import_installed.OUT = tmp / 'imports'
        import_installed.main()
        config = tmp / 'engine.cfg'
        config.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(BIN) + '\\\n'
                          '[Libraries]\nReadFile.dll\nx86math.dll\n' + str(BIN / 'EngBase.dll') +
                          '\nThorn.dll\n[Engine]\nAnimation\nHardpoint\n')
        exe = tmp / 'sample.exe'
        sources = [HERE / 'sample.cpp']
        if sound:
            sources = ['/DTEST_ROOM_SOUND', *sources, HERE / 'test_rumble.cpp']
        if doors:
            client = ROOT / 'src/freelancer/Client'
            sources = ['/DTEST_ROOM_DOORS', '/D_ITERATOR_DEBUG_LEVEL=1', '/I' + str(client),
                        *sources, HERE / 'test_room_doors.cpp',
                        client / 'room_doors.cpp', client / 'room_pilot.cpp', client / 'anim_script_set.cpp']
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MD', '/utf-8',
                        '/I' + str(ROOT / 'src/include'), *sources, '/Fe' + str(exe),
                        '/link', '/LIBPATH:' + str(ROOT / 'bin'), tmp / 'imports/Common.lib',
                        'DALib.lib', 'dacom.lib'], env=env, cwd=tmp, check=True)

        def run(*args):
            result = subprocess.run([exe, config, *map(str, args)], cwd=tmp, env=env,
                                    capture_output=True, timeout=30)
            if result.returncode:
                raise RuntimeError(f'{args} ({result.returncode}): {result.stderr[-1500:]}')
            return result.stdout.decode('latin1').splitlines()

        yield run


def scene(run, path, step=10):
    rows = np.loadtxt(run('scene', path, step))
    assert rows.shape[1] == 13 and np.isfinite(rows).all()
    assert rows[0, 0] == 0 and np.all(np.diff(rows[:, 0]) > 0)
    assert np.ptp(rows[:, 10:], axis=0).max() > 5, path
    return rows


def model(run, path, motion='', steps=0, library=None):
    return read_poses(run('model', path, library or path, motion, steps))


def read_poses(rows):
    poses = {}
    duration = 0.
    for row in rows:
        index, name, *values = row.split('\t')
        if index == 'duration':
            duration = float(name)
            continue
        frame = poses.setdefault(int(index), {})
        assert name not in frame, (index, name)
        frame[name] = np.asarray(values, float)
    return duration, poses
