"""Build the offline x64 mesh-distance helper in a temporary directory."""
from contextlib import contextmanager
import ctypes as ct
import _ctypes
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from capture import HERE, OUT, compiler_env


def check_minimum(minimum):
    tri = np.array([[[0., 0, 0], [1, 0, 0], [0, 1, 0]]])
    poses = np.array([[list(np.eye(3).flatten()) + [0, 0, 0]]])
    across = np.array([[[.2, .2, -1], [.2, .2, 1], [.4, .2, 1]]])
    for count in (1, 9):
        body = np.repeat(tri, count, axis=0)
        for offset, expected in (([0, 0, 4], 4), ([3, 0, 0], 2), ([.3, .3, 0], 0)):
            gap, i, j = minimum(body, [tri + offset], poses)
            assert abs(gap - expected) < 1e-8 and i == j == 0
        assert minimum(body, [across], poses)[0] == 0
        second = poses.copy()
        second[:, :, 11] = 3
        assert minimum(body, [tri], np.concatenate([second, poses])) == (0., 1, 0)


@contextmanager
def engine():
    compiler, env = compiler_env()
    compiler = compiler.parent / 'x64'
    env['LIB'] = env['LIB'].replace('\\x86', '\\x64')
    with tempfile.TemporaryDirectory(dir=OUT, prefix='distance_') as folder:
        dll = Path(folder) / 'distance.dll'
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/LD',
                        '/Fe' + str(dll), HERE / 'distance.cpp'], cwd=folder, env=env, check=True)
        lib = ct.CDLL(str(dll))
        floats = np.ctypeslib.ndpointer(np.float64, flags='C_CONTIGUOUS')
        ints = np.ctypeslib.ndpointer(np.int32, flags='C_CONTIGUOUS')
        lib.minimum.argtypes = [floats, ct.c_int, floats, ct.c_int, ints, floats, ct.c_int, ints, ints, ct.c_double]
        lib.minimum.restype = ct.c_double

        def minimum(body, panels, poses, threshold=0.):
            assert body.shape[1:] == (3, 3) and len(body)
            assert len(poses) and poses.shape[1:] == (len(panels), 12)
            counts = np.array(list(map(len, panels)), np.int32)
            door = np.ascontiguousarray(np.concatenate(panels), float)
            assert door.shape[1:] == (3, 3) and counts.min() > 0
            frame, part = np.zeros(2, np.int32), np.zeros(2, np.int32)
            value = lib.minimum(np.ascontiguousarray(body, float), len(body), door, len(panels), counts,
                                np.ascontiguousarray(poses, float), len(poses), frame, part, threshold)
            return value, int(frame[0]), int(part[0])

        try:
            check_minimum(minimum)
            yield minimum
        finally:
            _ctypes.FreeLibrary(lib._handle)
