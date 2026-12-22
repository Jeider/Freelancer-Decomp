"""Bake the shared gas volume. RP9 takes a separate texture per filtered level."""
from pathlib import Path
import struct

import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter


def bake(path: Path):
    size = 128
    axis = (np.arange(size, dtype=np.float32) + .5) * (2 / size) - 1
    z, y, x = np.meshgrid(axis, axis, axis, indexing='ij')
    rng = np.random.default_rng(5760)

    def noise(scale, u, v, w):
        tile = rng.standard_normal((24, 24, 24), dtype=np.float32)
        return map_coordinates(tile, [w * scale, v * scale, u * scale], order=3, mode='grid-wrap')

    # Roll the gas around two offset eddies. Smaller disturbances fold the edges.
    r2 = x*x + y*y + z*z
    twist = 2.1 * np.exp(-6 * ((x + .19)**2 + (y - .14)**2 + .46*z*z))
    twist -= 1.9 * np.exp(-8 * ((x - .35)**2 + (y + .13)**2 + .5*z*z))
    a = x * np.cos(twist) - y * np.sin(twist)
    b = y * np.cos(twist) + x * np.sin(twist)
    c = z + .14 * np.sin(6*a + 3*b)

    def fold():
        return (.115 * noise(2.6, a, b, c) + .044 * noise(6, a, b, c)
                + .014 * noise(14, x, y, z) + .005 * noise(31, x, y, z))

    u, v, w = a + fold(), b + fold(), c + fold()
    # Uneven banks, thin interfaces and torn ends of the same flow.
    bank = noise(2.35, u, v, w) + .30 * noise(6.7, u, v, w)
    bank += .13 * noise(15, u, v, w) + .045 * noise(31, x, y, z)
    centre = np.exp(-3.1 * (u*u + 2.3*v*v + 1.42*w*w))
    tail = np.exp(-9 * (.27*(u+.4)**2 + 3*(v-.21*u-.12)**2 + 1.5*(w+.07)**2))
    plume = np.exp(-7 * (2*(u-.42+.38*v)**2 + .51*(v-.12)**2 + 1.25*(w-.17)**2))
    envelope = (.76*centre + .43*tail + .56*plume) * np.clip(3.2 * (.97 - r2), 0, 1)
    body = np.clip(.52 + .54*bank - .29*r2, 0, 1)
    folds = np.exp(-16 * (bank - .05)**2)
    fine = noise(4.3, u, v, w)
    knots = np.clip(.36 + .52*fine, 0, 1)
    filaments = folds * knots + .32 * np.exp(-26 * (fine - .25)**2) * body
    density = envelope * (.045 + body**2 + .24*folds)
    # Integrate shadowing from above in local space once, outside the ray loop.
    shadow = np.cumsum(density[:, ::-1, :], axis=1)[:, ::-1, :] * (2 / size)
    light = np.exp(-5.4 * shadow)
    charge = gaussian_filter(density * knots, sigma=4)
    scatter = .56 * light + .88 * charge
    motion = .5 + .21 * noise(2.2, x, y, z) + .06 * noise(5, x, y, z)
    # BGRA on disk for D3DFMT_A8R8G8B8.
    rgba = np.stack((filaments, scatter, density, motion), axis=3)
    np.rint(np.clip(rgba, 0, 1) * 255).astype('uint8').tofile(path)


def pack(source, target):
    data = np.fromfile(source, dtype=np.uint8).reshape(128, 128, 128, 4)
    with target.open('wb') as stream:
        stream.write(struct.pack('<4sIII', b'GAS1', 128, 32, 16))
        data.tofile(stream)
        for size in (32, 16):
            step = 128 // size
            cells = data.reshape(size, step, size, step, size, step, 4)
            level = cells.mean(axis=(1, 3, 5))
            np.rint(level).astype('uint8').tofile(stream)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    source = root / 'out/graphics_settings/nebula_asteroid_mesh/gas_puff/volume/cloud.bgra'
    source.parent.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        bake(source)
    pack(source, root / 'DATA_EXTRA/VOLUMETRIC/gas_puff.bin')
