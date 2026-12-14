"""Keep the native cargo mounts and add vertical intakes inside the tunnel. Offline only."""
import copy
import json
import shutil
import struct

import numpy as np

import build_miner_panels as panels
from build_miner_cargo import hardpoints
from inspect_miner_sur import read_hulls

mesh = panels.mesh
SOURCE = panels.DATA / 'SOLAR/DOCKABLE/gas_miner_b_lod.cmp'
WORK = panels.ROOT / 'out/cargo_loading/route/gas_miner'
OUT = WORK / 'clearance'
# The middle flat ceiling panel takes two lifts. Keep the four slot IDs for saves.
INTAKE_Z = (92, 48, 21, -27)
INTAKE_HEIGHTS = [('', 26), ('_inside', 46), ('_hidden', 58)]


def original_model():
    # Keep the native authoring input so repeated exports never salt a previous export.
    original = WORK / 'source' / SOURCE.name
    previous = json.loads((WORK / 'model.json').read_text())
    assert panels.digest(original) == previous['source_sha256']
    known = {previous['source_sha256'], previous['sha256']}
    known.add(json.loads((WORK / 'interior/model.json').read_text())['sha256'])
    if (OUT / 'model.json').exists():
        known.add(json.loads((OUT / 'model.json').read_text())['sha256'])
    if panels.digest(SOURCE) not in known:
        raise ValueError('Live model changed. Review manual hardpoints before exporting.')
    if panels.digest(SOURCE.with_suffix('.sur')) != previous['sur_sha256']:
        raise ValueError('Live collision model changed. Review the intake clearance.')
    return original


def check_clearance(nodes, mounts):
    flat = {p.lower(): n.blob for p, n in mesh.walk(nodes)}
    transforms = panels.audit.matrices(panels.audit.constructs(flat))
    hulls = []
    for part, chunks in panels.read_sur(SOURCE.with_suffix('.sur').read_bytes()):
        if b'surf' not in dict(chunks):
            continue
        name = next(name for name in transforms if mesh.crc(name) == part)
        rotation, offset = transforms[name]
        for _, hull in read_hulls(dict(chunks)[b'surf']):
            hulls.append(hull @ rotation.T + offset)
    faces = []
    names = {file.lower(): name.lower() for name, file in panels.components(nodes).items()}
    library = {mesh.crc(n.name): panels.audit.decode(mesh.child(n, 'VMeshData').blob)
               for n in mesh.child(nodes[0], 'VMeshLibrary').children}
    for path, leaf in flat.items():
        if not path.endswith('/vmeshref') or ('/level' in path and '/level0/' not in path):
            continue
        rotation, offset = transforms[names[path.split('/')[2]]]
        for group in panels.audit.a.extract(leaf, library):
            faces.append(group['corners'][..., :3].reshape(-1, 3, 3) @ rotation.T + offset)
    mesh_count = sum(len(group) for group in faces)
    faces = np.concatenate(faces + hulls)
    minimum, maximum = faces.min(axis=1), faces.max(axis=1)

    def intersects(low, high, mesh_only=False):
        # Conservative triangle bounds are sufficient where they separate. Clip
        # the remaining faces to the swept box before reporting a real overlap.
        candidates = np.all((minimum < high) & (maximum > low), axis=1)
        if mesh_only:
            candidates[mesh_count:] = False
        for triangle in faces[candidates]:
            poly = list(triangle)
            for axis in range(3):
                for sign, edge in ((1, low[axis]), (-1, high[axis])):
                    clipped = []
                    for a, b in zip(poly, poly[1:] + poly[:1]):
                        inside = (a[axis] - edge) * sign > 0
                        if inside:
                            clipped.append(a)
                        if inside != ((b[axis] - edge) * sign > 0):
                            clipped.append(a + (b - a) * ((edge - a[axis]) / (b[axis] - a[axis])))
                    poly = clipped
            if poly:
                return True
        return False

    # Report the original end-wall overlap separately. Never move a native HP
    # to fix a discrepancy in the station's SUR.
    overlaps = []
    for name, (x, y, z) in mounts.items():
        low = (x - 15.2, y - 10.1, z - 5.1)
        high = (x + 15.2, y + 0.1, z + 5.1)
        assert not intersects(low, high, mesh_only=True), name
        if intersects(low, high):
            overlaps.append(name)
    assert set(overlaps) <= {'HpCargo15'}, overlaps
    # Check the whole upper edge of the capture band, including the 6 m tolerance.
    # The SUR has a flat ceiling but the visible mesh has three tapered projections.
    y = INTAKE_HEIGHTS[0][1]
    assert not intersects((-15.5, y - 6 - 5.1, min(INTAKE_Z) - 25 - 5.5), (15.5, y + 6 + 5.1, 230.5))
    # Each aligned pod must reach the flat underside (Y=40.33) before meeting
    # any geometry. Include a metre of clearance around the footprint.
    for z in INTAKE_Z:
        assert not intersects((-16.5, y, z - 6.5), (16.5, 40.3, z + 6.5)), z
    assert max(pos[1] for pos in mounts.values()) < y - 6 - 5.1
    assert max(INTAKE_Z) + 25 + 5.5 < 123
    # Each centre belongs to only its own slot, even if a neighbour is missing.
    assert all(25 < a - b <= 50 for a, b in zip(INTAKE_Z, INTAKE_Z[1:]))
    return len(hulls), overlaps


