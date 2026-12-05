"""Offline terminal HUD contours and the explicitly requested test LOD MAT."""
import copy
import json
import math
import shutil
import struct
import uuid
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import depot_terminal_dock_cmp as source
from depot_terminal_lod_reference import ROOT, read_levels, write

TOPIC = ROOT / 'out/ship_design/depot_terminal'
BASE = TOPIC / 'prototypes/dt16_lod_01'
OUT = TOPIC / 'prototypes/dt16_wire_01'


def decode_wire(nodes):
    flat = {p.lower(): n.blob for p, n in source.mesh.walk(nodes)}
    transforms = source.full.matrices(source.full.constructs(flat))
    names = {source.mesh.string(b).lower(): source.mesh.string(flat[p.rsplit('/', 1)[0] + '/object name'])
             for p, b in flat.items() if '/cmpnd/' in p and p.endswith('/file name')}
    libraries = {source.mesh.crc(p.split('/')[-2]): source.audit.decode(n.blob)[0]
                 for p, n in source.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    result = {}
    for path, raw in flat.items():
        if not path.endswith('/vwiredata'):
            continue
        owner = names[path.split('/')[2]]
        size, crc, bias, count, length, total = struct.unpack_from('<II4H', raw)
        ids = np.frombuffer(raw, '<u2', offset=16)
        assert size == 16 and len(ids) == length and length % 2 == 0
        assert ids.max() + bias < len(libraries[crc])
        rotation, offset = transforms.get(owner.lower(), (np.eye(3), np.zeros(3)))
        result[owner] = (libraries[crc][bias + ids, :3] @ rotation.T + offset).reshape(-1, 2, 3)
    return result


def contours():
    geometry = json.loads((BASE / 'lod_geometry.json').read_text('utf8'))[2]
    objects = {o['name']: o for o in geometry['objects']}
    features = defaultdict(list)

    def points(name):
        return np.array([c[:3] for g in objects[name]['groups'] for t in g['corners'] for c in t])

    def chain(name, values, closed=False):
        values = np.asarray(values, float)
        if closed:
            values = np.concatenate((values, values[:1]))
        features[name].extend(np.stack((values[:-1], values[1:]), axis=1))

    # The uninterrupted outer shell: no dock circles, bays, panel borders or diagonals.
    p = points('LOD3 | closed silhouette shell')
    width = float(abs(p[:, 0]).max())
    front, rear = float(p[:, 2].max()), float(p[:, 2].min())
    top = [(0, 8), (25, 6.7), (50, 0), (width, -9.2)]
    bottom = [(0, -27), (25, -26), (50, -22.5), (width, -17.2)]
    xs = [-width, -50, -25, 0, 25, 50, width]
    profile = [(x, float(np.interp(abs(x), [a for a, b in top], [b for a, b in top]))) for x in xs]
    profile += [(x, float(np.interp(abs(x), [a for a, b in bottom], [b for a, b in bottom]))) for x in reversed(xs)]
    rings = [np.array([(x * scale, y, z) for x, y in profile])
             for z, scale in [(rear, .92), (rear + 10, 1), (front - 4, 1), (front, .92)]]
    chain('Root/body_front', rings[0], True)
    chain('Root/body_rear', rings[-1], True)
    for index in (0, 6, 7, 13):
        chain('Root/body_corners', [ring[index] for ring in rings])
    # Crown and keel are silhouette lines in side view, not panel subdivisions.
    for index in (3, 10):
        chain('Root/body_crown_and_keel', [rings[0][index], rings[-1][index]])

    # Three large tower volumes. Intermediate panel seams and window rims are absent.
    for label, heights in [('tapered occupied stem', [8, 29]),
                           ('undercut cantilever', [27, 37]),
                           ('two occupied command decks', [37, 44, 49])]:
        p = points('LOD3 | Tower | ' + label)
        rings = []
        for y in heights:
            q = np.unique(np.round(p[abs(p[:, 1] - y) < .002], 5), axis=0)
            center = q[:, [0, 2]].mean(0)
            order = np.argsort(np.arctan2(q[:, 2] - center[1], q[:, 0] - center[0]))
            rings.append(q[order])
        feature = 'upper_tower/' + label
        if label == 'two occupied command decks':
            for ring in rings:
                chain(feature, ring, True)
        else:
            chain(feature, rings[0], True)
        assert len({len(r) for r in rings}) == 1
        for index in range(len(rings[0])):
            chain(feature, [ring[index] for ring in rings])
    # Broad side ledges are part of the tower silhouette, drawn as thin planforms.
    for side in (-1, 1):
        p = points('LOD3 | Tower | service collar ' + str(side))
        lo, hi = p.min(0), p.max(0)
        chain('upper_tower/side_ledge', [(lo[0], hi[1], lo[2]), (hi[0], hi[1], lo[2]),
              (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])], True)
    chain('upper_tower/mast', [(0, 49, -46), (0, 78, -46)])

    # Native lower module reduced to its hexagonal envelope and main shoulders.
    p = points('LOD3 | native outpost lower module')
    rings = []
    for low, high in [(-29, -28), (-36, -35), (-42, -41), (-59, -58)]:
        q = p[(p[:, 1] > low) & (p[:, 1] < high)]
        y = float(np.median(q[:, 1]))
        if not rings:
            y = -27  # Continue the neck into the root's underside collar.
        center = np.array([.05925, y, -.5743])
        radius = float((q[:, 0].max() - q[:, 0].min()) / 2)
        ring = np.array([center + [radius * math.cos(a), 0, radius * math.sin(a)]
                         for a in np.arange(6) * math.pi / 3])
        rings.append(ring)
    for index in (0, 2, 3):
        chain('lower_tower/shoulders', rings[index], True)
    tip = np.array([.05925, float(p[:, 1].min()), -.5743])
    for index in range(6):
        chain('lower_tower/outline', [ring[index] for ring in rings] + [tip])

    parts = defaultdict(dict)
    for name, lines in features.items():
        owner = name.split('/')[0]
        for line in lines:
            key = tuple(sorted(tuple(v.round(5)) for v in line))
            if key[0] != key[1]:
                parts[owner][key] = line
    return {name: np.array(list(lines.values())) for name, lines in parts.items()}, features


