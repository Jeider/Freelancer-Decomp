"""Offline terminal clearance revision; preserve UVs, native controls and all LODs."""
import copy
import json
import shutil
import struct
from pathlib import Path

import numpy as np
import depot_terminal_wire as wire
from depot_terminal_lod_reference import read_levels, write

source = wire.source
BASE = wire.OUT
OUT = wire.TOPIC / 'prototypes/dt16_scale_02'
SCALE = 1.2
LOWER_SCALE = 2.0
LOWER_TOP = -30.0
LOWER_OFFSET = np.array([0, LOWER_TOP + 26.9 * LOWER_SCALE, 0])
NUMS = {135985979, 4068125644}


def transform(points, owner):
    p = np.asarray(points, float)
    return p * LOWER_SCALE + LOWER_OFFSET if owner == 'lower_tower' else p * SCALE


def number_one(uv):
    # Only the bottom-row second numbered hatch. Other STANUMS regions stay intact.
    p = np.asarray(uv, float).copy()
    selected = (p[..., 0] > .275) & (p[..., 0] < .49) & (p[..., 1] > .76) & (p[..., 1] < .98)
    p[..., 0] -= selected * .25
    return p, int(selected.sum())


def transform_geometry(data):
    for obj in data['objects']:
        for g in obj['groups']:
            a = np.array(g['corners'])
            a[..., :3] = transform(a[..., :3], obj['owner'])
            if obj['owner'].startswith('dock_front_') and g['material'] in NUMS:
                a[..., 6:8], _ = number_one(a[..., 6:8])
            g['corners'] = a
    for hp in data.get('hardpoints', []):
        hp['position'] = (np.array(hp['position']) * SCALE).tolist()
    for receiver in data['receivers']:
        receiver['center'] = (np.array(receiver['center']) * SCALE).tolist()
        receiver['entry'] = (np.array(receiver['entry']) * SCALE).tolist()
    for dock in data.get('docks', []):
        dock['origin'] = (np.array(dock['origin']) * SCALE).tolist()
        for leaf in dock['leaves']:
            leaf['origin'] = (np.array(leaf['origin']) * SCALE).tolist()
            leaf['travel'] *= SCALE
    return data


def collision(manifest, resources, levels):
    names = {source.mesh.crc(name): name for name in resources}
    raw = bytearray(b'vers' + struct.pack('<f', 2))
    for pid, chunks in source.sur_check.read_sur(Path(manifest['sur']['path']).read_bytes()):
        owner = names[pid]
        old_origin = np.array(manifest['resource_mapping'][owner]['origin'])
        new_origin = np.array(resources[owner]['origin'])
        hulls = []
        for hid, hull in source.sur_check.leaf_hulls(dict(chunks)[b'surf']):
            points = transform(hull.points + old_origin, names[hid]) - new_origin
            hulls.append(source.sur.make_hull(points, hid))
        blob, lo, hi = source.sur.encode_surface(hulls)
        raw += struct.pack('<II', pid, 3 if owner == 'Root' else 2)
        if owner == 'Root':
            raw += b'!fxd'
        raw += b'exts' + struct.pack('<6f', *lo, *hi) + b'surf' + struct.pack('<I', len(blob)) + blob
    path = OUT / 'assets/depot_terminal.sur'
    path.write_bytes(raw)
    parts = {}
    for name in resources:
        origin = np.array(resources[name]['origin'])
        triangles = np.concatenate([g['corners'][..., :3] for g in levels[0] if g['part'] == name]) - origin
        parts[name] = source.sur.Part(name, triangles, {}, None if name == 'Root' else 'Root', np.eye(3), origin)
    checked = source.sur_check.validate(path, parts, independent_parts=[n for n in parts if n.startswith('dock_')])
    return dict(path=str(path), sha256=source.sha(path), validation=checked)


