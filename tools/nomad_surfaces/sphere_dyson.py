"""Build standalone Dyson alternatives for the four tunnel meshes in Sphere."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import secrets
import struct

import numpy as np

from audit_system import DATA, ROOT, asset, crc, ini, utf, walk
from repair_panel_normals import triangles


OUT = ROOT / 'out/stations/sphere_dyson'
LIBRARY = 'solar/Solar_mat_dyson.mat'
FOLDER = Path('DATA/SOLAR/MISC/DYSON')
MODELS = {
    'sphere_airlock_tube': 'sphere_dyson_tunnel',
    'lair_connect': 'sphere_dyson_tunnel_short',
    'lair_locked_door': 'sphere_dyson_locked_door',
    'sphere_door_tube': 'sphere_dyson_adapter',
}
WALL = 'detailmap_dyson_skin04'
RIB = 'detailmap_dyson_skin03'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def panel_axes(points, sides, offset=0):
    x, y = points[:, :2].mean(axis=0)
    step = math.tau / sides
    angle = round((math.atan2(y, x) - offset) / step) * step + offset
    c, s = math.cos(angle), math.sin(angle)
    return points[:, 0]*c + points[:, 1]*s, points[:, 1]*c - points[:, 0]*s


def surface(model, old, points):
    # U runs along the passage. Use a single scale across each longitudinal
    # panel, including triangles meeting at different depths along the bevel.
    x, y, z = points.T
    r = np.hypot(x, y)
    depth, width = panel_axes(points, 6, math.pi/6)
    middle = .44
    if model == 'lair_locked_door':
        if old == crc('lair_int_door'):
            # Six matching leaves, mirrored front to back.
            return WALL, .487 + width/101, .822 - depth/101
        if old == crc('detailmap_lair_skin02'):
            side = points[1] - points[0]
            if np.linalg.norm(side[:2]) < 1:
                side = points[2] - points[0]
            side = side / np.linalg.norm(side[:2])
            return RIB, .50 + (x*side[0] + y*side[1])/106, .25 + z/106
        if old == crc('detailmap_lair_skin03'):
            return RIB, .5 + x/128, .5 + y/128
        return WALL, .5 + x/245, .44 + y/245

    if model == 'sphere_door_tube':
        # Twenty-sided entry sleeve. Close the UV seam on a whole tile.
        angle = np.unwrap(np.arctan2(y, x))
        if r.min() < 80:
            scale = (r/127.4)**.30 / 296
            return WALL, .5 + x*scale, middle + y*scale
        if old == crc('detailmap_dyson_skin03'):
            return RIB, angle*8/math.tau, .5 + (z + .34*(r-128))/102
        if z.min() > 60 and r.max() < 160:
            scale = np.maximum(1, r/143.14)**.44 / 110
            return RIB, .5 + x*scale, .5 + y*scale
        if z.min() > 60:
            return WALL, angle*5/math.tau, middle + (z-96)*1.1/206
        return WALL, angle*4/math.tau, middle + z/211

    if old == crc('detailmap_lair_skin03'):
        if r.max() < 70:
            slope = .18 if np.ptp(z) > 4 else .07
            scale = (r/52.3)**slope / 128
            return RIB, .5 + x*scale, .5 + y*scale
        radial, tangent = panel_axes(points, 6)
        if np.ptp(z) < 40:
            return RIB, .5 + tangent*1.59/110, .5 + (radial-90)/110
        # The two narrow faces of each dark rib meet at its spine.
        band = np.sign(tangent)*np.hypot(tangent, radial-123.46)
        return RIB, z/127, .5 + band/127

    if np.ptp(z) < 1:
        return WALL, .5 + x/245, middle + y/245
    if r.max() < 70:
        return WALL, z/188, middle + width/188
    if model == 'lair_connect' or z.max() < -340:
        return WALL, .5 + width/194, middle + (depth - 72)*1.53/194
    if np.min(np.abs(z)) > 300:
        # A three-triangle fan forms each shoulder. Unfold the two raised
        # corners across its diagonals, keeping the middle triangle intact.
        corner = r > 100
        across = np.where(corner, np.sign(width)*38.2, width)
        along = np.where(corner, -12.1, (81.8-depth)*1.31)
        return WALL, .5 + across/205, middle + along/205

    # The long wall folds inwards down the middle of each of the six facets.
    center = np.where(np.abs(z) > 300, 81.8, 90.4)
    across = np.sign(width)*np.hypot(width, depth-center)
    return WALL, z/212, middle + across/212


def unpack(root):
    resource, = utf.child(root, 'VMeshLibrary').children
    blob = utf.child(resource, 'VMeshData').blob
    info, groups, corners = triangles(blob)
    assert info[:2] == (1, 4)
    ref = utf.child(utf.child(root, 'VMeshPart'), 'VMeshRef').blob
    assert struct.unpack_from('<II6H', ref) == (60, crc(resource.name), 0, info[5], 0, info[3], 0, info[2])
    vertices = np.frombuffer(blob, '<f4', offset=len(blob)-32*info[5]).reshape(-1, 8)
    wire = []
    for leaf in walk([root]):
        if leaf.name == 'VWireData':
            size, key, bias, remap, count, limit = struct.unpack_from('<II4H', leaf.blob)
            assert size == 16 and key == crc(resource.name) and not bias
            indices = struct.unpack('<%dH' % count, leaf.blob[16:])
            assert len(set(indices)) == remap and max(indices) < len(vertices)
            wire = [vertices[j, :3].tobytes() for j in indices]
    faces = []
    for (mat, size, unused), block in zip(groups, corners):
        assert unused == 204
        for i in range(0, size, 3):
            faces.append((mat, np.frombuffer(b''.join(block[i:i+3]), '<f4').reshape(3, 8)))
    return resource.name, faces, wire


def rebuild(model, root, resource_name):
    old_name, faces, wire = unpack(root)
    groups = {WALL: [], RIB: []}
    for mat, face in faces:
        if mat == crc('lair_energyglow_ni'):
            assert model == 'sphere_airlock_tube'
            continue
        new, u, v = surface(model, mat, face[:, :3].astype(float))
        for vertex, a, b in zip(face, u, v):
            groups[new].append(vertex[:6].tobytes() + struct.pack('<ff', a, b))

    # One draw group per material. Wire indices address the remapped FVF pool.
    headers = bytearray()
    indices = []
    vertices = []
    for name, corners in groups.items():
        local = {}
        for corner in corners:
            indices.append(local.setdefault(corner, len(local)))
        start = len(vertices)
        vertices.extend(local)
        headers.extend(struct.pack('<I4H', crc(name), start, len(vertices)-1, len(corners), 204))
    blob = struct.pack('<II4H', 1, 4, len(groups), len(indices), 0x112, len(vertices))
    blob += headers + struct.pack('<%dH' % len(indices), *indices) + b''.join(vertices)
    resource = utf.child(root, 'VMeshLibrary').children[0]
    resource.name = resource_name
    utf.child(resource, 'VMeshData').blob = blob
    key = crc(resource_name)
    ref = utf.child(utf.child(root, 'VMeshPart'), 'VMeshRef')
    ref.blob = struct.pack('<II6H', 60, key, 0, len(vertices), 0, len(indices), 0, len(groups)) + ref.blob[20:]
    if wire:
        by_pos = {v[:12]: i for i, v in enumerate(vertices)}
        ids = [by_pos[p] for p in wire]
        data = utf.child(utf.child(root, 'VMeshWire'), 'VWireData')
        data.blob = struct.pack('<II4H', 16, key, 0, len(set(ids)), len(ids), max(ids)+1)
        data.blob += struct.pack('<%dH' % len(ids), *ids)
    if model == 'sphere_door_tube':
        # The adapter ships with older, embedded versions of the shared MAT.
        root.children = [node for node in root.children if node.name.lower() not in ('material library', 'texture library')]
    return old_name


def validate(source, dest):
    _, (original,) = utf.read_tree(source.read_bytes())
    _, (result,) = utf.read_tree(dest.read_bytes())
    old, before, original_wire = unpack(original)
    new, after, wire = unpack(result)
    assert crc(old) != crc(new) and wire == original_wire
    assert all(n.name.lower() not in ('texture library', 'material library', 'materialanim') for n in walk([result]))
    def fixed(root):
        hp = [n for n in root.children if n.name == 'Hardpoints']
        return [(n.name, n.blob) for n in walk(hp)]
    assert fixed(original) == fixed(result)
    assert utf.child(utf.child(original, 'VMeshPart'), 'VMeshRef').blob[20:] == utf.child(utf.child(result, 'VMeshPart'), 'VMeshRef').blob[20:]
    expected = [t for m,t in before if m != crc('lair_energyglow_ni')]
    assert Counter(t[:, :6].tobytes() for t in expected) == Counter(t[:, :6].tobytes() for m,t in after)
    assert sha(source.with_suffix('.sur')) == sha(dest.with_suffix('.sur'))
    assert {m for m,t in after} == {crc(WALL), crc(RIB)}
    ratios = []
    edges = Counter()
    for m, face in after:
        tri = face.astype(float)
        delta = tri[1:]-tri[0]
        axes = np.linalg.solve(delta[:, 6:], delta[:, :3])
        a, b = np.linalg.svd(axes, compute_uv=False)
        ratios.append(a/b)
        for p,q in zip(tri, np.roll(tri, 1, axis=0)):
            edges[tuple(sorted((tuple(p[:3].round(2)),tuple(q[:3].round(2)))))] += 1
    borders = [e for e,count in edges.items() if count == 1]
    if 'tunnel' in dest.stem:
        assert len(borders) == 12 and all(abs(p[2]-q[2]) < .02 for p,q in borders)
    return dict(triangles=len(after), removed=len(before)-len(after), wire_segments=len(wire)//2,
                hardpoints=[n for n,b in fixed(result) if n.startswith('Hp')], groups=2,
                uv_ratio_median_p95_max=np.percentile(ratios, [50,95,100]).round(3).tolist(),
                model_sha256=sha(dest), sur_sha256=sha(dest.with_suffix('.sur')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', type=int)
    version = parser.parse_args().version
    folder = OUT / f'v{version:02d}'
    assert version > 0 and not folder.exists(), 'Choose a new working version'
    assert Path.cwd() == ROOT
    solar = {s['nickname'][0].lower(): s for k,s in ini(DATA/'SOLAR/solararch.ini') if k == 'solar' and s['nickname']}
    objects = [s for k,s in ini(DATA/'UNIVERSE/SPECIAL/SPHERE/sphere.ini') if k == 'object']
    library = asset(LIBRARY)[0]
    _, (mat,) = utf.read_tree((DATA/LIBRARY).read_bytes())
    for name in (WALL, RIB):
        fields = library[crc(name)]['fields']
        assert fields['Type'] == 'DcDtBt' and fields['Dt_name'] == name[10:]+'.tga'
        for field in ('Dt_name', 'Bt_name'):
            texture = utf.child(utf.child(mat, 'texture library'), fields[field])
            assert utf.child(texture, 'MIPS').blob.startswith(b'DDS ')
    ref = 'solar/asteroids_mod/dyson/dyson_medium_box_fixed2.3db'
    assert {m['material'] for m in asset(ref)[1]} == {crc(WALL)}
    salt = secrets.token_hex(5)
    report = dict(salt=salt, library=LIBRARY, library_sha256=sha(DATA/LIBRARY), reference=ref, models={})
    (folder/FOLDER).mkdir(parents=True)
    for model, name in MODELS.items():
        src = DATA / solar[model]['da_archetype'][0]
        dest = folder/FOLDER/(name+'.3db')
        assert name not in solar and not (DATA/'SOLAR/MISC/DYSON'/dest.name).exists()
        header, (root,) = utf.read_tree(src.read_bytes())
        new = f'{name}.{salt}.lod0-112.vms'
        old = rebuild(model, root, new)
        dest.write_bytes(utf.write_tree(header, [root]))
        dest.with_suffix('.sur').write_bytes(src.with_suffix('.sur').read_bytes())
        result = validate(src, dest)
        assert result['removed'] == (24 if model == 'sphere_airlock_tube' else 0)
        placements = [o['nickname'][0] for o in objects if o.get('archetype',[''])[0].lower() == model]
        report['models'][model] = dict(source=str(src), source_sha256=sha(src), output=str(dest.relative_to(folder)),
            old_vms=old, old_crc=crc(old), vms=new, crc=crc(new), placements=placements, **result)
        print(name, len(placements), result['triangles'], result['uv_ratio_median_p95_max'])
    assert len({m['crc'] for m in report['models'].values()}) == len(MODELS)
    (folder/'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(folder)


if __name__ == '__main__':
    main()
