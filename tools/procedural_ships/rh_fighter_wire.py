"""Authored HUD contours on the installed F01 fighter. Offline CMP only."""
import copy
import json
import secrets
import shutil
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

import rh_fighter_final as d
import rh_fighter_f01_body as body
from rh_pir_elite_build import salt_tree

f = d.f
SOURCE = d.GAME / 'DATA/ships/rheinland/rh_pir_fighter/rh_pir_fighter.cmp'
EXPECTED = 'b6e5765825c6f1626b29837cabbc45f24d821f981e42e9c5ca5a0f15799101f0'
OUT = d.OUT / 'wire_revision'
TARGET = OUT / 'rh_pir_fighter.cmp'


def decode(nodes):
    libraries = {f.mesh.crc(p.split('/')[-2]): f.audit.decode(n.blob)[0]
                 for p, n in f.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    result = {}
    for file, owner in f.component_map(nodes).items():
        part = f.mesh.child(nodes[0], file)
        raw = f.mesh.child(f.mesh.child(part, 'VMeshWire'), 'VWireData').blob
        size, crc, bias, nv, ni, total = struct.unpack_from('<II4H', raw)
        ids = np.frombuffer(raw, '<u2', offset=16)
        assert size == 16 and ni == len(ids) and ni % 2 == 0
        assert nv == len(set(ids)) == total
        if ni:
            assert max(ids) + bias < len(libraries[crc])
        result[owner] = libraries[crc][bias + ids, :3].reshape(-1, 2, 3)
    return result


def authored_root():
    source = d.read('blender_input.json')
    objects = {o['name']: o['groups'] for o in source['original_objects']}
    origin = np.array(source['origin_offset'])
    features = {}

    def chain(name, points, closed=False, rebase=True):
        p = np.array(points, float) - (origin if rebase else 0)
        if closed:
            p = np.concatenate((p, p[:1]))
        features.setdefault(name, []).extend(np.stack((p[:-1], p[1:]), axis=1))

    # Native cabin: continuous longitudinal ribs and two lower belts. Do not
    # expose the arbitrary diagonals of its convex triangulation in the HUD.
    cabin = d.points(objects['Native_cabin'])
    tree = cKDTree(cabin)

    def cabin_chain(points, closed=False):
        distances, indices = tree.query(points)
        assert distances.max() < .025, distances.max()
        chain('native_cabin', cabin[indices], closed=closed, rebase=False)

    top = [[-.8296, .2443, -3.695], [-.8313, -.0582, -4.6319], [-.3649, -.0582, -4.8669]]
    lip = [[-1.6254, -3.0972, -3.8939], [-1.336, -3.0972, -5.4176],
           [-1.0355, -3.0949, -5.9859], [-.6082, -3.0949, -6.2326]]
    chin = [[-.3071, -3.7181, -4.375], [-.6237, -3.7181, -4.9233], [-.3071, -3.7181, -5.4717]]
    for half in (top, lip, chin):
        cabin_chain(half + [[-x, y, z] for x, y, z in reversed(half)], closed=True)
    for sign in (-1, 1):
        for profile in (
            [top[1], [-.9579, -.4303, -4.804], [-1.0899, -1.0057, -5.1665],
             [-1.1682, -1.5458, -5.3382], lip[1]],
            [top[2], [-.4626, -1.1843, -5.8801], [-.532, -1.8123, -6.082], lip[-1]],
            [top[0], lip[0]], [lip[0], chin[0]], [lip[-1], chin[-1]],
        ):
            cabin_chain([[sign*abs(x), y, z] for x, y, z in profile])
    # Follow the real shoulder and keel stations. No convex chords across steps.
    for sign in (-1, 1):
        side = 'port' if sign < 0 else 'starboard'
        chain(side + '_flank', [[sign * body.s.side_x(z, y), y, z]
                               for z, y in body.OUTLINE], closed=True)
        chain(side + '_roof', [[sign * body.roof_w(z), y, z] for z, y in body.ROOF])
        chain(side + '_keel', [[sign * .98, y - .20, z] for z, y in body.s.SIDE[5:]])
        # A single large angular well identifies the side's changing plane.
        chain(side + '_vent_mouth', [[sign * body.s.side_x(z, y), y, z]
                                     for z, y in body.VENT], closed=True)
    for z in (-4.25, -1.50, -.70, 1.30, 2.24):
        y = float(np.interp(z, body.TOP[:, 0], body.TOP[:, 1]))
        w = body.s.side_x(z, y)
        chain('shoulder_sections', [[-w, y, z], [-body.roof_w(z), body.roof_y(z), z],
                                    [body.roof_w(z), body.roof_y(z), z], [w, y, z]])
    for z, y in body.s.SIDE[[5, 10]]:
        w = body.s.side_x(z, y)
        chain('keel_sections', [[-w, y, z], [-.98, y-.20, z],
                               [.98, y-.20, z], [w, y, z]])

    # The short neck is already convex in the actual model; take its real creases.
    blob, vertices = f.mesh.pack(f.merge(d.packed(objects['Native_cabin_transition'])))
    raw = f.clean_feature_wire(blob, 0, angle=35)
    ids = np.frombuffer(raw, '<u2', offset=16)
    features['neck'] = [line for line in vertices[ids, :3].reshape(-1, 2, 3)
                        if np.linalg.norm(line[1]-line[0]) > .20]

    # Two coaxial, equally sampled rims. A convex decimator had made each rim
    # irregular and inserted diagonal connections across the drum's thickness.
    p = d.points(objects['Armored_transverse_drum'])
    lo, hi = p.min(0), p.max(0)
    center = (lo + hi) / 2
    radius = (hi[0] - lo[0]) / 2
    angles = np.arange(32) * np.pi / 16
    rings = []
    for z in (lo[2] + .07, hi[2] - .07):
        ring = np.column_stack((radius*np.cos(angles), center[1] + radius*np.sin(angles),
                                np.full(32, z)))
        rings.append(ring)
        chain('drum_rims', ring, closed=True, rebase=False)
    for i in range(0, 32, 4):
        chain('drum_thickness', [rings[0][i], rings[1][i]], rebase=False)
    drum_error = float(cKDTree(p).query(np.concatenate(rings))[0].max())
    assert drum_error < 2e-5, drum_error

    # Retain the little stern receiver below the drum, without its thin ribs.
    for name in ('Tapered_lower_receiver',):
        blob, vertices = f.mesh.pack(f.merge(d.packed(objects[name])))
        raw = f.clean_feature_wire(blob, 0, angle=40)
        ids = np.frombuffer(raw, '<u2', offset=16)
        features[name] = [line for line in vertices[ids, :3].reshape(-1, 2, 3)
                          if np.linalg.norm(line[1]-line[0]) > .25]

    unique = {}
    for lines in features.values():
        for line in lines:
            if np.linalg.norm(line[1]-line[0]) < 1e-5:
                continue
            key = tuple(sorted(tuple(p.round(5)) for p in line))
            unique[key] = line
    return np.array(list(unique.values())), features, dict(
        drum_radius=radius, drum_center=center, ring_segments=32,
        drum_rim_vertex_error=drum_error, stations=body.ROOF,
        feature_edges={name: len(lines) for name, lines in features.items()})


def replace_root(nodes, lines):
    file = next(file for file, name in f.component_map(nodes).items() if name == 'Root')
    part = f.mesh.child(nodes[0], file)
    wire = f.mesh.child(f.mesh.child(part, 'VMeshWire'), 'VWireData')
    old_crc = struct.unpack_from('<I', wire.blob, 4)[0]
    library = f.mesh.child(nodes[0], 'VMeshLibrary')
    # Replace only the dedicated root wire backing, never a render VMesh.
    render_crcs = {struct.unpack_from('<I', n.blob, 4)[0] for p, n in f.mesh.walk(nodes)
                   if p.lower().endswith('/vmeshref')}
    assert old_crc not in render_crcs
    backing = next(n for n in library.children if f.mesh.crc(n.name) == old_crc)
    vertices = {}
    for line in lines:
        for p in line:
            vertices.setdefault(tuple(p.round(5)), len(vertices))
    gs = f.local_geometry(nodes)[file]
    valid = dict(gs[0], corners=gs[0]['corners'][:1], unused=204)
    raw, vv = f.mesh.pack([valid])
    bias = len(vv)
    extra = np.zeros((len(vertices), 8), '<f4')
    extra[:, :3] = list(vertices)
    extra[:, 4] = 1
    raw = bytearray(raw)
    struct.pack_into('<H', raw, 14, bias + len(extra))
    raw += extra.tobytes()
    f.mesh.child(backing, 'VMeshData').blob = bytes(raw)
    ids = [vertices[tuple(p.round(5))] for line in lines for p in line]
    wire.blob = (struct.pack('<II4H', 16, old_crc, bias, len(vertices), len(ids), len(vertices))
                 + np.array(ids, '<u2').tobytes())


def check(before, after, expected):
    names = f.component_map(before)
    newnames = f.component_map(after)
    counts = []
    for level in range(3):
        a = {names[k]: gs for k, gs in f.local_geometry(before, level).items()}
        b = {newnames[k]: gs for k, gs in f.local_geometry(after, level).items()}
        assert a.keys() == b.keys()
        for name, groups in a.items():
            assert len(groups) == len(b[name])
            for x, y in zip(groups, b[name]):
                assert x['material'] == y['material']
                assert np.array_equal(x['corners'], y['corners']), (level, name)
        counts.append(sum(len(g['corners']) for gs in a.values() for g in gs))
    for tag in ('Animation', 'Cmpnd'):
        a, b = [f.mesh.child(ns[0], tag) for ns in (before, after)]
        if tag == 'Cmpnd':
            a, b = [f.mesh.child(n, 'Cons') for n in (a, b)]
        assert [(p, n.blob) for p, n in f.mesh.walk([a])] == [(p, n.blob) for p, n in f.mesh.walk([b])]
    a, b = [d.hardpoints(ns) for ns in (before, after)]
    assert a.keys() == b.keys()
    for name, hp in a.items():
        assert hp['leaves'] == b[name]['leaves'] and hp['owner'] == b[name]['owner']
    zero, _ = f.audit.transforms(after)
    flight, _ = f.audit.transforms(after, ('Sc_extend wing', 0))
    newwire, oldwire = decode(after), decode(before)
    for file, owner in newnames.items():
        if owner == 'Root':
            assert np.allclose(newwire[owner], expected, atol=6e-6)
        else:
            assert np.array_equal(newwire[owner], oldwire[owner])
        if len(newwire[owner]):
            assert all(np.allclose(x, y, atol=2e-6) for x, y in zip(zero[file.lower()], flight[file.lower()]))
    assert not any(n.name.lower() in ('material library', 'texture library') for _, n in f.mesh.walk(after))
    return dict(lod_triangles=counts, hardpoints=len(a), exact_render_geometry_uv_normals=True,
                exact_hp_leaves_and_owners=True, exact_animation_and_constructs=True,
                unchanged_other_wire_parts=True, static_flight_wire=True,
                wire_edges={k: len(v) for k, v in newwire.items()})


def previews(old, new):
    size = 2
    canvas = Image.new('RGB', (1600*size, 1320*size), '#0c1825')
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 20*size)
    small = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 16*size)
    views = [('Сбоку', [0, 0, 1], [0, -1, 0]),
             ('Сверху', [1, 0, 0], [0, 0, 1]),
             ('Сзади', [1, 0, 0], [0, -1, 0]),
             ('Объём', [.8, 0, .6], [.3, -.8660254, -.4])]
    allpoints = np.concatenate([a.reshape(-1, 3) for a in new.values() if len(a)])
    for col, (title, wires) in enumerate((('Было', old), ('Новый контур', new))):
        draw.text((size*(col*800+25), size*14), title, font=font, fill='white')
        for row, (label, right, down) in enumerate(views):
            projection = np.array([right, down]).T
            points = allpoints @ projection
            lo, hi = points.min(0), points.max(0)
            center = (lo+hi)/2
            scale = min(580/(hi-lo)[0], 240/(hi-lo)[1])
            draw.text((size*(col*800+20), size*(row*310+60)), label, font=small, fill='#aac3d7')
            for owner, lines in wires.items():
                color = '#b3e8fa' if owner == 'Root' else '#7bacc7'
                for edge in lines:
                    projected = edge @ projection - center
                    large = (projected*scale + [col*800+325, row*310+200])*size
                    draw.line([tuple(p) for p in large], fill=color, width=size)
                    hudscale = min(140/(hi-lo)[0], 140/(hi-lo)[1])
                    hud = (projected*hudscale + [col*800+710, row*310+200])*size
                    draw.line([tuple(p) for p in hud], fill=color, width=size)
    draw.text((30*size, 1290*size), 'VWireData из CMP • справа в каждой ячейке — масштаб HUD • офлайн, без скрытия задних линий',
              font=small, fill='#aac3d7')
    canvas.resize((1600, 1320), Image.Resampling.LANCZOS).save(OUT/'comparison.png')


