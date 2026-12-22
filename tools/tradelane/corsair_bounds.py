"""Stage only the three undersized VMeshRef radii in the existing Corsair ring."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
OUT = ROOT / 'out/tradelane_docking'
MODEL = 'SOLAR/DOCKABLE/co_tlr.cmp'
sys.path.insert(0, str(ROOT / 'tools'))
from generate_station_lods import crc
from repair_panel_normals import leaves


def data_folder(root):
    source = GAME / 'Assets/Pythonlancer/tools/data_folder.py'
    spec = importlib.util.spec_from_file_location('lane_data_folder', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DataFolder(root=root)


def radii(data):
    payload, nodes = leaves(data)
    meshes = {crc(path.split('/')[-2]): blob for path, _, blob in nodes
              if path.endswith('/VMeshData')}
    for path, node, ref in nodes:
        if not path.endswith('/VMeshRef'):
            continue
        size, mesh_id, first, count = struct.unpack_from('<IIHH', ref)
        mesh = meshes[mesh_id]
        _, primitive, groups, indices, fvf, vertices = struct.unpack_from('<II4H', mesh)
        assert size == len(ref) == 60 and primitive == 4 and fvf == 0x112
        assert 0 < count and first + count <= vertices
        start = 16 + 12 * groups + 2 * indices
        end = start + 32 * vertices
        assert 0 <= len(mesh) - end < 4 and not any(mesh[end:])
        center = struct.unpack_from('<3f', ref, 44)
        points = (struct.unpack_from('<3f', mesh, start + 32 * i)
                  for i in range(first, first + count))
        extent = max(math.dist(center, point) for point in points)
        radius, = struct.unpack_from('<f', ref, 56)
        offset, = struct.unpack_from('<I', data, node + 16)
        yield path.split('/')[-5], payload + offset + 56, radius, extent


def main():
    original = data_folder(GAME).data_path(MODEL).read_bytes()
    result = bytearray(original)
    corrections = {}
    for part, offset, radius, extent in radii(original):
        if radius + 0.001 >= extent:
            continue
        # Round outwards to the next millimetre before storing a float.
        struct.pack_into('<f', result, offset, math.ceil(extent * 1000) / 1000)
        corrections[part] = dict(offset=offset, before=radius, extent=extent,
                                 after=struct.unpack_from('<f', result, offset)[0])
    if not corrections:
        print('Corsair ring bounds already cover the mesh')
        return
    assert set(corrections) == {'Main_lod1.3db', 'ringA_lod1.3db', 'ringB_lod1.3db'}
    staged = data_folder(OUT / 'npc_build').sync_data_file(MODEL, bytes(result))
    check = staged.read_bytes()
    assert check == result and len(check) == len(original)
    for part, offset, radius, extent in radii(check):
        assert radius + 0.001 >= extent
        if part in corrections:
            assert radius >= extent
            result[offset:offset + 4] = original[offset:offset + 4]
    assert result == original
    report = dict(source=hashlib.sha256(original).hexdigest(),
                  corrected=hashlib.sha256(check).hexdigest(), radii=corrections)
    (OUT / 'corsair_bounds.json').write_text(json.dumps(report, indent=2))
    print('PASS Corsair ring', corrections)


if __name__ == '__main__':
    main()
