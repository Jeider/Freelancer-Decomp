"""Install the real Higa as ku_higa_body. Does not launch the game."""
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/hatcher_hair'))
from build import GAME, DataFolder, read_tree, write_tree, child, blob
from generate_station_lods import Node

OUT = ROOT / 'out/character_rounding/higa/ku_higa_body'
REL = 'CHARACTERS/BODIES/ku_higa_body.dfm'
DONOR = 'BODIES/ku_kym_body_gen.dfm'
TEXTURE = Path('D:/work/MESHY/higa1/Meshy_AI_Golden_Armored_Warrior_20261119_texture.png')
RENAME = {'RHand_End': 'Right__hand_END', 'LHand_End': 'Left__hand_END'}


def branch(name, children):
    node = Node(name)
    node.children = children
    return node


def array(name, values, kind):
    return Node(name, np.asarray(values, dtype=kind).tobytes())


def dds_bytes(image):
    levels, header = [], None
    image = image.convert('RGB')
    image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    while True:
        stream = io.BytesIO()
        image.save(stream, format='DDS', pixel_format='DXT1')
        raw = stream.getvalue()
        if header is None:
            header = bytearray(raw[:128])
        levels.append(raw[128:])
        if image.size == (1, 1):
            break
        image = image.resize((max(1, image.width // 2), max(1, image.height // 2)), Image.Resampling.BOX)
    struct.pack_into('<I', header, 8, struct.unpack_from('<I', header, 8)[0] | 0x20000)
    struct.pack_into('<I', header, 28, len(levels))
    struct.pack_into('<I', header, 108, 0x401008)
    return bytes(header) + b''.join(levels)


def main():
    mesh = np.load(OUT / 'mesh.npz', allow_pickle=True)
    points, normals, uv = mesh['points'], mesh['normals'], mesh['uv']
    weights = mesh['weights']
    faces = mesh['faces']
    names = [RENAME.get(n, n) for n in mesh['bone_names'].tolist()]
    assert len(points) < 65536 and faces.max() < len(points)
    assert np.max(np.abs(weights.sum(1) - 1)) < 1e-3
    source = (GAME / 'DATA/CHARACTERS' / DONOR).read_bytes()
    header, roots = read_tree(source)
    root = roots[0]
    bone_ids = {
        blob(part, 'Object name').rstrip(b'\0').decode(): struct.unpack('<I', blob(part, 'Index'))[0]
        for part in child(root, 'Cmpnd').children if any(x.name == 'Index' for x in part.children)
    }
    missing = [n for n in names if n not in bone_ids]
    if missing:
        raise SystemExit('unknown bones ' + ', '.join(missing))
    remapped = np.zeros((len(points), max(bone_ids.values()) + 1), np.float32)
    for column, name in enumerate(names):
        remapped[:, bone_ids[name]] += weights[:, column]
    remapped /= np.maximum(remapped.sum(1, keepdims=True), 1e-8)
    first, counts, ids, values = [], [], [], []
    for row in remapped:
        idx = np.flatnonzero(row > 0.002)[:4]
        total = float(row[idx].sum())
        first.append(len(ids))
        counts.append(len(idx))
        ids.extend(int(i) for i in idx)
        values.extend(float(row[i] / total) for i in idx)
    geometry = branch('Geometry', [
        array('Points', points, '<f4'),
        array('Vertex_normals', normals, '<f4'),
        array('Point_indices', np.arange(len(points)), '<u4'),
        array('UV0', uv, '<f4'),
        array('UV0_indices', np.arange(len(points)), '<u4'),
        array('Point_bone_first', first, '<u4'),
        array('Point_bone_count', counts, '<u4'),
        array('Bone_id_chain', ids, '<u4'),
        array('Bone_weight_chain', values, '<f4'),
    ])
    groups = branch('Face_groups', [
        array('Count', [1], '<u4'),
        branch('Group0', [
            Node('Material_name', b'ku_higa_body\0'),
            array('Face_indices', faces, '<u2'),
        ]),
    ])
    child(root, 'MultiLevel').children = [
        array('Fractions', [1.0], '<f4'),
        branch('Mesh0', [groups, geometry]),
    ]
    texture = dds_bytes(Image.open(TEXTURE))
    child(root, 'Material library').children = [
        array('Material count', [1], '<u4'),
        branch('ku_higa_body', [
            Node('Type', b'DcDt\0'),
            Node('Dt_name', b'ku_higa_body.tga\0'),
            array('Dt_flags', [64], '<u4'),
        ]),
    ]
    child(root, 'Texture library').children = [
        branch('ku_higa_body.tga', [Node('MIPS', texture)]),
    ]
    payload = write_tree(header, roots)
    body_block = (
        b'[Body]\r\n'
        b'nickname = ku_higa_body\r\n'
        b'mesh = characters\\bodies\\ku_higa_body.dfm\r\n'
    )
    live = DataFolder(root=GAME)
    parts_rel = 'CHARACTERS/bodyparts.ini'
    costumes_rel = 'CHARACTERS/costumes.ini'
    parts = live.data_path(parts_rel).read_bytes()
    costumes = live.data_path(costumes_rel).read_bytes()
    if b'nickname = ku_higa_body' not in parts:
        anchor = b'mesh = characters\\bodies\\higa_body.dfm\r\n'
        if anchor not in parts:
            raise SystemExit('higa_body anchor missing')
        parts = parts.replace(anchor, anchor + b'\r\n' + body_block, 1)
    old = b'nickname = higa\r\nhead = ku_kym_head_gen\r\nbody = higa_body\r\n'
    new = b'nickname = higa\r\nhead = ku_kym_head_gen\r\nbody = ku_higa_body\r\n'
    if old not in costumes and new not in costumes:
        raise SystemExit('higa costume block not found')
    costumes = costumes.replace(old, new, 1)
    stage = DataFolder(root=OUT / 'stage')
    stage.sync_data_file(REL, payload)
    stage.sync_data_file(parts_rel, parts)
    stage.sync_data_file(costumes_rel, costumes)
    live.sync_data_file(REL, payload)
    live.sync_data_file(parts_rel, parts)
    live.sync_data_file(costumes_rel, costumes)
    sha = lambda b: hashlib.sha256(b).hexdigest()
    manifest = {
        'body': 'ku_higa_body',
        'costume': 'higa',
        'head': 'ku_kym_head_gen',
        'points': int(len(points)),
        'tris': int(len(faces)),
        'installed': True,
        'game_launched': False,
        'files': {
            REL: sha(payload),
            parts_rel: sha(parts),
            costumes_rel: sha(costumes),
        },
    }
    (OUT / 'installation.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