def add_wire(nodes, lines, manifest):
    library = source.mesh.child(nodes[0], 'VMeshLibrary')
    levels, _ = read_levels(Path(manifest['cmp']))
    for owner, world in lines.items():
        local = world - manifest['resource_mapping'][owner]['origin']
        vertices = sorted({tuple(v.round(5)) for line in local for v in line})
        indices = {v: i for i, v in enumerate(vertices)}
        ids = [indices[tuple(v.round(5))] for line in local for v in line]
        # A valid triangle VMesh with unreferenced wire vertices, as on previous ships.
        group = copy.deepcopy(next(g for g in levels[0] if g['part'] == owner))
        group['corners'] = np.array(group['corners'][:1])
        group['corners'][:, :, :3] -= manifest['resource_mapping'][owner]['origin']
        group['unused'] = 204
        blob, base = source.mesh.pack([group])
        extra = np.zeros((len(vertices), 8), '<f4')
        extra[:, :3] = vertices
        extra[:, 4] = 1
        raw = bytearray(blob)
        struct.pack_into('<H', raw, 14, len(base) + len(extra))
        raw += extra.tobytes()
        name = 'dt16_' + owner + '_wire.vms'
        library.children.append(source.folder(name, source.mesh.Node('VMeshData', bytes(raw))))
        wire = struct.pack('<II4H', 16, source.mesh.crc(name), len(base), len(vertices), len(ids), len(vertices))
        wire += np.asarray(ids, '<u2').tobytes()
        part = source.mesh.child(nodes[0], manifest['resource_mapping'][owner]['file'])
        part.children.append(source.folder('VMeshWire', source.mesh.Node('VWireData', wire)))


def salt_resources(nodes, manifest, prefix='dt16'):
    salt = uuid.uuid4().hex[:12]
    mapping = {}
    library = source.mesh.child(nodes[0], 'VMeshLibrary')
    for i, node in enumerate(library.children):
        old = node.name
        node.name = f'{prefix}_wire_{i:02d}_{salt}.vms'
        mapping[old] = node.name
    crcs = {source.mesh.crc(a): source.mesh.crc(b) for a, b in mapping.items()}
    for path, node in source.mesh.walk(nodes):
        if path.lower().endswith(('/vmeshref', '/vwiredata')):
            raw = bytearray(node.blob)
            old = struct.unpack_from('<I', raw, 4)[0]
            if old:
                struct.pack_into('<I', raw, 4, crcs[old])
            node.blob = bytes(raw)
    for entry in source.mesh.child(nodes[0], 'Cmpnd').children:
        if entry.name == 'Cons':
            continue
        leaf = source.mesh.child(entry, 'File name')
        old = source.mesh.string(leaf.blob)
        owner = source.mesh.string(source.mesh.child(entry, 'Object name').blob)
        new = f'{prefix}_{owner}_{salt}.3db'
        source.mesh.child(nodes[0], old).name = new
        leaf.blob = new.encode() + b'\0'
        mapping[old] = new
    resources = copy.deepcopy(manifest['resource_mapping'])
    for data in resources.values():
        data['file'] = mapping[data['file']]
        data['mesh'] = mapping[data['mesh']]
    return salt, mapping, resources


