"""Stage the retail ring for the mod's two gf_TLR_powerout emitters."""
import json
import math
from pathlib import Path
import struct
import sys
import uuid

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/procedural_ships'))
from tradelane_tc03 import crc, native, utf

OUT = ROOT/'out/travel_settings/ring_shape'
DOCK = 'SOLAR/DOCKABLE/'


def position(nodes, name):
    key = '/' + name + '/Position'
    blob, = [b for p, b in native.leaves(nodes) if p.endswith(key)]
    return np.array(struct.unpack('<3f', blob))


def main():
    source = native.DataFolder(root=native.GAME)
    stage = native.DataFolder(root=OUT/'install')
    original = source.data_path(DOCK+'tlr_lod.3db').read_bytes()
    collision = source.data_path(DOCK+'tlr_lod.sur').read_bytes()
    shield = source.data_path(DOCK+'tlr_shield_bubble.3db').read_bytes()
    header, nodes = utf.read_tree(original)
    root = nodes[0]
    left = position(nodes, 'HpLeftLane')
    right = position(nodes, 'HpRightLane')
    connect = position(utf.read_tree(shield)[1], 'SpConnect')
    # Align the authored (+225,+125) emitter with the actual right lane.
    delta = right - left
    angle = math.atan2(delta[1], delta[0]) - math.atan2(125, 225)
    c, s = math.cos(angle), math.sin(angle)
    rotation = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    origin = (left + right) / 2 + rotation @ connect
    mount = utf.child(utf.child(utf.child(root, 'Hardpoints'), 'Fixed'), 'HpMount')
    utf.child(mount, 'Orientation').blob = rotation.astype('<f4').tobytes()
    utf.child(mount, 'Position').blob = origin.astype('<f4').tobytes()

    salt = uuid.uuid4().hex[:12]
    meshes = {}
    mapping = {}
    for entry in utf.child(root, 'VMeshLibrary').children:
        old = entry.name
        entry.name = 'tlc_' + salt + '.' + old.split('.')[-2] + '.vms'
        mapping[old] = entry.name
        meshes[crc(old)] = crc(entry.name)
    assert len(set(meshes.values())) == len(meshes) == 4
    assert not set(meshes).intersection(meshes.values())
    refs = [utf.child(utf.child(root, 'VMeshWire'), 'VWireData')]
    for level in utf.child(root, 'MultiLevel').children:
        if level.name.startswith('Level'):
            refs.append(utf.child(utf.child(level, 'VMeshPart'), 'VMeshRef'))
    assert len(refs) == 5
    for ref in refs:
        data = bytearray(ref.blob)
        old_id, = struct.unpack_from('<I', data, 4)
        struct.pack_into('<I', data, 4, meshes[old_id])
        ref.blob = bytes(data)

    result = utf.write_tree(header, nodes)
    after = dict(native.leaves(utf.read_tree(result)[1]))
    before = dict(native.leaves(utf.read_tree(original)[1]))
    assert len(after) == len(before)
    for path, data in before.items():
        if '/HpMount/' in path:
            continue
        if path.endswith(('/VWireData', '/VMeshRef')):
            old_id, = struct.unpack_from('<I', data, 4)
            assert after[path] == data[:4] + struct.pack('<I', meshes[old_id]) + data[8:]
        elif '/VMeshLibrary/' in path:
            name = path.split('/')[-2]
            assert after[path.replace(name, mapping[name])] == data
        else:
            assert after[path] == data
    stage.sync_data_file(DOCK+'tlr_classic.3db', result)
    stage.sync_data_file(DOCK+'tlr_classic.sur', collision)
    report = dict(salt=salt, private_names=mapping, origin=origin.tolist(),
                  angle=math.degrees(angle), original=native.digest(original),
                  shield=native.digest(shield), model=native.digest(result),
                  sur=native.digest(collision))
    (OUT/'classic.json').write_text(json.dumps(report, indent=2))
    print('PASS classic, 4 LODs, wire, unchanged SUR, only HpMount adjusted', report['model'])


if __name__ == '__main__':
    main()