def main():
    assert f.digest(SOURCE) == EXPECTED, 'Installed source changed: reconcile before rebuilding'
    assert shutil.disk_usage(d.ROOT).free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    header, before = d.tree(SOURCE)
    nodes = copy.deepcopy(before)
    old = decode(before)
    lines, features, design = authored_root()
    replace_root(nodes, lines)
    salt = secrets.token_hex(6)
    resources = salt_tree(nodes, salt)
    TARGET.write_bytes(f.mesh.write_tree(header, nodes))
    _, after = d.tree(TARGET)
    validation = check(before, after, lines)
    new = decode(after)
    previews(old, new)
    controls = dict(hardpoints=d.hardpoints(after),
                    native_leaves={p: n.blob.hex() for p, n in f.mesh.walk(after)
                                   if n.blob and ('/Cmpnd/' in p or '/Animation/' in p)})
    d.dump(OUT/'authoring_controls.json', controls)
    d.dump(OUT/'wire.json', dict(parts=new, features=features, before=old,
                                pose='static flight; native coordinates'))
    d.dump(OUT/'manifest.json', dict(source=str(SOURCE), source_sha256=EXPECTED,
        output=str(TARGET), sha256=f.digest(TARGET), export_salt=salt, private_resources=resources,
        geometry_source=str(d.OUT/'blender_input.json'), geometry_source_sha256=f.digest(d.OUT/'blender_input.json'),
        design=design, validation=validation, installed=False, game_launched=False,
        unchanged_external_files={str(p): f.digest(p) for p in (SOURCE, SOURCE.with_suffix('.sur'), d.MAT)}))
    print(json.dumps(validation, indent=2), flush=True)
    print(TARGET, flush=True)


if __name__ == '__main__':
    main()
