"""Add a fixed external rack to solar_plant_big and check both moving and fixed clearances."""
import copy
import json
import shutil
import struct
import sys

import numpy as np
from scipy.optimize import linprog
from scipy.spatial import ConvexHull

import build_miner_panels as panels
from build_miner_cargo import hardpoints

sys.path.insert(0, str(panels.ROOT / 'tools'))
import solar_plant_collision as collision
from solar_plant_export import full, mesh, read_cmp


ROOT = panels.ROOT / 'out/stations/solar_plant/solar_plant_big'
OUT = ROOT / 'cargo'
MODEL = 'solar_plant_big.cmp'
ORIGINAL = ROOT / 'assets' / MODEL
LIVE = panels.DATA / 'SOLAR/DOCKABLE' / MODEL
CMP_HASH = '7d4bbca347d1058c004497e089eb8dcb1473c67111079a8c535ec5f951e70a42'
SUR_HASH = 'd15388580182a525b906bd8eb04e8a1eaaa8be19386e284ab1b5388c8474528a'

# Top edge of the fixed rib in LOD0, in station coordinates.
TOP = np.array([-.0171, -26.10, 98.09])
END = np.array([-.0171, -52.16, 130.77])
LENGTH = np.linalg.norm(END - TOP)
ALONG = (END - TOP) / LENGTH
INWARD = np.array([0, -ALONG[2], ALONG[1]])
AXES = np.column_stack((ALONG, INWARD, [1, 0, 0]))
STATIONS = (8, LENGTH / 2, LENGTH - 8)


def pod(name):
    path = panels.DATA / f'EQUIPMENT/models/commodities/crates_old/pod_{name}.3db'
    _, tree = mesh.read_tree(path.read_bytes())
    vertices = np.concatenate([g['corners'] for g in panels.groups(tree, tree[0])])[:, :, :3]
    point = next(n for key, n in mesh.walk(tree) if key.lower().endswith('/hpconnect/position'))
    connect = struct.unpack('<3f', point.blob)
    return vertices.reshape(-1, 3), np.array(connect)


def verify_rack(path, joints, flat, owners):
    vertices, connect = pod('hightech')
    # Enclose both possible 180 degree rotations about the +Y mount axis.
    width, _, length = abs(vertices - connect).max(0)
    assert 8 > width and np.min(np.diff(STATIONS)) > 2 * width
    assert 4 * np.ptp(vertices[:, 0]) > LENGTH
    machines, _ = pod('machines')
    center = (machines.min(0) + machines.max(0)) / 2
    radius = np.linalg.norm((machines - center)[:, :2], axis=1).max()
    assert radius < 8 and abs((machines - center)[:, 2]).max() < 18

    hulls = collision.read_hulls(path, owners)
    channels = full.channels(flat, joints)
    checked = 0
    for script in ('sc_solar_fold', 'sc_solar_unfold'):
        for frame in range(61):
            keys = {c['child']: c['values'][frame] for c in channels if c['script'] == script}
            poses = full.matrices(joints, keys)
            for name in hulls:
                if name not in collision.BLADES and (frame or script != 'sc_solar_fold'):
                    continue
                r, t = poses[name.lower()]
                for hull in hulls[name]:
                    points = (hull.points[hull.vertices] @ r.T + t - TOP) @ AXES
                    for station in STATIONS:
                        low = np.array([station - width, -10.2, -length])
                        high = np.array([station + width, -.10, length])
                        if np.any(points.min(0) > high) or np.any(points.max(0) < low):
                            continue
                        # Intersect the convex solid with the full pod envelope.
                        planes = ConvexHull(points).equations
                        result = linprog([0, 0, 0], A_ub=planes[:, :3], b_ub=-planes[:, 3],
                                         bounds=list(zip(low, high)))
                        assert result.status == 2, (script, frame, name, station, result.x)
            checked += 1
    return dict(rib_metres=LENGTH, minimum_gap_metres=np.min(np.diff(STATIONS)) - 2 * width,
                pod_span_metres=2 * length, incoming_radius_metres=radius, poses=checked)


