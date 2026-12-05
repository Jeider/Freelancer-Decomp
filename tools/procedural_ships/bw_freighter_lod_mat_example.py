"""User-requested offline MAT donor for manual merging into the shared BW MAT."""
import json
import struct

import bw_freighter_final as d
from bw_freighter_min_lod import OUT, ATLAS


def main():
    info = json.loads((OUT / 'atlas.json').read_text('utf8'))
    dds = OUT / (ATLAS + '.dds')
    payload = dds.read_bytes()
    assert d.f.digest(dds) == info['dds_sha256']
    assert payload[:4] == b'DDS ' and payload[84:88] == b'DXT1'
    assert struct.unpack_from('<II', payload, 12) == (2048, 2048)
    assert struct.unpack_from('<I', payload, 28)[0] == 12
    assert d.f.mesh.crc(info['material']) == info['material_crc']

    shared_hash = d.f.digest(d.MAT)
    header, nodes = d.tree(d.MAT)
    material = d.f.folder(info['material'])
    material.children = [d.f.mesh.Node(name, bytes.fromhex(value))
                         for name, value in info['fields_hex'].items()]
    texture = d.f.folder(info['texture'], d.f.mesh.Node('MIPS', payload))
    nodes[0].children = [d.f.folder('Material library', material),
                         d.f.folder('Texture library', texture)]
    path = OUT / 'bw_pir_freighter_lod_merge_example.mat'
    path.write_bytes(d.f.mesh.write_tree(header, nodes))

    _, reopened = d.tree(path)
    libraries = reopened[0].children
    assert [node.name for node in libraries] == ['Material library', 'Texture library']
    assert len(libraries[0].children) == len(libraries[1].children) == 1
    actual_mat = libraries[0].children[0]
    actual_tex = libraries[1].children[0]
    assert actual_mat.name == info['material']
    assert {node.name: node.blob.hex() for node in actual_mat.children} == info['fields_hex']
    assert actual_tex.name == info['texture']
    assert len(actual_tex.children) == 1
    assert actual_tex.children[0].name == 'MIPS'
    assert actual_tex.children[0].blob == payload
    assert d.f.digest(d.MAT) == shared_hash
    d.prototype.native.dump(OUT / 'mat_example_check.json', dict(
        path=str(path), sha256=d.f.digest(path), bytes=path.stat().st_size,
        material=info['material'], texture=info['texture'],
        dds_sha256=info['dds_sha256'], readback_exact=True,
        shared_mat=str(d.MAT), shared_mat_sha256=shared_hash,
        shared_mat_unchanged=True, installed=False, purpose='manual_merge_donor'))
    print('READY', path)
    print('Verified: one material, one exact DDS/MIPS payload; shared MAT unchanged.')


if __name__ == '__main__':
    main()
