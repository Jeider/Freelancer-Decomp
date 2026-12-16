"""Bake eight procedural orbital streams for the active ring's TexturePanels."""
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/black_hole/plasma'
sys.path.insert(0, str(ROOT / 'tools'))
from generate_station_lods import Node, read_tree, write_tree


def stream(index):
    rng = np.random.default_rng(90731 + index)
    y, x = np.mgrid[-1:1:256j, -1:1:512j]

    def noise(u, v, horizontal, vertical):
        samples = rng.standard_normal((128, 128))
        return map_coordinates(samples, (v * vertical, u * horizontal), mode='grid-wrap')

    # Turbulence carries both the broad folds and thin incandescent layers.
    # Distort their shared cross section, keeping a continuous flow along x.
    width = [.23, .32, .21, .29, .42, .39, .17, .24][index]
    bend = noise(x, y, 1.45, .52) * .105
    cross = y + bend + .054 * noise(x, y, 3.2, 4)
    cross += .027 * noise(x, cross, 7, 9) + .012 * noise(x, cross, 17, 26)
    cross += .005 * noise(x, cross, 46, 44)
    fold = noise(x, cross, 1.7, 7)
    knots = noise(x, cross, 4, 17)
    fine = noise(x, cross, 8, 41)
    grains = noise(x, cross, 23, 88)
    body = np.exp(-.68 * (cross / width)**2)
    opacity = body * np.exp(.46 * fold + .31 * knots + .20 * fine + .10 * grains)

    filaments = np.zeros_like(y)
    for i in range(22):
        position = rng.normal(0, width * .7)
        tilt = rng.normal(0, .085)
        radius = rng.uniform(.009, .036)
        spine = (cross - position - tilt * x) / radius
        length = rng.uniform(.16, .64)
        along = (x - rng.uniform(-.6, .6)) / length
        filaments += np.exp(-spine**2 - along**2) * rng.uniform(.23, 1.5)
    energy = (.44 * opacity + filaments * np.clip(.85 + fine * .24 + grains * .16, 0, 2))
    turbulence = .23 * noise(x, cross, 33, 39) + .17 * noise(x, cross, 71, 84)
    energy *= np.exp(turbulence - .08)
    if index in (4, 5):
        energy *= .43
    if index == 6:
        energy *= 1.45
    if index == 7:
        # A broken, cooling wake with isolated hot fragments.
        energy *= .25
        for i in range(95):
            u, v = rng.uniform(-.8, .8), rng.normal(0, .22)
            dx = (x - u) / rng.uniform(.005, .051)
            dy = (y + bend - v) / rng.uniform(.004, .018)
            energy += np.exp(-dx**2 - dy**2) * rng.uniform(.35, 3)

    edge = np.clip((1 - x*x) * 1.17, 0, 1)**2 * np.clip((.87 - abs(y)) * 4, 0, 1)**2
    heat = np.clip(.67 * energy, 0, 1)
    red = .46 + .54 * np.clip(heat * 3, 0, 1)
    green = .063 + .85 * heat**.87
    blue = .014 + .70 * heat**2.25
    alpha = edge * (1 - np.exp(-.69 * energy - .065 * opacity))
    return np.stack((red, green, blue, alpha), axis=-1)


def node(name, blob=None):
    result = Node(name, blob)
    result.raw[8] = 16 if blob is None else 128
    return result


def pack(atlas):
    root = node('\\')
    library = node('Texture library')
    texture = node('bh_plasma')
    root.children.append(library)
    library.children.append(texture)
    level = 0
    while True:
        height, width = atlas.shape[:2]
        header = struct.pack('<BBB9xHHBB', 0, 0, 2, width, height, 32, 0)
        bgra = np.rint(atlas[::-1, :, [2, 1, 0, 3]] * 255).astype('u1')
        texture.children.insert(0, node(f'MIP{level}', header + bgra.tobytes()))
        # The TGA loader accepts single digit MIP names. At 32px there are
        # still 16x8 texels per tile, keeping neighbouring streams separate.
        if width == 32:
            break
        # Filter radiance times coverage so a hot thread survives the lower mips.
        atlas[:, :, :3] *= atlas[:, :, 3:]
        atlas = atlas.reshape(height//2, 2, width//2, 2, 4).mean(axis=(1, 3))
        atlas[:, :, :3] /= np.maximum(atlas[:, :, 3:], 1e-10)
        level += 1
    return write_tree([0x20465455, 257, 56, 0, 0, 44] + [0]*8, [root])


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = [stream(i) for i in range(8)]
    atlas = np.vstack([np.hstack(tiles[i:i+2]) for i in range(0, 8, 2)])
    rgb, alpha = atlas[:, :, :3], atlas[:, :, 3:]
    preview = rgb * alpha + np.array([.055, .029, .023]) * (1 - alpha)
    Image.fromarray(np.rint(preview * 255).astype('u1')).save(OUT / 'plasma.png')
    data = pack(atlas.copy())
    mips = read_tree(data)[1][0].children[0].children[0].children
    assert len(mips) == 6 and mips[-1].name == 'MIP0'
    assert all(len(n.blob) == 18 + 4*(1024 >> i)**2 for i, n in enumerate(reversed(mips)))
    assert all(np.max(t[[0, -1], :, 3]) == np.max(t[:, [0, -1], 3]) == 0 for t in tiles)
    (OUT / 'bh_plasma.txm').write_bytes(data)
    print('Alpha per shape:', [round(float(t[:, :, 3].mean()), 3) for t in tiles])
