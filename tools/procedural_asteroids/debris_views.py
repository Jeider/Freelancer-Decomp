"""Orthographic review of LOD0 in its native zero pose, from the installed VMesh data."""
from functools import lru_cache
import io
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from debris_audit import OUT, lod_mesh, materials, native

PREVIEWS = OUT / 'views'
PRIMARY = ['dyn_debris_1', 'dyn_debris_2', 'dyn_debris_3', 'dyn_debris_4',
           'debris_large01', 'debris_large02', 'debris_large03', 'debris_box_2025']


@lru_cache(maxsize=12)
def mipmaps(lib, mid):
    source = materials(lib)[mid]
    texture = Image.open(io.BytesIO(source['blob'])).convert('RGBA')
    levels = [np.asarray(texture)]
    while min(texture.size) > 16:
        texture = texture.reduce(2)
        levels.append(np.asarray(texture))
    return levels


def load_textures(row):
    images = {}
    for entry in row['materials']:
        if not entry['textured']:
            continue
        mid = int(entry['id'], 16)
        images[mid] = mipmaps(Path(entry['library']), mid)
    return images


def view(scene, images, camera, size, clay=False, fixed_extent=None):
    # Same orthographic basis and UV sampler as procedural_ships/preview.py.
    forward = native.mesh.unit(np.asarray(camera, dtype=float))
    right = native.mesh.unit(np.cross([0, 1, 0], forward))
    basis = np.stack([right, np.cross(forward, right), forward])
    xyz = np.concatenate([g['corners'][..., :3] for g in scene]) @ basis.T
    low = xyz.min(axis=(0, 1))
    high = xyz.max(axis=(0, 1))
    center = (low + high) / 2
    scale = size * .90 / (fixed_extent or max(high[:2] - low[:2]))
    pixels = np.full((size, size, 3), (24, 31, 41), dtype=np.uint8)
    depth = np.full((size, size), -np.inf)
    light = native.mesh.unit(np.array([-.45, .85, .95]))
    for group in scene:
        corners = group['corners']
        screen = (corners[..., :3] @ basis.T - center) * scale
        screen[..., 1] *= -1
        screen[..., :2] += size / 2
        normals = corners[..., 3:6] @ basis.T
        levels = images.get(group['material'])
        for index, triangle in enumerate(screen):
            points = triangle[:, :2]
            left, top = np.maximum(0, points.min(axis=0).astype(int))
            right, bottom = np.minimum(size, points.max(axis=0).astype(int) + 1)
            a, b, c = points
            u, v = a - c, b - c
            det = u[0]*v[1] - u[1]*v[0]
            if abs(det) < 1e-8:
                continue
            y, x = np.mgrid[top:bottom, left:right]
            dx = x + .5 - c[0]
            dy = y + .5 - c[1]
            w1 = (v[1]*dx - v[0]*dy) / det
            w2 = (u[0]*dy - u[1]*dx) / det
            w3 = 1 - w1 - w2
            mask = (w1 >= 0) & (w2 >= 0) & (w3 >= 0)
            if not mask.any():
                continue
            weights = np.stack([w1[mask], w2[mask], w3[mask]], axis=1)
            x, y = x[mask], y[mask]
            z = weights @ triangle[:, 2]
            front = z > depth[y, x] + .00001
            if not front.any():
                continue
            weights, x, y, z = weights[front], x[front], y[front], z[front]
            normal = native.mesh.unit(weights @ normals[index])
            normal[normal[:, 2] < 0] *= -1
            lit = np.maximum(0, normal @ light)
            if clay or levels is None:
                rgb = np.array([185, 196, 209]) * (.36 + .64 * lit[:, None])
            else:
                uv = corners[index, :, 6:8]
                ab, ac = uv[1:] - uv[0]
                texels = abs(ab[0]*ac[1] - ab[1]*ac[0]) * np.prod(levels[0].shape[:2])
                lod = int(.5 * np.log2(max(1, texels / abs(det))) + .35)
                texture = levels[min(lod, len(levels) - 1)]
                rgba = native.mesh.sample(texture, weights @ uv)
                keep = rgba[:, 3] >= 100
                rgb = rgba[keep, :3] * (.60 + .64 * lit[keep, None])
                x, y, z = x[keep], y[keep], z[keep]
            pixels[y, x] = np.clip(rgb, 0, 255).astype('uint8')
            depth[y, x] = z
    return Image.fromarray(pixels)