def main():
    assert shutil.disk_usage(ROOT).free > 256 * 1024**2
    assert panels.digest(ORIGINAL) == CMP_HASH and panels.digest(ORIGINAL.with_suffix('.sur')) == SUR_HASH
    known = [(CMP_HASH, SUR_HASH)]
    if (OUT / 'model.json').exists():
        old = json.loads((OUT / 'model.json').read_text())
        known.append((old['sha256'], old['sur_sha256']))
        # The panel correction keeps this exact CMP and changes only the SUR body flags.
        report = OUT / 'panel_physics/report.json'
        if report.exists():
            fix = json.loads(report.read_text())
            if (fix['cmp_sha256'], fix['before']) == (old['sha256'], old['sur_sha256']):
                known.append((old['sha256'], fix['after']))
    if (panels.digest(LIVE), panels.digest(LIVE.with_suffix('.sur'))) not in known:
        raise ValueError('Live solar plant changed. Review its hardpoints and SUR before exporting.')
    OUT.mkdir(exist_ok=True)
    header, nodes = mesh.read_tree(ORIGINAL.read_bytes())
    names = panels.components(nodes)
    expected = {name: hardpoints(mesh.child(nodes[0], file)) for name, file in names.items()}
    root = mesh.child(nodes[0], names['Root'])
    fixed = mesh.child(mesh.child(root, 'Hardpoints'), 'Fixed')
    points = {}
    assert np.isclose(np.linalg.det(AXES), 1)
    for index, station in enumerate(STATIONS, 1):
        hp = copy.deepcopy(mesh.child(fixed, 'HpFreight01'))
        hp.name = f'HpCargo{index:02}'
        position = TOP + station * ALONG - .12 * INWARD
        mesh.child(hp, 'Position').blob = struct.pack('<3f', *position)
        mesh.child(hp, 'Orientation').blob = struct.pack('<9f', *AXES.ravel())
        fixed.children.append(hp)
        for field in ('Position', 'Orientation'):
            expected['Root'][f'Fixed/{hp.name}/{field}'] = mesh.child(hp, field).blob
        points[hp.name] = dict(owner='Root', position=position.tolist(), orientation=AXES.tolist())

    salt, mapping = panels.salt_resources(nodes, 'solar')
    target = OUT / MODEL
    target.write_bytes(mesh.write_tree(header, nodes))
    _, result = mesh.read_tree(target.read_bytes())
    for name, file in panels.components(result).items():
        assert hardpoints(mesh.child(result[0], file)) == expected[name]
    levels, joints, flat, owners = read_cmp(target)
    original, _, before, _ = read_cmp(ORIGINAL)
    for key, value in before.items():
        if '/animation/' in key or '/cmpnd/cons/' in key:
            assert flat[key] == value
    for a, b in zip(original, levels, strict=True):
        assert a.keys() == b.keys()
        for name in a:
            for x, y in zip(a[name], b[name], strict=True):
                assert x['material'] == y['material'] and np.array_equal(x['corners'], y['corners'])

    sur = target.with_suffix('.sur')
    collision.collision(sur, levels[0], joints)
    ports = collision.verify(sur, levels, joints, flat)
    checks = verify_rack(sur, joints, flat, owners)
    report = dict(source=str(ORIGINAL), source_sha256=CMP_HASH, sha256=panels.digest(target),
                  sur_sha256=panels.digest(sur), export_salt=salt, resource_mapping=mapping,
                  points=points, ports=ports, rack=checks, pod_connect=pod('hightech')[1].tolist())
    (OUT / 'model.json').write_text(json.dumps(report, indent=2))
    print('PASS: unchanged original HP, animation and all LODs, 3 fixed cargo pods, clear ports', checks)


if __name__ == '__main__':
    main()