def test_mat():
    recipe = json.loads((BASE / 'lod_material.json').read_text('utf8'))
    dds = Path(recipe['texture_payload']).read_bytes()
    shared = source.DATA / recipe['target_library']
    original_hash = source.sha(shared)
    header, nodes = source.mesh.read_tree(shared.read_bytes())
    material = source.folder(recipe['material'], source.textnode('Type', recipe['type']),
                             source.mesh.Node('Dc', struct.pack('<3f', *recipe['Dc'])),
                             source.textnode('Dt_name', recipe['Dt_name']),
                             source.mesh.Node('Dt_flags', struct.pack('<I', recipe['Dt_flags'])))
    texture = source.folder(recipe['texture_node'], source.mesh.Node('MIPS', dds))
    nodes[0].children = [source.folder('Material library', material), source.folder('Texture library', texture)]
    path = OUT / 'assets/depot_terminal_lod_test.mat'
    path.write_bytes(source.mesh.write_tree(header, nodes))
    _, reopened = source.mesh.read_tree(path.read_bytes())
    read_mat = source.mesh.child(source.mesh.child(reopened[0], 'Material library'), recipe['material'])
    read_tex = source.mesh.child(source.mesh.child(reopened[0], 'Texture library'), recipe['texture_node'])
    assert [(n.name, n.blob) for n in read_mat.children] == [(n.name, n.blob) for n in material.children]
    assert source.mesh.child(read_tex, 'MIPS').blob == dds
    table = source.audit.material_table([path])
    assert table[source.mesh.crc(recipe['material'])]['image'] is not None
    assert source.sha(shared) == original_hash
    result = dict(path=str(path), sha256=source.sha(path), material=recipe['material'], texture=recipe['texture_node'],
                  dds_sha256=source.sha(Path(recipe['texture_payload'])), recipe=recipe, readback_exact=True,
                  shared_mat_sha256=original_hash, shared_mat_unchanged=True, installed=False,
                  authorization='Explicit user request: сделай тестовый mat-файл', purpose='offline LOD test/manual merge')
    write(OUT / 'test_mat.json', result)
    return result


def preview(reference, terminal):
    canvas = Image.new('RGB', (1600, 1200), '#0c1825')
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 20)
    views = [('Объём', [.8, 0, .6], [.3, -.8660254, -.4]),
             ('Сверху', [1, 0, 0], [0, 0, 1]),
             ('Спереди', [1, 0, 0], [0, -1, 0]),
             ('Сбоку', [0, 0, 1], [0, -1, 0])]
    for col, (title, wires) in enumerate([('trading_outpost · родной HUD', reference), ('DT16 · внешние контуры', terminal)]):
        draw.text((col * 800 + 24, 10), title, font=font, fill='white')
        for row, (label, right, down) in enumerate(views):
            projection = np.array([right, down]).T
            all_points = np.concatenate(list(wires.values())).reshape(-1, 3) @ projection
            lo, hi = all_points.min(0), all_points.max(0)
            center = (lo + hi) / 2
            scale = min(560 / max(hi[0] - lo[0], .01), 210 / max(hi[1] - lo[1], .01))
            hud_scale = 132 / max(hi - lo)
            draw.text((col * 800 + 24, row * 280 + 45), label, font=font, fill='#99b8cc')
            for owner, lines in wires.items():
                color = '#b3e8fa' if owner == 'Root' else '#79aacb'
                for line in lines:
                    q = line @ projection - center
                    for pixels, offset in [(scale, [col * 800 + 310, row * 280 + 172]),
                                           (hud_scale, [col * 800 + 710, row * 280 + 172])]:
                        draw.line([tuple(v) for v in q * pixels + offset], fill=color, width=1)
    draw.text((24, 1160), 'VWireData из CMP · маленький вид — масштаб HUD · без скрытия задних линий', font=font, fill='#99b8cc')
    canvas.save(OUT / 'wire_comparison.png')