def overview(report):
    models = {Path(row['path']).stem: row for row in report['models']}
    canvas = Image.new('RGB', (1600, 1220), '#0e151e')
    draw = ImageDraw.Draw(canvas)
    font = Path('C:/Windows/Fonts')
    title = ImageFont.truetype(str(font / 'segoeuib.ttf'), 37)
    label = ImageFont.truetype(str(font / 'segoeuib.ttf'), 24)
    small = ImageFont.truetype(str(font / 'segoeui.ttf'), 21)
    code = ImageFont.truetype(str(font / 'consola.ttf'), 19)
    draw.text((40, 23), 'Freelancer    /    Обломки в полях', font=title, fill='#eff4ff')
    draw.text((40, 82), 'Ближний план   •   один масштаб для всех четырёх моделей', font=small, fill='#85dcda')
    draw.text((40, 621), 'Дальний план   •   каждая модель вписана в кадр, размеры приведены до увеличения ×5',
              font=small, fill='#f4bf77')
    draw.text((1194, 621), 'Добыча   •   два архетипа', font=small, fill='#c2b1ff')
    titles = ['A    Ось с ободами', 'B    Открытый барабан', 'C    Согнутая секция',
              'D    Многоярусная рама', 'A    Обшивка', 'B    Излом панели',
              'C    Панель с фермой', 'Рама с 29 ящиками']
    for i, key in enumerate(PRIMARY):
        row = models[key]
        scene, _, _ = lod_mesh(Path(row['path']))
        camera = (1.15, .66, 1)
        tile = view(scene, load_textures(row), camera, 360, fixed_extent=395 if i < 4 else None)
        left = 40 + (i % 4) * 385
        top = 124 if i < 4 else 664
        canvas.paste(tile, (left, top))
        colour = '#85dcda' if i < 4 else '#f4bf77' if i < 7 else '#c2b1ff'
        draw.rectangle((left, top, left+359, top+2), fill=colour)
        draw.text((left, top+369), titles[i], font=label, fill='#eff4ff')
        draw.text((left, top+408), Path(row['path']).name, font=code, fill=colour)
        extent = ' × '.join(str(round(x)) for x in row['dimensions'])
        draw.text((left, top+439), f"{extent} м   /   {row['lods']['0']} треуг.", font=small, fill='#c5d0dc')
    draw.text((40, 1170), 'LOD0   /   габариты по осям модели   /   офлайн-просмотр геометрии и диффузных текстур',
              font=small, fill='#a4b4c6')
    canvas.save(OUT / 'overview.png')


def main():
    report = json.loads((OUT / 'inventory.json').read_text(encoding='utf-8'))
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 1 or 'overview' in sys.argv:
        overview(report)
    order = sorted(report['models'], key=lambda row: Path(row['path']).stem not in PRIMARY)
    for row in order:
        if not row['lods']:
            continue
        path = Path(row['path'])
        name = path.name
        if len(sys.argv) > 1 and path.stem not in sys.argv[1:]:
            continue
        scene, _, _ = lod_mesh(path)
        featured = path.stem in PRIMARY
        size = 768 if featured else 420
        images = load_textures(row)
        view(scene, images, (1.15, .66, 1), size).save(PREVIEWS / (name + '.png'))
        if path.stem == 'debris_box_lod':
            level1, _, _ = lod_mesh(path, selected_level=1)
            view(level1, {}, (1.15, .66, 1), size, clay=True).save(PREVIEWS / (name + '.lod1.png'))
        if featured:
            view(scene, images, (-.58, .48, -1.3), size, clay=True).save(PREVIEWS / (name + '.shape.png'))
        print(name, flush=True)


if __name__ == '__main__':
    main()
