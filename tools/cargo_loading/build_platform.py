"""Add cargo mounts to the native rotating platform. Offline export only."""
import copy
import json
import math
import shutil
import struct

import numpy as np

import build_miner_panels as panels
from build_miner_cargo import hardpoints


mesh = panels.mesh
SOURCE = panels.DATA / 'SOLAR/DOCKABLE/manufacturing_platform_lod.cmp'
OUT = panels.ROOT / 'out/cargo_loading/route/manufacturing_platform'
ORIGINAL = OUT / 'source' / SOURCE.name
MODEL_HASH = 'cdbbf41a767f48ba055aba128e91fc2a41a83d96d9efb3cade707a16e4555580'
SUR_HASH = '4b02e2e2a8d51df4c7aa0fadcfa6972874c39d65cdaee8e6cc51e2576cc554b0'
RIBS = (30, 60, 120, 150, 210, 240, 300, 330)


def main():
    assert shutil.disk_usage(OUT.parent).free > 256 * 1024**2
    known = {MODEL_HASH}
    if (OUT / 'model.json').exists():
        known.add(json.loads((OUT / 'model.json').read_text())['sha256'])
    if panels.digest(SOURCE) not in known or panels.digest(SOURCE.with_suffix('.sur')) != SUR_HASH:
        raise ValueError('Platform changed. Review live hardpoints and clearance before exporting.')
    if not ORIGINAL.exists():
        assert panels.digest(SOURCE) == MODEL_HASH
        ORIGINAL.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE, ORIGINAL)
    assert panels.digest(ORIGINAL) == MODEL_HASH
    header, nodes = mesh.read_tree(ORIGINAL.read_bytes())
    before = copy.deepcopy(nodes)
    names = panels.components(nodes)
    flat = {p.lower(): n.blob for p, n in mesh.walk(nodes)}
    rotation, center = panels.audit.matrices(panels.audit.constructs(flat))['quarters_lod1']
    assert np.allclose(rotation, np.eye(3), atol=1e-6)
    root = mesh.child(nodes[0], names['Root'])
    template = mesh.child(mesh.child(mesh.child(root, 'Hardpoints'), 'Fixed'), 'HpDockMountA')
    expected = {name: hardpoints(mesh.child(nodes[0], file)) for name, file in names.items()}
    points = {}

    def add(part, name, position, axes):
        assert np.isclose(np.linalg.det(axes), 1)
        hp = copy.deepcopy(template)
        hp.name = name
        mesh.child(hp, 'Position').blob = struct.pack('<3f', *position)
        # CMP stores rows. The three local basis vectors are its columns.
        mesh.child(hp, 'Orientation').blob = struct.pack('<9f', *np.array(axes).T.ravel())
        owner = mesh.child(nodes[0], names[part])
        mesh.child(mesh.child(owner, 'Hardpoints'), 'Fixed').children.append(hp)
        for field in ('Position', 'Orientation'):
            expected[part][f'Fixed/{name}/{field}'] = mesh.child(hp, field).blob
        points[name] = dict(owner=part, position=list(position), axes=axes)

    # The pod's HpConnect sits on its +Y face. Aim that face at the drum.
    for index, degrees in enumerate(RIBS, 1):
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        add('quarters_lod1', f'HpCargo{index:02}', (-45.08, 35*c, 35*s),
            ((0, -s, c), (0, -c, -s), (1, 0, 0)))

    # Both ends share the stationary axis. Do not inherit roll while inserting.
    for index, side in enumerate((-1, 1), 1):
        for suffix, distance in (('', 140), ('_inside', 95), ('_hidden', 75)):
            add('Root', f'HpFoundry{index:02}' + suffix, center + (side*distance, 0, 0),
                ((0, 0, -side), (0, 1, 0), (side, 0, 0)))

    salt, mapping = panels.salt_resources(nodes)
    data = mesh.write_tree(header, nodes)
    _, reopened = mesh.read_tree(data)
    final_names = panels.components(reopened)
    all_names = [p.split('/')[-2].lower() for p, n in mesh.walk(reopened)
                 if '/hardpoints/' in p.lower() and p.lower().endswith('/position')]
    assert len(set(all_names)) == len(all_names) == 64
    for name, file in names.items():
        old = mesh.child(before[0], file)
        new = mesh.child(reopened[0], final_names[name])
        assert hardpoints(new) == expected[name]
        old_groups, new_groups = panels.groups(before, old), panels.groups(reopened, new)
        assert len(new_groups) == len(old_groups)
        for a, b in zip(old_groups, new_groups):
            assert a['material'] == b['material'] and np.array_equal(a['corners'], b['corners'])
    controls = {p: n.blob for p, n in mesh.walk(before) if '/animation/' in p.lower() or '/cmpnd/cons/' in p.lower()}
    assert controls.items() <= {p: n.blob for p, n in mesh.walk(reopened)}.items()
    target = OUT / SOURCE.name
    target.write_bytes(data)
    report = dict(source=str(ORIGINAL), source_sha256=MODEL_HASH, sha256=panels.digest(target),
                  sur_sha256=SUR_HASH, export_salt=salt, resource_mapping=mapping, points=points)
    (OUT / 'model.json').write_text(json.dumps(report, indent=2))
    print('PASS: 8 rotating mounts, 2 axial intakes, original HP, meshes and animation intact', report['sha256'])


if __name__ == '__main__':
    main()