def main():
    assert shutil.disk_usage(OUT.parent).free > 256 * 1024**2
    original = original_model()
    header, nodes = mesh.read_tree(original.read_bytes())
    before = copy.deepcopy(nodes)
    names = panels.components(nodes)
    root = mesh.child(nodes[0], names['Root'])
    fixed = mesh.child(mesh.child(root, 'Hardpoints'), 'Fixed')
    expected = hardpoints(root)
    original_names = [p.split('/')[-2].lower() for p, n in mesh.walk(nodes)
                      if '/hardpoints/' in p.lower() and p.lower().endswith('/position')]
    assert not any(name.startswith('hpfreight') for name in original_names)
    mounts = {}
    for i in range(1, 16):
        name = f'HpCargo{i:02}'
        mounts[name] = struct.unpack('<3f', expected[f'Fixed/{name}/Position'])
    hulls, overlaps = check_clearance(nodes, mounts)
    points = {}
    for i, z in enumerate(INTAKE_Z, 1):
        for suffix, y in INTAKE_HEIGHTS:
            hp = copy.deepcopy(mesh.child(fixed, 'HpCargo01'))
            hp.name = f'HpFreight{i:02}' + suffix
            fixed.children.append(hp)
            points[hp.name] = (0, y, z)
            mesh.child(hp, 'Position').blob = struct.pack('<3f', *points[hp.name])
            expected[f'Fixed/{hp.name}/Position'] = mesh.child(hp, 'Position').blob
            expected[f'Fixed/{hp.name}/Orientation'] = mesh.child(hp, 'Orientation').blob

    salt, mapping = panels.salt_resources(nodes)
    data = mesh.write_tree(header, nodes)
    _, reopened = mesh.read_tree(data)
    all_names = [p.split('/')[-2].lower() for p, n in mesh.walk(reopened)
                 if '/hardpoints/' in p.lower() and p.lower().endswith('/position')]
    assert all(all_names.count(name.lower()) == 1 for name in (*mounts, *points))
    final_names = panels.components(reopened)
    for name, file in names.items():
        old = mesh.child(before[0], file)
        new = mesh.child(reopened[0], final_names[name])
        assert hardpoints(new) == (expected if name == 'Root' else hardpoints(old))
        old_groups, new_groups = panels.groups(before, old), panels.groups(reopened, new)
        assert len(new_groups) == len(old_groups)
        for a, b in zip(old_groups, new_groups):
            assert a['material'] == b['material'] and np.array_equal(a['corners'], b['corners'])
    controls = {p: n.blob for p, n in mesh.walk(before) if '/animation/' in p.lower() or '/cmpnd/cons/' in p.lower()}
    assert controls.items() <= {p: n.blob for p, n in mesh.walk(reopened)}.items()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / SOURCE.name
    target.write_bytes(data)
    report = dict(source=str(original), source_sha256=panels.digest(original), sha256=panels.digest(target),
                  sur_sha256=panels.digest(SOURCE.with_suffix('.sur')), collision_hulls=hulls,
                  native_sur_overlaps=overlaps, export_salt=salt, resource_mapping=mapping, points={**mounts, **points})
    (OUT / 'model.json').write_text(json.dumps(report, indent=2))
    if overlaps:
        print('Native pod bounds intersect the existing SUR:', overlaps)
    print('PASS: 15 native mounts preserved, 4 internal lifts, unchanged mesh, materials, animation and SUR', report['sha256'])


if __name__ == '__main__':
    main()
