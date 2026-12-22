"""Offline station prototypes. The installed exit has no animation channels."""
import struct
import sys
import uuid
from types import ModuleType
import numpy as np
from scipy.spatial import cKDTree
from capture import ROOT, OUT, model
from assets import child, Node, read_tree, write_tree, geometry, transform, digest, optional
from clips import EXIT, scripts

sys.modules['settings'] = ModuleType('settings')
sys.path.insert(0, str(ROOT / 'tools/base_interiors'))
from native_common import node, get_parts
from native_patch import pack, ref
from depot_relief_export import salt_resources

PANELS = list(EXIT)[:3]


def reference_exit(run, path):
    meshes = geometry(read_tree(path.read_bytes())[1][0])
    pose = model(run, path)[1][-1]
    return {name: transform(meshes[name], pose[name]) for name in PANELS}


def select(groups, mask):
    result = []
    start = 0
    for g in groups:
        end = start + len(g['corners'])
        selected = g['corners'][mask[start:end]]
        if len(selected):
            result.append(dict(g, corners=selected))
        start = end
    assert start == len(mask) and result
    return result


def mesh_ref(root, name, groups):
    key = name + '.vms'
    data = pack(groups)
    child(root, 'VMeshLibrary').children.append(node(key, [Node('VMeshData', data)]))
    return ref(key, data, groups, None)


def add_part(root, name, groups):
    comp = child(root, 'Cmpnd')
    index = max(struct.unpack('<I', child(p, 'Index').blob)[0]
                for p in comp.children if optional(p, 'Index')) + 1
    file = name + '.3db'
    record = node('Part_' + name, [
        Node('Object name', name.encode() + b'\0'),
        Node('File name', file.encode() + b'\0'),
        Node('Index', struct.pack('<I', index)),
    ])
    comp.children.insert(comp.children.index(child(comp, 'Cons')), record)
    mesh = Node('VMeshRef', mesh_ref(root, name, groups))
    root.children.append(node(file, [node('VMeshPart', [mesh])]))


def separate_barbican(root, part, reference):
    # Use Rheinland only to identify the matching faces. Keep the local
    # material IDs, UVs and vertex normals for every Bretonian triangle.
    triangles = np.concatenate([g['corners'][:, :, :3] for g in part['groups']])
    lookup = cKDTree(triangles.mean(axis=1))
    keep = np.ones(len(triangles), bool)
    for name in PANELS:
        dist, indices = lookup.query(reference[name].mean(axis=1))
        assert dist.max() < .001 and len(set(indices)) == len(indices)
        assert keep[indices].all()
        mask = np.zeros_like(keep)
        mask[indices] = True
        keep[indices] = False
        add_part(root, name, select(part['groups'], mask))
    assert (~keep).sum() == 68
    part['ref'].blob = mesh_ref(root, 'BarbicanFixed', select(part['groups'], keep))


def lower_insert(root, part):
    # The static lower leaf ends below the central notch. Adapt only
    # the crown from this deck's own entry. The two 180° turns cancel.
    corners = np.concatenate([g['corners'][:, :, :3] for g in part['groups']])
    mask = corners[:, :, 1].max(1) > .8 * corners[:, :, 1].max()
    assert mask.sum() == 11
    groups = select(part['groups'], mask)
    low = corners[mask].min((0, 1))
    high = corners[mask].max((0, 1))
    start = np.array([-4.71, -8.22, -34.58])
    end = np.array([3.99, -4.98, -32.75])
    scale = (end - start) / (high - low)
    for g in groups:
        xyz = g['corners'][:, :, :3]
        xyz[:] = (xyz - low) * scale + start
        normals = g['corners'][:, :, 3:6]
        normals /= scale
        normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    add_part(root, 'ExitDoorInsert', groups)


def guides(root, embedded):
    cons = child(child(root, 'Cmpnd'), 'Cons')
    fixed = optional(cons, 'Fix')
    prism = child(cons, 'Pris')
    found = {}
    keep = bytearray()
    for pos in range(0, len(fixed.blob) if fixed else 0, 176):
        record = fixed.blob[pos:pos + 176]
        parent, name, *base = struct.unpack('<64s64s12f', record)
        name = name.partition(b'\0')[0].decode('ascii')
        if name in PANELS:
            assert parent.partition(b'\0')[0] == b'Root'
            found[name] = base
        else:
            keep.extend(record)
    assert set(found) == (set() if embedded else set(PANELS))
    if fixed:
        fixed.blob = bytes(keep)
    for name, (axis, limit) in EXIT.items():
        default = [0, 0, 0, *np.eye(3).flatten()]
        base = found.get(name, default)
        prism.blob += struct.pack('<64s64s20f', b'Root', name.encode(), *base[:3], 0, 0, 0,
                                  *base[3:], *axis, 0, limit)


def prototype(run, path, header, root, clips, reference):
    parts = {p['name']: p for p in get_parts(root)}
    embedded = path.stem.startswith('br_')
    if embedded:
        separate_barbican(root, parts['Root'], reference)
    lower_insert(root, parts['Door03'])
    guides(root, embedded)
    scripts(root).children.extend(clips)
    salt = uuid.uuid4().hex[:12]
    data, mapping = salt_resources(write_tree(header, [root]), salt)
    file = OUT / 'stations' / path.name
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(data)
    meshes = geometry(read_tree(data)[1][0])
    old = geometry(read_tree(path.read_bytes())[1][0])
    original = model(run, path)[1][-1]
    poses = model(run, file, 'Sc_exit_open', 20)[1]
    for name in original:
        assert np.allclose(poses[-1][name], original[name], atol=1e-5), name
    for name, (axis, stroke) in EXIT.items():
        for i in range(21):
            actual = poses[i][name][9:] - poses[-1][name][9:]
            expected = np.asarray(axis) * stroke * (1 - i / 20)
            assert np.allclose(actual, expected, atol=.0001), (name, i, actual, expected)
    for name, mesh in old.items():
        if embedded and name == 'Root':
            merged = np.concatenate([meshes[n] for n in ['Root'] + PANELS])
            assert sorted(t.tobytes() for t in merged) == sorted(t.tobytes() for t in mesh)
        else:
            assert np.array_equal(meshes[name], mesh), name
    return file, dict(salt=salt, mapping=mapping, sha256=digest(file), separated_triangles=68 if embedded else 0,
                      added_triangles=11)
