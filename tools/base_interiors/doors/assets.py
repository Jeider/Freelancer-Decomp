"""Read the installed deck bindings, ship packages and indexed LOD0 geometry."""
from collections import defaultdict
from functools import lru_cache
import hashlib
import re
import struct
import sys
import uuid
import numpy as np
from capture import DATA, ROOT

sys.path.insert(0, str(ROOT / 'tools'))
from generate_station_lods import Node, child, read_tree, write_tree, crc
sys.path.insert(0, str(ROOT / 'tools/m02_m08_cutscenes'))
from binary import read_binary

mesh_id = lru_cache(None)(crc)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sections(path):
    section = {}
    for line in path.read_text('latin1').splitlines():
        line = line.partition(';')[0].strip()
        if line.startswith('['):
            if section:
                yield section
            section = {'_': line[1:].split(']')[0].lower()}
        elif section and '=' in line:
            key, value = line.split('=', 1)
            section[key.lower().strip()] = value.strip()
    if section:
        yield section


def rooms():
    petal = (DATA / 'petaldb.ini').read_text('latin1')
    mapping = {key.lower(): DATA / value.strip() for key, value in re.findall(
        r'^room\s*=\s*(\w+),\s*([^;\r\n]+)', petal, re.I | re.M)}
    bindings = defaultdict(list)
    for path in sorted((DATA / 'UNIVERSE/ROOM').rglob('*.ini')):
        room = list(sections(path))
        info = next((r for r in room if r['_'] == 'room_info'), {})
        for pad in room:
            if pad['_'] != 'playershipplacement':
                continue
            if 'landing_script' not in pad and 'launching_script' not in pad:
                continue
            assert info['animation_oneshot'] == 'Sc_no loop', path
            key = info['set_script'], pad['landing_script'], pad['launching_script']
            bindings[key].append(str(path.relative_to(DATA)))
    for (scene, land, launch), files in bindings.items():
        script = read_binary((DATA / scene).read_bytes())
        main, = [e for e in script['entities'] if e.get('entity_name', '').lower().startswith('set_')]
        assert np.allclose(main['spatialprops']['orient'], np.eye(3))
        path = mapping[main['template_name'].lower()]
        yield path, dict(set_script=scene, land=land, launch=launch, rooms=files,
                         offset=main['spatialprops']['pos'])


def ships():
    arch = {s['nickname']: s for s in sections(DATA / 'SHIPS/shiparch.ini') if s['_'] == 'ship'}
    for good in sections(DATA / 'EQUIPMENT/GENERATED/ship_packages.ini'):
        if good.get('category') == 'shiphull':
            nickname = good['ship']
            ship = arch[nickname]
            assert ship['type'] in ('FIGHTER', 'FREIGHTER') and float(ship.get('scale', 1)) == 1
            yield nickname, DATA / ship['da_archetype']


def text(node):
    return node.blob.split(b'\0')[0].decode('ascii')


def optional(node, name):
    return next((n for n in node.children if n.name.lower() == name.lower()), None)


def walk(node):
    yield node
    for part in node.children:
        yield from walk(part)


def salt_resources(root, prefix):
    salt = uuid.uuid4().hex[:12]
    mapping = {}
    models = [part for part in root.children if part.name.lower().endswith('.3db')]
    for i, part in enumerate(models):
        mapping[part.name] = f'{prefix}_{salt}_{i:02d}.3db'
    for i, mesh in enumerate(child(root, 'VMeshLibrary').children):
        mapping[mesh.name] = f'{prefix}_{salt}_{i:02d}.vms'
    crcs = {crc(a): crc(b) for a, b in mapping.items()}
    assert len(set(crcs.values())) == len(mapping)
    for node in walk(root):
        if node.name == 'File name':
            # The three extra KU docking nodes have no embedded 3DB.
            if text(node) in mapping:
                node.blob = mapping[text(node)].encode() + b'\0'
        if node.name in ('VMeshRef', 'VWireData'):
            key = struct.unpack_from('<I', node.blob, 4)[0]
            node.blob = node.blob[:4] + struct.pack('<I', crcs[key]) + node.blob[8:]
        node.name = mapping.get(node.name, node.name)
    return salt, mapping


def geometry(root):
    # Some original refs give an end index instead of a count. Follow the
    # actual draw groups and per-group vertex offsets, as the renderer does.
    lib = {mesh_id(n.name): child(n, 'VMeshData').blob for n in child(root, 'VMeshLibrary').children}
    meshes = {}
    for part in child(root, 'Cmpnd').children:
        if part.name.lower() == 'cons':
            continue
        name = text(child(part, 'Object name'))
        model = optional(root, text(child(part, 'File name')))
        if not model:
            assert name in ('Door01a', 'Door02a', 'Door03a'), name
            continue
        levels = optional(model, 'MultiLevel')
        mesh = optional(child(levels, 'Level0') if levels else model, 'VMeshPart')
        if not mesh:
            assert optional(model, 'VMeshWire'), name
            continue
        ref = child(mesh, 'VMeshRef').blob
        size, key, sv, nv, si, ni, sg, ng = struct.unpack_from('<II6H', ref)
        blob = lib[key]
        flags, primitive, count, length, fvf, verts = struct.unpack_from('<II4H', blob)
        assert size == 60 and flags == 1 and primitive == 4 and fvf & 255 == 0x12
        stride = 6 + 2 * (fvf >> 8)
        offset = 16 + 12 * count
        indices = np.frombuffer(blob, '<u2', length, offset).astype(int)
        points = np.frombuffer(blob, '<f4', verts * stride, offset + 2 * length).reshape(verts, stride)
        start = si
        batches = []
        for g in range(sg, sg + ng):
            material, lo, hi, num, _ = struct.unpack_from('<I4H', blob, 16 + 12 * g)
            ids = indices[start:start + num] + lo + sv
            assert num % 3 == 0 and len(ids) == num and ids.max() < verts
            batches.append(points[ids, :3].reshape(-1, 3, 3))
            start += num
        meshes[name] = np.concatenate(batches).astype(float)
    return meshes


def transform(points, matrix):
    return points @ matrix[:9].reshape(3, 3).T + matrix[9:]


def mounted(meshes, pose, root):
    mount, = [n for n in walk(root) if n.name.lower() == 'hpmount']
    position = np.frombuffer(child(mount, 'Position').blob, '<f4')
    rotation = np.frombuffer(child(mount, 'Orientation').blob, '<f4').reshape(3, 3)
    owner, = [part for part in root.children if any(n is mount for n in walk(part))]
    obj, = [text(child(part, 'Object name')) for part in child(root, 'Cmpnd').children
            if optional(part, 'File name') and text(child(part, 'File name')).lower() == owner.name.lower()]
    ship = np.concatenate([transform(tri, pose[name]) for name, tri in meshes.items()])
    return (ship - transform(position, pose[obj])) @ pose[obj][:9].reshape(3, 3) @ rotation