def main():
    assert shutil.disk_usage(ROOT).free > 4 * 1024**3
    (OUT / 'assets').mkdir(parents=True, exist_ok=True)
    manifest = json.loads((BASE / 'manifest.json').read_text('utf8'))
    src = Path(manifest['cmp'])
    assert source.sha(src) == manifest['cmp_sha256'], 'Inspect manual CMP changes first'
    assert source.sha(Path(manifest['source']['working_blend'])) == manifest['source']['working_blend_sha256']
    live = source.DATA / 'solar/depot_terminal.cmp'
    live_hp = source.controls.extract(live)['hardpoints']
    staged_hp = {h['name']: h['values'] for h in source.controls.extract(src)['hardpoints']}
    changed = [h['name'] for h in live_hp if staged_hp.get(h['name']) != h['values']]
    assert not changed, ('Reconcile manual hardpoints first', changed)
    write(OUT / 'live_authority_check.json', dict(path=str(live), sha256=source.sha(live),
          live_hardpoints=len(live_hp), changed_hardpoints=changed, read_only=True))
    header, before = source.mesh.read_tree(src.read_bytes())
    assert not decode_wire(before), 'Source now has authored wire: inspect before replacing'
    donor = source.DATA / 'solar/dockable/trading_outpost_lod.cmp'
    _, donor_nodes = source.mesh.read_tree(donor.read_bytes())
    reference = decode_wire(donor_nodes)
    authored, features = contours()
    nodes = copy.deepcopy(before)
    add_wire(nodes, authored, manifest)
    salt, renamed, resources = salt_resources(nodes, manifest)
    target = OUT / 'assets/depot_terminal.cmp'
    target.write_bytes(source.mesh.write_tree(header, nodes))
    _, after = source.mesh.read_tree(target.read_bytes())
    actual = decode_wire(after)
    assert actual.keys() == authored.keys() == {'Root', 'upper_tower', 'lower_tower'}
    for owner in actual:
        assert np.allclose(actual[owner], authored[owner], atol=2e-5)
    previous_levels, _ = read_levels(src)
    new_levels, _ = read_levels(target)
    for level in range(4):
        a = [(g['part'], g['material'], g['corners'].tobytes()) for g in previous_levels[level]]
        b = [(g['part'], g['material'], g['corners'].tobytes()) for g in new_levels[level]]
        assert a == b, ('Render mesh changed', level)
    old_hp = source.controls.extract(src)
    new_hp = source.controls.extract(target)
    assert [(h['name'], h['values']) for h in old_hp['hardpoints']] == [(h['name'], h['values']) for h in new_hp['hardpoints']]
    rig = lambda ns: {p: n.blob for p, n in source.mesh.walk(ns) if '/Cmpnd/Cons/' in p or '/Animation/' in p}
    assert rig(before) == rig(after)
    assert not any(n.name.lower() in ('material library', 'texture library') for _, n in source.mesh.walk(after))
    sur = OUT / 'assets/depot_terminal.sur'
    shutil.copyfile(manifest['sur']['path'], sur)
    shutil.copyfile(BASE / 'geometry.json', OUT / 'geometry.json')
    write(OUT / 'authoring_controls.json', new_hp)
    mat = test_mat()
    write(OUT / 'wire.json', dict(parts=actual, features=features, coordinates='native world',
          source=str(src), source_sha256=manifest['cmp_sha256']))
    report = dict(cmp_sha256=source.sha(target), source=str(src), source_sha256=manifest['cmp_sha256'],
                  reference=str(donor), reference_sha256=source.sha(donor),
                  reference_edges={k: len(v) for k, v in reference.items()}, edges={k: len(v) for k, v in actual.items()},
                  render_lods_exact=True, lod_triangles=manifest['lod_triangles'], hardpoints_exact=True,
                  constructs_and_animation_exact=True, no_bays_panels_docks=True, installed=False)
    write(OUT / 'wire_check.json', report)
    preview(reference, actual)
    write(OUT / 'manifest.json', dict(manifest, cmp=str(target), cmp_sha256=source.sha(target), salt=salt,
          resource_mapping=resources, private_resource_renames=renamed,
          sur=dict(path=str(sur), sha256=source.sha(sur), unchanged=True),
          previous_cmp=str(src), previous_cmp_sha256=manifest['cmp_sha256'], wire=report, test_mat=mat, installed=False))
    print(json.dumps(dict(cmp=str(target), edges=report['edges'], test_mat=mat['path']), indent=2))


if __name__ == '__main__':
    main()
