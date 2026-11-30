"""UV-only baydoor correction on UV15; retain both exported user HP sets."""
import copy
import json
import shutil
from pathlib import Path
import numpy as np
import bw_elite_b04_uv_15 as prev

b, f = prev.b, prev.f
OUT = prev.OUT.parent/'b04_uv_16'
A = prev.A
METAL = f.mesh.crc('metal03D')
PANEL_D = f.mesh.crc('pir_bw_panel_256D')


def main():
    assert shutil.disk_usage(b.ROOT).free > 3*1024**3
    old_manifest = json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    for key in ('export', 'animated_export'):
        entry = old_manifest[key]
        assert f.digest(Path(entry['path'])) == entry['sha256'], 'New manual CMP edits: pin/adopt before rebuild'
    if (OUT/'manifest.json').exists():
        prior = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
        for key in ('export', 'animated_export'):
            entry = prior[key]; path = Path(entry['path'])
            assert not path.exists() or f.digest(path) == entry['sha256'], f'Preserve manual edits first: {path}'
    OUT.mkdir(exist_ok=True); (OUT/'references').mkdir(exist_ok=True)
    ref = OUT/'references/review_01.png'
    if not ref.exists(): shutil.copyfile('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-Is6XsX.png', ref)
    b.dump(OUT/'references/manifest.json', [dict(path=str(ref), sha256=f.digest(ref))])
    data = json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    original = copy.deepcopy(data)
    assert data['materials'][str(PANEL_D)]['name'] == 'pir_bw_panel_256D'
    changes = {}; total_inner = 0
    for obj in data['objects']:
        top = inner = 0
        for group in obj['groups']:
            rows = np.array(group['corners'])
            if group['material'] == METAL:
                assert obj['owner'].startswith('baydoor') or obj['name'].startswith('Octagonal_upper')
                group['material'] = PANEL_D
                for t in rows:
                    axis = int(np.argmax(abs(t[0, 3:6])))
                    if axis == 1:
                        # Common metric chart for the floor and leaf backs.
                        t[:, 6:8] = np.c_[.035+(t[:, 0]+.943)*.45, .040+(t[:, 2]-.389)*.45]
                    elif axis == 0:
                        t[:, 6:8] = np.c_[.035+(t[:, 2]-.389)*.45, .975-(t[:, 1]-1.082)*.45]
                    else:
                        t[:, 6:8] = np.c_[.035+(t[:, 0]+.943)*.45, .975-(t[:, 1]-1.082)*.45]
                inner += len(rows)
            elif obj['owner'].startswith('baydoor') and group['material'] == A:
                for t in rows:
                    if t[0, 4] > .90:
                        # One unmirrored chart across BOTH leaves. Same physical
                        # scale in X/Z, about 2.5x the former texel density.
                        t[:, 6:8] = np.c_[.045+(t[:, 0]+.943)*.47, .025+(t[:, 2]-.389)*.47]
                        top += 1
            else: continue
            group['corners'] = rows.tolist()
        if top or inner:
            changes[obj['name']] = dict(top_triangles=top, interior_triangles=inner, type='UV/material only')
        total_inner += inner
    assert len(changes) == 3 and total_inner == 171
    geometry_exact = all(np.array_equal(np.array(g['corners'])[:, :, :6], np.array(h['corners'])[:, :, :6])
        for a, c in zip(original['objects'], data['objects']) for g, h in zip(a['groups'], c['groups']))
    assert geometry_exact
    exact = [a['name'] for a, c in zip(original['objects'], data['objects']) if a == c]
    assert len(exact) == 35
    data['sources'][str(prev.OUT/'geometry.json')] = f.digest(prev.OUT/'geometry.json')
    b.dump(OUT/'geometry.json', data)
    world = {}
    for obj in data['objects']:
        for group in obj['groups']: world.setdefault(obj['owner'], []).append(dict(group, corners=np.array(group['corners'])))
    world = {k: f.merge(v) for k, v in world.items()}
    manifest = copy.deepcopy(old_manifest); hp_checks = []
    for key, animated, name in [('export', False, 'bw_pir_elite_b04_review_open.cmp'),
                                ('animated_export', True, 'bw_pir_elite_b04_animated.cmp')]:
        source = Path(old_manifest[key]['path'])
        header, nodes = f.mesh.read_tree(source.read_bytes())
        result = b.export(header, nodes, world, ('Sc_extend wing', 0), OUT/name, animated=animated)
        new = f.mesh.read_tree((OUT/name).read_bytes())[1]
        assert prev.hp_leaves(nodes) == prev.hp_leaves(new)
        def rig(tree):
            return {p:n.blob for p,n in f.mesh.walk(tree) if not n.children and
                    ('/animation/' in p.lower() or '/cmpnd/cons/' in p.lower())}
        assert rig(nodes) == rig(new)
        hp_checks.append(dict(path=str(OUT/name), sha256=result['sha256'], source=str(source),
            source_sha256=f.digest(source), all_57_hardpoints_byte_exact=True, constructs_animation_exact=True))
        manifest[key] = result
    manifest.update(revision='B04 UV/16 — baydoor exterior scale and native dark panel256 interior',
        baseline=str(prev.OUT/'geometry.json'), sources=data['sources'], authored_changes=changes,
        uv_recipes=dict(outer='shared XZ chart, uniform 0.47 UV/unit, panel128',
            interior='uniform 0.45 UV/unit, native pir_bw_panel_256D, floor/walls/leaf backs'),
        reference_priority=['UV15 plus one baydoor UV review'],
        cargo_metal_triangles=0, external_cargo_library=str(b.MAT), cargo_dark_panel_triangles=total_inner,
        animation_source=dict(path=old_manifest['animated_export']['path'], sha256=old_manifest['animated_export']['sha256']))
    palette = prev.OUT/'b04_review_palette.mat'
    if not palette.exists(): palette = prev.OUT.parent/'b04_uv_13/b04_review_palette.mat'
    assert f.digest(palette) == old_manifest['external_prototype_palette']['sha256']
    shutil.copyfile(palette, OUT/'b04_review_palette.mat')
    manifest['external_prototype_palette']['path'] = str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'manifest.json', manifest)
    b.dump(OUT/'hardpoint_validation.json', dict(total=57, authoritative_source=str(prev.HP_SOURCE),
        authoritative_sha256=prev.HP_HASH, exports=hp_checks))
    b.dump(OUT/'scope_validation.json', dict(geometry_normals_and_triangle_order_exact=True,
        triangle_count=manifest['total_triangles'], exact_objects=exact, changes=changes,
        material_definitions_exact=original['materials']==data['materials'], topology_unchanged=True,
        cargo_walls_floor_and_leaf_backs_material='pir_bw_panel_256D'))
    print('UV16:', manifest['total_triangles'], 'triangles; 35 exact objects; 57 HP byte-exact in both exports')


if __name__ == '__main__': main()