def main():
    assert shutil.disk_usage(wire.ROOT).free > 3 * 1024**3
    (OUT / 'assets').mkdir(parents=True, exist_ok=True)
    manifest = json.loads((BASE / 'manifest.json').read_text('utf8'))
    original = Path(manifest['cmp'])
    assert source.sha(original) == manifest['cmp_sha256']
    assert source.sha(Path(manifest['source']['working_blend'])) == manifest['source']['working_blend_sha256']
    old_controls = source.controls.extract(original)
    review_path = OUT.parent / 'dt16_scale_01/manifest.json'
    review = json.loads(review_path.read_text('utf8'))
    assert source.sha(Path(review['cmp'])) == review['cmp_sha256'], 'Inspect manual SCALE01 changes'
    live = source.DATA / 'solar/DOCKABLE/depot_terminal.cmp'
    hp_values = lambda c: {h['name']:h['values'] for h in c['hardpoints']}
    assert hp_values(source.controls.extract(live)) == hp_values(source.controls.extract(Path(review['cmp']))), 'Reconcile manual HP edits'
    header, nodes = source.mesh.read_tree(original.read_bytes())
    resources = copy.deepcopy(manifest['resource_mapping'])
    owners = {v['file'].lower(): k for k, v in resources.items()}
    library = source.mesh.child(nodes[0], 'VMeshLibrary')
    libs = {source.mesh.crc(n.name): n for n in library.children}
    refs = []
    number_vertices = {}
    for path, node in source.mesh.walk(nodes):
        if not path.lower().endswith(('/vmeshref', '/vwiredata')):
            continue
        crc = struct.unpack_from('<I', node.blob, 4)[0]
        if not crc:
            continue
        owner = owners[path.split('/')[2].lower()]
        refs.append((node, libs[crc], owner, path))
    seen = set()
    for ref, lib, owner, path in refs:
        if lib.name in seen:
            continue
        seen.add(lib.name)
        leaf = source.mesh.child(lib, 'VMeshData')
        raw = bytearray(leaf.blob)
        _, _, ng, ni, fvf, nv = struct.unpack_from('<II4H', raw)
        assert fvf == 0x112
        start = 16 + 12 * ng + 2 * ni
        vertices = np.frombuffer(raw, '<f4', offset=start).reshape(nv, 8)
        old_origin = np.array(resources[owner]['origin'])
        new_origin = transform(old_origin, owner)
        world = transform(vertices[:, :3] + old_origin, owner)
        # Coarse native LODs start their cut neck below LOD0. Continue that last
        # simple neck up into the enlarged body instead of leaving a gap.
        if owner == 'lower_tower' and '/level0/' not in path.lower() and '/vwiredata' not in path.lower():
            top = world[:, 1].max()
            world[abs(world[:, 1] - top) < .02, 1] = LOWER_TOP
        vertices[:, :3] = world - new_origin
        count = 0
        if owner.startswith('dock_front_'):
            for i in range(ng):
                material, first, last, _, _ = struct.unpack_from('<I4H', raw, 16 + 12 * i)
                if material in NUMS:
                    vertices[first:last + 1, 6:8], changed = number_one(vertices[first:last + 1, 6:8])
                    count += changed
            assert count > 0
            number_vertices[path] = count
        leaf.blob = bytes(raw)
    for ref, lib, owner, path in refs:
        if path.lower().endswith('/vmeshref'):
            blob = source.mesh.child(lib, 'VMeshData').blob
            vertices = source.audit.decode(blob)[0]
            ref.blob = source.reference(lib.name, blob, vertices)
    for name, row in resources.items():
        row['origin'] = transform(row['origin'], name).tolist()
    for path, node in source.mesh.walk(nodes):
        low = path.lower()
        if low.endswith(('/cons/fix', '/cons/pris')):
            raw = bytearray(node.blob)
            size = 176 if low.endswith('/fix') else 208
            for pos in range(0, len(raw), size):
                name = raw[pos + 64:pos + 128].split(b'\0')[0].decode()
                struct.pack_into('<3f', raw, pos + 128, *resources[name]['origin'])
                if size == 208:
                    a, b = struct.unpack_from('<2f', raw, pos + 200)
                    struct.pack_into('<2f', raw, pos + 200, a * SCALE, b * SCALE)
            node.blob = bytes(raw)
        elif '/hardpoints/' in low and low.endswith('/position'):
            node.blob = (np.frombuffer(node.blob, '<f4') * SCALE).astype('<f4').tobytes()
        elif '/animation/' in low and low.endswith('/frames'):
            a = np.frombuffer(node.blob, '<f4').copy().reshape(-1, 2)
            a[:, 1] *= SCALE
            node.blob = a.tobytes()
    data = transform_geometry(json.loads((BASE / 'geometry.json').read_text('utf8')))
    routes = []
    # Explicit center-based animation targets. Native-size pod sits just above
    # the enlarged floor, then moves sideways to the solid central spine.
    floor = -18.0 * SCALE
    half_height = 9.959045886993408 / 2
    root_hp = source.mesh.child(source.mesh.child(source.mesh.child(nodes[0], resources['Root']['file']), 'Hardpoints'), 'Fixed')
    for receiver in data['receivers']:
        bottom = list(receiver['center'])
        bottom[1] = floor + half_height + .12
        hidden = [0.0, bottom[1], bottom[2]]
        names = []
        for suffix, position in [('bottom', bottom), ('hidden', hidden)]:
            name = receiver['name'] + '_' + suffix
            names.append(name)
            data['hardpoints'].append(dict(name=name, owner='Root', kind='Fixed', position=position, orientation=receiver['orientation']))
            root_hp.children.append(source.folder(name,
                source.mesh.Node('Position', np.array(position, '<f4').tobytes()),
                source.mesh.Node('Orientation', np.array(receiver['orientation'], '<f4').tobytes())))
        routes.append(dict(receiver=receiver['name'], bottom=names[0], hidden=names[1],
                           bottom_position=bottom, hidden_position=hidden, entry=receiver['entry'],
                           container_scale=1, coordinates='visual container center; not HpConnect'))
    write(OUT / 'container_routes.json', dict(routes=routes, floor_y=floor, floor_clearance=.12,
          container_height=half_height*2, native_animation_created=False,
          sequence='entry -> bottom -> hidden; reverse for departure'))
    salt, renamed, resources = wire.salt_resources(nodes, dict(manifest, resource_mapping=resources))
    target = OUT / 'assets/depot_terminal.cmp'
    target.write_bytes(source.mesh.write_tree(header, nodes))
    levels, check = read_levels(target)
    old_levels, _ = read_levels(original)
    for level, groups in levels.items():
        assert sum(len(g['corners']) for g in groups) == sum(len(g['corners']) for g in old_levels[level])
        for a, b in zip(old_levels[level], groups):
            assert a['part'] == b['part'] and a['material'] == b['material']
            expected = transform(a['corners'][..., :3], a['part'])
            # Only coarse neck attachment endpoints are deliberately lengthened.
            if a['part'] != 'lower_tower' or level == 0:
                assert np.allclose(expected, b['corners'][..., :3], atol=3e-5, rtol=0)
            uv = a['corners'][..., 6:8]
            if a['part'].startswith('dock_front_') and a['material'] in NUMS:
                uv, _ = number_one(uv)
            assert np.allclose(uv, b['corners'][..., 6:8], atol=1e-7, rtol=0)
        write(OUT / f'readback_lod{level}.json', dict(groups=groups))
    write(OUT / 'geometry.json', data)
    controls = source.controls.extract(target)
    actual_hp = {h['name']:h for h in controls['hardpoints']}
    for old in old_controls['hardpoints']:
        new = actual_hp[old['name']]
        assert old['name'] == new['name']
        assert np.allclose(np.array(old['values']['Position']) * SCALE, new['values']['Position'], atol=2e-5)
        assert old['values']['Orientation'] == new['values']['Orientation']
    write(OUT / 'authoring_controls.json', controls)
    actual_wire = wire.decode_wire(nodes)
    write(OUT / 'wire.json', dict(parts=actual_wire, coordinates='native world', source=str(original)))
    collision_report = collision(manifest, resources, levels)
    mat = OUT / 'assets/depot_terminal_lod_test.mat'
    shutil.copyfile(BASE / 'assets/depot_terminal_lod_test.mat', mat)
    lower = np.concatenate([g['corners'][..., :3].reshape(-1, 3) for g in levels[0] if g['part'] == 'lower_tower'])
    report = dict(base_scale=SCALE, lower_native_scale=LOWER_SCALE * 26 / 115.3925666809082,
                  lower_previous_scale=26 / 115.3925666809082, lower_factor_from_wire01=LOWER_SCALE,
                  lower_bounds=[lower.min(0), lower.max(0)], lower_dimensions=np.ptp(lower, axis=0),
                  container_size_unchanged=True, front_dock_number=1, rear_dock_number=2,
                  number_vertices=number_vertices, all_lod_uvs_preserved_except_front_number=True,
                  atlas_reused='Independent uniform hull/upper/lower regions; doors use native UVs at every LOD',
                  live_cmp=str(live), live_cmp_sha256=source.sha(live), live_has_wire=True,
                  supersedes=str(review_path.parent), user_confirmed_wire_working=True, installed=False)
    write(OUT / 'scale_check.json', report)
    wire_report = dict(edges={k:len(v) for k,v in actual_wire.items()}, no_bays_panels_docks=True)
    write(OUT / 'wire_check.json', wire_report)
    result = dict(manifest, cmp=str(target), cmp_sha256=source.sha(target), resource_mapping=resources,
                  salt=salt, private_resource_renames=renamed, sur=collision_report, wire=wire_report,
                  previous_cmp=str(original), previous_cmp_sha256=manifest['cmp_sha256'], scale=report,
                  docks=data['docks'], dock_travel=15.6, hardpoints=len(data['hardpoints']), installed=False,
                  test_mat=dict(path=str(mat), sha256=source.sha(mat), reused_exact=True))
    write(OUT / 'manifest.json', result)
    print(json.dumps(dict(cmp=str(target), lods=check['triangles'], lower_dimensions=report['lower_dimensions'].tolist(), wire=wire_report), indent=2))


if __name__ == '__main__':
    main()
