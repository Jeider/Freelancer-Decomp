"""Read current Space Arch models in their zero pose. Only write offline review files."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/procedural_asteroids'))
from debris_audit import DATA, describe, lod_mesh, sections
from debris_views import load_textures, view

OUT = ROOT / 'out/space_arch_chunks/review'
ARCH = DATA / 'universe/dangeon/arch/arch.ini'
CAMERAS = {'front': (0, .08, 1), 'side': (1, .14, .03), 'back': (-.32, -.3, -1),
           'top': (.1, 1, .06), 'angle': (.52, .31, 1)}


def edge_lengths(groups):
    lengths = {}
    for group in groups:
        xyz = group['corners'][:, :, :3]
        edges = xyz - np.roll(xyz, 1, axis=1)
        lengths.setdefault(group['material'], []).extend(np.linalg.norm(edges, axis=2).flat)
    return {material: np.sort(values) for material, values in lengths.items()}


def uv_stretch(groups):
    # Square diffuse maps. Weight by physical area so tiny slivers don't dominate the result.
    triangles = np.concatenate([g['corners'] for g in groups])
    edges = triangles[:, 1:] - triangles[:, :1]
    xyz = edges[:, :, :3]
    area = np.linalg.norm(np.cross(xyz[:, 0], xyz[:, 1]), axis=1) * .5
    jacobian = np.linalg.pinv(xyz) @ edges[:, :, 6:8]
    scales = np.linalg.svd(jacobian, compute_uv=False)
    ratio = scales[:, 0] / np.maximum(scales[:, 1], 1e-10)
    return {f'area_percent_over_{limit}x': round(100 * area[ratio > limit].sum() / area.sum(), 2)
            for limit in (2, 4, 8)}


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    definitions = {d['nickname']: d for k, d in sections(DATA / 'solar/solararch.ini') if k == 'solar'}
    models = {}
    field = []
    field_textures = {}
    large_chunks = []
    for kind, obj in sections(ARCH):
        if kind != 'object' or not obj.get('archetype', '').startswith('space_arch'):
            continue
        name = obj['archetype']
        record = definitions[name]
        path = DATA / record['da_archetype']
        key = name.removeprefix('space_arch_chunk')
        row = dict(path=str(path), records=[dict(kind='solar', **record)],
                   position=obj['pos'], rotation=obj.get('rotate', '0, 0, 0'))
        scene, lods, warnings = lod_mesh(path)
        materials = describe(row, scene, lods, warnings)
        assert not warnings and all(m['textured'] for m in row['materials'])
        row['triangles_by_material'] = {}
        for group in scene:
            material = materials[group['material']]['name']
            counts = row['triangles_by_material']
            counts[material] = counts.get(material, 0) + len(group['corners'])
        if key in ('1a', '1b'):
            large_chunks.extend(scene)
        if name.startswith('space_arch_chunk'):
            row['longest_edge'] = round(max(edges[-1] for edges in edge_lengths(scene).values()), 3)
            row['rock_uv'] = uv_stretch(scene)
        if name == 'space_arch_asteroid2':
            rock = [g for g in scene if g['part'].startswith('asteroid_')]
            row['rock_uv'] = uv_stretch(rock)
        models[key] = row
        textures = load_textures(row)
        # Match the solar Euler order in bake_vienna.euler_matrix (Rz @ Ry @ Rx).
        rotation = Rotation.from_euler('xyz', np.fromstring(row['rotation'], sep=','), degrees=True)
        position = np.fromstring(row['position'], sep=',')
        for group in scene:
            corners = group['corners'].copy()
            corners[:, :, :3] = corners[:, :, :3] @ rotation.as_matrix().T + position
            corners[:, :, 3:6] = corners[:, :, 3:6] @ rotation.as_matrix().T
            field.append(dict(group, corners=corners))
        field_textures.update(textures)
        if name == 'space_arch':
            dock = scene
            dock_textures = textures
            continue
        if name == 'space_arch_asteroid2':
            assert row['position'] == models['space_arch']['position']
            assert row['rotation'] == models['space_arch']['rotation']
            scene += dock
            textures.update(dock_textures)
            key = 'arch'
        size = 960 if key in ('arch', '1a', '1b') else 560
        for camera, direction in CAMERAS.items():
            view(scene, textures, direction, size).save(OUT / f'{key}_{camera}.png')
        view(scene, {}, CAMERAS['angle'], size, clay=True).save(OUT / f'{key}_clay.png')
        print(key, lods, row['dimensions'], flush=True)

    assert len(models) == 11
    view(field, field_textures, (-1, .31, .12), 1600).save(OUT / 'field_angle.png')
    view(field, {}, (0, 1, .00001), 1600, clay=True).save(OUT / 'field_top.png')
    # Tekagi uses a baked pair. Check the edge lengths independently of the object poses.
    batch = DATA / definitions['batch_tekagi_debris_structure0']['da_archetype']
    groups, levels, warnings = lod_mesh(batch)
    assert not warnings
    separate = edge_lengths(large_chunks)
    combined = edge_lengths(groups)
    assert separate.keys() == combined.keys()
    for material, edges in separate.items():
        np.testing.assert_allclose(edges, combined[material], atol=.001, rtol=0)
    print(batch.name, levels, '1A + 1B edge lengths match by material')
    (OUT / 'inventory.json').write_text(json.dumps(models, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
