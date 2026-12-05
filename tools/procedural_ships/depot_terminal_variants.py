"""Four offline terminal identities, native letter patches and a shared SUR03."""
import copy
import json
import os
import shutil
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import depot_terminal_wire as wire
from depot_terminal_lod_reference import read_levels, write

source = wire.source
ROOT = wire.ROOT
BASE = wire.TOPIC / 'prototypes/dt16_sur_03'
OUT = wire.TOPIC / 'variants'
NUMS = {135985979, 4068125644}


def letter_uv(uv, owner, letter):
    values = np.asarray(uv).copy()
    old_column = 0 if owner.startswith('dock_front_') else 1
    u = values[..., 0] - old_column * .25
    selected = (u > .025) & (u < .24) & (values[..., 1] > .76) & (values[..., 1] < .98)
    values[..., 0] += selected * (ord(letter) - ord('A') - old_column) * .25
    values[..., 1] -= selected * .75
    return values, int(selected.sum())


def main():
    assert shutil.disk_usage(ROOT).free > 3 * 1024**3
    assets = OUT / 'assets'
    assets.mkdir(parents=True, exist_ok=True)
    baseline = json.loads((BASE / 'manifest.json').read_text('utf8'))
    original = Path(baseline['cmp'])
    live = source.DATA / 'solar/DOCKABLE/depot_terminal.cmp'
    assert source.sha(original) == baseline['cmp_sha256']
    assert source.sha(live) == baseline['cmp_sha256'], 'Inspect manual controls before cloning'
    working = baseline['source']
    assert source.sha(Path(working['working_blend'])) == working['working_blend_sha256']
    common_sur = assets / 'depot_terminal.sur'
    original_sur = Path(baseline['sur']['path'])
    assert source.sha(original_sur) == baseline['sur']['sha256']
    if common_sur.exists():
        assert common_sur.read_bytes() == original_sur.read_bytes()
    else:
        shutil.copyfile(original_sur, common_sur)
    original_levels, original_stats = read_levels(original)
    header, original_nodes = source.mesh.read_tree(original.read_bytes())
    original_wire = wire.decode_wire(original_nodes)
    # This file is a reference for HP positions, not another geometry copy.
    geometry = Path(baseline['geometry'])
    libraries = [source.DATA / 'solar/solar_mat_dockable02.mat',
                 source.DATA / 'solar/solar_mat_misc01.mat', source.DATA / 'fx/envmapbasic.mat']
    materials = source.audit.material_table(libraries)
    needed = {g['material'] for groups in original_levels.values() for g in groups}
    # LOD atlas is external and may still be the explicitly requested test MAT.
    if not needed <= materials.keys():
        libraries.append(Path(baseline['test_mat']['path']))
        materials.update(source.audit.material_table(libraries[-1:]))
    assert needed <= materials.keys(), needed - materials.keys()
    assert all(materials[mid]['image'] is not None for mid in needed)
    write(OUT / 'materials.json', dict(libraries=[dict(path=str(p), sha256=source.sha(p)) for p in libraries],
        materials={mid: {k: v for k, v in materials[mid].items() if k != 'image'} for mid in sorted(needed)},
        created_materials=False, created_textures=False, shared_libraries_unchanged=True))
    for mat in materials.values():
        if mat['image'] is not None:
            mat['image'].thumbnail((1024, 1024))  # Review-only memory, native payloads stay intact.
    rows = []
    all_names = set()
    all_crcs = set()
    for letter in 'ABCD':
        code = 'depot_terminal_' + letter.lower()
        folder = OUT / letter.lower()
        folder.mkdir(exist_ok=True)
        nodes = copy.deepcopy(original_nodes)
        owners = {v['file'].lower(): k for k, v in baseline['resource_mapping'].items()}
        library = source.mesh.child(nodes[0], 'VMeshLibrary')
        meshes = {source.mesh.crc(n.name): n for n in library.children}
        seen = set()
        changed = []
        for path, ref in source.mesh.walk(nodes):
            if not path.lower().endswith('/vmeshref'):
                continue
            owner = owners[path.split('/')[2].lower()]
            if not owner.startswith('dock_'):
                continue
            mesh_crc = struct.unpack_from('<I', ref.blob, 4)[0]
            if not mesh_crc or mesh_crc in seen:
                continue
            seen.add(mesh_crc)
            leaf = source.mesh.child(meshes[mesh_crc], 'VMeshData')
            raw = bytearray(leaf.blob)
            _, _, ng, ni, fvf, nv = struct.unpack_from('<II4H', raw)
            assert fvf == 0x112
            vertices = np.frombuffer(raw, '<f4', offset=16 + ng * 12 + ni * 2).reshape(nv, 8)
            count = 0
            for i in range(ng):
                material, first, last, _, _ = struct.unpack_from('<I4H', raw, 16 + i * 12)
                if material in NUMS:
                    vertices[first:last+1, 6:8], n = letter_uv(vertices[first:last+1, 6:8], owner, letter)
                    count += n
            assert count > 0, path
            leaf.blob = bytes(raw)
            changed.append(dict(owner=owner, path=path, vertices=count))
        assert len(changed) == 16  # Four moving leaves, all four LODs.
        salt, mapping, resources = wire.salt_resources(nodes, baseline, code)
        names = {name.lower() for name in mapping.values()}
        crcs = {source.mesh.crc(name) for name in names}
        assert len(crcs) == len(names) and not names & all_names and not crcs & all_crcs
        all_names.update(names)
        all_crcs.update(crcs)
        target = assets / (code + '.cmp')
        assert not target.exists(), 'Preserve an existing variant; review before rebuilding'
        target.write_bytes(source.mesh.write_tree(header, nodes))
        # Native loader replaces CMP extension with SUR. Keep one physical SUR
        # with four matching names instead of designing four collision variants.
        sur_alias = assets / (code + '.sur')
        os.link(common_sur, sur_alias)
        assert os.path.samefile(common_sur, sur_alias)
        actual, stats = read_levels(target)
        write(folder / 'dock_readback.json', {level: [g for g in groups if g['part'].startswith('dock_')]
              for level, groups in actual.items()})
        assert stats['triangles'] == original_stats['triangles']
        assert stats['switches'] == original_stats['switches']
        for level, groups in actual.items():
            for old, new in zip(original_levels[level], groups):
                assert old['part'] == new['part'] and old['material'] == new['material']
                a, b = old['corners'], new['corners']
                assert np.array_equal(a[..., :6], b[..., :6])
                expected = a[..., 6:8]
                if old['part'].startswith('dock_') and old['material'] in NUMS:
                    expected, _ = letter_uv(expected, old['part'], letter)
                assert np.allclose(expected, b[..., 6:8], rtol=0, atol=6e-8)
        # Reversing only the resource renames and planned UV writes must recover
        # every other original UTF leaf byte-for-byte, including HP/Cons/Animation.
        before = {p: n.blob for p, n in source.mesh.walk(original_nodes) if not n.children}
        after = {}
        reverse = {b: a for a, b in mapping.items()}
        crc_reverse = {source.mesh.crc(b): source.mesh.crc(a) for a, b in mapping.items() if b.endswith('.vms')}
        for path, node in source.mesh.walk(nodes):
            if node.children:
                continue
            old_path = '/'.join(reverse.get(bit, bit) for bit in path.split('/'))
            blob = node.blob
            if path.lower().endswith(('/vmeshref', '/vwiredata')):
                raw = bytearray(blob)
                crc = struct.unpack_from('<I', raw, 4)[0]
                if crc:
                    struct.pack_into('<I', raw, 4, crc_reverse[crc])
                blob = bytes(raw)
            elif '/Cmpnd/' in path and path.endswith('/File name'):
                blob = reverse[source.mesh.string(blob)].encode() + b'\0'
            elif path.endswith('/VMeshData'):
                # Positions/normals/materials/indices already verified from readback;
                # also compare the raw mesh headers and all non-UV vertex bytes.
                raw, old = bytearray(blob), before[old_path]
                _, _, ng, ni, fvf, nv = struct.unpack_from('<II4H', raw)
                offset = 16 + ng * 12 + ni * 2
                for i in range(nv):
                    uv = offset + i * 32 + 24
                    raw[uv:uv+8] = old[uv:uv+8]
                blob = bytes(raw)
            after[old_path] = blob
        assert before == after, 'Unexpected control, geometry or resource change'
        reread = source.mesh.read_tree(target.read_bytes())[1]
        hud = wire.decode_wire(reread)
        assert all(np.array_equal(original_wire[k], hud[k]) for k in original_wire)
        controls = source.controls.extract(target)
        write(folder / 'authoring_controls.json', controls)
        report = dict(letter=letter, both_docks=True, all_four_lods=True, changed_uv_meshes=changed,
            unchanged_geometry_normals_materials=True, unchanged_hardpoints_joints_animation=True,
            unchanged_hud=True, triangles=stats['triangles'], switches=stats['switches'],
            unique_private_resources=len(names), shared_sur_same_file=True,
            cmp_sha256=source.sha(target), sur_sha256=source.sha(common_sur), installed=False)
        write(folder / 'variant_check.json', report)
        manifest = copy.deepcopy(baseline)
        manifest.update(cmp=str(target), cmp_sha256=source.sha(target), salt=salt,
            resource_mapping=resources, private_resource_renames=mapping, geometry=str(geometry),
            variant=report, previous_cmp=str(original), previous_cmp_sha256=baseline['cmp_sha256'],
            source_to_clone=working, source=None, installed=False)
        manifest['sur'].update(path=str(sur_alias), shared_path=str(common_sur), shared_alias=True)
        write(folder / 'manifest.json', manifest)
        # Actual readback faces on both ends; no re-generated stand-in mesh.
        for side, sign, z in [('front', 1, 74.25255), ('rear', -1, -81.45255)]:
            groups = [g for g in actual[0] if g['part'].startswith('dock_'+side+'_') or g['part'] == side+'_face']
            source.audit.render(groups, materials, np.array([0, -12, z]), 27,
                (0, 0, sign), 600, 'texture').save(folder / (side + '.png'))
        rows.append(dict(letter=letter, code=code, manifest=str(folder/'manifest.json'),
                         cmp=str(target), cmp_sha256=source.sha(target), salt=salt,
                         sur_alias=str(sur_alias), private_names=sorted(names)))
        print(code, stats['triangles'], 'verified; shared SUR03', flush=True)
    sheet = Image.new('RGB', (2400, 1260), (24, 29, 37))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 24)
    for col, row in enumerate(rows):
        for index, side in enumerate(('front', 'rear')):
            y = index * 630
            sheet.paste(Image.open(OUT/row['letter'].lower()/(side+'.png')), (col*600, y+30))
            draw.text((col*600+20, y+3), row['letter']+' / '+side, font=font, fill='white')
    sheet.save(OUT/'dock_letters.png')
    write(OUT/'variants.json', dict(variants=rows, shared_sur=str(common_sur),
        sur_sha256=source.sha(common_sur), source_cmp=str(original), source_cmp_sha256=source.sha(original),
        semantic_parts_and_hardpoints_preserved=True, cross_variant_resource_crcs_unique=True,
        source_blend=working, installed=False, archive_created=False))
    assert source.sha(live) == baseline['cmp_sha256']


if __name__ == '__main__':
    main()
